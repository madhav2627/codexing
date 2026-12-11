import pytest

from app import create_app
from app.extensions import db
from app.seeds import seed_all


@pytest.fixture()
def app():
    flask_app = create_app("testing")
    with flask_app.app_context():
        db.create_all()
        seed_all(include_demo_users=False)
        yield flask_app
        db.session.remove()
        db.drop_all()


@pytest.fixture()
def client(app):
    return app.test_client()


def get_csrf(client) -> str:
    resp = client.get("/api/auth/csrf")
    assert resp.status_code == 200
    return resp.get_json()["csrf_token"]


def api_post(client, url: str, payload: dict):
    token = get_csrf(client)
    return client.post(url, json=payload, headers={"X-CSRF-Token": token})


def api_put(client, url: str, payload: dict):
    token = get_csrf(client)
    return client.put(url, json=payload, headers={"X-CSRF-Token": token})


def api_patch(client, url: str, payload: dict):
    token = get_csrf(client)
    return client.patch(url, json=payload, headers={"X-CSRF-Token": token})


def api_delete(client, url: str):
    token = get_csrf(client)
    return client.delete(url, headers={"X-CSRF-Token": token})


def register_and_onboard_student(client, name="Test Student", email="student@example.com", password="Password123", invite_code="CREW-2026"):
    reg = api_post(
        client,
        "/api/auth/register",
        {
            "full_name": name,
            "email": email,
            "password": password,
            "confirm_password": password,
            "invite_code": invite_code,
        },
    )
    assert reg.status_code == 201, reg.get_json()
    data = reg.get_json()
    token = data.get("dev_verification_token")
    assert token

    ver = api_post(client, "/api/auth/verify-email", {"token": token})
    assert ver.status_code == 200, ver.get_json()

    onb = api_post(client, "/api/auth/onboarding", {"language": "python"})
    assert onb.status_code == 200, onb.get_json()
    return data["user"]


def login_user(client, email: str, password: str):
    resp = api_post(client, "/api/auth/login", {"email": email, "password": password})
    assert resp.status_code == 200, resp.get_json()
    return resp.get_json()
