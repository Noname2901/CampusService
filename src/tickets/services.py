"""Өтінімнің өмірлік циклі. Мәртебе мен жауапты тек осы модуль арқылы өзгереді.

Ережелер (docs/requirements/workflow.md, CS-06, CS-08, CS-13):

    Жаңа → Тағайындалды → Жұмыста → Шешілді → Жабылды
    Шешілді → Жұмыста (қайта ашу, себеп міндетті)

- Тағайындауды тек әкімші жасайды, тек белсенді IT маманына.
- Жұмысқа алу және шешу — тек тағайындалған IT маманы.
- Растау және қайта ашу — тек өтінім авторы.
- Түсініктеме — автор немесе тағайындалған маман (CS-09).

Рұқсат жоқ болса — PermissionDenied (403), ауысу мүмкін емес болса — TransitionError (422).
Әр өзгеріс TicketHistory-ге жазылады және хабарлама жасайды (NFR-07, CS-12).
"""
from django.conf import settings
from django.contrib.auth import get_user_model
from django.core.exceptions import PermissionDenied
from django.db import IntegrityError, transaction
from django.urls import reverse
from django.utils import timezone
from django.utils.translation import gettext_lazy as _

from accounts.models import Role
from mailer.models import MessageKind
from mailer.outbox import absolute_url, enqueue
from accounts.services import get_role

from .models import (
    COMMENT_MAX,
    DESCRIPTION_MAX,
    Comment,
    HistoryKind,
    Notification,
    NotificationKind,
    Status,
    Ticket,
    TicketHistory,
)

User = get_user_model()

REPORTER_ROLES = (Role.STUDENT, Role.TEACHER)
STAFF_ROLES = (Role.IT_SPECIALIST, Role.ADMIN)


class TransitionError(Exception):
    """Ағымдағы мәртебеде әрекет мүмкін емес немесе деректер жарамсыз (HTTP 422)."""

    def __init__(self, message):
        super().__init__(message)
        self.message = message


# ---------- Қолжетімділік ----------


def is_author(user, ticket):
    return user.is_authenticated and ticket.author_id == user.pk


def is_assignee(user, ticket):
    return user.is_authenticated and ticket.assignee_id == user.pk


def can_view(user, ticket):
    """Автор өз өтінімін; IT маманы мен әкімші ортақ кезекті көреді (NFR-05)."""
    return is_author(user, ticket) or get_role(user) in STAFF_ROLES


def visible_tickets(user):
    queryset = Ticket.objects.select_related("room__building", "workstation", "category", "assignee", "author")
    role = get_role(user)
    if role in STAFF_ROLES:
        return queryset
    return queryset.filter(author=user)


def _is_active_specialist(user):
    return bool(user) and active_specialists().filter(pk=user.pk).exists()


def active_specialists():
    return (
        # Бұғатталған және жабылған мамандар жаңа тағайындауларға ұсынылмайды.
        User.objects.filter(is_active=True, profile__role=Role.IT_SPECIALIST, profile__status="active")
        .order_by("last_name", "first_name", "id")
    )


def allowed_actions(user, ticket):
    """Карточкада көрсетілетін әрекеттер. Сервер оларды әрекет кезінде қайта тексереді."""
    role = get_role(user)
    status = ticket.status
    actions = set()
    if role == Role.ADMIN and status in (Status.NEW, Status.ASSIGNED):
        actions.add("assign")
    if is_assignee(user, ticket) and role == Role.IT_SPECIALIST:
        if status == Status.ASSIGNED:
            actions.add("start")
        if status == Status.IN_PROGRESS:
            actions.add("solve")
    if is_author(user, ticket) and status == Status.SOLVED:
        actions.update({"confirm", "reopen"})
    if (is_author(user, ticket) or is_assignee(user, ticket)) and status != Status.CLOSED:
        actions.add("comment")
    return actions


# ---------- Хабарламалар ----------


def deliver_notification(recipient, ticket, kind, status, event_id):
    """Хабарламаны бір рет жасайды. Сол event_id қайта келсе, жаңа хабарлама жасалмайды."""
    try:
        with transaction.atomic():
            notification, created = Notification.objects.get_or_create(
                recipient=recipient,
                event_id=event_id,
                defaults={"ticket": ticket, "kind": kind, "status": status},
            )
    except IntegrityError:
        notification, created = Notification.objects.get(recipient=recipient, event_id=event_id), False
    return notification, created


def _notify(recipients, entry, kind):
    for recipient in recipients:
        if recipient is None or recipient.pk == entry.actor_id:
            continue
        deliver_notification(recipient, entry.ticket, kind, entry.new_status, f"history:{entry.pk}")


def _record(ticket, actor, kind, old_status, *, old_assignee=None, note=""):
    return TicketHistory.objects.create(
        ticket=ticket,
        kind=kind,
        actor=actor,
        old_status=old_status or "",
        new_status=ticket.status,
        old_assignee=old_assignee,
        new_assignee=ticket.assignee,
        note=note,
    )


def _locked(ticket):
    return Ticket.objects.select_for_update().get(pk=ticket.pk)


def _clean_text(value, max_length, empty_message):
    text = (value or "").strip()
    if not text:
        raise TransitionError(empty_message)
    if len(text) > max_length:
        raise TransitionError(_("The text is too long."))
    return text


def _queue_email(kind, to_email, key, ticket):
    enqueue(
        kind,
        to_email,
        key,
        ticket=ticket,
        payload={
            "number": ticket.number,
            "room": ticket.room.code,
            "url": absolute_url(reverse("ticket_detail", args=[ticket.pk])),
        },
    )


def _status_email_profile(user):
    """CS-18: келісім берген және email-і расталған автордың профилі, әйтпесе None."""
    from accounts.models import Profile

    profile = Profile.objects.filter(user=user).select_related("user").first()
    return profile if profile and profile.wants_status_emails else None


def _queue_status_email(entry):
    """CS-18: мәртебе туралы хат авторға — тек мәртебе шын өзгергенде (old_status != new_status).

    Кім өзгерткені маңызды емес: автордың өзі жабуы не қайта ашуы да хат береді.
    Шарт: email расталған және келісім бар. Хат сол транзакцияда кезекке қойылады; dedupe_key
    оқиғаға (тарих жазбасына) байланған, сондықтан оқиға қайта өңделсе де, екінші хат жасалмайды.
    Хатты жіберу мәртебені бұғаттамайды.
    """
    if not entry.old_status or entry.old_status == entry.new_status:
        return
    ticket = entry.ticket
    profile = _status_email_profile(ticket.author)
    if profile is None:
        return
    enqueue(
        MessageKind.TICKET_STATUS,
        profile.user.email,
        f"ticket_status:history:{entry.pk}",
        ticket=ticket,
        language=profile.status_emails_language,
        payload={
            "number": ticket.number,
            "status": entry.new_status,
            "url": absolute_url(reverse("ticket_detail", args=[ticket.pk])),
        },
    )


def _notify_author_status(entry):
    """Маман/әкімші әрекеті: авторға жүйе ішіндегі хабарлама (CS-12, бұрынғы ереже) және хат (CS-18)."""
    _notify([entry.ticket.author], entry, NotificationKind.STATUS)
    _queue_status_email(entry)


# ---------- Әрекеттер ----------


@transaction.atomic
def create_ticket(author, room, category, description, workstation=None, equipment=None):
    if get_role(author) not in REPORTER_ROLES:
        raise PermissionDenied
    if not room.is_active or not room.building.is_active or not category.is_active:
        raise TransitionError(_("Choose an active classroom and category."))
    if workstation is not None and (workstation.room_id != room.pk or not workstation.is_active):
        raise TransitionError(_("The workstation does not belong to the chosen classroom."))
    if equipment is not None and (
        not equipment.is_active
        or equipment.room_id != room.pk
        or equipment.workstation_id != (workstation.pk if workstation else None)
    ):
        raise TransitionError(_("The equipment does not match the chosen classroom or workstation."))
    description = _clean_text(description, DESCRIPTION_MAX, _("Describe the problem."))

    ticket = Ticket.objects.create(
        author=author,
        room=room,
        workstation=workstation,
        equipment=equipment,
        category=category,
        description=description,
    )
    ticket.number = Ticket.make_number(ticket.pk, timezone.localtime(ticket.created_at))
    ticket.save(update_fields=["number"])
    entry = _record(ticket, author, HistoryKind.CREATED, "")
    # Автордың өзіне «тіркелді» хабарламасы (CS-12).
    deliver_notification(author, ticket, NotificationKind.CREATED, ticket.status, f"history:{entry.pk}")
    # IT кезекші қызметіне хат — осы транзакцияда кезекке қойылады, жіберуді outbox өңдеушісі орындайды.
    _queue_email(MessageKind.TICKET_CREATED, settings.IT_DUTY_EMAIL, f"ticket_created:{ticket.pk}", ticket)
    return ticket


@transaction.atomic
def assign(ticket, specialist, actor):
    ticket = _locked(ticket)
    if get_role(actor) != Role.ADMIN:
        raise PermissionDenied
    if ticket.status not in (Status.NEW, Status.ASSIGNED):
        raise TransitionError(_("A specialist can be assigned only to a new or assigned request."))
    if not _is_active_specialist(specialist):
        raise TransitionError(_("Choose an active IT specialist."))
    if ticket.assignee_id == specialist.pk:
        raise TransitionError(_("This specialist is already assigned."))

    old_status, old_assignee = ticket.status, ticket.assignee
    ticket.assignee = specialist
    ticket.status = Status.ASSIGNED
    if ticket.assigned_at is None:
        ticket.assigned_at = timezone.now()
    ticket.save()
    entry = _record(ticket, actor, HistoryKind.ASSIGNED, old_status, old_assignee=old_assignee)
    _notify_author_status(entry)
    _notify([specialist], entry, NotificationKind.ASSIGNED_TO_YOU)
    # Әр нақты тағайындау — жаңа тарих жазбасы. Сол маманды қайта сақтау қабылданбайды (жоғарыда),
    # сондықтан екінші хат болмайды; қайта тағайындағанда жаңа маман хат алады.
    _queue_email(MessageKind.TICKET_ASSIGNED, specialist.email, f"ticket_assigned:history:{entry.pk}", ticket)
    return ticket


@transaction.atomic
def reassign_open(ticket, specialist, actor, note=""):
    """Әкімші жабылмаған өтінімді (тағайындалды, жұмыста, шешілді) басқа белсенді маманға береді.

    Мәртебе өзгермейді — тек жауапты ауысады. Аккаунтты бұғаттау не жабу алдында қолданылады.
    """
    ticket = _locked(ticket)
    if get_role(actor) != Role.ADMIN:
        raise PermissionDenied
    if ticket.status in (Status.NEW, Status.CLOSED) or ticket.assignee_id is None:
        raise TransitionError(_("Only an open request with a specialist can be reassigned."))
    if not _is_active_specialist(specialist):
        raise TransitionError(_("Choose an active IT specialist."))
    if ticket.assignee_id == specialist.pk:
        raise TransitionError(_("This specialist is already assigned."))
    old_assignee = ticket.assignee
    ticket.assignee = specialist
    ticket.save(update_fields=["assignee", "updated_at"])
    entry = _record(ticket, actor, HistoryKind.ASSIGNED, ticket.status, old_assignee=old_assignee, note=note)
    _notify([specialist], entry, NotificationKind.ASSIGNED_TO_YOU)
    _queue_email(MessageKind.TICKET_ASSIGNED, specialist.email, f"ticket_assigned:history:{entry.pk}", ticket)
    return ticket


@transaction.atomic
def start(ticket, actor):
    ticket = _locked(ticket)
    if not is_assignee(actor, ticket) or get_role(actor) != Role.IT_SPECIALIST:
        raise PermissionDenied
    if ticket.status != Status.ASSIGNED:
        raise TransitionError(_("Only an assigned request can be taken into work."))
    old_status = ticket.status
    ticket.status = Status.IN_PROGRESS
    ticket.started_at = ticket.started_at or timezone.now()
    ticket.save()
    entry = _record(ticket, actor, HistoryKind.STATUS, old_status)
    _notify_author_status(entry)
    return ticket


@transaction.atomic
def solve(ticket, actor, resolution):
    ticket = _locked(ticket)
    if not is_assignee(actor, ticket) or get_role(actor) != Role.IT_SPECIALIST:
        raise PermissionDenied
    if ticket.status != Status.IN_PROGRESS:
        raise TransitionError(_("Only a request in progress can be marked as solved."))
    resolution = _clean_text(resolution, DESCRIPTION_MAX, _("Describe the solution."))
    old_status = ticket.status
    ticket.status = Status.SOLVED
    ticket.resolution = resolution
    ticket.solved_at = timezone.now()
    ticket.save()
    entry = _record(ticket, actor, HistoryKind.STATUS, old_status, note=resolution)
    _notify_author_status(entry)
    return ticket


@transaction.atomic
def confirm(ticket, actor):
    ticket = _locked(ticket)
    if not is_author(actor, ticket):
        raise PermissionDenied
    if ticket.status != Status.SOLVED:
        raise TransitionError(_("Only a solved request can be confirmed and closed."))
    old_status = ticket.status
    ticket.status = Status.CLOSED
    ticket.closed_at = timezone.now()
    ticket.save()
    entry = _record(ticket, actor, HistoryKind.STATUS, old_status)
    _notify([ticket.assignee], entry, NotificationKind.STATUS)
    _queue_status_email(entry)
    return ticket


@transaction.atomic
def reopen(ticket, actor, reason):
    ticket = _locked(ticket)
    if not is_author(actor, ticket):
        raise PermissionDenied
    if ticket.status != Status.SOLVED:
        raise TransitionError(_("Only a solved request can be returned to work."))
    reason = _clean_text(reason, DESCRIPTION_MAX, _("Explain why the problem is not solved."))
    old_status = ticket.status
    ticket.status = Status.IN_PROGRESS
    ticket.solved_at = None
    ticket.save()
    entry = _record(ticket, actor, HistoryKind.REOPENED, old_status, note=reason)
    _notify([ticket.assignee], entry, NotificationKind.REOPENED)
    _queue_status_email(entry)
    return ticket


@transaction.atomic
def add_comment(ticket, actor, text):
    ticket = _locked(ticket)
    if not (is_author(actor, ticket) or is_assignee(actor, ticket)):
        raise PermissionDenied
    if ticket.status == Status.CLOSED:
        raise TransitionError(_("Comments cannot be added to a closed request."))
    text = _clean_text(text, COMMENT_MAX, _("The comment is empty."))
    comment = Comment.objects.create(ticket=ticket, author=actor, text=text)
    others = [user for user in (ticket.author, ticket.assignee) if user is not None and user.pk != actor.pk]
    for recipient in others:
        deliver_notification(recipient, ticket, NotificationKind.COMMENT, ticket.status, f"comment:{comment.pk}")
    return comment
