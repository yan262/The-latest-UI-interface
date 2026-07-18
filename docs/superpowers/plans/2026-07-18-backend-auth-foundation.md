# Backend Auth Foundation Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Add the first deployable-system backend layer: SQLite initialization, seeded users, password hashing, JWT login, current-user lookup, and protected-route dependencies.

**Architecture:** Keep `web_app/backend_server.py` as the FastAPI entry point and model inference owner. Add small focused backend modules under `web_app/` for settings, security, SQLite access, schemas, user repository behavior, and auth routes. Use built-in `sqlite3` for this phase to keep deployment simple and avoid ORM migration overhead.

**Tech Stack:** Python 3, FastAPI, Pydantic, sqlite3, passlib bcrypt, python-jose JWT, pytest, FastAPI TestClient.

## Global Constraints

- Do not load the PyTorch model during tests.
- Existing `/api/predict`, `/api/health`, and `/api/model_info` behavior must remain available.
- Default seed accounts are `admin / 123456` and `doctor / 123456`.
- Passwords must be stored only as hashes, never as plaintext.
- JWT payload must include `sub`, `username`, `role`, and `exp`.
- Disabled users must not be allowed to log in or access protected endpoints.
- Admin-only dependencies must reject doctor users with HTTP 403.
- SQLite database file defaults to `web_app/colposcreen.db` for app runs and an in-memory database for tests.
- Keep all new backend code ASCII except user-facing Chinese messages already required by the app.

---

## File Structure

- Create `web_app/app_config.py`: environment-backed backend settings.
- Create `web_app/security.py`: password hash/verify, JWT create/decode, token exceptions.
- Create `web_app/database.py`: SQLite connection, schema creation, seed data.
- Create `web_app/users_repository.py`: user row mapping and user database operations.
- Create `web_app/auth_schemas.py`: Pydantic request/response schemas for auth and users.
- Create `web_app/auth_routes.py`: `/api/auth/login` and `/api/auth/me`.
- Modify `web_app/backend_server.py`: initialize database on startup and include auth router before static mount.
- Modify `web_app/requirements.txt`: add security and test dependencies.
- Create `web_app/tests/test_security.py`: tests for password hashing and JWT.
- Create `web_app/tests/test_database.py`: tests for schema and seed users.
- Create `web_app/tests/test_auth_api.py`: tests for login, `/me`, disabled user, role guard.
- Modify `web_app/README.md`: add backend auth/database startup notes.

---

### Task 1: Security Settings And Token Primitives

**Files:**
- Create: `web_app/app_config.py`
- Create: `web_app/security.py`
- Create: `web_app/tests/test_security.py`
- Modify: `web_app/requirements.txt`

**Interfaces:**
- Produces: `AppSettings`, `get_settings()`, `hash_password(password: str) -> str`, `verify_password(password: str, password_hash: str) -> bool`, `create_access_token(user: Mapping[str, Any], settings: AppSettings | None = None) -> str`, `decode_access_token(token: str, settings: AppSettings | None = None) -> dict`.
- Consumes: no project-local interfaces.

- [ ] **Step 1: Add failing security tests**

Create `web_app/tests/test_security.py`:

```python
from datetime import timedelta

import pytest
from jose import JWTError

from app_config import AppSettings
from security import create_access_token, decode_access_token, hash_password, verify_password


def test_hash_password_does_not_store_plaintext_and_verifies():
    password_hash = hash_password("123456")

    assert password_hash != "123456"
    assert verify_password("123456", password_hash) is True
    assert verify_password("wrong", password_hash) is False


def test_access_token_round_trips_user_claims():
    settings = AppSettings(secret_key="unit-test-secret", access_token_minutes=30)
    token = create_access_token(
        {"id": "user-admin", "username": "admin", "role": "admin"},
        settings=settings,
    )

    payload = decode_access_token(token, settings=settings)

    assert payload["sub"] == "user-admin"
    assert payload["username"] == "admin"
    assert payload["role"] == "admin"
    assert "exp" in payload


def test_access_token_rejects_wrong_secret():
    token = create_access_token(
        {"id": "user-admin", "username": "admin", "role": "admin"},
        settings=AppSettings(secret_key="first-secret"),
    )

    with pytest.raises(JWTError):
        decode_access_token(token, settings=AppSettings(secret_key="second-secret"))
```

- [ ] **Step 2: Run tests to verify RED**

Run:

```powershell
cd E:\My_dataset\cervical_screening_project\.worktrees\frontend-logic-optimization\web_app
python -m pytest tests/test_security.py -q
```

Expected: FAIL because `app_config` or `security` does not exist.

- [ ] **Step 3: Add dependencies**

Modify `web_app/requirements.txt`:

```txt
# Web 服务
fastapi>=0.100.0
uvicorn[standard]>=0.23.0
python-multipart>=0.0.6

# 可部署系统认证与测试
passlib[bcrypt]>=1.7.4
python-jose[cryptography]>=3.3.0
pytest>=8.0.0
httpx>=0.27.0

# 注意：以下 ML 依赖已在 conda 环境 pytorch 中安装，无需重复安装
# torch>=2.0.0
# torchvision>=0.15.0
# pillow
# numpy
# scikit-learn
```

- [ ] **Step 4: Implement settings**

Create `web_app/app_config.py`:

```python
import os
from dataclasses import dataclass
from pathlib import Path


@dataclass(frozen=True)
class AppSettings:
    secret_key: str = "colposcreen-development-secret-change-me"
    algorithm: str = "HS256"
    access_token_minutes: int = 480
    database_path: str = str(Path(__file__).with_name("colposcreen.db"))
    cors_origins: tuple[str, ...] = ("http://localhost:5173", "http://127.0.0.1:5173", "http://127.0.0.1:5174")


def _split_origins(value: str) -> tuple[str, ...]:
    return tuple(origin.strip() for origin in value.split(",") if origin.strip())


def get_settings() -> AppSettings:
    return AppSettings(
        secret_key=os.getenv("COLPOSCREEN_SECRET_KEY", AppSettings.secret_key),
        algorithm=os.getenv("COLPOSCREEN_JWT_ALGORITHM", AppSettings.algorithm),
        access_token_minutes=int(os.getenv("COLPOSCREEN_ACCESS_TOKEN_MINUTES", AppSettings.access_token_minutes)),
        database_path=os.getenv("COLPOSCREEN_DATABASE_PATH", AppSettings.database_path),
        cors_origins=_split_origins(os.getenv("COLPOSCREEN_CORS_ORIGINS", ",".join(AppSettings.cors_origins))),
    )
```

- [ ] **Step 5: Implement security primitives**

Create `web_app/security.py`:

```python
from datetime import datetime, timedelta, timezone
from typing import Any, Mapping

from jose import jwt
from passlib.context import CryptContext

from app_config import AppSettings, get_settings


password_context = CryptContext(schemes=["bcrypt"], deprecated="auto")


def hash_password(password: str) -> str:
    return password_context.hash(password)


def verify_password(password: str, password_hash: str) -> bool:
    return password_context.verify(password, password_hash)


def create_access_token(user: Mapping[str, Any], settings: AppSettings | None = None) -> str:
    active_settings = settings or get_settings()
    expires_at = datetime.now(timezone.utc) + timedelta(minutes=active_settings.access_token_minutes)
    payload = {
        "sub": str(user["id"]),
        "username": str(user["username"]),
        "role": str(user["role"]),
        "exp": expires_at,
    }
    return jwt.encode(payload, active_settings.secret_key, algorithm=active_settings.algorithm)


def decode_access_token(token: str, settings: AppSettings | None = None) -> dict[str, Any]:
    active_settings = settings or get_settings()
    return jwt.decode(token, active_settings.secret_key, algorithms=[active_settings.algorithm])
```

- [ ] **Step 6: Run tests to verify GREEN**

Run:

```powershell
python -m pytest tests/test_security.py -q
```

Expected: PASS.

---

### Task 2: SQLite User Schema And Seed Accounts

**Files:**
- Create: `web_app/database.py`
- Create: `web_app/users_repository.py`
- Create: `web_app/tests/test_database.py`

**Interfaces:**
- Consumes: `hash_password()` from `security.py`.
- Produces: `connect_database(database_path: str) -> sqlite3.Connection`, `initialize_database(database_path: str | None = None) -> None`, `UserRepository`, `UserRepository.find_by_username_and_role(username: str, role: str) -> dict | None`, `UserRepository.find_by_id(user_id: str) -> dict | None`, `UserRepository.set_enabled(user_id: str, enabled: bool) -> dict | None`.

- [ ] **Step 1: Add failing database tests**

Create `web_app/tests/test_database.py`:

```python
from database import connect_database, initialize_database
from security import verify_password
from users_repository import UserRepository


def test_initialize_database_seeds_default_users(tmp_path):
    database_path = tmp_path / "colposcreen-test.db"

    initialize_database(str(database_path))

    with connect_database(str(database_path)) as connection:
        repository = UserRepository(connection)
        admin = repository.find_by_username_and_role("admin", "admin")
        doctor = repository.find_by_username_and_role("doctor", "doctor")

    assert admin["id"] == "user-admin"
    assert admin["password_hash"] != "123456"
    assert verify_password("123456", admin["password_hash"]) is True
    assert doctor["id"] == "user-doctor"
    assert doctor["enabled"] is True


def test_initialize_database_does_not_duplicate_seed_users(tmp_path):
    database_path = tmp_path / "colposcreen-test.db"

    initialize_database(str(database_path))
    initialize_database(str(database_path))

    with connect_database(str(database_path)) as connection:
        count = connection.execute("select count(*) from users").fetchone()[0]

    assert count == 2


def test_repository_can_disable_and_find_user(tmp_path):
    database_path = tmp_path / "colposcreen-test.db"
    initialize_database(str(database_path))

    with connect_database(str(database_path)) as connection:
        repository = UserRepository(connection)
        disabled = repository.set_enabled("user-doctor", False)
        found = repository.find_by_id("user-doctor")

    assert disabled["enabled"] is False
    assert found["enabled"] is False
```

- [ ] **Step 2: Run tests to verify RED**

Run:

```powershell
python -m pytest tests/test_database.py -q
```

Expected: FAIL because `database` and `users_repository` do not exist.

- [ ] **Step 3: Implement database schema and seeding**

Create `web_app/database.py`:

```python
import sqlite3
from datetime import datetime, timezone
from pathlib import Path

from app_config import get_settings
from security import hash_password


SCHEMA_SQL = """
create table if not exists users (
    id text primary key,
    username text not null unique,
    display_name text not null,
    role text not null check (role in ('doctor', 'admin')),
    department text not null,
    password_hash text not null,
    enabled integer not null default 1,
    created_at text not null,
    updated_at text not null,
    last_login_at text
);

create table if not exists audit_logs (
    id text primary key,
    timestamp text not null,
    user_id text,
    username text not null,
    role text not null,
    module text not null,
    action text not null,
    status text not null,
    detail text not null
);
"""


SEED_USERS = [
    ("user-admin", "admin", "System Admin", "admin", "Administration"),
    ("user-doctor", "doctor", "Screening Doctor", "doctor", "Gynecology"),
]


def utc_now() -> str:
    return datetime.now(timezone.utc).isoformat()


def connect_database(database_path: str | None = None) -> sqlite3.Connection:
    path = database_path or get_settings().database_path
    if path != ":memory:":
        Path(path).parent.mkdir(parents=True, exist_ok=True)
    connection = sqlite3.connect(path)
    connection.row_factory = sqlite3.Row
    connection.execute("pragma foreign_keys = on")
    return connection


def initialize_database(database_path: str | None = None) -> None:
    with connect_database(database_path) as connection:
        connection.executescript(SCHEMA_SQL)
        seed_users(connection)
        connection.commit()


def seed_users(connection: sqlite3.Connection) -> None:
    existing_count = connection.execute("select count(*) from users").fetchone()[0]
    if existing_count:
        return

    now = utc_now()
    for user_id, username, display_name, role, department in SEED_USERS:
        connection.execute(
            """
            insert into users (
                id, username, display_name, role, department, password_hash,
                enabled, created_at, updated_at, last_login_at
            ) values (?, ?, ?, ?, ?, ?, 1, ?, ?, null)
            """,
            (user_id, username, display_name, role, department, hash_password("123456"), now, now),
        )
```

- [ ] **Step 4: Implement user repository**

Create `web_app/users_repository.py`:

```python
import sqlite3
from datetime import datetime, timezone


def _now() -> str:
    return datetime.now(timezone.utc).isoformat()


def user_from_row(row: sqlite3.Row | None) -> dict | None:
    if row is None:
        return None
    value = dict(row)
    value["enabled"] = bool(value["enabled"])
    return value


class UserRepository:
    def __init__(self, connection: sqlite3.Connection):
        self.connection = connection

    def find_by_id(self, user_id: str) -> dict | None:
        row = self.connection.execute("select * from users where id = ?", (user_id,)).fetchone()
        return user_from_row(row)

    def find_by_username_and_role(self, username: str, role: str) -> dict | None:
        row = self.connection.execute(
            "select * from users where lower(username) = lower(?) and role = ?",
            (username.strip(), role),
        ).fetchone()
        return user_from_row(row)

    def update_last_login(self, user_id: str) -> dict | None:
        self.connection.execute(
            "update users set last_login_at = ?, updated_at = ? where id = ?",
            (_now(), _now(), user_id),
        )
        self.connection.commit()
        return self.find_by_id(user_id)

    def set_enabled(self, user_id: str, enabled: bool) -> dict | None:
        self.connection.execute(
            "update users set enabled = ?, updated_at = ? where id = ?",
            (1 if enabled else 0, _now(), user_id),
        )
        self.connection.commit()
        return self.find_by_id(user_id)
```

- [ ] **Step 5: Run tests to verify GREEN**

Run:

```powershell
python -m pytest tests/test_database.py -q
```

Expected: PASS.

---

### Task 3: Auth Schemas, Routes, And Protected Dependencies

**Files:**
- Create: `web_app/auth_schemas.py`
- Create: `web_app/auth_routes.py`
- Create: `web_app/tests/test_auth_api.py`
- Modify: `web_app/backend_server.py`

**Interfaces:**
- Consumes: `connect_database()`, `initialize_database()`, `UserRepository`, `verify_password()`, `create_access_token()`, `decode_access_token()`.
- Produces: `auth_router`, `get_current_user()`, `require_admin()`, `POST /api/auth/login`, `GET /api/auth/me`, `GET /api/auth/admin-check`.

- [ ] **Step 1: Add failing auth API tests**

Create `web_app/tests/test_auth_api.py`:

```python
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
```

- [ ] **Step 2: Run tests to verify RED**

Run:

```powershell
python -m pytest tests/test_auth_api.py -q
```

Expected: FAIL because `create_app` and auth routes do not exist.

- [ ] **Step 3: Implement auth schemas**

Create `web_app/auth_schemas.py`:

```python
from pydantic import BaseModel, Field


class LoginRequest(BaseModel):
    username: str = Field(min_length=1)
    password: str = Field(min_length=1)
    role: str = Field(pattern="^(doctor|admin)$")
    remember: bool = False


class UserPublic(BaseModel):
    id: str
    username: str
    displayName: str
    role: str
    department: str
    enabled: bool


class LoginResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"
    user: UserPublic


def to_public_user(user: dict) -> UserPublic:
    return UserPublic(
        id=user["id"],
        username=user["username"],
        displayName=user["display_name"],
        role=user["role"],
        department=user["department"],
        enabled=bool(user["enabled"]),
    )
```

- [ ] **Step 4: Implement auth routes and dependencies**

Create `web_app/auth_routes.py`:

```python
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Request, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from jose import JWTError

from auth_schemas import LoginRequest, LoginResponse, UserPublic, to_public_user
from database import connect_database
from security import create_access_token, decode_access_token, verify_password
from users_repository import UserRepository


auth_router = APIRouter(prefix="/api/auth", tags=["auth"])
bearer_scheme = HTTPBearer(auto_error=False)


def database_path_from_request(request: Request) -> str | None:
    return getattr(request.app.state, "database_path", None)


def get_current_user(
    request: Request,
    credentials: Annotated[HTTPAuthorizationCredentials | None, Depends(bearer_scheme)],
) -> dict:
    if credentials is None:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Missing bearer token")

    try:
        payload = decode_access_token(credentials.credentials)
    except JWTError as exc:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid bearer token") from exc

    user_id = payload.get("sub")
    if not user_id:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid bearer token")

    with connect_database(database_path_from_request(request)) as connection:
        user = UserRepository(connection).find_by_id(str(user_id))

    if user is None:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="User not found")
    if not user["enabled"]:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="User is disabled")
    return user


def require_admin(current_user: Annotated[dict, Depends(get_current_user)]) -> dict:
    if current_user["role"] != "admin":
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Admin role required")
    return current_user


@auth_router.post("/login", response_model=LoginResponse)
def login(request: Request, payload: LoginRequest) -> LoginResponse:
    with connect_database(database_path_from_request(request)) as connection:
        repository = UserRepository(connection)
        user = repository.find_by_username_and_role(payload.username, payload.role)
        if user is None or not verify_password(payload.password, user["password_hash"]):
            raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="账号或密码错误")
        if not user["enabled"]:
            raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="账号已停用")
        user = repository.update_last_login(user["id"])

    return LoginResponse(
        access_token=create_access_token(user),
        user=to_public_user(user),
    )


@auth_router.get("/me", response_model=UserPublic)
def me(current_user: Annotated[dict, Depends(get_current_user)]) -> UserPublic:
    return to_public_user(current_user)


@auth_router.get("/admin-check")
def admin_check(current_user: Annotated[dict, Depends(require_admin)]) -> dict:
    return {"ok": True, "username": current_user["username"]}
```

- [ ] **Step 5: Refactor backend app creation and include auth routes**

Modify `web_app/backend_server.py`:

1. Add imports near existing FastAPI imports:

```python
from auth_routes import auth_router
from database import initialize_database
from app_config import get_settings
```

2. Replace the direct global app construction block with a factory that preserves the same metadata:

```python
def create_app(database_path: str | None = None, load_static: bool = True) -> FastAPI:
    settings = get_settings()
    app_instance = FastAPI(
        title="宫颈癌阴道镜AI筛查推理服务",
        description=f"""
## Swin-Transformer 多图融合患者级二分类模型

- **模型**: Swin-T ({config.SWIN_VARIANT}) + Attention-based Multi-Instance Fusion
- **任务**: Normal(正常) / Abnormal(异常, 含LSIL/HSIL/Cancer)
- **数据集**: IARCImageBankColpo 国际癌症研究机构阴道镜图像库
- **输入**: 单患者 3~4 张阴道镜图像
- **输出**: 二分类标签 + 两类预测概率 + 推理耗时 + 注意力权重
- **推理设备**: {DEVICE}
        """,
        version="1.0.0",
    )
    app_instance.state.database_path = database_path or settings.database_path
    app_instance.add_middleware(
        CORSMiddleware,
        allow_origins=list(settings.cors_origins) or ["*"],
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )
    app_instance.include_router(auth_router)
    register_inference_routes(app_instance)
    if load_static:
        frontend_dir = Path(__file__).parent
        if frontend_dir.exists():
            app_instance.mount("/", StaticFiles(directory=str(frontend_dir), html=True), name="static")
    return app_instance
```

3. Move existing route functions into a new function by replacing decorators like `@app.post(...)` with `@app_instance.post(...)` inside:

```python
def register_inference_routes(app_instance: FastAPI) -> None:
    @app_instance.post("/api/predict", response_model=PredictionResponse)
    async def predict(files: list[UploadFile] = File(..., description="患者多张阴道镜图像（3~4张）")):
        ...

    @app_instance.get("/api/health")
    async def health_check():
        ...

    @app_instance.get("/api/model_info")
    async def model_info():
        ...
```

4. After `create_app`, initialize the module-level app:

```python
app = create_app()


@app.on_event("startup")
def startup_database() -> None:
    initialize_database(app.state.database_path)
```

5. Keep the `if __name__ == "__main__":` block, still calling `load_model()` before `uvicorn.run(app, host="0.0.0.0", port=8000)`.

- [ ] **Step 6: Run auth API tests to verify GREEN**

Run:

```powershell
python -m pytest tests/test_auth_api.py -q
```

Expected: PASS.

---

### Task 4: Backend Foundation Verification And Docs

**Files:**
- Modify: `web_app/README.md`
- Test: `web_app/tests/test_security.py`, `web_app/tests/test_database.py`, `web_app/tests/test_auth_api.py`

**Interfaces:**
- Consumes: all interfaces from Tasks 1-3.
- Produces: documented startup and auth API notes.

- [ ] **Step 1: Update README backend dependency and auth notes**

Modify `web_app/README.md` under the backend startup section:

```markdown
### 后端数据库与登录账号

后端启动时会自动创建 SQLite 数据库：

```powershell
E:\My_dataset\cervical_screening_project\web_app\colposcreen.db
```

首次启动会初始化两个账号：

| 角色 | 用户名 | 初始密码 |
|------|--------|----------|
| 系统管理员 | admin | 123456 |
| 医护用户 | doctor | 123456 |

认证接口：

- `POST /api/auth/login`
- `GET /api/auth/me`

生产部署前建议设置环境变量：

```powershell
$env:COLPOSCREEN_SECRET_KEY="请替换为随机长密钥"
$env:COLPOSCREEN_DATABASE_PATH="E:\My_dataset\cervical_screening_project\web_app\colposcreen.db"
```
```

- [ ] **Step 2: Run all backend foundation tests**

Run:

```powershell
cd E:\My_dataset\cervical_screening_project\.worktrees\frontend-logic-optimization\web_app
python -m pytest tests/test_security.py tests/test_database.py tests/test_auth_api.py -q
```

Expected: PASS.

- [ ] **Step 3: Run existing frontend tests to catch accidental breakage**

Run:

```powershell
cd E:\My_dataset\cervical_screening_project\.worktrees\frontend-logic-optimization\web_app\vue_frontend
npm.cmd test -- --run
```

Expected: PASS.

- [ ] **Step 4: Run frontend production build**

Run:

```powershell
npm.cmd run build
```

Expected: PASS. Rollup may emit existing `@vueuse/core` pure-annotation warnings; those are acceptable if the build exits with code 0.

- [ ] **Step 5: Run whitespace check**

Run:

```powershell
cd E:\My_dataset\cervical_screening_project\.worktrees\frontend-logic-optimization
git diff --check
```

Expected: PASS with no whitespace errors. Windows line-ending warnings are acceptable.

---

## Plan Self-Review

- Spec coverage: This plan covers deployable-system migration stage 1 only: database schema foundation, password hashing, JWT auth, seed users, auth endpoints, and startup docs. It intentionally does not implement patients, records, admin user APIs, logs APIs, frontend API migration, or prediction persistence; those need follow-up plans after this backend foundation is green.
- Placeholder scan: No placeholders, TBDs, or unspecified implementation steps remain.
- Type consistency: `AppSettings`, `UserRepository`, `LoginRequest`, `LoginResponse`, `UserPublic`, `create_app`, `get_current_user`, and `require_admin` are defined before being consumed.
