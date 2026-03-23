"""Authentication utilities.

Password hashing, JWT creation/verification, and Redis caching.
"""

import json
import os
from datetime import datetime, timedelta, timezone
from typing import Optional

import redis
from dotenv import load_dotenv
from fastapi import Depends, HTTPException, status
from fastapi.security import OAuth2PasswordBearer
from jose import JWTError, jwt
from passlib.context import CryptContext
from sqlalchemy.orm import Session

from database import get_db

load_dotenv()

SECRET_KEY: str = os.getenv("SECRET_KEY", "")
ALGORITHM: str = os.getenv("ALGORITHM", "HS256")
ACCESS_TOKEN_EXPIRE_MINUTES: int = int(
    os.getenv("ACCESS_TOKEN_EXPIRE_MINUTES", "30")
)
EMAIL_TOKEN_EXPIRE_HOURS: int = int(
    os.getenv("EMAIL_TOKEN_EXPIRE_HOURS", "24")
)
REDIS_URL: str = os.getenv("REDIS_URL", "redis://localhost:6379/0")

pwd_context = CryptContext(schemes=["bcrypt"], deprecated="auto")
oauth2_scheme = OAuth2PasswordBearer(tokenUrl="/auth/login")

# Redis client – connection errors are raised lazily on first operation
_redis_client: Optional[redis.Redis] = None


def get_redis() -> redis.Redis:
    """Return a module-level Redis client instance (lazy initialisation).

    Returns:
        A connected :class:`redis.Redis` client.
    """
    global _redis_client
    if _redis_client is None:
        _redis_client = redis.from_url(REDIS_URL, decode_responses=True)
    return _redis_client


def hash_password(password: str) -> str:
    """Hash a plain-text password using bcrypt.

    Args:
        password: The plain-text password to hash.

    Returns:
        A bcrypt-hashed password string.
    """
    return pwd_context.hash(password)


def verify_password(plain_password: str, hashed_password: str) -> bool:
    """Verify a plain-text password against a stored bcrypt hash.

    Args:
        plain_password: The plain-text password provided by the user.
        hashed_password: The stored bcrypt hash.

    Returns:
        ``True`` if the password matches, ``False`` otherwise.
    """
    return pwd_context.verify(plain_password, hashed_password)


def _encode_token(data: dict, expires_delta: timedelta) -> str:
    """Encode a JWT with the given payload and expiry.

    Args:
        data: Arbitrary claims to include in the token.
        expires_delta: How long until the token expires.

    Returns:
        A signed JWT string.
    """
    payload = data.copy()
    expire = datetime.now(timezone.utc) + expires_delta
    payload.update({"exp": expire})
    return jwt.encode(payload, SECRET_KEY, algorithm=ALGORITHM)


def create_access_token(data: dict) -> str:
    """Create a short-lived access JWT.

    Args:
        data: Claims to embed (typically ``{"sub": email}``).

    Returns:
        A signed JWT string valid for :data:`ACCESS_TOKEN_EXPIRE_MINUTES`.
    """
    return _encode_token(data, timedelta(minutes=ACCESS_TOKEN_EXPIRE_MINUTES))


def create_email_token(data: dict) -> str:
    """Create a long-lived email-verification JWT.

    Args:
        data: Claims to embed (typically ``{"sub": email}``).

    Returns:
        A signed JWT string valid for :data:`EMAIL_TOKEN_EXPIRE_HOURS`.
    """
    return _encode_token(data, timedelta(hours=EMAIL_TOKEN_EXPIRE_HOURS))


def create_password_reset_token(email: str) -> str:
    """Create a short-lived password-reset JWT.

    Args:
        email: The e-mail address of the user requesting a reset.

    Returns:
        A signed JWT string valid for 1 hour, carrying
        ``{"sub": email, "scope": "password_reset"}``.
    """
    return _encode_token(
        {"sub": email, "scope": "password_reset"},
        timedelta(hours=1),
    )


def decode_token(token: str) -> Optional[str]:
    """Decode a JWT and return the ``sub`` claim, or ``None`` if invalid.

    Args:
        token: The JWT string to decode.

    Returns:
        The ``sub`` claim value, or ``None`` if the token is invalid
        or expired.
    """
    try:
        payload = jwt.decode(token, SECRET_KEY, algorithms=[ALGORITHM])
        return payload.get("sub")
    except JWTError:
        return None


def decode_password_reset_token(token: str) -> Optional[str]:
    """Decode a password-reset JWT, validating the ``scope`` claim.

    Args:
        token: The password-reset JWT string.

    Returns:
        The e-mail address from the ``sub`` claim, or ``None`` if the token is
        invalid, expired, or lacks the ``password_reset`` scope.
    """
    try:
        payload = jwt.decode(token, SECRET_KEY, algorithms=[ALGORITHM])
        if payload.get("scope") != "password_reset":
            return None
        return payload.get("sub")
    except JWTError:
        return None


def get_current_user(
    token: str = Depends(oauth2_scheme),
    db: Session = Depends(get_db),
):
    """FastAPI dependency: resolve a Bearer token to a :class:`~models.User`.

    The user record is cached in Redis for 15 minutes to avoid repeated
    database queries on every authenticated request.

    Args:
        token: The Bearer JWT extracted from the ``Authorization`` header.
        db: The SQLAlchemy database session (injected by FastAPI).

    Raises:
        :exc:`fastapi.HTTPException` 401: If the token is missing, invalid, or
            the associated user does not exist.

    Returns:
        The authenticated :class:`~models.User` instance.
    """
    from models import User  # local import to avoid circular dependency

    credentials_exception = HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail="Could not validate credentials",
        headers={"WWW-Authenticate": "Bearer"},
    )
    email = decode_token(token)
    if not email:
        raise credentials_exception

    cache_key = f"user:{email}"
    try:
        r = get_redis()
        cached = r.get(cache_key)
        if cached:
            user_data = json.loads(cached)
            user = db.query(User).filter(User.id == user_data["id"]).first()
            if user:
                return user
    except Exception:
        pass  # Redis unavailable – fall through to DB

    user = db.query(User).filter(User.email == email).first()
    if not user:
        raise credentials_exception

    try:
        r = get_redis()
        r.setex(
            cache_key, 900,
            json.dumps({"id": user.id, "email": user.email}),
        )
    except Exception:
        pass  # Redis unavailable – caching is optional

    return user
