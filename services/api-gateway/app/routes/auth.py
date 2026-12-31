"""Authentication, token refresh, and RBAC user management routes."""

import re
from uuid import UUID

import jwt
from fastapi import APIRouter, Depends, HTTPException, Request, status
from sqlalchemy.orm import Session

from app.dependencies import CurrentUser, get_correlation_id, require_permissions
from shared.database.base import get_db
from shared.database.models import AuditLog, Organization, Role, User, UserRole
from shared.schemas.auth import (
    RoleUpdateRequest,
    TokenRefreshRequest,
    TokenResponse,
    UserLoginRequest,
    UserProfile,
    UserRegisterRequest,
)
from shared.security.jwt import create_access_token, create_refresh_token, decode_token
from shared.security.passwords import hash_password, verify_password
from shared.security.rbac import Permission, RoleName, get_permissions_for_roles
from shared.utilities.config import get_settings

router = APIRouter(prefix="/api/v1", tags=["Authentication & Users"])


def _slugify(name: str) -> str:
    slug = re.sub(r"[^a-z0-9]+", "-", name.lower()).strip("-")
    return slug or "default-org"


def _ensure_role(db: Session, role_name: str) -> Role:
    role = db.query(Role).filter(Role.name == role_name).first()
    if not role:
        role = Role(name=role_name, description=f"{role_name} role")
        db.add(role)
        db.flush()
    return role


@router.post("/auth/register", response_model=UserProfile, status_code=status.HTTP_201_CREATED)
def register(
    payload: UserRegisterRequest,
    request: Request,
    db: Session = Depends(get_db),
) -> UserProfile:
    """Register a new user; creates organization if needed and assigns default role."""
    existing = db.query(User).filter(User.email == payload.email.lower()).first()
    if existing:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="Email already registered")

    slug = _slugify(payload.organization_name)
    org = db.query(Organization).filter(Organization.slug == slug).first()
    is_first_org_user = False
    if not org:
        org = Organization(name=payload.organization_name, slug=slug)
        db.add(org)
        db.flush()
        is_first_org_user = True
    else:
        user_count = db.query(User).filter(User.organization_id == org.id).count()
        is_first_org_user = user_count == 0

    default_role_name = RoleName.ADMIN.value if is_first_org_user else RoleName.VIEWER.value
    role = _ensure_role(db, default_role_name)

    user = User(
        organization_id=org.id,
        email=payload.email.lower(),
        full_name=payload.full_name,
        password_hash=hash_password(payload.password),
    )
    db.add(user)
    db.flush()
    db.add(UserRole(user_id=user.id, role_id=role.id))

    db.add(
        AuditLog(
            organization_id=org.id,
            user_id=user.id,
            correlation_id=get_correlation_id(request),
            action="user.register",
            resource_type="user",
            resource_id=str(user.id),
            ip_address=request.client.host if request.client else None,
            details={"assigned_role": default_role_name},
        )
    )
    db.commit()

    roles = [default_role_name]
    permissions = get_permissions_for_roles(roles)
    return UserProfile(
        id=user.id,
        email=user.email,
        full_name=user.full_name,
        organization_id=org.id,
        roles=roles,
        permissions=permissions,
    )


@router.post("/auth/login", response_model=TokenResponse)
def login(
    payload: UserLoginRequest,
    request: Request,
    db: Session = Depends(get_db),
) -> TokenResponse:
    """Authenticate user with email & password and issue JWT access + refresh tokens."""
    user = (
        db.query(User)
        .filter(User.email == payload.email.lower(), User.is_deleted.is_(False))
        .first()
    )
    if not user or not verify_password(payload.password, user.password_hash):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid email or password",
        )
    if not user.is_active:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Account is disabled")

    roles = [ur.role.name for ur in user.roles] or [RoleName.VIEWER.value]
    permissions = get_permissions_for_roles(roles)
    settings = get_settings()

    access_token = create_access_token(
        subject=str(user.id),
        organization_id=str(user.organization_id),
        roles=roles,
        permissions=permissions,
    )
    refresh_token = create_refresh_token(
        subject=str(user.id),
        organization_id=str(user.organization_id),
    )

    db.add(
        AuditLog(
            organization_id=user.organization_id,
            user_id=user.id,
            correlation_id=get_correlation_id(request),
            action="user.login",
            resource_type="user",
            resource_id=str(user.id),
            ip_address=request.client.host if request.client else None,
        )
    )
    db.commit()

    return TokenResponse(
        access_token=access_token,
        refresh_token=refresh_token,
        expires_in=settings.access_token_expire_minutes * 60,
    )


@router.post("/auth/refresh", response_model=TokenResponse)
def refresh_token(payload: TokenRefreshRequest, db: Session = Depends(get_db)) -> TokenResponse:
    """Issue a new access token from a valid refresh token."""
    try:
        decoded = decode_token(payload.refresh_token, expected_type="refresh")
        user_id = UUID(decoded["sub"])
    except (jwt.PyJWTError, KeyError, ValueError) as exc:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid refresh token"
        ) from exc

    user = db.query(User).filter(User.id == user_id, User.is_deleted.is_(False)).first()
    if not user or not user.is_active:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="User unavailable")

    roles = [ur.role.name for ur in user.roles] or [RoleName.VIEWER.value]
    permissions = get_permissions_for_roles(roles)
    settings = get_settings()

    return TokenResponse(
        access_token=create_access_token(
            subject=str(user.id),
            organization_id=str(user.organization_id),
            roles=roles,
            permissions=permissions,
        ),
        refresh_token=create_refresh_token(
            subject=str(user.id),
            organization_id=str(user.organization_id),
        ),
        expires_in=settings.access_token_expire_minutes * 60,
    )


@router.post("/auth/forgot-password")
def forgot_password(email: str) -> dict[str, str]:
    """Accept password reset request without leaking whether the email exists."""
    return {"message": "If an account with that email exists, reset instructions have been queued."}


@router.get("/auth/me", response_model=UserProfile)
def get_me(
    current_user: CurrentUser = Depends(require_permissions()),
    db: Session = Depends(get_db),
) -> UserProfile:
    user = db.query(User).filter(User.id == current_user.id).first()
    return UserProfile(
        id=current_user.id,
        email=current_user.email,
        full_name=user.full_name if user else "",
        organization_id=current_user.organization_id,
        roles=current_user.roles,
        permissions=current_user.permissions,
    )


@router.get("/users", response_model=list[UserProfile])
def list_users(
    current_user: CurrentUser = Depends(require_permissions(Permission.USER_MANAGE)),
    db: Session = Depends(get_db),
) -> list[UserProfile]:
    users = (
        db.query(User)
        .filter(User.organization_id == current_user.organization_id, User.is_deleted.is_(False))
        .all()
    )
    result: list[UserProfile] = []
    for u in users:
        roles = [ur.role.name for ur in u.roles]
        result.append(
            UserProfile(
                id=u.id,
                email=u.email,
                full_name=u.full_name,
                organization_id=u.organization_id,
                roles=roles,
                permissions=get_permissions_for_roles(roles),
            )
        )
    return result


@router.patch("/users/{user_id}/role", response_model=UserProfile)
def update_user_role(
    user_id: UUID,
    payload: RoleUpdateRequest,
    request: Request,
    current_user: CurrentUser = Depends(require_permissions(Permission.USER_MANAGE)),
    db: Session = Depends(get_db),
) -> UserProfile:
    """Update a user's role within the same organization."""
    try:
        RoleName(payload.role_name)
    except ValueError as exc:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST, detail="Invalid role name"
        ) from exc

    user = (
        db.query(User)
        .filter(
            User.id == user_id,
            User.organization_id == current_user.organization_id,
            User.is_deleted.is_(False),
        )
        .first()
    )
    if not user:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="User not found")

    role = _ensure_role(db, payload.role_name)
    db.query(UserRole).filter(UserRole.user_id == user.id).delete()
    db.add(UserRole(user_id=user.id, role_id=role.id))
    db.add(
        AuditLog(
            organization_id=current_user.organization_id,
            user_id=current_user.id,
            correlation_id=get_correlation_id(request),
            action="user.role_updated",
            resource_type="user",
            resource_id=str(user.id),
            details={"new_role": payload.role_name},
        )
    )
    db.commit()

    roles = [payload.role_name]
    return UserProfile(
        id=user.id,
        email=user.email,
        full_name=user.full_name,
        organization_id=user.organization_id,
        roles=roles,
        permissions=get_permissions_for_roles(roles),
    )
