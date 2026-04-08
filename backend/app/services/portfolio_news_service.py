"""portfolio news radar: live-first news feed ranked by portfolio exposure.

design notes
------------
- I keep this service live-first on purpose: news always come from NewsClient,
  never from the parquet cache used by the research-oriented SentimentService.
- shared scoring: FinBERT runs through finbert_scorer.score_batch in a single
  forward pass for all collected headlines.
- exposure: position weights intentionally prefer the latest OHLCV close when
  it exists, and only fall back to stored DB price if market data is missing.
  that lets the response be honest about freshness instead of pretending the
  stored position price is a live market observation.
- sector expansion: peers come from SectorResolver.full_map() — known tickers
  in the same sector that the user does NOT hold. each peer is fetched
  independently so the resulting items still carry a real ticker.
- degradation:
  * `source_status="unavailable"` when every upstream call rejects (missing
    API key, auth error, etc.) — distinct from "no news today";
  * `source_status="degraded"` when at least one fetch failed but others
    succeeded;
  * `source_status="ok"` only when every attempted fetch returned cleanly.
"""
from __future__ import annotations

import asyncio
import logging
from dataclasses import dataclass, field
from datetime import datetime, timedelta, timezone
from decimal import Decimal
from typing import Iterable
from uuid import UUID

import httpx
import numpy as np
import pandas as pd
from sqlalchemy.orm import Session

from app.clients.news_client import NewsClient
from app.ml.finbert_scorer import finbert_scorer
from app.repositories.portfolio import PortfolioRepository
from app.schemas.news_radar import (
    NewsRadarItem,
    PortfolioNewsRadarResponse,
    PortfolioNewsSummary,
    SourceStatus,
)
from app.services.data_loader import load_ohlcv_frame
from app.services.market_service import MarketDataService
from app.services.sector_resolver import SectorResolver
from app.utils.news_normalizer import (
    NormalizedNewsItem,
    dedupe as dedupe_news_items,
    normalize as normalize_news_item,
)


logger = logging.getLogger(__name__)


# relevance weights — sum should equal 1.0
W_EXPOSURE = 0.40
W_RECENCY = 0.20
W_DIRECT = 0.15
W_INTENSITY = 0.15
W_SECTOR = 0.10

HIGH_EXPOSURE_THRESHOLD = 0.10  # 10% of portfolio
NEGATIVE_SENTIMENT_THRESHOLD = -0.15

# limits to keep latency / quota under control
MAX_POSITIONS_FETCHED = 15
MAX_SECTORS_EXPANDED = 3
MAX_TOP_ALERTS = 5

# anything older than 1 trading day is surfaced as "stale" — matches the
# schema contract in PortfolioNewsRadarResponse.prices_stale_days, which says
# "null when prices are fresh (<= 1 trading day)".
STALE_PRICE_THRESHOLD_TRADING_DAYS = 1


# ---------------------------------------------------------------------------
# fetch outcome — distinguishes "no source" from "source returned nothing"
# ---------------------------------------------------------------------------


@dataclass
class _FetchOutcome:
    raw: list[dict] = field(default_factory=list)
    ok: bool = True            # the request itself completed without errors
    unavailable: bool = False  # the source is not configured / auth-rejected


@dataclass
class PositionWithExposure:
    symbol: str
    sector: str | None
    weight: float          # 0..1
    quantity: float
    price: float
    price_age_days: int | None  # days since the most recent market observation
    #                              None = unknown (db price without market reference)
    price_source: str       # "market" | "db_stored" | "db_stored_unknown_age"


@dataclass
class _RadarBuildContext:
    positions: list[PositionWithExposure]
    portfolio_symbols: set[str]
    sector_weights: dict[str, float]
    sector_peers: dict[str, list[str]]   # sector -> peer symbols
    notes: list[str] = field(default_factory=list)
    fetch_attempts: int = 0
    fetch_failures: int = 0
    unavailable_failures: int = 0  # 401/403/config — fuente no disponible
    transient_failures: int = 0    # 5xx/timeout/other — fallo puntual


class PortfolioNewsService:
    """This are the operational portfolio radar, not the research sentiment view.

    The critical job here is to turn live news into something the user can
    trust: fetch it, score it, rank it, and be explicit when the source degrades.
    """

    def __init__(self, db: Session) -> None:
        self.db = db
        self.portfolio_repo = PortfolioRepository(db)
        self.market_service = MarketDataService(db)
        self.news_client = NewsClient()
        self.scorer = finbert_scorer
        self.sector_resolver = SectorResolver()

    # ------------------------------------------------------------------
    # public entrypoint
    # ------------------------------------------------------------------

    async def build_radar(
        self,
        portfolio_id: UUID,
        *,
        max_per_ticker: int = 5,
        sector_peers_per_sector: int = 3,
    ) -> PortfolioNewsRadarResponse:
        portfolio = self.portfolio_repo.get_with_positions(portfolio_id)
        if portfolio is None:
            raise ValueError(f"portfolio {portfolio_id} not found")

        all_positions, total_value = self._compute_weights(portfolio)
        if not all_positions:
            return self._empty_response(
                portfolio_id,
                portfolio_value=total_value,
                total_positions=len(portfolio.assets),
                tracked_positions=0,
                note="no positions with available market data",
            )

        # cap to top-N positions by weight to bound the number of API calls
        all_positions.sort(key=lambda p: p.weight, reverse=True)
        positions = all_positions[:MAX_POSITIONS_FETCHED]

        known_ages = [
            p.price_age_days for p in positions if p.price_age_days is not None
        ]
        max_price_age = max(known_ages, default=0)
        # contract (see schema): null when prices are fresh (<= 1 trading day)
        prices_stale_days = (
            max_price_age
            if max_price_age > STALE_PRICE_THRESHOLD_TRADING_DAYS
            else None
        )
        positions_with_unknown_age = [
            p.symbol for p in positions if p.price_age_days is None
        ]

        sector_by_symbol = await self._resolve_sectors([p.symbol for p in positions])
        for position in positions:
            position.sector = sector_by_symbol.get(position.symbol)

        sector_weights = self._aggregate_sector_weights(positions)
        sector_peers = self._pick_sector_peers(
            sector_weights,
            portfolio_symbols={p.symbol for p in positions},
            k=sector_peers_per_sector,
        )

        ctx = _RadarBuildContext(
            positions=positions,
            portfolio_symbols={p.symbol for p in positions},
            sector_weights=sector_weights,
            sector_peers=sector_peers,
        )

        if len(all_positions) > len(positions):
            ctx.notes.append(
                f"only the top {len(positions)} positions by weight were evaluated; "
                f"{len(all_positions) - len(positions)} smaller positions were skipped"
            )

        if prices_stale_days is not None:
            ctx.notes.append(
                f"exposure ranking uses market prices up to {prices_stale_days} "
                f"trading day{'s' if prices_stale_days != 1 else ''} old "
                "(OHLCV cache is not fresh)"
            )

        if positions_with_unknown_age:
            sample = ", ".join(positions_with_unknown_age[:5])
            more = (
                f" (and {len(positions_with_unknown_age) - 5} more)"
                if len(positions_with_unknown_age) > 5
                else ""
            )
            ctx.notes.append(
                "exposure uses stored DB prices of unknown age for: "
                f"{sample}{more}"
            )

        direct_items = await self._fetch_direct_news(positions, max_per_ticker, ctx)
        sector_items = await self._fetch_sector_peer_news(sector_peers, max_per_ticker, ctx)

        source_status = self._compute_source_status(ctx)
        if source_status == "unavailable":
            ctx.notes.insert(
                0,
                "live news source is unavailable",
            )

        all_items = dedupe_news_items(direct_items + sector_items)
        if not all_items:
            # Pick exactly ONE root-cause note for the empty payload so the
            # API contract is unambiguous. When the source is unavailable the
            # explanation is already at the front of ctx.notes and there was
            # nothing to "return no usable items from" in the first place.
            if source_status == "unavailable":
                root_cause: str | None = None
            elif source_status == "degraded":
                root_cause = (
                    "live news source responded partially; no usable items returned"
                )
            else:
                root_cause = "no live news available for current portfolio positions"

            extra = ctx.notes if root_cause is not None else list(ctx.notes)

            return self._empty_response(
                portfolio_id,
                portfolio_value=total_value,
                total_positions=len(portfolio.assets),
                tracked_positions=len(positions),
                note=root_cause,
                source_status=source_status,
                extra_notes=extra,
                prices_stale_days=prices_stale_days,
            )

        # batch FinBERT scoring — single forward pass for everything
        scores = self.scorer.score_batch([item.headline for item in all_items])

        radar_items = self._build_radar_items(all_items, scores, ctx)

        # split into direct vs sector after tag promotion
        direct_radar = [item for item in radar_items if "Direct" in item.tags]
        sector_radar = [item for item in radar_items if "Direct" not in item.tags]

        direct_radar.sort(key=lambda r: r.relevance_score, reverse=True)
        sector_radar.sort(key=lambda r: r.relevance_score, reverse=True)

        top_alerts = sorted(radar_items, key=lambda r: r.relevance_score, reverse=True)[:MAX_TOP_ALERTS]

        summary = self._build_summary(
            radar_items,
            positions=positions,
            portfolio_value=total_value,
            total_positions=len(portfolio.assets),
            tracked_positions=len(positions),
        )

        return PortfolioNewsRadarResponse(
            portfolio_id=portfolio_id,
            as_of=datetime.now(timezone.utc),
            summary=summary,
            top_alerts=top_alerts,
            direct_ticker_news=direct_radar,
            sector_news=sector_radar,
            source_status=source_status,
            degraded=source_status != "ok",
            notes=ctx.notes,
            prices_stale_days=prices_stale_days,
        )

    # ------------------------------------------------------------------
    # exposure
    # ------------------------------------------------------------------

    def _compute_weights(self, portfolio) -> tuple[list[PositionWithExposure], Decimal]:
        """mirrors the price fallback used by RebalancingAgent.perceive.

        I treat `current_price` as a usable number but not as trustworthy
        freshness metadata. The ranking is only as honest as the timestamp
        behind the market observation:
        - if OHLCV is available, `price_age_days` reflects the OHLCV last row,
          regardless of which numeric value we picked for weighting;
        - if OHLCV is unavailable and we fall back to `current_price`, age is
          genuinely unknown → `price_age_days=None` and `price_source` flags it.
        """
        position_data: dict[
            str,
            tuple[float, float, int | None, str],
        ] = {}
        for position in portfolio.assets:
            symbol = position.asset_symbol.upper()
            try:
                ohlcv_frame = load_ohlcv_frame(symbol, self.market_service, days=30)
            except Exception as exc:
                logger.debug("failed to load OHLCV for %s: %s", symbol, exc)
                ohlcv_frame = None

            db_price = float(position.current_price or 0)
            ohlcv_price = 0.0
            ohlcv_age: int | None = None
            if ohlcv_frame is not None and not ohlcv_frame.empty:
                ohlcv_price = float(ohlcv_frame["close"].iloc[-1])
                ohlcv_age = self._estimate_price_age_days(ohlcv_frame)

            # choose the numeric value and determine how we should describe it
            if ohlcv_price > 0:
                chosen_price = ohlcv_price
                price_age_days: int | None = ohlcv_age
                price_source = "market"
            elif db_price > 0:
                chosen_price = db_price
                price_age_days = None  # unknown: DB has no timestamp for price
                price_source = "db_stored_unknown_age"
            else:
                continue

            position_data[symbol] = (
                float(position.quantity),
                chosen_price,
                price_age_days,
                price_source,
            )

        total = sum(qty * price for qty, price, _age, _src in position_data.values())

        out: list[PositionWithExposure] = []
        if total <= 0:
            n = max(1, len(position_data))
            for symbol, (qty, price, age, src) in position_data.items():
                out.append(
                    PositionWithExposure(
                        symbol=symbol,
                        sector=None,
                        weight=1.0 / n,
                        quantity=qty,
                        price=price,
                        price_age_days=age,
                        price_source=src,
                    )
                )
        else:
            for symbol, (qty, price, age, src) in position_data.items():
                out.append(
                    PositionWithExposure(
                        symbol=symbol,
                        sector=None,
                        weight=(qty * price) / total,
                        quantity=qty,
                        price=price,
                        price_age_days=age,
                        price_source=src,
                    )
                )

        return out, Decimal(str(round(total, 2)))

    @staticmethod
    def _estimate_price_age_days(ohlcv_frame: pd.DataFrame) -> int:
        """returns how many TRADING days old the most recent OHLCV row is.

        calendar days are misleading here: a Friday close queried on Monday
        morning is 3 calendar days but only 1 trading day — nothing is stale.
        we use numpy.busday_count which treats Mon-Fri as trading days
        (doesn't model exchange holidays, but that's a rounding error for
        the coarse "is my cache fresh?" decision the radar cares about).
        """
        try:
            last_index = ohlcv_frame.index[-1]
            last_ts = pd.to_datetime(last_index, utc=False)
            if pd.isna(last_ts):
                return 0

            # normalize both ends to naive date objects (date-only; no tz math).
            # use pd.Timestamp.date() directly — going via .to_pydatetime()
            # emits a nanosecond-truncation UserWarning on intraday timestamps.
            last_date = last_ts.date()
            today = datetime.now(timezone.utc).date()
            if today <= last_date:
                return 0

            trading_days = int(
                np.busday_count(last_date, today)
            )
            return max(0, trading_days)
        except Exception:
            return 0

    # ------------------------------------------------------------------
    # sectors
    # ------------------------------------------------------------------

    async def _resolve_sectors(self, symbols: list[str]) -> dict[str, str | None]:
        results = await asyncio.gather(
            *(self.sector_resolver.get_sector(s) for s in symbols),
            return_exceptions=True,
        )
        out: dict[str, str | None] = {}
        for symbol, result in zip(symbols, results):
            if isinstance(result, Exception):
                logger.debug("sector lookup failed for %s: %s", symbol, result)
                out[symbol] = None
            else:
                out[symbol] = result
        return out

    @staticmethod
    def _aggregate_sector_weights(positions: list[PositionWithExposure]) -> dict[str, float]:
        weights: dict[str, float] = {}
        for position in positions:
            sector = position.sector
            if not sector:
                continue
            weights[sector] = weights.get(sector, 0.0) + position.weight
        return weights

    def _pick_sector_peers(
        self,
        sector_weights: dict[str, float],
        *,
        portfolio_symbols: set[str],
        k: int,
    ) -> dict[str, list[str]]:
        if not sector_weights:
            return {}

        # only expand the top-N sectors by weight to bound API usage
        top_sectors = sorted(sector_weights.items(), key=lambda kv: kv[1], reverse=True)[:MAX_SECTORS_EXPANDED]

        full_map = self.sector_resolver.full_map()
        peers_by_sector: dict[str, list[str]] = {}
        for sector, _weight in top_sectors:
            candidates = [
                ticker
                for ticker, ticker_sector in full_map.items()
                if ticker_sector == sector and ticker not in portfolio_symbols
            ]
            peers_by_sector[sector] = candidates[:k]
        return peers_by_sector

    # ------------------------------------------------------------------
    # news fetch
    # ------------------------------------------------------------------

    async def _fetch_direct_news(
        self,
        positions: list[PositionWithExposure],
        max_per_ticker: int,
        ctx: _RadarBuildContext,
    ) -> list[NormalizedNewsItem]:
        tasks = [self._safe_fetch(position.symbol, max_per_ticker) for position in positions]
        outcomes = await asyncio.gather(*tasks, return_exceptions=False)

        out: list[NormalizedNewsItem] = []
        for position, outcome in zip(positions, outcomes):
            self._record_outcome(ctx, outcome)
            if not outcome.raw:
                continue
            for raw in outcome.raw[:max_per_ticker]:
                normalized = normalize_news_item(
                    raw,
                    fetched_for=position.symbol,
                    fetched_via="direct",
                    raw_provider="finnhub",
                )
                if normalized is not None:
                    out.append(normalized)
        return out

    async def _fetch_sector_peer_news(
        self,
        sector_peers: dict[str, list[str]],
        max_per_ticker: int,
        ctx: _RadarBuildContext,
    ) -> list[NormalizedNewsItem]:
        flat_peers: list[tuple[str, str]] = []
        for sector, peers in sector_peers.items():
            for peer in peers:
                flat_peers.append((sector, peer))

        if not flat_peers:
            return []

        tasks = [self._safe_fetch(peer, max_per_ticker) for _sector, peer in flat_peers]
        outcomes = await asyncio.gather(*tasks, return_exceptions=False)

        out: list[NormalizedNewsItem] = []
        for (sector, peer), outcome in zip(flat_peers, outcomes):
            self._record_outcome(ctx, outcome)
            if not outcome.raw:
                continue
            for raw in outcome.raw[:max_per_ticker]:
                normalized = normalize_news_item(
                    raw,
                    fetched_for=peer,
                    fetched_via="sector_peer",
                    raw_provider="finnhub",
                )
                if normalized is not None:
                    normalized.raw_payload["__sector__"] = sector
                    out.append(normalized)
        return out

    async def _safe_fetch(self, symbol: str, max_items: int) -> _FetchOutcome:
        try:
            items = await self.news_client.get_company_news_finnhub(symbol, days_back=7)
            raw = items[:max_items] if items else []
            return _FetchOutcome(raw=raw, ok=True, unavailable=False)
        except ValueError as exc:
            # raised by NewsClient when FINNHUB_API_KEY is not set — config issue
            logger.warning("news source unavailable for %s: %s", symbol, exc)
            return _FetchOutcome(raw=[], ok=False, unavailable=True)
        except httpx.HTTPStatusError as exc:
            status_code = exc.response.status_code if exc.response is not None else 0
            # 401/403 mean the key is rejected → unavailable, not a transient failure
            if status_code in (401, 403):
                logger.warning("news source rejected auth for %s: %s", symbol, exc)
                return _FetchOutcome(raw=[], ok=False, unavailable=True)
            logger.warning("news fetch failed for %s (status %s): %s", symbol, status_code, exc)
            return _FetchOutcome(raw=[], ok=False, unavailable=False)
        except Exception as exc:
            logger.warning("news fetch failed for %s: %s", symbol, exc)
            return _FetchOutcome(raw=[], ok=False, unavailable=False)

    @staticmethod
    def _record_outcome(ctx: _RadarBuildContext, outcome: _FetchOutcome) -> None:
        ctx.fetch_attempts += 1
        if not outcome.ok:
            ctx.fetch_failures += 1
            if outcome.unavailable:
                ctx.unavailable_failures += 1
            else:
                ctx.transient_failures += 1

    @staticmethod
    def _compute_source_status(ctx: _RadarBuildContext) -> SourceStatus:
        """I separate "source unavailable" from "partial outage" deliberately.

        That distinction matters because "there is no news" and "the feed is
        broken" look identical unless I classify them explicitly here.
        """
        if ctx.fetch_attempts == 0:
            return "ok"
        # only "unavailable" if EVERY attempted fetch was rejected for config
        # or auth reasons — a mix of 401 + 503 is a degraded source, not an
        # unavailable one.
        if (
            ctx.unavailable_failures == ctx.fetch_attempts
            and ctx.transient_failures == 0
        ):
            return "unavailable"
        if ctx.fetch_failures > 0:
            return "degraded"
        return "ok"

    # ------------------------------------------------------------------
    # scoring + tagging
    # ------------------------------------------------------------------

    def _build_radar_items(
        self,
        items: list[NormalizedNewsItem],
        scores: list[tuple[float, str, float]],
        ctx: _RadarBuildContext,
    ) -> list[NewsRadarItem]:
        symbol_to_position = {p.symbol: p for p in ctx.positions}
        now = datetime.now(timezone.utc)

        radar_items: list[NewsRadarItem] = []
        for item, (score, label, confidence) in zip(items, scores):
            position = symbol_to_position.get(item.fetched_for) if item.fetched_via == "direct" else None
            sector = position.sector if position else item.raw_payload.get("__sector__")
            if isinstance(sector, str) and not sector:
                sector = None

            # exposure weight: direct -> position weight; sector -> sector weight
            if position is not None:
                exposure_weight = position.weight
            elif sector and sector in ctx.sector_weights:
                exposure_weight = ctx.sector_weights[sector]
            else:
                exposure_weight = 0.0

            # determine which held symbols this item touches. for a direct
            # fetch that is at minimum the fetched_for symbol (if held), plus
            # anything the provider listed in "related". for a sector peer
            # item it's the intersection with the portfolio.
            held_mentions: list[str] = list(
                dict.fromkeys(  # dedupe preserving order
                    [s for s in item.mentioned_symbols if s in ctx.portfolio_symbols]
                )
            )
            if (
                item.fetched_via == "direct"
                and item.fetched_for in ctx.portfolio_symbols
                and item.fetched_for not in held_mentions
            ):
                held_mentions.insert(0, item.fetched_for)

            is_direct = item.fetched_via == "direct" or bool(held_mentions)

            # pick the SAME primary symbol for ranking and for display. this
            # guarantees the ticker shown in the UI is the one whose weight
            # drove the relevance score — no mismatch between attribution and
            # ranking.
            primary_symbol: str | None = None
            if held_mentions:
                primary_symbol = max(
                    held_mentions,
                    key=lambda s: symbol_to_position[s].weight if s in symbol_to_position else 0.0,
                )

            if primary_symbol and primary_symbol in symbol_to_position:
                primary_position = symbol_to_position[primary_symbol]
                exposure_weight = max(exposure_weight, primary_position.weight)
                sector = sector or primary_position.sector

            relevance = self._compute_relevance(
                exposure_weight=exposure_weight,
                published_at=item.published_at,
                now=now,
                is_direct=is_direct,
                sentiment=score,
                sector_weight=ctx.sector_weights.get(sector or "", 0.0),
            )

            tags = self._compute_tags(
                is_direct=is_direct,
                exposure_weight=exposure_weight,
                sentiment=score,
            )

            if primary_symbol:
                ticker_label: str | None = primary_symbol
            elif item.fetched_via == "sector_peer":
                ticker_label = item.fetched_for
            else:
                ticker_label = None

            radar_items.append(
                NewsRadarItem(
                    headline=item.headline,
                    source=item.source,
                    url=item.url,
                    published_at=item.published_at,
                    ticker=ticker_label,
                    sector=sector,
                    mentioned_symbols=item.mentioned_symbols,
                    sentiment_score=score,
                    sentiment_label=label,
                    sentiment_confidence=confidence,
                    relevance_score=round(relevance, 4),
                    exposure_weight=round(exposure_weight, 4),
                    tags=tags,
                )
            )

        return radar_items

    @staticmethod
    def _compute_relevance(
        *,
        exposure_weight: float,
        published_at: datetime,
        now: datetime,
        is_direct: bool,
        sentiment: float,
        sector_weight: float,
    ) -> float:
        # exposure already 0..1
        exposure_term = max(0.0, min(1.0, exposure_weight))

        # normalize both ends to tz-aware UTC so we never subtract naive/aware
        now_aware = now if now.tzinfo is not None else now.replace(tzinfo=timezone.utc)
        pub_aware = (
            published_at
            if published_at.tzinfo is not None
            else published_at.replace(tzinfo=timezone.utc)
        )

        # freshness: 1.0 if today, 0.0 after 7 days
        age_hours = max(0.0, (now_aware - pub_aware).total_seconds() / 3600.0)
        freshness = max(0.0, 1.0 - (age_hours / (7 * 24)))

        direct_bonus = 1.0 if is_direct else 0.0
        intensity = min(1.0, abs(sentiment))
        sector_term = max(0.0, min(1.0, sector_weight))

        relevance = (
            W_EXPOSURE * exposure_term
            + W_RECENCY * freshness
            + W_DIRECT * direct_bonus
            + W_INTENSITY * intensity
            + W_SECTOR * sector_term
        )
        return max(0.0, min(1.0, relevance))

    @staticmethod
    def _compute_tags(*, is_direct: bool, exposure_weight: float, sentiment: float) -> list[str]:
        tags: list[str] = []
        if is_direct:
            tags.append("Direct")
        else:
            tags.append("Sector")
        if exposure_weight >= HIGH_EXPOSURE_THRESHOLD:
            tags.append("High exposure")
        if sentiment <= NEGATIVE_SENTIMENT_THRESHOLD:
            tags.append("Negative sentiment")
        return tags

    # ------------------------------------------------------------------
    # summary
    # ------------------------------------------------------------------

    @staticmethod
    def _build_summary(
        radar_items: list[NewsRadarItem],
        *,
        positions: list[PositionWithExposure],
        portfolio_value: Decimal,
        total_positions: int,
        tracked_positions: int,
    ) -> PortfolioNewsSummary:
        # coverage must honor EVERY held ticker an item touches — not just the
        # one we chose to display. a single "AAPL + MSFT partner on chip"
        # news item covers both positions, regardless of which one the UI
        # shows as `ticker`. a sector peer item with ticker=NVDA that does
        # not mention any held symbol contributes nothing (ticker is the peer,
        # not a held position).
        portfolio_symbols = {p.symbol for p in positions}
        symbols_with_news: set[str] = set()
        for item in radar_items:
            if "Direct" not in item.tags:
                continue
            # the displayed ticker, if held
            if item.ticker and item.ticker in portfolio_symbols:
                symbols_with_news.add(item.ticker)
            # any additional held tickers mentioned by the item
            for symbol in item.mentioned_symbols:
                if symbol in portfolio_symbols:
                    symbols_with_news.add(symbol)

        # coverage is a fraction OF THE TRACKED SUBSET, not of the full
        # portfolio. if tracked positions sum to 0.72 of the portfolio, full
        # coverage of that subset must still read as 1.0. otherwise the cap
        # silently caps the metric too.
        tracked_weight_total = sum(p.weight for p in positions)
        covered_weight_absolute = sum(
            p.weight for p in positions if p.symbol in symbols_with_news
        )
        if tracked_weight_total > 0:
            covered_weight = covered_weight_absolute / tracked_weight_total
        else:
            covered_weight = 0.0
        positions_with_news = sum(1 for p in positions if p.symbol in symbols_with_news)

        # weighted sentiment uses every relevant item (direct + sector) so the
        # narrative reflects "everything that touches your exposure", not just
        # the items inside your held tickers.
        total_w = sum(item.exposure_weight for item in radar_items)
        if total_w > 0:
            weighted_sentiment = sum(
                item.sentiment_score * item.exposure_weight for item in radar_items
            ) / total_w
        else:
            weighted_sentiment = 0.0

        # sector with strongest |weighted sentiment|
        sector_scores: dict[str, tuple[float, float]] = {}
        for item in radar_items:
            if not item.sector:
                continue
            agg_score, agg_w = sector_scores.get(item.sector, (0.0, 0.0))
            sector_scores[item.sector] = (
                agg_score + item.sentiment_score * item.exposure_weight,
                agg_w + item.exposure_weight,
            )

        most_impacted_sector: str | None = None
        most_impacted_score: float | None = None
        for sector, (s, w) in sector_scores.items():
            if w <= 0:
                continue
            avg = s / w
            if most_impacted_score is None or abs(avg) > abs(most_impacted_score):
                most_impacted_sector = sector
                most_impacted_score = round(avg, 4)

        return PortfolioNewsSummary(
            portfolio_value=portfolio_value,
            total_positions=total_positions,
            tracked_positions=tracked_positions,
            positions_with_news=positions_with_news,
            coverage_pct=round(covered_weight, 4),
            weighted_sentiment=round(weighted_sentiment, 4),
            weighted_sentiment_label=PortfolioNewsService._label_for_score(weighted_sentiment),
            most_impacted_sector=most_impacted_sector,
            most_impacted_sector_score=most_impacted_score,
        )

    @staticmethod
    def _label_for_score(score: float) -> str:
        if score > 0.05:
            return "positive"
        if score < -0.05:
            return "negative"
        return "neutral"

    # ------------------------------------------------------------------
    # empty / degraded
    # ------------------------------------------------------------------

    @staticmethod
    def _empty_response(
        portfolio_id: UUID,
        *,
        portfolio_value: Decimal,
        total_positions: int,
        tracked_positions: int,
        note: str | None,
        source_status: SourceStatus = "ok",
        extra_notes: Iterable[str] = (),
        prices_stale_days: int | None = None,
    ) -> PortfolioNewsRadarResponse:
        notes: list[str] = []
        if note:
            notes.append(note)
        for n in extra_notes:
            if n:
                notes.append(n)
        summary = PortfolioNewsSummary(
            portfolio_value=portfolio_value,
            total_positions=total_positions,
            tracked_positions=tracked_positions,
            positions_with_news=0,
            coverage_pct=0.0,
            weighted_sentiment=0.0,
            weighted_sentiment_label="neutral",
            most_impacted_sector=None,
            most_impacted_sector_score=None,
        )
        return PortfolioNewsRadarResponse(
            portfolio_id=portfolio_id,
            as_of=datetime.now(timezone.utc),
            summary=summary,
            top_alerts=[],
            direct_ticker_news=[],
            sector_news=[],
            source_status=source_status,
            degraded=source_status != "ok",
            notes=notes,
            prices_stale_days=prices_stale_days,
        )
