"""Email outbox: кезекке қою, өңдеу, қайталау және көшірмеден қорғау.

- enqueue() оқиғаны тудырған транзакцияның ішінде шақырылады (бір транзакция).
  dedupe_key бірегей: бір оқиға үшін тек бір хат.
- process_outbox() хаттарды SELECT … FOR UPDATE SKIP LOCKED арқылы «алады», сондықтан
  бірнеше өңдеуші қатар іске қосылса да, бір хатты тек біреуі жібереді.
- Уақытша қате (байланыс үзілді, timeout, SMTP 4xx) → кейінірек қайталау; ең көбі 3 рет (CS-18).
  Тұрақты қате (SMTP 5xx) → бірден «сәтсіз». Әр әрекет DeliveryAttempt журналына жазылады.
"""
import logging
import smtplib
import socket
from datetime import timedelta

from django.conf import settings
from django.core.mail import EmailMessage
from django.db import transaction
from django.db.models import Q
from django.template.loader import render_to_string
from django.utils import timezone, translation

from .models import DeliveryAttempt, MessageKind, MessageStatus, OutboxMessage

log = logging.getLogger("mailer")

MAX_ATTEMPTS = 4  # бірінші әрекет + 3 қайталау (CS-18)
RETRY_DELAYS = [timedelta(minutes=1), timedelta(minutes=5), timedelta(minutes=15)]
LOCK_TIME = timedelta(minutes=5)
TICKET_LANGUAGES = ("kk", "ru", "en")
# Жеке хаттар тек алушының тілінде (өтінім хаттары — үш тілде).
PERSONAL_KINDS = (MessageKind.DEADLINE_REMINDER, MessageKind.EMAIL_CODE, MessageKind.TICKET_STATUS, MessageKind.PASSWORD_RESET)
# Құпия мәтіні бар хаттар: соңғы күйге жеткенде payload тазаланады (растау коды дерекқорда қалмайды).
SECRET_KINDS = (MessageKind.EMAIL_CODE, MessageKind.PASSWORD_RESET)


# ---------- Кезекке қою ----------


def absolute_url(path):
    """Хаттағы толық сілтеме. Render-де — жалпыға ашық HTTPS мекенжайы (PUBLIC_BASE_URL)."""
    base = getattr(settings, "PUBLIC_BASE_URL", "") or getattr(settings, "LOCAL_BASE_URL", "http://localhost:8000")
    return base.rstrip("/") + path


def enqueue(kind, to_email, dedupe_key, *, send_after=None, payload=None, language="", ticket=None, deadline=None,
            deadline_version=None):
    """Хатты кезекке қояды. Сол dedupe_key бұрын болса, жаңа жазба жасалмайды."""
    if not to_email:
        return None
    message, _ = OutboxMessage.objects.get_or_create(
        dedupe_key=dedupe_key,
        defaults={
            "kind": kind,
            "to_email": to_email,
            "language": language,
            "payload": payload or {},
            "ticket": ticket,
            "deadline": deadline,
            "deadline_version": deadline_version,
            "send_after": send_after or timezone.now(),
        },
    )
    return message


def cancel_pending(**filters):
    """Әлі жіберілмеген хаттарды болдырмау (мысалы, дедлайн ауыстырылғанда не жойылғанда)."""
    return OutboxMessage.objects.filter(status=MessageStatus.PENDING, **filters).update(
        status=MessageStatus.CANCELLED, updated_at=timezone.now()
    )


# ---------- Хат мәтіні ----------


def render_message(message):
    """(тақырып, мәтін). Өтінім хаттары үш тілде, дедлайн еске салғышы — иесінің тілінде."""
    if message.kind == MessageKind.PASSWORD_RESET and not message.language:
        # Әкімші жіберген сілтеме: иесінің тілі белгісіз — хат үш тілде.
        languages = list(TICKET_LANGUAGES)
    elif message.kind in PERSONAL_KINDS:
        languages = [message.language or settings.LANGUAGE_CODE]
    else:
        languages = list(TICKET_LANGUAGES)
    context = {"m": message, "p": message.payload, "ticket": message.ticket, "deadline": message.deadline}
    if message.kind == MessageKind.TICKET_STATUS:
        from tickets.models import Status

        # Хаттағы мәртебе — оқиға кезіндегі мәртебе (жалқау мәтін: әр тілде аударылады).
        status = message.payload.get("status", "")
        context["status_label"] = Status(status).label if status in Status.values else status
    subject = None
    parts = []
    for lang in languages:
        with translation.override(lang), timezone.override(settings.TIME_ZONE):
            if subject is None:
                subject = render_to_string(f"mail/{message.kind}_subject.txt", context).strip()
            parts.append(render_to_string(f"mail/{message.kind}_body.txt", context).strip())
    return " ".join(subject.split()), "\n\n— — —\n\n".join(parts) + "\n"


# ---------- Өңдеу ----------


def email_configured():
    """SMTP бэкенді таңдалып, бірақ хост берілмесе — пошта бапталмаған деп саналады."""
    backend = settings.EMAIL_BACKEND
    return not (backend.endswith("smtp.EmailBackend") and not settings.EMAIL_HOST)


def is_permanent(error):
    """SMTP 5xx — тұрақты қате (қайталау мағынасыз). Қалғаны уақытша деп саналады."""
    if isinstance(error, smtplib.SMTPRecipientsRefused):
        codes = [code for code, _ in error.recipients.values()]
        return bool(codes) and all(500 <= code < 600 for code in codes)
    if isinstance(error, smtplib.SMTPResponseException):
        return 500 <= error.smtp_code < 600
    return False


def describe(error):
    """Журналға қысқа сипаттама. Құпиялар (құпиясөз, кілт) мұнда түспейді."""
    text = " ".join(str(error).split())
    return f"{type(error).__name__}: {text}"[:300]


def claim(batch, now):
    """Жіберуге дайын хаттарды бұғаттап алады. Басқа өңдеуші алған жолдар өткізіледі (SKIP LOCKED)."""
    with transaction.atomic():
        rows = list(
            OutboxMessage.objects.select_for_update(skip_locked=True)
            .filter(
                Q(status=MessageStatus.PENDING, send_after__lte=now)
                # Өңдеуші құлап қалса, бұғат мерзімі өткен «sending» хаттары қайта алынады.
                | Q(status=MessageStatus.SENDING, locked_until__lt=now)
            )
            .order_by("send_after", "id")[:batch]
        )
        for row in rows:
            row.status = MessageStatus.SENDING
            row.locked_until = now + LOCK_TIME
            row.attempts += 1
            row.save(update_fields=["status", "locked_until", "attempts", "updated_at"])
    return rows


def _status_email_allowed(message):
    """CS-18: жіберер алдында қайта тексеру — автор келісімін алып тастаса не email өзгерсе, хат жіберілмейді."""
    from accounts.models import Profile

    ticket = message.ticket
    if ticket is None:
        return False
    profile = Profile.objects.filter(user_id=ticket.author_id).select_related("user").first()
    return bool(profile and profile.wants_status_emails and profile.user.email == message.to_email)


def _still_relevant(message):
    """Дедлайн еске салғышы: дедлайн жойылса немесе ауыстырылса, ескі хат жіберілмейді."""
    if message.kind == MessageKind.TICKET_STATUS:
        return _status_email_allowed(message)
    if message.kind != MessageKind.DEADLINE_REMINDER:
        return True
    from deadlines.models import Deadline

    deadline = Deadline.objects.filter(pk=message.deadline_id).select_related("owner").first()
    return bool(
        deadline
        and deadline.version == message.deadline_version
        and deadline.remind_at is not None
        and deadline.owner.email == message.to_email
        # Мерзімі әлдеқашан өткен дедлайн туралы кешіккен еске салғыш мағынасыз.
        and deadline.due_at > timezone.now() - timedelta(hours=1)
    )


def _finish(message, **fields):
    """Нәтижені тек хат әлі осы өңдеушіде болса жазады."""
    if message.kind in SECRET_KINDS and fields.get("status") in (MessageStatus.SENT, MessageStatus.FAILED, MessageStatus.CANCELLED):
        fields["payload"] = {}
    fields["locked_until"] = None
    fields["updated_at"] = timezone.now()
    return OutboxMessage.objects.filter(pk=message.pk, status=MessageStatus.SENDING).update(**fields)


def deliver(message, connection=None, now=None):
    now = now or timezone.now()
    if not _still_relevant(message):
        _finish(message, status=MessageStatus.CANCELLED)
        return "cancelled"
    try:
        subject, body = render_message(message)
        EmailMessage(
            subject=subject,
            body=body,
            from_email=settings.DEFAULT_FROM_EMAIL,
            to=[message.to_email],
            connection=connection,
        ).send(fail_silently=False)
    except (smtplib.SMTPException, socket.error, OSError, TimeoutError) as error:
        DeliveryAttempt.objects.create(message=message, success=False, error=describe(error))
        if is_permanent(error) or message.attempts >= MAX_ATTEMPTS:
            _finish(message, status=MessageStatus.FAILED, last_error=describe(error))
            log.warning("outbox %s failed permanently after %s attempt(s): %s", message.pk, message.attempts, describe(error))
            return "failed"
        delay = RETRY_DELAYS[min(message.attempts, len(RETRY_DELAYS)) - 1]
        _finish(message, status=MessageStatus.PENDING, send_after=now + delay, last_error=describe(error))
        log.info("outbox %s will retry in %s: %s", message.pk, delay, describe(error))
        return "retry"
    except Exception as error:  # noqa: BLE001 — күтпеген қате хатты шексіз айналдырмауы керек
        DeliveryAttempt.objects.create(message=message, success=False, error=describe(error))
        _finish(message, status=MessageStatus.FAILED, last_error=describe(error))
        log.exception("outbox %s failed with an unexpected error", message.pk)
        return "failed"
    DeliveryAttempt.objects.create(message=message, success=True)
    _finish(message, status=MessageStatus.SENT, sent_at=timezone.now(), last_error="")
    return "sent"


def process_outbox(batch=20, now=None):
    """Бір өту: дайын хаттарды жіберу. Нәтиже бойынша санауыштар қайтарылады."""
    now = now or timezone.now()
    result = {"sent": 0, "retry": 0, "failed": 0, "cancelled": 0}
    if not email_configured():
        # SMTP әлі бапталмаған: хаттар кезекте қалады, ештеңе жоғалмайды және журналға шықпайды.
        return result
    # Әр хатқа жеке SMTP қосылымы: бір хаттағы үзіліс келесілеріне әсер етпейді.
    for message in claim(batch, now):
        result[deliver(message, now=now)] += 1
    return result


def requeue_failed():
    """Пошта баптаулары түзетілгеннен кейін «сәтсіз» хаттарды қайта кезекке қою."""
    return OutboxMessage.objects.filter(status=MessageStatus.FAILED).update(
        status=MessageStatus.PENDING, attempts=0, send_after=timezone.now(), updated_at=timezone.now()
    )
