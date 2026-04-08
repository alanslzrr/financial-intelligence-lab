"""normalizer for raw news payloads from finnhub / alpha vantage / json caches.

Keep more context than the legacy sentiment normalizer because the radar has
to explain why a headline matters, not just display it. That is why I preserve
metadata needed for:
- provider_id for fine-grained dedupe
- mentioned_symbols for direct/sector tag promotion
- summary and raw payload for downstream debugging
"""
from __future__ import annotations

import re
from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Any, Iterable, Literal

import pandas as pd


FetchedVia = Literal["direct", "sector_peer"]


@dataclass
class NormalizedNewsItem:
    headline: str
    source: str
    url: str
    published_at: datetime

    # enriched metadata
    provider_id: str | None = None
    summary: str | None = None
    mentioned_symbols: list[str] = field(default_factory=list)
    raw_provider: str = "finnhub"
    raw_payload: dict[str, Any] = field(default_factory=dict)
    fetched_for: str = ""
    fetched_via: FetchedVia = "direct"

    def to_basic_dict(self) -> dict[str, Any]:
        """returns the legacy 4-field shape used by sentiment_service."""
        return {
            "headline": self.headline,
            "source": self.source,
            "url": self.url,
            "published_at": self.published_at,
        }

    def dedupe_keys(self) -> tuple[str, ...]:
        """returns candidate dedupe keys ordered from strongest to weakest."""
        keys: list[str] = []
        if self.url:
            keys.append(f"url::{_normalize_url(self.url)}")
        headline_norm = _normalize_headline(self.headline)
        if self.provider_id:
            keys.append(f"pid::{self.raw_provider}::{self.provider_id}")
        if headline_norm:
            keys.append(f"hl::{headline_norm}::{self.source.lower()}")
        return tuple(keys)


_HEADLINE_TRIM_RE = re.compile(r"\s+")


def _normalize_headline(headline: str) -> str:
    if not headline:
        return ""
    return _HEADLINE_TRIM_RE.sub(" ", headline.strip().lower())


def _normalize_url(url: str) -> str:
    if not url:
        return ""
    cleaned = url.strip().lower()
    # drop common tracking suffixes that fragment urls without changing target
    cleaned = re.sub(r"[?&](utm_[^=]+|ref|src|cmpid)=[^&]+", "", cleaned)
    return cleaned.rstrip("/?&")


def _coerce_datetime(value: Any) -> datetime | None:
    """parses any provider timestamp into a tz-aware UTC datetime.

    Normalize everything to aware UTC because recency is part of the ranking,
    and naive timestamps are an easy way to silently lie about freshness.
    """
    if value is None or value == "":
        return None
    if isinstance(value, datetime):
        return value if value.tzinfo else value.replace(tzinfo=timezone.utc)
    if isinstance(value, (int, float)):
        # finnhub returns unix seconds
        try:
            return datetime.fromtimestamp(float(value), tz=timezone.utc)
        except (OverflowError, OSError, ValueError):
            return None
    # strings: try pandas with utc=True so we always land on aware datetimes
    parsed = pd.to_datetime(value, utc=True, errors="coerce")
    if pd.isna(parsed):
        return None
    parsed_py = parsed.to_pydatetime()
    if parsed_py.tzinfo is None:
        parsed_py = parsed_py.replace(tzinfo=timezone.utc)
    return parsed_py


def _extract_mentioned_symbols(item: dict[str, Any], raw_provider: str) -> list[str]:
    symbols: list[str] = []

    if raw_provider == "finnhub":
        related = item.get("related") or ""
        if isinstance(related, str):
            symbols = [s.strip().upper() for s in related.split(",") if s.strip()]
        elif isinstance(related, list):
            symbols = [str(s).strip().upper() for s in related if str(s).strip()]
    elif raw_provider == "alpha_vantage":
        ticker_sentiments = item.get("ticker_sentiment") or []
        if isinstance(ticker_sentiments, list):
            symbols = [
                str(t.get("ticker", "")).strip().upper()
                for t in ticker_sentiments
                if isinstance(t, dict) and t.get("ticker")
            ]

    # generic fallbacks
    for key in ("symbols", "tickers", "mentioned_symbols"):
        if not symbols and isinstance(item.get(key), list):
            symbols = [str(s).strip().upper() for s in item[key] if str(s).strip()]

    # dedupe preserving order
    seen: set[str] = set()
    out: list[str] = []
    for sym in symbols:
        if sym and sym not in seen:
            seen.add(sym)
            out.append(sym)
    return out


def _slim_payload(item: dict[str, Any], max_chars: int = 2000) -> dict[str, Any]:
    """returns a shallow copy of the payload, trimming long string fields."""
    slim: dict[str, Any] = {}
    for key, value in item.items():
        if isinstance(value, str) and len(value) > max_chars:
            slim[key] = value[:max_chars] + "..."
        else:
            slim[key] = value
    return slim


def normalize(
    item: dict[str, Any],
    *,
    fetched_for: str,
    fetched_via: FetchedVia = "direct",
    raw_provider: str = "finnhub",
) -> NormalizedNewsItem | None:
    """converts a raw provider item into a NormalizedNewsItem.

    Only discard payloads that cannot produce a meaningful headline; the rest
    should survive with enough context for scoring, tagging, and debugging.
    """
    headline = item.get("headline") or item.get("title")
    if not headline:
        return None

    published_at = _coerce_datetime(
        item.get("datetime") or item.get("published_at") or item.get("date") or item.get("time_published")
    ) or datetime.now(timezone.utc)

    provider_id = item.get("id") or item.get("uuid") or item.get("guid")
    if provider_id is not None:
        provider_id = str(provider_id)

    summary = item.get("summary") or item.get("description") or item.get("snippet")
    if summary is not None:
        summary = str(summary).strip() or None

    return NormalizedNewsItem(
        headline=str(headline).strip(),
        source=str(item.get("source") or item.get("site") or "external_news"),
        url=str(item.get("url") or item.get("link") or ""),
        published_at=published_at,
        provider_id=provider_id,
        summary=summary,
        mentioned_symbols=_extract_mentioned_symbols(item, raw_provider),
        raw_provider=raw_provider,
        raw_payload=_slim_payload(item),
        fetched_for=fetched_for.upper(),
        fetched_via=fetched_via,
    )


def dedupe(items: Iterable[NormalizedNewsItem]) -> list[NormalizedNewsItem]:
    """removes duplicates using the layered key strategy from NormalizedNewsItem.

    earlier items win; later items merge their mentioned_symbols into the kept
    one so the dedupe step never loses ticker context for tag promotion.
    """
    seen: dict[str, NormalizedNewsItem] = {}
    order: list[NormalizedNewsItem] = []

    for item in items:
        keys = item.dedupe_keys()
        match: NormalizedNewsItem | None = None
        for key in keys:
            if key in seen:
                match = seen[key]
                break

        if match is None:
            for key in keys:
                seen[key] = item
            order.append(item)
            continue

        # merge mentioned symbols into the kept item without duplicating
        merged: list[str] = list(match.mentioned_symbols)
        for sym in item.mentioned_symbols:
            if sym not in merged:
                merged.append(sym)
        match.mentioned_symbols = merged

    return order
