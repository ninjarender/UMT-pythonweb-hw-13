"""Integration tests for user profile routes."""

from io import BytesIO
from unittest.mock import patch


class TestGetMe:
    def test_get_me_authenticated(self, client, test_user, auth_headers):
        response = client.get("/users/me", headers=auth_headers)
        assert response.status_code == 200
        data = response.json()
        assert data["email"] == test_user.email
        assert data["role"] == "user"

    def test_get_me_unauthenticated_returns_401(self, client):
        response = client.get("/users/me")
        assert response.status_code == 401

    def test_get_me_admin_has_admin_role(
        self, client, admin_user, admin_headers
    ):
        response = client.get("/users/me", headers=admin_headers)
        assert response.status_code == 200
        assert response.json()["role"] == "admin"


class TestUpdateAvatar:
    def test_admin_can_update_avatar(self, client, admin_headers):
        fake_result = {
            "secure_url": "https://cloudinary.example.com/avatar.png"
        }
        with patch("cloudinary.uploader.upload", return_value=fake_result):
            response = client.patch(
                "/users/me/avatar",
                files={"file": (
                    "avatar.png",
                    BytesIO(b"fake-image-data"),
                    "image/png"
                )},
                headers=admin_headers,
            )
        assert response.status_code == 200
        assert response.json()["avatar_url"] == fake_result["secure_url"]

    def test_regular_user_cannot_update_avatar_returns_403(
        self, client, auth_headers
    ):
        response = client.patch(
            "/users/me/avatar",
            files={"file": (
                "avatar.png",
                BytesIO(b"fake-image-data"),
                "image/png",
            )},
            headers=auth_headers,
        )
        assert response.status_code == 403

    def test_unauthenticated_cannot_update_avatar_returns_401(self, client):
        response = client.patch(
            "/users/me/avatar",
            files={"file": (
                "avatar.png",
                BytesIO(b"fake-image-data"),
                "image/png",
            )},
        )
        assert response.status_code == 401
