"""Жеке кабинеттегі сандар мен тізімдер. Барлығы дерекқордан, рөл құқықтарымен (visible_tickets)."""
from django.db.models import Count, Q
from django.utils import timezone

from accounts.models import Role

from .models import Status
from .overdue import mark_assignment_overdue
from .services import visible_tickets

OPEN = [Status.NEW, Status.ASSIGNED, Status.IN_PROGRESS, Status.SOLVED]


def dashboard_context(user, role):
    tickets = visible_tickets(user)
    if role == Role.ADMIN:
        return _admin(tickets)
    if role == Role.IT_SPECIALIST:
        return _specialist(tickets, user)
    return _reporter(tickets, user)


def _admin(tickets):
    today = timezone.localdate()
    counts = tickets.aggregate(
        unassigned=Count("id", filter=Q(status=Status.NEW)),
        new_today=Count("id", filter=Q(created_at__date=today)),
        in_work=Count("id", filter=Q(status__in=[Status.ASSIGNED, Status.IN_PROGRESS])),
        awaiting=Count("id", filter=Q(status=Status.SOLVED)),
    )
    return {
        "counts": counts,
        # Ең ұзақ күтіп тұрған тағайындалмаған өтінімдер — бірінші.
        # CS-16: «Тағайындау кешікті» белгісі.
        "unassigned": mark_assignment_overdue(tickets.filter(status=Status.NEW).order_by("created_at")[:5]),
        "recent": mark_assignment_overdue(tickets.order_by("-created_at")[:6]),
    }


def _specialist(tickets, user):
    mine = tickets.filter(assignee=user)
    counts = mine.aggregate(
        to_start=Count("id", filter=Q(status=Status.ASSIGNED)),
        in_progress=Count("id", filter=Q(status=Status.IN_PROGRESS)),
        awaiting=Count("id", filter=Q(status=Status.SOLVED)),
    )
    counts["queue_new"] = tickets.filter(status=Status.NEW).count()
    return {
        "counts": counts,
        # Алдымен жұмысқа алынбағандары (ескісі бірінші), содан кейін жұмыстағылары.
        "assigned": list(
            mine.filter(status__in=[Status.ASSIGNED, Status.IN_PROGRESS]).order_by("status", "created_at")[:8]
        ),
        # Кезектегі соңғы жаңа өтінімдер (маман кез келген карточканы көре алады, әрекет — тек тағайындалғанға).
        "queue_latest": list(tickets.filter(status=Status.NEW).order_by("-created_at")[:5]),
    }


def _reporter(tickets, user):
    own = tickets.filter(author=user)
    counts = own.aggregate(
        open=Count("id", filter=Q(status__in=[Status.NEW, Status.ASSIGNED, Status.IN_PROGRESS])),
        awaiting=Count("id", filter=Q(status=Status.SOLVED)),
        closed=Count("id", filter=Q(status=Status.CLOSED)),
        total=Count("id"),
    )
    return {
        "counts": counts,
        # Шешілгендері автордың әрекетін күтеді: растау немесе қайта ашу.
        "needs_action": list(own.filter(status=Status.SOLVED).order_by("-solved_at")[:5]),
        "recent": list(own.exclude(status=Status.SOLVED).order_by("-created_at")[:6]),
    }
