from .rbac import get_role_permissions, get_user_role


def rbac_context(request):
    if not getattr(request, "user", None) or not request.user.is_authenticated:
        return {"user_role": None, "rbac_perms": set()}
    return {
        "user_role": get_user_role(request.user),
        "rbac_perms": get_role_permissions(request.user),
    }
