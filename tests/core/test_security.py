from datetime import UTC, datetime, timedelta

import jwt
import pytest

from app.core.config import settings
from app.core.security import (
    create_access_token,
    decode_access_token,
    hash_password,
    verify_password,
)


def encode(claims, key=None):
    return jwt.encode(
        claims,
        key or settings.secret_key.get_secret_value(),
        algorithm=settings.jwt_algorithm,
    )


def in_one_hour():
    return datetime.now(UTC) + timedelta(hours=1)


def test_hash_password_does_not_return_plain_password():
    assert hash_password("s3cret-password") != "s3cret-password"


def test_hash_password_uses_a_random_salt():
    assert hash_password("s3cret-password") != hash_password("s3cret-password")


def test_verify_password_accepts_the_right_password():
    hashed = hash_password("s3cret-password")

    assert verify_password("s3cret-password", hashed) is True


def test_verify_password_rejects_a_wrong_password():
    hashed = hash_password("s3cret-password")

    assert verify_password("wrong-password", hashed) is False


def test_access_token_round_trip_returns_subject():
    token = create_access_token("42")

    assert decode_access_token(token) == "42"


def test_access_token_expires_after_configured_minutes():
    token = create_access_token("42")

    claims = jwt.decode(token, options={"verify_signature": False})

    assert claims["exp"] - claims["iat"] == settings.access_token_expire_minutes * 60


def test_decode_rejects_expired_token():
    token = create_access_token("42", expires_delta=timedelta(seconds=-1))

    with pytest.raises(jwt.ExpiredSignatureError):
        decode_access_token(token)


def test_decode_rejects_wrong_signature():
    token = encode({"sub": "42", "exp": in_one_hour()}, key="x" * 64)

    with pytest.raises(jwt.InvalidSignatureError):
        decode_access_token(token)


def test_decode_rejects_garbage_token():
    with pytest.raises(jwt.InvalidTokenError):
        decode_access_token("not-a-token")


@pytest.mark.parametrize("missing_claim", ["sub", "exp"])
def test_decode_rejects_token_without_required_claim(missing_claim):
    claims = {"sub": "42", "exp": in_one_hour()}
    del claims[missing_claim]

    with pytest.raises(jwt.MissingRequiredClaimError):
        decode_access_token(encode(claims))
