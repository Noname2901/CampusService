"""Дедлайнды сақтау және жою: еске салғыш хат осы өзгеріспен бір транзакцияда кезекке қойылады."""
from datetime import timedelta

from django.db import transaction
from django.urls import reverse

from mailer.models import MessageKind
from mailer.outbox import absolute_url, cancel_pending, enqueue

from .models import Deadline


def _reminder_key(deadline):
    return f"deadline:{deadline.pk}:v{deadline.version}"


@transaction.atomic
def save_deadline(deadline, language):
    """Жаңа немесе өзгертілген дедлайнды сақтайды.

    Мерзім не еске салу уақыты өзгерсе: нұсқа өседі, әлі жіберілмеген ескі хат болдырылмайды,
    жаңа хат кезекке қойылады. Тек атауы өзгерсе, хат сол күйінде қалады (мәтін жіберу кезінде құрастырылады).
    """
    deadline.remind_at = (
        deadline.due_at - timedelta(minutes=deadline.remind_before) if deadline.remind_before is not None else None
    )
    deadline.language = language or deadline.language
    reschedule = deadline.pk is None
    if deadline.pk is not None:
        current = Deadline.objects.select_for_update().get(pk=deadline.pk)
        if (current.due_at, current.remind_at) != (deadline.due_at, deadline.remind_at):
            deadline.version = current.version + 1
            cancel_pending(deadline=current)
            reschedule = True
    deadline.save()
    if reschedule and deadline.remind_at is not None:
        enqueue(
            MessageKind.DEADLINE_REMINDER,
            deadline.owner.email,
            _reminder_key(deadline),
            send_after=deadline.remind_at,
            language=deadline.language,
            deadline=deadline,
            deadline_version=deadline.version,
            payload={"title": deadline.title, "url": absolute_url(reverse("deadline_list"))},
        )
    return deadline


@transaction.atomic
def delete_deadline(deadline):
    cancel_pending(deadline=deadline)
    deadline.delete()
