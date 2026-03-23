"""Integration tests for contacts routes."""

from datetime import date, timedelta

from models import Contact


CONTACT_PAYLOAD = {
    "first_name": "John",
    "last_name": "Doe",
    "email": "john.doe@example.com",
    "phone": "+1234567890",
    "birthday": "1990-05-15",
}


def _create_contact(db, user, **kwargs):
    """Helper: persist a Contact directly in the test DB."""
    data = {**CONTACT_PAYLOAD, **kwargs}
    contact = Contact(
        first_name=data["first_name"],
        last_name=data["last_name"],
        email=data["email"],
        phone=data["phone"],
        birthday=date.fromisoformat(data["birthday"]),
        additional_info=data.get("additional_info"),
        user_id=user.id,
    )
    db.add(contact)
    db.commit()
    db.refresh(contact)
    return contact


class TestCreateContact:
    def test_create_contact_authenticated(self, client, auth_headers):
        response = client.post(
            "/contacts/", json=CONTACT_PAYLOAD, headers=auth_headers
        )
        assert response.status_code == 201
        data = response.json()
        assert data["email"] == CONTACT_PAYLOAD["email"]
        assert "id" in data

    def test_create_contact_unauthenticated_returns_401(self, client):
        response = client.post("/contacts/", json=CONTACT_PAYLOAD)
        assert response.status_code == 401

    def test_create_duplicate_email_returns_409(
        self, client, db, test_user, auth_headers
    ):
        _create_contact(db, test_user)
        response = client.post(
            "/contacts/", json=CONTACT_PAYLOAD, headers=auth_headers
        )
        assert response.status_code == 409

    def test_create_contact_missing_field_returns_422(
        self, client, auth_headers
    ):
        payload = {k: v for k, v in CONTACT_PAYLOAD.items() if k != "phone"}
        response = client.post(
            "/contacts/", json=payload, headers=auth_headers
        )
        assert response.status_code == 422


class TestGetContacts:
    def test_get_empty_list(self, client, auth_headers):
        response = client.get("/contacts/", headers=auth_headers)
        assert response.status_code == 200
        assert response.json() == []

    def test_get_contacts_returns_own_contacts(
        self, client, db, test_user, auth_headers
    ):
        _create_contact(db, test_user)
        response = client.get("/contacts/", headers=auth_headers)
        assert response.status_code == 200
        assert len(response.json()) == 1

    def test_filter_by_first_name(self, client, db, test_user, auth_headers):
        _create_contact(db, test_user)
        response = client.get(
            "/contacts/?first_name=John", headers=auth_headers
        )
        assert response.status_code == 200
        assert len(response.json()) == 1

    def test_filter_no_match_returns_empty(
        self, client, db, test_user, auth_headers
    ):
        _create_contact(db, test_user)
        response = client.get(
            "/contacts/?first_name=Nobody", headers=auth_headers
        )
        assert response.status_code == 200
        assert response.json() == []

    def test_filter_by_email(self, client, db, test_user, auth_headers):
        _create_contact(db, test_user)
        response = client.get("/contacts/?email=john", headers=auth_headers)
        assert response.status_code == 200
        assert len(response.json()) == 1

    def test_unauthenticated_returns_401(self, client):
        response = client.get("/contacts/")
        assert response.status_code == 401


class TestGetContact:
    def test_get_existing_contact(self, client, db, test_user, auth_headers):
        contact = _create_contact(db, test_user)
        response = client.get(f"/contacts/{contact.id}", headers=auth_headers)
        assert response.status_code == 200
        assert response.json()["id"] == contact.id

    def test_get_nonexistent_contact_returns_404(self, client, auth_headers):
        response = client.get("/contacts/9999", headers=auth_headers)
        assert response.status_code == 404

    def test_get_other_users_contact_returns_404(
        self, client, db, admin_user, auth_headers
    ):
        contact = _create_contact(
            db, admin_user, email="admin.contact@example.com"
        )
        response = client.get(f"/contacts/{contact.id}", headers=auth_headers)
        assert response.status_code == 404


class TestUpdateContact:
    def test_update_contact(self, client, db, test_user, auth_headers):
        contact = _create_contact(db, test_user)
        response = client.put(
            f"/contacts/{contact.id}",
            json={"first_name": "Jane"},
            headers=auth_headers,
        )
        assert response.status_code == 200
        assert response.json()["first_name"] == "Jane"

    def test_update_nonexistent_returns_404(self, client, auth_headers):
        response = client.put(
            "/contacts/9999", json={"first_name": "X"}, headers=auth_headers
        )
        assert response.status_code == 404

    def test_update_email_conflict_returns_409(
        self, client, db, test_user, auth_headers
    ):
        c1 = _create_contact(db, test_user)
        c2 = _create_contact(db, test_user, email="second@example.com")
        response = client.put(
            f"/contacts/{c2.id}",
            json={"email": c1.email},
            headers=auth_headers,
        )
        assert response.status_code == 409


class TestDeleteContact:
    def test_delete_contact(self, client, db, test_user, auth_headers):
        contact = _create_contact(db, test_user)
        response = client.delete(
            f"/contacts/{contact.id}", headers=auth_headers
        )
        assert response.status_code == 204

    def test_delete_nonexistent_returns_404(self, client, auth_headers):
        response = client.delete("/contacts/9999", headers=auth_headers)
        assert response.status_code == 404

    def test_delete_other_users_contact_returns_404(
        self, client, db, admin_user, auth_headers
    ):
        contact = _create_contact(
            db, admin_user, email="admin.deleted@example.com"
        )
        response = client.delete(
            f"/contacts/{contact.id}", headers=auth_headers
        )
        assert response.status_code == 404


class TestBirthdays:
    def test_upcoming_birthdays_empty(self, client, auth_headers):
        response = client.get("/contacts/birthdays", headers=auth_headers)
        assert response.status_code == 200
        assert response.json() == []

    def test_birthday_today_included(
        self, client, db, test_user, auth_headers
    ):
        today = date.today()
        birthday = today.replace(year=today.year - 30)
        contact = Contact(
            first_name="Birthday",
            last_name="Person",
            email="bday@example.com",
            phone="+0000000000",
            birthday=birthday,
            user_id=test_user.id,
        )
        db.add(contact)
        db.commit()
        response = client.get("/contacts/birthdays", headers=auth_headers)
        assert response.status_code == 200
        emails = [c["email"] for c in response.json()]
        assert "bday@example.com" in emails

    def test_birthday_in_10_days_not_included(
        self, client, db, test_user, auth_headers
    ):
        future = date.today() + timedelta(days=10)
        birthday = future.replace(year=future.year - 30)
        contact = Contact(
            first_name="Far",
            last_name="Future",
            email="future@example.com",
            phone="+0000000001",
            birthday=birthday,
            user_id=test_user.id,
        )
        db.add(contact)
        db.commit()
        response = client.get("/contacts/birthdays", headers=auth_headers)
        assert response.status_code == 200
        emails = [c["email"] for c in response.json()]
        assert "future@example.com" not in emails
