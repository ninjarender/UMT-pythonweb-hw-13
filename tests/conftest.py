"""Shared pytest fixtures for unit and integration tests."""

from unittest.mock import MagicMock, patch

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from database import Base, get_db
from main import app
from models import User, UserRole
from services.auth import hash_password, create_access_token

# ── In-memory SQLite database for tests ──────────────────────────────────────

SQLITE_URL = "sqlite:///:memory:"

engine = create_engine(
    SQLITE_URL,
    connect_args={"check_same_thread": False},
    poolclass=StaticPool,
)
TestingSessionLocal = sessionmaker(
    autocommit=False, autoflush=False, bind=engine
)


@pytest.fixture(scope="function", autouse=True)
def setup_db():
    """Create all tables before each test and drop them after.

    Also patches Redis so tests do not rely on a running Redis instance and
    cache state does not leak between tests.
    """
    Base.metadata.create_all(bind=engine)
    mock_redis = MagicMock()
    mock_redis.get.return_value = None
    mock_redis.setex.return_value = True
    with patch("services.auth._redis_client", mock_redis):
        yield
    Base.metadata.drop_all(bind=engine)


def override_get_db():
    """Dependency override that returns a test SQLite session."""
    db = TestingSessionLocal()
    try:
        yield db
    finally:
        db.close()


app.dependency_overrides[get_db] = override_get_db


@pytest.fixture
def db():
    """Return a fresh test database session."""
    session = TestingSessionLocal()
    try:
        yield session
    finally:
        session.close()


@pytest.fixture
def client():
    """Return a FastAPI TestClient with the in-memory DB override applied."""
    return TestClient(app)


@pytest.fixture
def test_user(db):
    """Create and return a regular (non-admin) user in the test DB."""
    user = User(
        email="user@example.com",
        hashed_password=hash_password("password123"),
        is_verified=True,
        role=UserRole.user,
    )
    db.add(user)
    db.commit()
    db.refresh(user)
    return user


@pytest.fixture
def admin_user(db):
    """Create and return an admin user in the test DB."""
    user = User(
        email="admin@example.com",
        hashed_password=hash_password("adminpass"),
        is_verified=True,
        role=UserRole.admin,
    )
    db.add(user)
    db.commit()
    db.refresh(user)
    return user


@pytest.fixture
def user_token(test_user):
    """Return a valid JWT access token for the regular test user."""
    return create_access_token({"sub": test_user.email})


@pytest.fixture
def admin_token(admin_user):
    """Return a valid JWT access token for the admin test user."""
    return create_access_token({"sub": admin_user.email})


@pytest.fixture
def auth_headers(user_token):
    """Return Authorization headers for the regular test user."""
    return {"Authorization": f"Bearer {user_token}"}


@pytest.fixture
def admin_headers(admin_token):
    """Return Authorization headers for the admin test user."""
    return {"Authorization": f"Bearer {admin_token}"}
