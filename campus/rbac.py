from functools import wraps
from django.contrib import messages
from django.shortcuts import redirect


ROLE_PERMISSIONS = {
    "admin": {
        "manage_users",
        "manage_facilities",
        "manage_resources",
        "allocate_resources",
        "view_reports",
        "view_audit_logs",
        "handle_maintenance",
        "submit_complaint",
        "view_directory",
    },
    "technician": {
        "handle_maintenance",
        "submit_complaint",
        "view_directory",
    },
    "faculty": {
        "handle_maintenance",
        "submit_complaint",
        "view_directory",
    },
    "staff": {
        "submit_complaint",
        "view_directory",
    },
    "student": {
        "submit_complaint",
        "view_directory",
    },
}


def get_user_role(user):
    if not user or not user.is_authenticated:
        return None
    if user.is_superuser or user.is_staff:
        return "admin"
    profile = getattr(user, "campus_profile", None)
    return profile.role if profile else "student"


def get_role_permissions(user):
    role = get_user_role(user)
    return ROLE_PERMISSIONS.get(role, set())


def has_permission(user, perm):
    return perm in get_role_permissions(user)


def require_roles(*allowed_roles):
    """Decorator enforcing role-based access control on views."""
    def decorator(view_func):
        @wraps(view_func)
        def _wrapped(request, *args, **kwargs):
            role = get_user_role(request.user)
            if role not in allowed_roles:
                messages.error(request, "Access denied: your role does not have permission for this action.")
                return redirect("dashboard")
            return view_func(request, *args, **kwargs)
        return _wrapped
    return decorator
