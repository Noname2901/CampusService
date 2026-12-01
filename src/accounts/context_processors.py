from .models import Role
from .services import get_role


def role(request):
    current = get_role(request.user) if hasattr(request, "user") else None
    unread = 0
    if current:
        unread = request.user.notifications.filter(is_read=False).count()
    return {
        "unread_notifications": unread,
        "user_role": current,
        "user_role_label": Role(current).label if current else "",
        "is_campus_admin": current == Role.ADMIN,
    }
