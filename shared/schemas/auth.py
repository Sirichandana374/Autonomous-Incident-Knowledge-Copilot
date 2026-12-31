"""Authentication and user Pydantic schemas."""

from uuid import UUID

from pydantic import BaseModel, EmailStr, Field


class UserRegisterRequest(BaseModel):
    email: EmailStr
    password: str = Field(min_length=8, max_length=128)
    full_name: str = Field(min_length=2, max_length=120)
    organization_name: str = Field(default="Default Organization", min_length=2, max_length=120)


class UserLoginRequest(BaseModel):
    email: EmailStr
    password: str


class TokenRefreshRequest(BaseModel):
    refresh_token: str


class TokenResponse(BaseModel):
    access_token: str
    refresh_token: str
    token_type: str = "bearer"
    expires_in: int


class UserProfile(BaseModel):
    id: UUID
    email: EmailStr
    full_name: str
    organization_id: UUID
    roles: list[str]
    permissions: list[str]


class RoleUpdateRequest(BaseModel):
    role_name: str
