"""News normalisation, headline scoring and the portfolio news radar with a stubbed feed."""
from __future__ import annotations

from datetime import datetime, timedelta, timezone

import httpx
import pytest

from app.clients.news_client import NewsClient
from app.ml.finbert_scorer import FinBERTScorer
from app.utils.news_normalizer import dedupe, normalize

API = "/api/v1"


def article(headline: str, *, days_old: float = 0.0, **fields) -> dict:
    published = datetime.now(timezone.utc) - timedelta(days=days_old)
    return {"headline": headline, "datetime": published.timestamp(), "source": "Reuters", **fields}


@pytest.fixture
def feed(monkeypatch):
    """Replace the upstream feed and the sentiment model; the headline decides the score."""
    articles: dict[str, list[dict] | Exception] = {}

    async def fetch(self, symbol: str, days_back: int = 7) -> list[dict]:
        answer = articles.get(symbol, [])
        if isinstance(answer, Exception):
            raise answer
        return answer

    def score(self, text: str) -> tuple[float, str, float]:
        return (-0.8, "negative", 0.9) if "loss" in text else (0.6, "positive", 0.9)

    monkeypatch.setattr(NewsClient, "get_company_news_finnhub", fetch)
    monkeypatch.setattr(FinBERTScorer, "score", score)
    monkeypatch.setattr(FinBERTScorer, "score_batch", lambda self, texts: [score(self, text) for text in texts])
    return articles


def http_error(status: int) -> httpx.HTTPStatusError:
    request = httpx.Request("GET", "https://example.com")
    return httpx.HTTPStatusError("rejected", request=request, response=httpx.Response(status, request=request))


@pytest.mark.parametrize(
    "value",
    [1704067200, "2024-01-01T00:00:00Z", "2024-01-01", "20240101T000000", datetime(2024, 1, 1)],
    ids=["unix seconds", "iso", "date", "compact", "naive datetime"],
)
def test_publication_dates_are_converted_to_utc(value):
    item = normalize({"title": " Results ", "published_at": value}, fetched_for="aapl")

    assert (item.headline, item.fetched_for) == ("Results", "AAPL")
    assert item.published_at == datetime(2024, 1, 1, tzinfo=timezone.utc)


def test_items_without_a_headline_are_discarded():
    assert normalize({"summary": "no title"}, fetched_for="AAPL") is None


def test_duplicates_are_merged_with_their_symbols():
    items = [
        normalize({"headline": "Deal", "url": "https://x.com/a?utm_source=rss", "related": "AAPL"}, fetched_for="AAPL"),
        normalize({"headline": "Deal!", "url": "https://x.com/a/", "related": "MSFT,AAPL"}, fetched_for="MSFT"),
        normalize({"headline": "Other", "url": "https://x.com/b"}, fetched_for="MSFT"),
    ]

    merged = dedupe(items)

    assert [item.headline for item in merged] == ["Deal", "Other"]
    assert merged[0].mentioned_symbols == ["AAPL", "MSFT"]


def test_live_headlines_take_precedence_over_the_cache(client, alice, feed):
    feed["AAPL"] = [article("Record sales"), article("Unexpected loss"), {"summary": "no headline"}]

    body = client.get(f"{API}/sentiment/AAPL", headers=alice.headers).json()

    assert (body["data_source"], body["news_count"]) == ("finnhub_live", 2)
    assert body["overall_score"] == pytest.approx((0.6 - 0.8) / 2)
    assert body["overall_label"] == "negative"


def test_failing_feed_falls_back_to_the_cache(client, alice, feed):
    feed["AAPL"] = http_error(429)

    body = client.get(f"{API}/sentiment/AAPL", headers=alice.headers).json()

    assert body["data_source"] == "parquet_cache"


def radar(client, account, portfolio_id: str) -> dict:
    response = client.get(f"{API}/portfolios/{portfolio_id}/news-radar", headers=account.headers)
    assert response.status_code == 200, response.text
    return response.json()


def test_radar_ranks_by_exposure_and_tags_the_items(client, alice, make_portfolio, seed_prices, feed):
    seed_prices("AAPL", "KO")
    portfolio_id = make_portfolio(alice, positions={"AAPL": ("95", "100.00"), "KO": ("5", "100.00")})
    feed["AAPL"] = [article("Quarterly loss"), article("Old news", days_old=6.5)]
    feed["KO"] = [article("Quarterly loss at KO")]
    feed["MSTR"] = [article("Peer results")]

    body = radar(client, alice, portfolio_id)

    assert (body["source_status"], body["degraded"]) == ("ok", False)
    assert [item["headline"] for item in body["top_alerts"]][0] == "Quarterly loss"
    assert body["top_alerts"][0]["tags"] == ["Direct", "High exposure", "Negative sentiment"]
    scores = [item["relevance_score"] for item in body["top_alerts"]]
    assert scores == sorted(scores, reverse=True)
    assert [(item["ticker"], item["tags"][0]) for item in body["sector_news"]] == [("MSTR", "Sector")]
    assert body["summary"]["positions_with_news"] == 2
    assert body["summary"]["coverage_pct"] == 1.0


@pytest.mark.parametrize(
    ("answers", "status"),
    [
        ({}, "ok"),
        ({"AAPL": http_error(503)}, "degraded"),
        ({"AAPL": httpx.ReadTimeout("timed out"), "KO": http_error(401)}, "degraded"),
    ],
    ids=["no news", "server error", "timeout and rejected key"],
)
def test_radar_tells_missing_news_from_a_failing_feed(
    client, alice, make_portfolio, seed_prices, feed, answers, status
):
    seed_prices("AAPL", "KO")
    portfolio_id = make_portfolio(alice, positions={"AAPL": ("1", "100.00"), "KO": ("1", "100.00")})
    feed.update(answers)

    body = radar(client, alice, portfolio_id)

    assert (body["source_status"], body["top_alerts"]) == (status, [])
    assert body["notes"]
