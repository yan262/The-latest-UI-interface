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
