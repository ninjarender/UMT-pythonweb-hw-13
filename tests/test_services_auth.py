"""Unit tests for services/auth.py."""

from datetime import timedelta
from unittest.mock import patch

import pytest

from services.auth import (
    _encode_token,
    create_access_token,
    create_email_token,
    create_password_reset_token,
    decode_password_reset_token,
    decode_token,
    get_current_user,
    get_redis,
    hash_password,
    verify_password,
)


# ── hash_password / verify_password ──────────────────────────────────────────

class TestPasswordHashing:
    def test_hash_produces_different_value(self):
        hashed = hash_password("secret")
        assert hashed != "secret"

    def test_verify_correct_password(self):
        hashed = hash_password("correct")
        assert verify_password("correct", hashed) is True

    def test_verify_wrong_password(self):
        hashed = hash_password("correct")
        assert verify_password("wrong", hashed) is False

    def test_same_password_different_hashes(self):
        h1 = hash_password("same")
        h2 = hash_password("same")
        assert h1 != h2


# ── Token creation / decoding ────────────────────────────────────────────────

class TestTokenCreation:
    def test_create_access_token_returns_string(self):
        token = create_access_token({"sub": "user@example.com"})
        assert isinstance(token, str)
        assert len(token) > 0

    def test_create_email_token_returns_string(self):
        token = create_email_token({"sub": "user@example.com"})
        assert isinstance(token, str)

    def test_create_password_reset_token_returns_string(self):
        token = create_password_reset_token("user@example.com")
        assert isinstance(token, str)

    def test_decode_token_returns_sub(self):
        token = create_access_token({"sub": "test@example.com"})
        assert decode_token(token) == "test@example.com"

    def test_decode_token_invalid_returns_none(self):
        assert decode_token("not-a-real-token") is None

    def test_decode_token_empty_returns_none(self):
        assert decode_token("") is None

    def test_decode_password_reset_token_valid(self):
        token = create_password_reset_token("reset@example.com")
        result = decode_password_reset_token(token)
        assert result == "reset@example.com"

    def test_decode_password_reset_token_wrong_scope(self):
        token = create_access_token({"sub": "user@example.com"})
        result = decode_password_reset_token(token)
        assert result is None

    def test_decode_password_reset_token_invalid(self):
        assert decode_password_reset_token("garbage") is None

    def test_encode_token_expired(self):
        token = _encode_token({"sub": "x@x.com"}, timedelta(seconds=-1))
        assert decode_token(token) is None


# ── get_redis ────────────────────────────────────────────────────────────────

class TestGetRedis:
    def test_get_redis_returns_redis_instance(self):
        import redis as redis_lib
        import services.auth as auth_module
        with patch.object(auth_module, "_redis_client", None):
            r = get_redis()
        assert isinstance(r, redis_lib.Redis)

    def test_get_redis_returns_same_instance(self):
        import services.auth as auth_module
        with patch.object(auth_module, "_redis_client", None):
            r1 = get_redis()
        with patch.object(auth_module, "_redis_client", r1):
            r2 = get_redis()
        assert r1 is r2


# ── get_current_user ─────────────────────────────────────────────────────────

class TestGetCurrentUser:
    def test_invalid_token_raises_401(self, db):
        from fastapi import HTTPException
        with pytest.raises(HTTPException) as exc_info:
            get_current_user(token="bad-token", db=db)
        assert exc_info.value.status_code == 401

    def test_valid_token_unknown_user_raises_401(self, db):
        from fastapi import HTTPException
        token = create_access_token({"sub": "ghost@example.com"})
        with pytest.raises(HTTPException) as exc_info:
            get_current_user(token=token, db=db)
        assert exc_info.value.status_code == 401

    def test_valid_token_existing_user_returns_user(self, db, test_user):
        token = create_access_token({"sub": test_user.email})
        with patch("services.auth.get_redis") as mock_redis:
            mock_redis.return_value.get.return_value = None
            mock_redis.return_value.setex.return_value = True
            result = get_current_user(token=token, db=db)
        assert result.email == test_user.email

    def test_uses_cache_when_available(self, db, test_user):
        import json
        token = create_access_token({"sub": test_user.email})
        cached_data = json.dumps(
            {"id": test_user.id, "email": test_user.email}
        )
        with patch("services.auth.get_redis") as mock_redis:
            mock_redis.return_value.get.return_value = cached_data
            result = get_current_user(token=token, db=db)
        assert result.id == test_user.id

    def test_redis_failure_falls_back_to_db(self, db, test_user):
        token = create_access_token({"sub": test_user.email})
        with patch(
            "services.auth.get_redis", side_effect=Exception("Redis down")
        ):
            result = get_current_user(token=token, db=db)
        assert result.email == test_user.email
