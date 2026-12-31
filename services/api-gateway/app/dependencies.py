"""FastAPI dependencies for authentication, RBAC, Redis, and database sessions."""

from collections.abc import Callable
from dataclasses import dataclass
from uuid import UUID

import jwt
import redis
from fastapi import Depends, HTTPException, Request, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy.orm import Session

from shared.database.base import get_db
from shared.database.models import User
from shared.security.jwt import decode_token
from shared.security.rbac import Permission, has_required_permissions
from shared.utilities.config import get_settings

bearer_scheme = HTTPBearer(auto_error=False)


@dataclass
class CurrentUser:
    id: UUID
    organization_id: UUID
    email: str
    roles: list[str]
    permissions: list[str]


def get_redis_client() -> redis.Redis | None:
    """Return a Redis client, or None if unavailable."""
    settings = get_settings()
    try:
        return redis.Redis.from_url(settings.redis_url, decode_responses=True, socket_timeout=1.5)
    except Exception:
        return None


def get_current_user(
    credentials: HTTPAuthorizationCredentials | None = Depends(bearer_scheme),
    db: Session = Depends(get_db),
) -> CurrentUser:
    """Validate Bearer JWT access token and return CurrentUser."""
    if not credentials or not credentials.credentials:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Missing authentication token",
            headers={"WWW-Authenticate": "Bearer"},
        )

    try:
        payload = decode_token(credentials.credentials, expected_type="access")
        user_id = UUID(payload["sub"])
        org_id = UUID(payload["org_id"])
    except (jwt.PyJWTError, KeyError, ValueError) as exc:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid or expired access token",
            headers={"WWW-Authenticate": "Bearer"},
        ) from exc

    user = db.query(User).filter(User.id == user_id, User.is_deleted.is_(False)).first()
    if not user or not user.is_active:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="User account is inactive or not found",
        )

    return CurrentUser(
        id=user_id,
        organization_id=org_id,
        email=user.email,
        roles=payload.get("roles", []),
        permissions=payload.get("permissions", []),
    )


def require_permissions(*required: Permission) -> Callable[[CurrentUser], CurrentUser]:
    """Dependency factory enforcing RBAC permissions on an endpoint."""

    def _checker(current_user: CurrentUser = Depends(get_current_user)) -> CurrentUser:
        if not has_required_permissions(current_user.permissions, list(required)):
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Insufficient permissions for this operation",
            )
        return current_user

    return _checker


def get_correlation_id(request: Request) -> str:
    """Retrieve correlation ID attached by CorrelationIdMiddleware."""
    return getattr(request.state, "correlation_id", "-")
