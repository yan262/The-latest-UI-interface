import os
import subprocess
import sys
from pathlib import Path

from fastapi.testclient import TestClient
from app_config import AppSettings
from backend_server import create_app
from database import connect_database
from security import create_access_token
from users_repository import UserRepository


WEB_APP_DIR = Path(__file__).resolve().parents[1]


def make_client(tmp_path):
    return TestClient(
        create_app(
            database_path=str(tmp_path / "auth-test.db"),
            load_static=False,
            load_model_on_startup=False,
        )
    )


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


def test_create_app_registers_inference_routes_without_loading_ml_runtime(tmp_path):
    app = create_app(
        database_path=str(tmp_path / "routes.db"),
        load_static=False,
        load_model_on_startup=False,
    )
    routes = {route.path for route in app.routes if hasattr(route, "path")}

    assert {"/api/predict", "/api/health", "/api/model_info"} <= routes
    assert "torch" not in sys.modules


def test_default_static_serving_does_not_expose_backend_files(tmp_path):
    app = create_app(
        database_path=str(tmp_path / "static.db"),
        load_model_on_startup=False,
    )
    static_mount = next((route for route in app.routes if getattr(route, "name", None) == "static"), None)
    expected_dist = WEB_APP_DIR / "vue_frontend" / "dist"
    if expected_dist.is_dir():
        assert Path(static_mount.app.directory) == expected_dist
    else:
        assert static_mount is None

    with TestClient(app) as client:
        assert client.get("/colposcreen.db").status_code == 404
        assert client.get("/backend_server.py").status_code == 404


def test_default_factory_loads_model_on_startup(monkeypatch, tmp_path):
    calls = []
    monkeypatch.setattr("backend_server.load_model", lambda: calls.append("loaded"))

    with TestClient(create_app(database_path=str(tmp_path / "startup.db"), load_static=False)):
        pass

    assert calls == ["loaded"]


def test_login_accepts_seeded_admin_and_me_returns_user(tmp_path):
    with make_client(tmp_path) as client:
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
    with make_client(tmp_path) as client:
        wrong_password = login(client, password="wrong")
        wrong_role = login(client, username="admin", password="123456", role="doctor")

        assert wrong_password.status_code == 401
        assert wrong_role.status_code == 401


def test_disabled_user_cannot_login_or_use_existing_token(tmp_path):
    database_path = str(tmp_path / "auth-test.db")
    with make_client(tmp_path) as client:
        token = login(client, username="doctor", role="doctor").json()["access_token"]

        with connect_database(database_path) as connection:
            UserRepository(connection).set_enabled("user-doctor", False)

        disabled_login = login(client, username="doctor", role="doctor")
        me = client.get("/api/auth/me", headers={"Authorization": f"Bearer {token}"})

        assert disabled_login.status_code == 403
        assert me.status_code == 403


def test_admin_dependency_rejects_doctor(tmp_path):
    with make_client(tmp_path) as client:
        token = login(client, username="doctor", role="doctor").json()["access_token"]

        response = client.get("/api/auth/admin-check", headers={"Authorization": f"Bearer {token}"})

        assert response.status_code == 403


def test_auth_events_are_written_to_audit_logs(tmp_path):
    database_path = str(tmp_path / "audit.db")

    with TestClient(
        create_app(database_path=database_path, load_static=False, load_model_on_startup=False)
    ) as client:
        successful_login = login(client)
        failed_login = login(client, password="wrong")
        logout = client.post(
            "/api/auth/logout",
            headers={"Authorization": f"Bearer {successful_login.json()['access_token']}"},
        )

    assert successful_login.status_code == 200
    assert failed_login.status_code == 401
    assert logout.status_code == 200
    assert logout.json() == {"ok": True}

    with connect_database(database_path) as connection:
        rows = connection.execute(
            "select username, role, module, action, status from audit_logs order by timestamp"
        ).fetchall()

    assert [tuple(row) for row in rows] == [
        ("admin", "admin", "auth", "login", "success"),
        ("admin", "admin", "auth", "login", "failed"),
        ("admin", "admin", "auth", "logout", "success"),
    ]


def test_factory_startup_initializes_its_database(tmp_path):
    database_path = str(tmp_path / "factory-startup.db")

    with TestClient(
        create_app(database_path=database_path, load_static=False, load_model_on_startup=False)
    ) as client:
        response = login(client)

    assert response.status_code == 200


def test_me_rejects_missing_bearer_token(tmp_path):
    database_path = str(tmp_path / "missing-token.db")

    with TestClient(
        create_app(database_path=database_path, load_static=False, load_model_on_startup=False)
    ) as client:
        response = client.get("/api/auth/me")

    assert response.status_code == 401
    assert response.json()["detail"] == "Missing bearer token"


def test_me_rejects_malformed_bearer_token(tmp_path):
    database_path = str(tmp_path / "malformed-token.db")

    with TestClient(
        create_app(database_path=database_path, load_static=False, load_model_on_startup=False)
    ) as client:
        response = client.get("/api/auth/me", headers={"Authorization": "Bearer malformed-token"})

    assert response.status_code == 401
    assert response.json()["detail"] == "Invalid bearer token"


def test_me_rejects_expired_bearer_token(tmp_path):
    database_path = str(tmp_path / "expired-token.db")
    expired_token = create_access_token(
        {"id": "user-admin", "username": "admin", "role": "admin"},
        settings=AppSettings(access_token_minutes=-1),
    )

    with TestClient(
        create_app(database_path=database_path, load_static=False, load_model_on_startup=False)
    ) as client:
        response = client.get("/api/auth/me", headers={"Authorization": f"Bearer {expired_token}"})

    assert response.status_code == 401
    assert response.json()["detail"] == "Invalid bearer token"
