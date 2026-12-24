"""Portfolios, operations and the positions derived from them."""
from __future__ import annotations

from decimal import Decimal

import pytest

from tests.helpers import operation_payload

PORTFOLIOS = "/api/v1/portfolios"
OPERATIONS = "/api/v1/operations"


def get_portfolio(client, account, portfolio_id: str) -> dict:
    response = client.get(f"{PORTFOLIOS}/{portfolio_id}", headers=account.headers)
    assert response.status_code == 200
    return response.json()


def test_portfolio_lifecycle(client, alice):
    created = client.post(
        f"{PORTFOLIOS}/", json={"name": " Core ", "base_currency": "eur"}, headers=alice.headers
    )
    assert created.status_code == 201
    portfolio_id = created.json()["id"]
    assert (created.json()["name"], created.json()["base_currency"]) == ("Core", "EUR")

    updated = client.put(f"{PORTFOLIOS}/{portfolio_id}", json={"description": "Long term"}, headers=alice.headers)
    assert (updated.json()["name"], updated.json()["description"]) == ("Core", "Long term")

    assert client.delete(f"{PORTFOLIOS}/{portfolio_id}", headers=alice.headers).status_code == 204
    assert client.get(f"{PORTFOLIOS}/{portfolio_id}", headers=alice.headers).status_code == 404


def test_names_are_unique_per_user(client, alice, bob, make_portfolio):
    make_portfolio(alice, "Core")

    duplicate = client.post(f"{PORTFOLIOS}/", json={"name": "Core"}, headers=alice.headers)

    assert duplicate.status_code == 409
    make_portfolio(bob, "Core")


def test_renaming_to_a_name_in_use_is_a_conflict(client, alice, make_portfolio):
    make_portfolio(alice, "Core")
    other = make_portfolio(alice, "Satellite")

    renamed = client.put(f"{PORTFOLIOS}/{other}", json={"name": "Core"}, headers=alice.headers)

    assert renamed.status_code == 409
    assert get_portfolio(client, alice, other)["name"] == "Satellite"
    # sending the current name again is not a conflict
    assert client.put(f"{PORTFOLIOS}/{other}", json={"name": "Satellite"}, headers=alice.headers).status_code == 200


def test_blank_names_and_symbols_are_rejected(client, alice, make_portfolio):
    portfolio_id = make_portfolio(alice)

    assert client.post(f"{PORTFOLIOS}/", json={"name": "   "}, headers=alice.headers).status_code == 422
    assert (
        client.put(f"{PORTFOLIOS}/{portfolio_id}", json={"name": "   "}, headers=alice.headers).status_code == 422
    )
    blank_symbol = operation_payload(portfolio_id, "   ")
    assert client.post(f"{OPERATIONS}/", json=blank_symbol, headers=alice.headers).status_code == 422


def test_buys_accumulate_at_the_weighted_average_price(client, alice, make_portfolio):
    portfolio_id = make_portfolio(alice, positions={"aapl": ("10", "100.00")})
    client.post(
        f"{OPERATIONS}/",
        json=operation_payload(portfolio_id, "AAPL", quantity="30", price="120.00", fees="5"),
        headers=alice.headers,
    )

    portfolio = get_portfolio(client, alice, portfolio_id)

    [position] = portfolio["assets"]
    assert position["asset_symbol"] == "AAPL"
    assert Decimal(position["quantity"]) == 40
    assert Decimal(position["average_price"]) == 115
    assert Decimal(position["current_price"]) == 120
    assert Decimal(portfolio["total_value"]) == 4800
    assert Decimal(portfolio["total_gain_loss"]) == 200


def test_selling_reduces_and_then_closes_the_position(client, alice, make_portfolio):
    portfolio_id = make_portfolio(alice, positions={"AAPL": ("10", "100.00")})

    def sell(quantity: str):
        payload = operation_payload(
            portfolio_id, "AAPL", operation_type="SELL", quantity=quantity, price="110.00", fees="2"
        )
        return client.post(f"{OPERATIONS}/", json=payload, headers=alice.headers)

    partial = sell("4")
    assert partial.status_code == 201
    assert Decimal(partial.json()["total_amount"]) == 4 * 110 - 2
    [position] = get_portfolio(client, alice, portfolio_id)["assets"]
    assert (Decimal(position["quantity"]), Decimal(position["average_price"])) == (6, 100)

    assert sell("6").status_code == 201
    closed = get_portfolio(client, alice, portfolio_id)
    assert closed["assets"] == []
    assert Decimal(closed["total_value"]) == 0


def test_overselling_changes_nothing(client, alice, make_portfolio):
    portfolio_id = make_portfolio(alice, positions={"AAPL": ("10", "100.00")})

    too_many = operation_payload(portfolio_id, "AAPL", operation_type="SELL", quantity="10.5")
    not_held = operation_payload(portfolio_id, "MSFT", operation_type="SELL", quantity="1")

    assert client.post(f"{OPERATIONS}/", json=too_many, headers=alice.headers).status_code == 400
    assert client.post(f"{OPERATIONS}/", json=not_held, headers=alice.headers).status_code == 400
    [position] = get_portfolio(client, alice, portfolio_id)["assets"]
    assert Decimal(position["quantity"]) == 10
    listed = client.get(f"{OPERATIONS}/", params={"portfolio_id": portfolio_id}, headers=alice.headers)
    assert len(listed.json()) == 1


@pytest.mark.parametrize("field", [{"quantity": "0"}, {"price": "-1"}, {"fees": "-1"}, {"operation_type": "HOLD"}])
def test_invalid_operations_are_rejected(client, alice, make_portfolio, field):
    payload = operation_payload(make_portfolio(alice), **field)

    assert client.post(f"{OPERATIONS}/", json=payload, headers=alice.headers).status_code == 422


def test_operations_can_be_filtered_and_summarised(client, alice, make_portfolio):
    portfolio_id = make_portfolio(alice)
    for overrides in (
        {"symbol": "AAPL", "operation_date": "2024-01-10T09:00:00", "fees": "1"},
        {"symbol": "MSFT", "operation_date": "2024-02-10T23:30:00", "fees": "1"},
        {"symbol": "AAPL", "operation_date": "2024-03-10T09:00:00", "operation_type": "SELL", "quantity": "5"},
    ):
        payload = operation_payload(portfolio_id, **overrides)
        assert client.post(f"{OPERATIONS}/", json=payload, headers=alice.headers).status_code == 201

    def listed(**filters) -> list[tuple[str, str]]:
        params = {"portfolio_id": portfolio_id, **filters}
        rows = client.get(f"{OPERATIONS}/", params=params, headers=alice.headers).json()
        return [(row["asset_symbol"], row["operation_type"]) for row in rows]

    assert listed() == [("AAPL", "SELL"), ("MSFT", "BUY"), ("AAPL", "BUY")]
    assert listed(asset_symbol="aapl", operation_type="BUY") == [("AAPL", "BUY")]
    # both ends of the range are inclusive
    assert listed(date_from="2024-01-10", date_to="2024-02-10") == [("MSFT", "BUY"), ("AAPL", "BUY")]
    assert listed(skip=1, limit=1) == [("MSFT", "BUY")]

    stats = client.get(f"{OPERATIONS}/stats/{portfolio_id}", headers=alice.headers).json()
    assert (stats["total_buys"], stats["total_sells"], stats["unique_assets"]) == (2, 1, 2)
    assert Decimal(stats["total_invested"]) == 2002
    assert Decimal(stats["total_withdrawn"]) == 500
    assert Decimal(stats["total_fees"]) == 2


def test_only_notes_and_date_of_an_operation_can_change(client, alice, make_portfolio):
    portfolio_id = make_portfolio(alice, positions={"AAPL": ("10", "100.00")})
    [operation] = client.get(
        f"{OPERATIONS}/", params={"portfolio_id": portfolio_id}, headers=alice.headers
    ).json()

    updated = client.put(
        f"{OPERATIONS}/{operation['id']}",
        json={"notes": "Initial buy", "quantity": "999", "price": "1"},
        headers=alice.headers,
    ).json()

    assert updated["notes"] == "Initial buy"
    assert (updated["quantity"], updated["price"]) == (operation["quantity"], operation["price"])
