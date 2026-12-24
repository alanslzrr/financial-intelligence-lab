"""Registration, login, token rotation and session invalidation through the API."""
from __future__ import annotations

from uuid import uuid4

import pytest

from app.core.security import jwt_handler
from app.models.user import User, UserSession
from tests.helpers import PASSWORD, create_account

AUTH = "/api/v1/auth"


def login(client, email: str, password: str = PASSWORD):
    return client.post(f"{AUTH}/login", json={"email": email, "password": password})


def bearer(token: str) -> dict[str, str]:
    return {"Authorization": f"Bearer {token}"}


def test_register_creates_a_user_without_exposing_the_password(client, db):
    response = client.post(
        f"{AUTH}/register",
        json={"email": "New.User@Example.com", "password": PASSWORD, "full_name": " New User "},
    )

    assert response.status_code == 201
    body = response.json()
    assert body["email"] == "new.user@example.com"
    assert body["full_name"] == "New User"
    assert not any("password" in field for field in body)
    stored = db.query(User).one()
    assert stored.password_hash != PASSWORD
    assert stored.profile.currency == "USD"


def test_email_is_unique_regardless_of_case(client, alice):
    response = client.post(
        f"{AUTH}/register",
        json={"email": "ALICE@example.com", "password": PASSWORD, "full_name": "Another Alice"},
    )

    assert response.status_code == 409


@pytest.mark.parametrize("password", ["Short1A", "alllowercase1", "ALLUPPERCASE1", "NoDigitsHere"])
def test_weak_passwords_are_rejected(client, password):
    response = client.post(
        f"{AUTH}/register",
        json={"email": "weak@example.com", "password": password, "full_name": "Weak Password"},
    )

    assert response.status_code == 422


def test_login_returns_tokens_that_open_the_profile(client, alice):
    response = login(client, "Alice@Example.com")

    assert response.status_code == 200
    tokens = response.json()
    assert tokens["expires_in"] == 30 * 60
    profile = client.get("/api/v1/users/me", headers=bearer(tokens["access_token"]))
    assert profile.status_code == 200
    assert profile.json()["id"] == str(alice.id)


def test_failed_logins_do_not_reveal_whether_the_account_exists(client, alice):
    wrong_password = login(client, alice.email, "Wrong1Password")
    unknown_account = login(client, "nobody@example.com")

    assert wrong_password.status_code == unknown_account.status_code == 401
    assert wrong_password.json() == unknown_account.json()


def test_email_wildcards_do_not_match_other_accounts(client, db):
    # "_" and "%" are valid in an address and are also LIKE wildcards
    create_account(db, "johnxdoe@example.com")
    client_response = client.post(
        f"{AUTH}/register",
        json={"email": "john_doe@example.com", "password": "Another1Password", "full_name": "John Doe"},
    )

    assert client_response.status_code == 201
    assert login(client, "john_doe@example.com", "Another1Password").status_code == 200
    assert login(client, "%@example.com", PASSWORD).status_code == 401


def test_consecutive_logins_open_independent_sessions(client, db, alice):
    first, second = login(client, alice.email), login(client, alice.email)

    assert first.status_code == second.status_code == 200
    assert first.json()["refresh_token"] != second.json()["refresh_token"]
    assert db.query(UserSession).count() == 2


def test_refresh_rotates_the_token_and_retires_the_old_one(client, alice):
    original = login(client, alice.email).json()["refresh_token"]

    renewed = client.post(f"{AUTH}/refresh", json={"refresh_token": original})

    assert renewed.status_code == 200
    assert client.post(f"{AUTH}/refresh", json={"refresh_token": original}).status_code == 401
    current = renewed.json()["refresh_token"]
    assert client.post(f"{AUTH}/refresh", json={"refresh_token": current}).status_code == 200


def test_access_and_refresh_tokens_are_not_interchangeable(client, alice):
    tokens = login(client, alice.email).json()

    assert client.post(f"{AUTH}/refresh", json={"refresh_token": tokens["access_token"]}).status_code == 401
    assert client.get("/api/v1/users/me", headers=bearer(tokens["refresh_token"])).status_code == 401


def test_refresh_needs_a_stored_session(client, alice):
    unsaved = jwt_handler.create_refresh_token({"sub": str(alice.id)})

    assert client.post(f"{AUTH}/refresh", json={"refresh_token": unsaved}).status_code == 401


def test_expired_and_invalid_access_tokens_are_rejected(client, alice, monkeypatch):
    unknown_user = jwt_handler.create_access_token({"sub": str(uuid4())})
    malformed_subject = jwt_handler.create_access_token({"sub": "not-a-uuid"})
    missing_subject = jwt_handler.create_access_token({})
    monkeypatch.setattr(jwt_handler, "access_token_expire_minutes", -1)
    expired = jwt_handler.create_access_token({"sub": str(alice.id)})

    for token in (expired, unknown_user, malformed_subject, missing_subject, "garbage"):
        response = client.get("/api/v1/users/me", headers=bearer(token))
        assert response.status_code == 401
        assert response.headers["www-authenticate"] == "Bearer"


def test_deactivated_user_loses_access(client, db, alice):
    refresh_token = login(client, alice.email).json()["refresh_token"]
    db.query(User).filter(User.id == alice.id).update({"is_active": False})
    db.commit()

    assert client.get("/api/v1/users/me", headers=alice.headers).status_code == 403
    assert client.post(f"{AUTH}/refresh", json={"refresh_token": refresh_token}).status_code == 401
    assert login(client, alice.email).status_code == 401


def test_logout_closes_one_session_and_logout_all_closes_the_rest(client, alice):
    first, second, third = (login(client, alice.email).json()["refresh_token"] for _ in range(3))

    assert client.post(f"{AUTH}/logout", json={"refresh_token": first}, headers=alice.headers).status_code == 204
    assert client.post(f"{AUTH}/refresh", json={"refresh_token": first}).status_code == 401
    assert client.post(f"{AUTH}/logout-all", headers=alice.headers).status_code == 204
    assert client.post(f"{AUTH}/refresh", json={"refresh_token": second}).status_code == 401
    assert client.post(f"{AUTH}/refresh", json={"refresh_token": third}).status_code == 401


def test_password_change_needs_the_current_one_and_closes_sessions(client, alice):
    refresh_token = login(client, alice.email).json()["refresh_token"]
    change = {"current_password": "Wrong1Password", "new_password": "Changed1Password"}

    assert client.put("/api/v1/users/me/password", json=change, headers=alice.headers).status_code == 400
    change["current_password"] = PASSWORD
    assert client.put("/api/v1/users/me/password", json=change, headers=alice.headers).status_code == 204

    assert client.post(f"{AUTH}/refresh", json={"refresh_token": refresh_token}).status_code == 401
    assert login(client, alice.email).status_code == 401
    assert login(client, alice.email, "Changed1Password").status_code == 200


def test_profile_update_changes_only_the_fields_sent(client, alice):
    response = client.put("/api/v1/users/me", json={"currency": "eur"}, headers=alice.headers)

    assert response.status_code == 200
    assert response.json()["profile"]["currency"] == "EUR"
    assert response.json()["profile"]["timezone"] == "UTC"
    assert response.json()["full_name"] == "Test User"
