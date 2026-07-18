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
