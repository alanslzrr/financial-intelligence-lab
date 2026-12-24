"""Builders and stubs shared by the tests. Imported after conftest.py has set the environment."""
from __future__ import annotations

from dataclasses import dataclass
from uuid import UUID

import numpy as np
import pandas as pd

from app.core.security import jwt_handler
from app.services.auth_service import AuthService

PASSWORD = "Correct1Horse"


@dataclass(frozen=True)
class Account:
    id: UUID
    email: str
    headers: dict[str, str]


def create_account(session, email: str) -> Account:
    user = AuthService(session).register(email=email, password=PASSWORD, full_name="Test User")
    token = jwt_handler.create_access_token({"sub": str(user.id)})
    return Account(id=user.id, email=user.email, headers={"Authorization": f"Bearer {token}"})


def operation_payload(portfolio_id: str, symbol: str = "AAPL", **overrides) -> dict:
    payload = {
        "portfolio_id": portfolio_id,
        "asset_symbol": symbol,
        "operation_type": "BUY",
        "quantity": "10",
        "price": "100.00",
        "fees": "0",
        "operation_date": "2024-01-15T10:30:00",
    }
    payload.update({key: str(value) for key, value in overrides.items()})
    return payload


class StubLanguageModel:
    """Stands in for OpenAIClient: returns canned payloads and records the prompts."""

    def __init__(self, structured=None, text=None, available: bool = True) -> None:
        self.structured = structured
        self.text = text
        self.available = available
        self.structured_calls: list[dict] = []
        self.text_calls: list[dict] = []

    def is_available(self) -> bool:
        return self.available

    def generate_structured(self, **kwargs):
        self.structured_calls.append(kwargs)
        return self.structured

    def generate_analysis(self, prompt, **kwargs):
        self.text_calls.append({"prompt": prompt, **kwargs})
        return self.text


def make_ohlcv(days: int = 300, seed: int = 7, end="2024-12-31", drift: float = 0.0004) -> pd.DataFrame:
    """Geometric random walk with consistent open/high/low/close, indexed by business day."""
    rng = np.random.default_rng(seed)
    index = pd.bdate_range(end=end, periods=days, name="date")
    close = 100.0 * np.exp(np.cumsum(rng.normal(drift, 0.012, size=days)))
    open_ = close * (1 + rng.normal(0, 0.003, size=days))
    spread = np.abs(rng.normal(0, 0.006, size=days))
    return pd.DataFrame(
        {
            "open": open_,
            "high": np.maximum(open_, close) * (1 + spread),
            "low": np.minimum(open_, close) * (1 - spread),
            "close": close,
            "volume": rng.integers(1_000_000, 5_000_000, size=days).astype(float),
        },
        index=index,
    )
