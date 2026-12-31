"""Role-Based Access Control (RBAC) definitions and permission checks."""

from enum import StrEnum


class RoleName(StrEnum):
    ADMIN = "Admin"
    INCIDENT_MANAGER = "Incident Manager"
    SUPPORT_ENGINEER = "Support Engineer"
    VIEWER = "Viewer"


class Permission(StrEnum):
    USER_MANAGE = "user:manage"
    SETTINGS_MANAGE = "settings:manage"
    DOC_UPLOAD = "doc:upload"
    DOC_DELETE = "doc:delete"
    DOC_READ = "doc:read"
    INCIDENT_CREATE = "incident:create"
    INCIDENT_READ = "incident:read"
    INCIDENT_UPDATE = "incident:update"
    INCIDENT_INVESTIGATE = "incident:investigate"
    APPROVAL_DECIDE = "approval:decide"
    APPROVAL_READ = "approval:read"
    TICKET_MANAGE = "ticket:manage"
    LOG_READ = "log:read"
    AUDIT_READ = "audit:read"


ROLE_PERMISSIONS: dict[RoleName, set[Permission]] = {
    RoleName.ADMIN: set(Permission),
    RoleName.INCIDENT_MANAGER: {
        Permission.DOC_UPLOAD,
        Permission.DOC_READ,
        Permission.INCIDENT_CREATE,
        Permission.INCIDENT_READ,
        Permission.INCIDENT_UPDATE,
        Permission.INCIDENT_INVESTIGATE,
        Permission.APPROVAL_DECIDE,
        Permission.APPROVAL_READ,
        Permission.TICKET_MANAGE,
        Permission.LOG_READ,
    },
    RoleName.SUPPORT_ENGINEER: {
        Permission.DOC_READ,
        Permission.INCIDENT_CREATE,
        Permission.INCIDENT_READ,
        Permission.INCIDENT_INVESTIGATE,
        Permission.APPROVAL_READ,
        Permission.LOG_READ,
    },
    RoleName.VIEWER: {
        Permission.DOC_READ,
        Permission.INCIDENT_READ,
        Permission.APPROVAL_READ,
    },
}


def get_permissions_for_roles(roles: list[str]) -> list[str]:
    """Resolve union of permissions for a list of role names."""
    perms: set[str] = set()
    for role in roles:
        try:
            role_enum = RoleName(role)
            perms.update(p.value for p in ROLE_PERMISSIONS[role_enum])
        except ValueError:
            continue
    return sorted(perms)


def has_required_permissions(user_permissions: list[str], required: list[Permission]) -> bool:
    """Return True if user_permissions contains all required permissions."""
    user_set = set(user_permissions)
    return all(req.value in user_set for req in required)
