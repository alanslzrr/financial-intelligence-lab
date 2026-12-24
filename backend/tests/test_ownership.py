"""A user can only reach their own data, and private routes need a token."""
from __future__ import annotations

import re
from uuid import uuid4

import pytest

from app.models.task_tracking import TaskTracking
from main import app
from tests.helpers import operation_payload

API = "/api/v1"

# market data is public by design; the rest are the entry points of a session
PUBLIC_ROUTES = {
    ("POST", f"{API}/auth/register"),
    ("POST", f"{API}/auth/login"),
    ("POST", f"{API}/auth/refresh"),
    ("GET", f"{API}/market/assets/search"),
    ("GET", f"{API}/market/assets/{{symbol}}"),
    ("GET", f"{API}/market/prices/{{symbol}}/current"),
    ("GET", f"{API}/market/prices/{{symbol}}/historical"),
}

PRIVATE_ROUTES = sorted(
    (method, route.path)
    for route in app.routes
    if route.path.startswith(API)
    for method in route.methods
    if (method, route.path) not in PUBLIC_ROUTES
)


@pytest.mark.parametrize(("method", "path"), PRIVATE_ROUTES, ids=lambda value: value)
def test_private_routes_require_a_valid_token(client, method, path):
    url = re.sub(r"\{\w*id\}", str(uuid4()), path).replace("{symbol}", "AAPL")

    anonymous = client.request(method, url, json={})
    invalid = client.request(method, url, json={}, headers={"Authorization": "Bearer invalid"})

    assert anonymous.status_code in {401, 403}
    assert invalid.status_code == 401


@pytest.fixture
def portfolio_requests():
    """Every endpoint that receives the id of a portfolio."""

    def _requests(portfolio_id: str) -> list[tuple[str, str, dict]]:
        scout = {"universe_kind": "PORTFOLIO", "portfolio_id": portfolio_id}
        return [
            ("GET", f"/portfolios/{portfolio_id}", {}),
            ("PUT", f"/portfolios/{portfolio_id}", {"json": {"name": "Taken"}}),
            ("DELETE", f"/portfolios/{portfolio_id}", {}),
            ("GET", f"/portfolios/{portfolio_id}/news-radar", {}),
            ("POST", "/operations/", {"json": operation_payload(portfolio_id)}),
            ("GET", "/operations/", {"params": {"portfolio_id": portfolio_id}}),
            ("GET", f"/operations/stats/{portfolio_id}", {}),
            ("POST", f"/analysis/portfolio/{portfolio_id}", {}),
            ("GET", "/analysis/history", {"params": {"portfolio_id": portfolio_id}}),
            ("DELETE", f"/analysis/cache/portfolio/{portfolio_id}", {}),
            ("GET", f"/sentiment/portfolio/{portfolio_id}", {}),
            ("POST", f"/prediction/optimization/{portfolio_id}", {"json": {}}),
            ("POST", f"/rebalancing/{portfolio_id}", {"json": {}}),
            ("POST", f"/rebalancing/{portfolio_id}/explain", {"json": {}}),
            ("POST", "/opportunities/scout", {"json": scout}),
        ]

    return _requests


def test_portfolio_of_another_user_is_forbidden(client, alice, bob, make_portfolio, portfolio_requests):
    portfolio_id = make_portfolio(alice, positions={"AAPL": ("10", "100.00")})

    for method, path, kwargs in portfolio_requests(portfolio_id):
        response = client.request(method, f"{API}{path}", headers=bob.headers, **kwargs)
        assert response.status_code == 403, f"{method} {path}: {response.text}"

    untouched = client.get(f"{API}/portfolios/{portfolio_id}", headers=alice.headers).json()
    assert untouched["name"] == "Core"
    assert len(untouched["assets"]) == 1
    assert client.get(f"{API}/portfolios/", headers=bob.headers).json() == []


def test_unknown_portfolio_is_not_found(client, alice, portfolio_requests):
    for method, path, kwargs in portfolio_requests(str(uuid4())):
        response = client.request(method, f"{API}{path}", headers=alice.headers, **kwargs)
        # the scout reports an unusable universe as a bad request
        expected = 400 if path == "/opportunities/scout" else 404
        assert response.status_code == expected, f"{method} {path}: {response.text}"


def test_operations_of_another_user_are_forbidden(client, alice, bob, make_portfolio):
    portfolio_id = make_portfolio(alice, positions={"AAPL": ("10", "100.00")})
    [operation] = client.get(
        f"{API}/operations/", params={"portfolio_id": portfolio_id}, headers=alice.headers
    ).json()
    url = f"{API}/operations/{operation['id']}"

    assert client.get(url, headers=bob.headers).status_code == 403
    assert client.put(url, json={"notes": "changed"}, headers=bob.headers).status_code == 403
    assert client.get(url, headers=alice.headers).json()["notes"] == operation["notes"]


def test_scout_runs_and_questions_of_another_user_are_forbidden(client, alice, bob, stub_model, seed_prices):
    seed_prices("JNJ", "KO", "PEP")
    stub_model.text = "The forecast is positive."
    scout = {"universe_kind": "MANUAL", "tickers": ["JNJ", "KO", "PEP"], "use_prediction": False}
    run = client.post(f"{API}/opportunities/scout", json=scout, headers=alice.headers).json()
    opportunity = f"{API}/opportunities/{run['opportunities'][0]['id']}"
    question = {"question": "Why is it first?"}

    for method, url, kwargs in [
        ("GET", f"{API}/opportunities/scout/{run['id']}", {}),
        ("GET", opportunity, {}),
        ("GET", f"{opportunity}/questions", {}),
        ("POST", f"{opportunity}/questions", {"json": question}),
    ]:
        assert client.request(method, url, headers=bob.headers, **kwargs).status_code == 403, url
        assert client.request(method, url, headers=alice.headers, **kwargs).status_code == 200, url

    assert client.get(f"{API}/opportunities/scout", headers=bob.headers).json() == []


def test_task_results_are_visible_only_to_their_owner(client, db, alice, bob):
    db.add(
        TaskTracking(
            celery_task_id="task-1",
            user_id=alice.id,
            task_type="rebalancing",
            status="completed",
            result={"weights": {"AAPL": 1.0}},
        )
    )
    db.add(TaskTracking(celery_task_id="task-2", user_id=None, task_type="news", status="completed", result={"n": 1}))
    db.commit()

    own = client.get(f"{API}/tasks/task-1", headers=alice.headers)
    assert own.json() == {"task_id": "task-1", "status": "completed", "result": {"weights": {"AAPL": 1.0}}}
    assert client.get(f"{API}/tasks/task-1", headers=bob.headers).status_code == 403
