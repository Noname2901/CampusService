from .models import Role
from .services import get_role


def role(request):
    current = get_role(request.user) if hasattr(request, "user") else None
    return {
        "user_role": current,
        "user_role_label": Role(current).label if current else "",
        "is_campus_admin": current == Role.ADMIN,
    }
