"""Integration tests for authentication routes."""

from unittest.mock import AsyncMock, patch


from services.auth import (
    create_access_token,
    create_email_token,
    create_password_reset_token,
)


class TestRegister:
    def test_register_new_user_returns_201(self, client):
        with patch(
            "routes.auth.send_verification_email", new_callable=AsyncMock
        ):
            response = client.post(
                "/auth/register",
                json={"email": "new@example.com", "password": "pass123"},
            )
        assert response.status_code == 201
        data = response.json()
        assert data["email"] == "new@example.com"
        assert data["is_verified"] is False
        assert data["role"] == "user"

    def test_register_duplicate_email_returns_409(self, client, test_user):
        with patch(
            "routes.auth.send_verification_email", new_callable=AsyncMock
        ):
            response = client.post(
                "/auth/register",
                json={"email": test_user.email, "password": "pass123"},
            )
        assert response.status_code == 409

    def test_register_invalid_email_returns_422(self, client):
        response = client.post(
            "/auth/register",
            json={"email": "not-an-email", "password": "pass123"},
        )
        assert response.status_code == 422


class TestLogin:
    def test_login_valid_credentials_returns_token(self, client, test_user):
        response = client.post(
            "/auth/login",
            json={"email": test_user.email, "password": "password123"},
        )
        assert response.status_code == 200
        data = response.json()
        assert "access_token" in data
        assert data["token_type"] == "bearer"

    def test_login_wrong_password_returns_401(self, client, test_user):
        response = client.post(
            "/auth/login",
            json={"email": test_user.email, "password": "wrong"},
        )
        assert response.status_code == 401

    def test_login_unknown_email_returns_401(self, client):
        response = client.post(
            "/auth/login",
            json={"email": "nobody@example.com", "password": "pass"},
        )
        assert response.status_code == 401


class TestVerifyEmail:
    def test_verify_valid_token(self, client, db, test_user):
        test_user.is_verified = False
        db.commit()
        token = create_email_token({"sub": test_user.email})
        response = client.get(f"/auth/verify/{token}")
        assert response.status_code == 200
        assert "verified" in response.json()["message"].lower()

    def test_verify_already_verified(self, client, test_user):
        token = create_email_token({"sub": test_user.email})
        response = client.get(f"/auth/verify/{token}")
        assert response.status_code == 200
        assert "already" in response.json()["message"].lower()

    def test_verify_invalid_token_returns_400(self, client):
        response = client.get("/auth/verify/bad-token")
        assert response.status_code == 400

    def test_verify_unknown_email_token_returns_404(self, client):
        token = create_email_token({"sub": "ghost@example.com"})
        response = client.get(f"/auth/verify/{token}")
        assert response.status_code == 404


class TestRequestPasswordReset:
    def test_returns_200_for_known_email(self, client, test_user):
        with patch(
            "routes.auth.send_password_reset_email", new_callable=AsyncMock
        ):
            response = client.post(
                "/auth/request-password-reset",
                json={"email": test_user.email},
            )
        assert response.status_code == 200
        assert "reset link" in response.json()["message"].lower()

    def test_returns_200_for_unknown_email(self, client):
        response = client.post(
            "/auth/request-password-reset",
            json={"email": "nobody@example.com"},
        )
        assert response.status_code == 200

    def test_invalid_email_returns_422(self, client):
        response = client.post(
            "/auth/request-password-reset",
            json={"email": "not-email"},
        )
        assert response.status_code == 422


class TestResetPassword:
    def test_valid_reset(self, client, test_user):
        token = create_password_reset_token(test_user.email)
        response = client.post(
            "/auth/reset-password",
            json={"token": token, "new_password": "newpass456"},
        )
        assert response.status_code == 200
        assert "reset successfully" in response.json()["message"].lower()

    def test_can_login_with_new_password_after_reset(self, client, test_user):
        token = create_password_reset_token(test_user.email)
        client.post(
            "/auth/reset-password",
            json={"token": token, "new_password": "newpass456"},
        )
        response = client.post(
            "/auth/login",
            json={"email": test_user.email, "password": "newpass456"},
        )
        assert response.status_code == 200

    def test_invalid_token_returns_400(self, client):
        response = client.post(
            "/auth/reset-password",
            json={"token": "garbage", "new_password": "newpass"},
        )
        assert response.status_code == 400

    def test_access_token_used_for_reset_returns_400(self, client, test_user):
        token = create_access_token({"sub": test_user.email})
        response = client.post(
            "/auth/reset-password",
            json={"token": token, "new_password": "newpass"},
        )
        assert response.status_code == 400
