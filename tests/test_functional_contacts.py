"""Функціональні тести маршрутів /contacts (pytest)."""

from datetime import date, timedelta


def test_root_endpoint(client):
    response = client.get("/")
    assert response.status_code == 200
    assert response.json()["message"] == "Contacts API"


def test_contacts_crud_flow(client, verified_user):
    headers = verified_user["headers"]
    birthday = (date.today() + timedelta(days=2)).isoformat()

    create_resp = client.post(
        "/contacts/",
        headers=headers,
        json={
            "first_name": "Марія",
            "last_name": "Коваленко",
            "email": "maria@example.com",
            "phone": "+380671112233",
            "birthday": birthday,
        },
    )
    assert create_resp.status_code == 201
    contact_id = create_resp.json()["id"]

    assert client.get("/contacts/", headers=headers).json()
    assert client.get(f"/contacts/{contact_id}", headers=headers).status_code == 200

    update_resp = client.put(
        f"/contacts/{contact_id}",
        headers=headers,
        json={"phone": "+380990000000"},
    )
    assert update_resp.status_code == 200

    birthdays = client.get("/contacts/birthdays/upcoming", headers=headers)
    assert any(c["id"] == contact_id for c in birthdays.json())

    assert client.delete(f"/contacts/{contact_id}", headers=headers).status_code == 204
    assert client.get(f"/contacts/{contact_id}", headers=headers).status_code == 404


def test_contacts_require_auth(client):
    assert client.get("/contacts/").status_code == 401


def test_contacts_duplicate_email(client, verified_user):
    headers = verified_user["headers"]
    payload = {
        "first_name": "A",
        "last_name": "B",
        "email": "dup@example.com",
        "phone": "1",
        "birthday": "2000-01-01",
    }
    assert client.post("/contacts/", headers=headers, json=payload).status_code == 201
    assert client.post("/contacts/", headers=headers, json=payload).status_code == 400


def test_contacts_update_duplicate_email(client, verified_user):
    headers = verified_user["headers"]
    base = {
        "first_name": "A",
        "last_name": "B",
        "phone": "1",
        "birthday": "2000-01-01",
    }
    client.post(
        "/contacts/",
        headers=headers,
        json={**base, "email": "one@example.com"},
    )
    second = client.post(
        "/contacts/",
        headers=headers,
        json={**base, "email": "two@example.com"},
    )
    contact_id = second.json()["id"]
    dup = client.put(
        f"/contacts/{contact_id}",
        headers=headers,
        json={"email": "one@example.com"},
    )
    assert dup.status_code == 400


def test_contacts_not_found(client, verified_user):
    headers = verified_user["headers"]
    assert client.get("/contacts/9999", headers=headers).status_code == 404
    assert client.put("/contacts/9999", headers=headers, json={"phone": "1"}).status_code == 404
    assert client.delete("/contacts/9999", headers=headers).status_code == 404
