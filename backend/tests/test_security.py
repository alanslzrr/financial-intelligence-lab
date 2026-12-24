"""Password hashing, signed tokens and one-time tokens."""
from __future__ import annotations

from datetime import datetime, timedelta

import pytest
from jose import jwt

from app.core.config import settings
from app.core.security import jwt_handler
from app.core.security.password import PasswordHasher
from app.core.security.tokens import (
    generate_token_with_expiration,
    hash_refresh_token,
    verify_token_expiration,
)


def test_password_hash_is_salted_and_verifiable():
    hasher = PasswordHasher(cost_factor=4)

    first, second = hasher.hash_password("Correct1Horse"), hasher.hash_password("Correct1Horse")

    assert "Correct1Horse" not in first
    assert first != second
    assert hasher.verify_password("Correct1Horse", first)
    assert not hasher.verify_password("correct1horse", first)


def test_default_cost_factor_is_twelve():
    assert PasswordHasher().hash_password("Correct1Horse").startswith("$2b$12$")


def test_access_token_round_trip():
    token = jwt_handler.create_access_token({"sub": "user-1"})

    assert jwt_handler.get_token_subject(token) == "user-1"
    assert jwt_handler.verify_token(token, "access")
    assert not jwt_handler.verify_token(token, "refresh")
    expires = datetime.utcfromtimestamp(jwt_handler.decode_token(token)["exp"])
    remaining = expires - datetime.utcnow()
    assert timedelta(minutes=29) < remaining <= timedelta(minutes=30)


def test_expired_token_is_rejected(monkeypatch):
    monkeypatch.setattr(jwt_handler, "access_token_expire_minutes", -1)
    token = jwt_handler.create_access_token({"sub": "user-1"})

    assert jwt_handler.decode_token(token) is None
    assert jwt_handler.get_token_subject(token) is None


def test_tokens_not_signed_with_the_application_key_are_rejected():
    claims = {"sub": "user-1", "type": "access", "exp": datetime.utcnow() + timedelta(hours=1)}
    genuine = jwt_handler.create_access_token({"sub": "user-1"})
    header, payload, signature = genuine.split(".")
    other_payload = jwt.encode({**claims, "sub": "user-2"}, settings.SECRET_KEY).split(".")[1]

    forged = {
        "another key": jwt.encode(claims, "another-key", algorithm="HS256"),
        "another algorithm": jwt.encode(claims, settings.SECRET_KEY, algorithm="HS512"),
        # {"alg":"none","typ":"JWT"}
        "unsigned": f"eyJhbGciOiJub25lIiwidHlwIjoiSldUIn0.{payload}.",
        "swapped payload": f"{header}.{other_payload}.{signature}",
        "not a token": "abc",
    }

    assert jwt_handler.decode_token(genuine) is not None
    for case, token in forged.items():
        assert jwt_handler.decode_token(token) is None, case


def test_tokens_issued_in_the_same_second_are_different():
    issued = {jwt_handler.create_refresh_token({"sub": "user-1"}) for _ in range(5)}

    assert len(issued) == 5


def test_refresh_tokens_are_stored_as_a_keyed_digest(monkeypatch):
    digest = hash_refresh_token("refresh-token")

    assert digest == hash_refresh_token("refresh-token")
    assert digest != hash_refresh_token("refresh-token-2")
    assert "refresh-token" not in digest
    monkeypatch.setattr(settings, "SECRET_KEY", "another-key")
    assert digest != hash_refresh_token("refresh-token")


@pytest.mark.parametrize(("age_hours", "valid"), [(0, True), (23, True), (25, False)])
def test_one_time_token_expiration(age_hours, valid):
    created = datetime.utcnow() - timedelta(hours=age_hours)

    assert verify_token_expiration(created, ttl_hours=24) is valid


def test_one_time_token_carries_its_deadline():
    token, expires_at = generate_token_with_expiration(ttl_hours=1)

    assert len(token) >= 43
    assert timedelta(minutes=59) < expires_at - datetime.utcnow() <= timedelta(hours=1)
