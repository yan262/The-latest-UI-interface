from fastapi.testclient import TestClient

from backend_server import create_app
from database import connect_database, initialize_database
from users_repository import UserRepository


def make_client(tmp_path):
    database_path = tmp_path / "auth-test.db"
    initialize_database(str(database_path))
    app = create_app(database_path=str(database_path), load_static=False)
    return TestClient(app), database_path


def login(client, username="admin", password="123456", role="admin"):
    return client.post(
        "/api/auth/login",
        json={"username": username, "password": password, "role": role, "remember": False},
    )


def test_login_accepts_seeded_admin_and_me_returns_user(tmp_path):
    client, _ = make_client(tmp_path)

    response = login(client)

    assert response.status_code == 200
    body = response.json()
    assert body["token_type"] == "bearer"
    assert body["access_token"]
    assert body["user"] == {
        "id": "user-admin",
        "username": "admin",
        "displayName": "System Admin",
        "role": "admin",
        "department": "Administration",
        "enabled": True,
    }

    me = client.get("/api/auth/me", headers={"Authorization": f"Bearer {body['access_token']}"})

    assert me.status_code == 200
    assert me.json()["username"] == "admin"


def test_login_rejects_wrong_password_and_role(tmp_path):
    client, _ = make_client(tmp_path)

    wrong_password = login(client, password="wrong")
    wrong_role = login(client, username="admin", password="123456", role="doctor")

    assert wrong_password.status_code == 401
    assert wrong_role.status_code == 401


def test_disabled_user_cannot_login_or_use_existing_token(tmp_path):
    client, database_path = make_client(tmp_path)
    token = login(client, username="doctor", role="doctor").json()["access_token"]

    with connect_database(str(database_path)) as connection:
        UserRepository(connection).set_enabled("user-doctor", False)

    disabled_login = login(client, username="doctor", role="doctor")
    me = client.get("/api/auth/me", headers={"Authorization": f"Bearer {token}"})

    assert disabled_login.status_code == 403
    assert me.status_code == 403


def test_admin_dependency_rejects_doctor(tmp_path):
    client, _ = make_client(tmp_path)
    token = login(client, username="doctor", role="doctor").json()["access_token"]

    response = client.get("/api/auth/admin-check", headers={"Authorization": f"Bearer {token}"})

    assert response.status_code == 403
