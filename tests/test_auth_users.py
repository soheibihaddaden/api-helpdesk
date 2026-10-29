# Tests de l'authentification et de la gestion des rôles.

from fastapi.testclient import TestClient

from app.models import User
from tests.conftest import auth


def test_register_login_me(client: TestClient):
    created = client.post(
        "/auth/register",
        json={"email": "nina@test.com", "password": "password123", "full_name": "Nina"},
    )
    assert created.status_code == 201
    # On ne choisit pas son rôle à l'inscription.
    assert created.json()["role"] == "user"
    token = client.post(
        "/auth/login", data={"username": "nina@test.com", "password": "password123"}
    ).json()["access_token"]
    me = client.get("/auth/me", headers={"Authorization": f"Bearer {token}"})
    assert me.json()["email"] == "nina@test.com"


def test_register_duplicate_returns_409(client: TestClient, alice: User):
    payload = {"email": "alice@test.com", "password": "password123", "full_name": "Alice 2"}
    assert client.post("/auth/register", json=payload).status_code == 409


def test_wrong_password_returns_401(client: TestClient, alice: User):
    response = client.post("/auth/login", data={"username": "alice@test.com", "password": "nope"})
    assert response.status_code == 401


def test_admin_promotes_user_to_technician(client: TestClient, admin: User, bob: User):
    response = client.patch(f"/users/{bob.id}", json={"role": "technician"}, headers=auth(admin))
    assert response.status_code == 200
    assert response.json()["role"] == "technician"


def test_technician_cannot_change_roles(client: TestClient, tech: User, bob: User):
    response = client.patch(f"/users/{bob.id}", json={"role": "admin"}, headers=auth(tech))
    assert response.status_code == 403


def test_simple_user_cannot_list_users(client: TestClient, alice: User):
    assert client.get("/users", headers=auth(alice)).status_code == 403


def test_staff_lists_technicians(client: TestClient, tech: User, tech2: User, alice: User):
    response = client.get("/users", params={"role": "technician"}, headers=auth(tech))
    assert response.status_code == 200
    assert {u["email"] for u in response.json()} == {"tech@test.com", "tech2@test.com"}
