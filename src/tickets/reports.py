"""Базалық есеп (CS-14). Барлық көрсеткіштер PostgreSQL-де агрегаттау арқылы есептеледі."""
from django.db.models import Avg, Count, DurationField, ExpressionWrapper, F, Q

from .models import Status, Ticket


def build_report(date_from, date_to):
    """Кезеңде тіркелген өтінімдер (created_at, Asia/Almaty күндері бойынша, шекаралары кіреді)."""
    tickets = Ticket.objects.filter(created_at__date__gte=date_from, created_at__date__lte=date_to)

    totals = tickets.aggregate(
        total=Count("id"),
        closed=Count("id", filter=Q(status=Status.CLOSED)),
        unassigned=Count("id", filter=Q(assignee__isnull=True)),
        # Орташа тағайындау уақыты: assigned_at − created_at, тек тағайындалған өтінімдер (CS-14).
        avg_assign=Avg(
            ExpressionWrapper(F("assigned_at") - F("created_at"), output_field=DurationField()),
            filter=Q(assigned_at__isnull=False),
        ),
    )

    by_status_raw = dict(tickets.values_list("status").annotate(n=Count("id")).values_list("status", "n"))
    by_status = [(value, label, by_status_raw.get(value, 0)) for value, label in Status.choices]

    by_assignee = list(
        tickets.filter(assignee__isnull=False)
        .values("assignee_id", "assignee__first_name", "assignee__last_name", "assignee__email")
        .annotate(
            total=Count("id"),
            closed=Count("id", filter=Q(status=Status.CLOSED)),
            open=Count("id", filter=~Q(status=Status.CLOSED)),
        )
        .order_by("-total", "assignee__last_name")
    )
    for row in by_assignee:
        row["name"] = f"{row['assignee__first_name']} {row['assignee__last_name']}".strip() or row["assignee__email"]

    avg = totals["avg_assign"]
    avg_minutes = round(avg.total_seconds() / 60, 1) if avg is not None else None

    return {
        "total": totals["total"],
        "closed": totals["closed"],
        "unassigned": totals["unassigned"],
        "by_status": by_status,
        "by_assignee": by_assignee,
        "avg_assign_minutes": avg_minutes,
    }
