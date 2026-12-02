from .models import Role
from .services import get_role


def role(request):
    current = get_role(request.user) if hasattr(request, "user") else None
    unread = 0
    nav_counts = {}
    if current:
        unread = request.user.notifications.filter(is_read=False).count()
        nav_counts = _nav_counts(request.user, current)
    return {
        "unread_notifications": unread,
        "nav_counts": nav_counts,
        "user_role": current,
        "user_role_label": Role(current).label if current else "",
        "is_campus_admin": current == Role.ADMIN,
    }


def _nav_counts(user, current):
    """Бүйірлік мәзірдегі сандар. Дерекқордан, рөл құқықтары ескеріліп (tickets.services)."""
    from tickets.models import Status
    from tickets.services import visible_tickets

    tickets = visible_tickets(user)
    if current == Role.ADMIN:
        return {"queue": tickets.filter(status=Status.NEW).count()}
    if current == Role.IT_SPECIALIST:
        return {"queue": tickets.filter(assignee=user, status__in=[Status.ASSIGNED, Status.IN_PROGRESS]).count()}
    counts = {"awaiting": tickets.filter(author=user, status=Status.SOLVED).count()}
    if current == Role.STUDENT:
        incoming = user.friend_requests_received.filter(status="pending").count()
        if incoming:
            counts["friend_requests"] = incoming
    return counts
