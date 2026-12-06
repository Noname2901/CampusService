"""CS-16: «Тағайындау кешікті» белгісі.

Өтінім тіркелгеннен (created_at) бері бекітілген жұмыс күнтізбесі бойынша кемінде 24 жұмыс
сағаты өтсе, ал жауапты маман әлі жоқ және өтінім аяқталмаған болса, әкімші кезегінде белгі
көрсетіледі. Есеп әрқашан created_at-тан: маман алынып тасталса, белгі қайта есептеледі.
"""
from datetime import timedelta

from django.utils import timezone

from campus.workcalendar import add_working_time, calendar_exceptions

from .models import Status

ASSIGNMENT_LIMIT = timedelta(hours=24)
FINISHED = (Status.SOLVED, Status.CLOSED)


def waits_for_assignment(ticket):
    return ticket.assignee_id is None and ticket.status not in FINISHED


def assignment_deadline(ticket, exceptions=None):
    return add_working_time(ticket.created_at, ASSIGNMENT_LIMIT, exceptions)


def mark_assignment_overdue(tickets, now=None):
    """Әр өтінімге assignment_overdue атрибутын қояды; тізімді қайтарады."""
    tickets = list(tickets)
    now = now or timezone.now()
    waiting = [t for t in tickets if waits_for_assignment(t)]
    exceptions = (
        calendar_exceptions(min(timezone.localdate(t.created_at) for t in waiting)) if waiting else {}
    )
    for ticket in tickets:
        ticket.assignment_overdue = ticket in waiting and now >= assignment_deadline(ticket, exceptions)
    return tickets
