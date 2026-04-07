"""portfolio news radar: live-first news feed ranked by portfolio exposure.

design notes
------------
- live-first: news always come from NewsClient, never from the parquet cache
  used by the research-oriented SentimentService.
- shared scoring: FinBERT runs through finbert_scorer.score_batch in a single
  forward pass for all collected headlines.
- exposure: position weights are computed with the same fallback pattern as
  RebalancingAgent.perceive (db price first, latest OHLCV close otherwise).
- sector expansion: peers are picked from SectorResolver.full_map() as known
  tickers in the same sector that the user does NOT hold. each peer is
  fetched independently so the resulting items still carry a real ticker.
- degradation: per-ticker fetch failures do not break the radar; the response
  marks `degraded=True` and adds a note for visibility.
"""
from __future__ import annotations

import asyncio
import logging
from dataclasses import dataclass, field
from datetime import datetime, timezone
from decimal import Decimal
from typing import Iterable
from uuid import UUID

from sqlalchemy.orm import Session

from app.clients.news_client import NewsClient
from app.ml.finbert_scorer import finbert_scorer
from app.repositories.portfolio import PortfolioRepository
from app.schemas.news_radar import (
    NewsRadarItem,
    PortfolioNewsRadarResponse,
    PortfolioNewsSummary,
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


@dataclass
class PositionWithExposure:
    symbol: str
    sector: str | None
    weight: float          # 0..1
    quantity: float
    price: float


@dataclass
class _RadarBuildContext:
    positions: list[PositionWithExposure]
    portfolio_symbols: set[str]
    sector_weights: dict[str, float]
    sector_peers: dict[str, list[str]]   # sector -> peer symbols
    notes: list[str] = field(default_factory=list)
    degraded: bool = False


class PortfolioNewsService:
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

        positions, total_value = self._compute_weights(portfolio)
        if not positions:
            return self._empty_response(
                portfolio_id,
                portfolio_value=total_value,
                total_positions=len(portfolio.assets),
                note="no positions with available market data",
            )

        # cap to top-N positions by weight to bound the number of API calls
        positions.sort(key=lambda p: p.weight, reverse=True)
        positions = positions[:MAX_POSITIONS_FETCHED]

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

        direct_items = await self._fetch_direct_news(positions, max_per_ticker, ctx)
        sector_items = await self._fetch_sector_peer_news(sector_peers, max_per_ticker, ctx)

        all_items = dedupe_news_items(direct_items + sector_items)
        if not all_items:
            return self._empty_response(
                portfolio_id,
                portfolio_value=total_value,
                total_positions=len(portfolio.assets),
                note="no live news available for current portfolio positions",
                degraded=ctx.degraded,
                extra_notes=ctx.notes,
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
            sector_weights=sector_weights,
        )

        return PortfolioNewsRadarResponse(
            portfolio_id=portfolio_id,
            as_of=datetime.now(timezone.utc).replace(tzinfo=None),
            summary=summary,
            top_alerts=top_alerts,
            direct_ticker_news=direct_radar,
            sector_news=sector_radar,
            degraded=ctx.degraded,
            notes=ctx.notes,
        )

    # ------------------------------------------------------------------
    # exposure
    # ------------------------------------------------------------------

    def _compute_weights(self, portfolio) -> tuple[list[PositionWithExposure], Decimal]:
        """mirrors the price fallback used by RebalancingAgent.perceive."""
        position_values: dict[str, tuple[float, float]] = {}  # symbol -> (qty, price)
        for position in portfolio.assets:
            symbol = position.asset_symbol.upper()
            try:
                ohlcv_frame = load_ohlcv_frame(symbol, self.market_service, days=30)
            except Exception as exc:
                logger.debug("failed to load OHLCV for %s: %s", symbol, exc)
                ohlcv_frame = None

            db_price = float(position.current_price or 0)
            fallback_price = 0.0
            if ohlcv_frame is not None and not ohlcv_frame.empty:
                fallback_price = float(ohlcv_frame["close"].iloc[-1])

            latest_price = db_price or fallback_price
            if latest_price <= 0:
                continue

            position_values[symbol] = (float(position.quantity), latest_price)

        total = sum(qty * price for qty, price in position_values.values())

        out: list[PositionWithExposure] = []
        if total <= 0:
            n = max(1, len(position_values))
            for symbol, (qty, price) in position_values.items():
                out.append(
                    PositionWithExposure(
                        symbol=symbol,
                        sector=None,
                        weight=1.0 / n,
                        quantity=qty,
                        price=price,
                    )
                )
        else:
            for symbol, (qty, price) in position_values.items():
                out.append(
                    PositionWithExposure(
                        symbol=symbol,
                        sector=None,
                        weight=(qty * price) / total,
                        quantity=qty,
                        price=price,
                    )
                )

        return out, Decimal(str(round(total, 2)))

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
        results = await asyncio.gather(*tasks, return_exceptions=False)

        out: list[NormalizedNewsItem] = []
        for position, raw_items in zip(positions, results):
            if not raw_items:
                continue
            for raw in raw_items[:max_per_ticker]:
                normalized = normalize_news_item(
                    raw,
                    fetched_for=position.symbol,
                    fetched_via="direct",
                    raw_provider="finnhub",
                )
                if normalized is not None:
                    out.append(normalized)

        # mark degraded if we asked for direct news but came back empty for all
        if positions and not out:
            ctx.degraded = True
            ctx.notes.append("no direct ticker news returned by upstream provider")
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
        results = await asyncio.gather(*tasks, return_exceptions=False)

        out: list[NormalizedNewsItem] = []
        for (sector, peer), raw_items in zip(flat_peers, results):
            if not raw_items:
                continue
            for raw in raw_items[:max_per_ticker]:
                normalized = normalize_news_item(
                    raw,
                    fetched_for=peer,
                    fetched_via="sector_peer",
                    raw_provider="finnhub",
                )
                if normalized is not None:
                    # stash sector context inside raw_payload (used downstream)
                    normalized.raw_payload["__sector__"] = sector
                    out.append(normalized)
        return out

    async def _safe_fetch(self, symbol: str, max_items: int) -> list[dict]:
        try:
            items = await self.news_client.get_company_news_finnhub(symbol, days_back=7)
            return items[:max_items] if items else []
        except Exception as exc:
            logger.warning("news fetch failed for %s: %s", symbol, exc)
            return []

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
        now = datetime.utcnow()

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

            # promote a sector_peer item to "Direct" if it mentions a held symbol
            mentioned_in_portfolio = [s for s in item.mentioned_symbols if s in ctx.portfolio_symbols]
            is_direct = item.fetched_via == "direct" or bool(mentioned_in_portfolio)
            if mentioned_in_portfolio and item.fetched_via != "direct":
                # use the largest-exposure mentioned symbol for ranking
                largest = max(
                    mentioned_in_portfolio,
                    key=lambda s: symbol_to_position[s].weight if s in symbol_to_position else 0.0,
                )
                if largest in symbol_to_position:
                    exposure_weight = max(exposure_weight, symbol_to_position[largest].weight)
                    sector = sector or symbol_to_position[largest].sector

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

            ticker_label: str | None
            if is_direct and item.fetched_via == "direct":
                ticker_label = item.fetched_for
            elif mentioned_in_portfolio:
                ticker_label = mentioned_in_portfolio[0]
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

        # freshness: 1.0 if today, 0.0 after 7 days
        age_hours = max(0.0, (now - published_at).total_seconds() / 3600.0)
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
        sector_weights: dict[str, float],
    ) -> PortfolioNewsSummary:
        # weight-coverage: sum of weights of positions that have at least one item
        symbols_with_news = {item.ticker for item in radar_items if item.ticker}
        covered_weight = sum(
            position.weight for position in positions if position.symbol in symbols_with_news
        )
        positions_with_news = sum(1 for p in positions if p.symbol in symbols_with_news)

        # weighted sentiment: average sentiment weighted by exposure_weight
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
        note: str,
        degraded: bool = False,
        extra_notes: Iterable[str] = (),
    ) -> PortfolioNewsRadarResponse:
        notes: list[str] = [note] + [n for n in extra_notes if n]
        summary = PortfolioNewsSummary(
            portfolio_value=portfolio_value,
            total_positions=total_positions,
            positions_with_news=0,
            coverage_pct=0.0,
            weighted_sentiment=0.0,
            weighted_sentiment_label="neutral",
            most_impacted_sector=None,
            most_impacted_sector_score=None,
        )
        return PortfolioNewsRadarResponse(
            portfolio_id=portfolio_id,
            as_of=datetime.now(timezone.utc).replace(tzinfo=None),
            summary=summary,
            top_alerts=[],
            direct_ticker_news=[],
            sector_news=[],
            degraded=degraded,
            notes=notes,
        )
