import os
import subprocess
import sys
from pathlib import Path

from fastapi.testclient import TestClient

from backend_server import create_app
from database import connect_database, initialize_database
from users_repository import UserRepository


DATABASE_PATH = ":memory:"
WEB_APP_DIR = Path(__file__).resolve().parents[1]


def make_client():
    initialize_database(DATABASE_PATH)
    with connect_database(DATABASE_PATH) as connection:
        UserRepository(connection).set_enabled("user-doctor", True)
    app = create_app(database_path=DATABASE_PATH, load_static=False)
    return TestClient(app)


def login(client, username="admin", password="123456", role="admin"):
    return client.post(
        "/api/auth/login",
        json={"username": username, "password": password, "role": role, "remember": False},
    )


def test_importing_backend_server_does_not_import_torch():
    dependency_path = str(WEB_APP_DIR / ".pytest-deps")
    python_path_parts = [dependency_path, str(WEB_APP_DIR)]
    if os.environ.get("PYTHONPATH"):
        python_path_parts.append(os.environ["PYTHONPATH"])

    script = """
import builtins

real_import = builtins.__import__
def guarded_import(name, *args, **kwargs):
    if name == "torch":
        raise AssertionError("backend_server imported torch")
    return real_import(name, *args, **kwargs)

builtins.__import__ = guarded_import
import backend_server
"""
    result = subprocess.run(
        [
            sys.executable,
            "-c",
            script,
        ],
        cwd=WEB_APP_DIR,
        env={**os.environ, "PYTHONPATH": os.pathsep.join(python_path_parts)},
        capture_output=True,
        text=True,
    )

    assert result.returncode == 0, result.stderr


def test_create_app_registers_inference_routes_without_loading_ml_runtime():
    app = create_app(database_path=DATABASE_PATH, load_static=False)
    routes = {route.path for route in app.routes if hasattr(route, "path")}

    assert {"/api/predict", "/api/health", "/api/model_info"} <= routes
    assert "torch" not in sys.modules


def test_login_accepts_seeded_admin_and_me_returns_user():
    client = make_client()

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


def test_login_rejects_wrong_password_and_role():
    client = make_client()

    wrong_password = login(client, password="wrong")
    wrong_role = login(client, username="admin", password="123456", role="doctor")

    assert wrong_password.status_code == 401
    assert wrong_role.status_code == 401


def test_disabled_user_cannot_login_or_use_existing_token():
    client = make_client()
    token = login(client, username="doctor", role="doctor").json()["access_token"]

    with connect_database(DATABASE_PATH) as connection:
        UserRepository(connection).set_enabled("user-doctor", False)

    disabled_login = login(client, username="doctor", role="doctor")
    me = client.get("/api/auth/me", headers={"Authorization": f"Bearer {token}"})

    assert disabled_login.status_code == 403
    assert me.status_code == 403


def test_admin_dependency_rejects_doctor():
    client = make_client()
    token = login(client, username="doctor", role="doctor").json()["access_token"]

    response = client.get("/api/auth/admin-check", headers={"Authorization": f"Bearer {token}"})

    assert response.status_code == 403
