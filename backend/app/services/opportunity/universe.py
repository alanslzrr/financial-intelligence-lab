"""universe resolution for the opportunity scout.

four sources, one output: a list of upper-cased tickers plus a human
label we store with the run so the history card can say "Sector:
Technology" or "Portfolio: Long-term growth" without looking the
original request up again.
"""
from __future__ import annotations

from dataclasses import dataclass
from typing import Iterable
from uuid import UUID

from sqlalchemy.orm import Session

from app.models.opportunity import UniverseKind
from app.repositories.portfolio import PortfolioRepository
from app.services.sector_resolver import SectorResolver


@dataclass(frozen=True)
class ResolvedUniverse:
    tickers: list[str]
    label: str
    portfolio_id: UUID | None = None


class UniverseResolver:
    """maps a ScoutRequest into the concrete ticker list.

    we rely on the SectorResolver's JSON map (the 52-ticker research set)
    for SP52 and SECTOR. the resolver already caches the json map, so
    repeated calls are cheap.
    """

    def __init__(self, db: Session | None = None) -> None:
        self.db = db
        self.sector_resolver = SectorResolver()
        self.portfolio_repo = PortfolioRepository(db) if db is not None else None

    # full 52-ticker universe ----------------------------------------------
    def _sp52_tickers(self) -> list[str]:
        mapping = self.sector_resolver.full_map()
        # the json keys are the 52 research tickers; sorting gives us a
        # deterministic order that is nice for screenshots.
        return sorted(mapping.keys())

    def list_sp52(self) -> list[str]:
        """expose the research universe for the frontend setup panel.

        the sidebar selector needs to know the size upfront so it can
        show "52 tickers" without making a real scout call.
        """
        return self._sp52_tickers()

    def list_sectors(self) -> list[str]:
        """unique sector names in the research universe, sorted."""
        mapping = self.sector_resolver.full_map()
        return sorted({sector for sector in mapping.values() if sector})

    # actual resolution ----------------------------------------------------
    def resolve(
        self,
        *,
        kind: UniverseKind,
        sector: str | None,
        portfolio_id: UUID | None,
        tickers: list[str] | None,
        user_id: UUID,
    ) -> ResolvedUniverse:
        if kind == UniverseKind.SP52:
            symbols = self._sp52_tickers()
            return ResolvedUniverse(
                tickers=symbols,
                label=f"Research universe ({len(symbols)} tickers)",
            )

        if kind == UniverseKind.SECTOR:
            target = (sector or "").strip()
            mapping = self.sector_resolver.full_map()
            symbols = sorted(
                sym for sym, sec in mapping.items() if sec.lower() == target.lower()
            )
            if not symbols:
                raise ValueError(f"no tickers found in sector '{target}'")
            return ResolvedUniverse(
                tickers=symbols,
                label=f"Sector: {target}",
            )

        if kind == UniverseKind.PORTFOLIO:
            if self.portfolio_repo is None or portfolio_id is None:
                raise ValueError("portfolio_id is required for PORTFOLIO universe")
            portfolio = self.portfolio_repo.get_with_positions(portfolio_id)
            if portfolio is None:
                raise ValueError(f"portfolio {portfolio_id} not found")
            if portfolio.user_id != user_id:
                # we hard-fail here so the endpoint can map it to a 403.
                raise PermissionError("portfolio does not belong to the current user")
            symbols = sorted({
                position.asset_symbol.upper()
                for position in portfolio.assets
                if position.quantity and float(position.quantity) > 0
            })
            if not symbols:
                raise ValueError("portfolio has no active positions")
            return ResolvedUniverse(
                tickers=symbols,
                label=f"Portfolio: {portfolio.name}",
                portfolio_id=portfolio_id,
            )

        if kind == UniverseKind.MANUAL:
            symbols = _dedupe_upper(tickers or [])
            if not symbols:
                raise ValueError("manual universe requires at least one ticker")
            return ResolvedUniverse(
                tickers=symbols,
                label=f"Manual list ({len(symbols)} tickers)",
            )

        raise ValueError(f"unsupported universe kind: {kind}")


def _dedupe_upper(values: Iterable[str]) -> list[str]:
    """uppercase, strip and dedupe while keeping insertion order stable."""
    seen: set[str] = set()
    out: list[str] = []
    for raw in values:
        token = (raw or "").strip().upper()
        if not token or token in seen:
            continue
        seen.add(token)
        out.append(token)
    return out
