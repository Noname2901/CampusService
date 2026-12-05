"""Email растау бір реттік кодпен (3-кезең).

- Код: 6 цифр, `secrets` арқылы. Дерекқорда тек HMAC-SHA256 хэші (SECRET_KEY + пайдаланушы + email).
- Жарамдылығы CODE_TTL; бір кодқа ең көбі MAX_ATTEMPTS әрекет; жаңа код ескісін жояды.
- Қайта жіберу: RESEND_COOLDOWN аралықпен, сағатына MAX_SENDS_PER_HOUR реттен аспайды.
- Хат тек mailer.outbox.enqueue арқылы, кодпен бір транзакцияда кезекке қойылады (ADR-0004).
  Жіберілгеннен кейін outbox жазбасынан код өшіріледі (mailer.outbox.deliver).
"""
import hashlib
import hmac
import secrets
from dataclasses import dataclass
from datetime import timedelta

from django.conf import settings
from django.db import transaction
from django.utils import timezone

from mailer.models import MessageKind, MessageStatus, OutboxMessage
from mailer.outbox import cancel_pending, enqueue

from .models import EmailCode, Profile

CODE_LENGTH = 6
CODE_TTL = timedelta(minutes=15)
MAX_ATTEMPTS = 5
RESEND_COOLDOWN = timedelta(seconds=60)
MAX_SENDS_PER_HOUR = 5


@dataclass
class SendResult:
    sent: bool
    wait_seconds: int = 0


class VerifyResult:
    OK = "ok"
    INVALID = "invalid"
    EXPIRED = "expired"
    NO_CODE = "no_code"


def _hash(user, email, code):
    message = f"{user.pk}:{email.lower()}:{code}".encode()
    return hmac.new(settings.SECRET_KEY.encode(), message, hashlib.sha256).hexdigest()


def _dedupe_prefix(user):
    return f"email_code:u{user.pk}:"


def needs_verification(user):
    """Жаңа тіркелген, бірақ email әлі расталмаған аккаунт: кіруге рұқсат жоқ."""
    profile = getattr(user, "profile", None)
    return bool(profile and profile.email_verification_required and not profile.email_verified)


def mark_required(user):
    """Жаңа тіркелу: аккаунт email расталғанша кіре алмайды."""
    Profile.objects.filter(user=user).update(email_verification_required=True)
    user.profile.refresh_from_db()


def resend_wait_seconds(user, now=None):
    """Келесі кодты қашан жіберуге болады (0 — қазір)."""
    now = now or timezone.now()
    recent = list(EmailCode.objects.filter(user=user, created_at__gte=now - timedelta(hours=1)).order_by("created_at"))
    waits = []
    if recent:
        waits.append((recent[-1].created_at + RESEND_COOLDOWN - now).total_seconds())
    if len(recent) >= MAX_SENDS_PER_HOUR:
        waits.append((recent[-MAX_SENDS_PER_HOUR].created_at + timedelta(hours=1) - now).total_seconds())
    return max([0, *[int(w) + (1 if w % 1 else 0) for w in waits]])


def active_code(user, now=None):
    now = now or timezone.now()
    return (
        EmailCode.objects.filter(user=user, email=user.email, used_at__isnull=True, revoked_at__isnull=True,
                                 expires_at__gt=now, attempts__lt=MAX_ATTEMPTS)
        .order_by("-created_at")
        .first()
    )


def send_code(user, language, *, now=None):
    """Жаңа код жасап, хатты кезекке қояды. Шектеу болса — жібермейді (wait_seconds)."""
    now = now or timezone.now()
    wait = resend_wait_seconds(user, now)
    if wait:
        return SendResult(sent=False, wait_seconds=wait)
    code = f"{secrets.randbelow(10 ** CODE_LENGTH):0{CODE_LENGTH}d}"
    with transaction.atomic():
        EmailCode.objects.filter(user=user, used_at__isnull=True, revoked_at__isnull=True).update(revoked_at=now)
        # Ескі код хаты әлі жіберілмесе — жібермейміз.
        cancel_pending(kind=MessageKind.EMAIL_CODE, dedupe_key__startswith=_dedupe_prefix(user))
        record = EmailCode.objects.create(
            user=user, email=user.email, code_hash=_hash(user, user.email, code), created_at=now, expires_at=now + CODE_TTL
        )
        enqueue(
            MessageKind.EMAIL_CODE,
            user.email,
            f"{_dedupe_prefix(user)}{record.pk}",
            payload={"code": code, "minutes": int(CODE_TTL.total_seconds() // 60), "name": user.first_name},
            language=language,
        )
    return SendResult(sent=True)


def verify_code(user, code, *, now=None):
    """Кодты тексереді. Сәтті болса — email расталды және кіруге рұқсат бар."""
    now = now or timezone.now()
    code = "".join((code or "").split())
    with transaction.atomic():
        record = (
            EmailCode.objects.select_for_update()
            .filter(user=user, used_at__isnull=True, revoked_at__isnull=True)
            .order_by("-created_at")
            .first()
        )
        if record is None or record.email != user.email or record.attempts >= MAX_ATTEMPTS:
            return VerifyResult.NO_CODE
        if record.expires_at <= now:
            return VerifyResult.EXPIRED
        if not (code.isdigit() and len(code) == CODE_LENGTH and hmac.compare_digest(record.code_hash, _hash(user, record.email, code))):
            record.attempts += 1
            record.save(update_fields=["attempts"])
            return VerifyResult.INVALID if record.attempts < MAX_ATTEMPTS else VerifyResult.NO_CODE
        record.used_at = now
        record.save(update_fields=["used_at"])
        Profile.objects.filter(user=user).update(email_verified_at=now, verified_email=user.email)
        # Пайдаланылған кодтың мәтіні outbox-та қалмауы керек (хат әлі жіберілмеген болса да).
        OutboxMessage.objects.filter(dedupe_key=f"{_dedupe_prefix(user)}{record.pk}", status=MessageStatus.PENDING).update(
            status=MessageStatus.CANCELLED, payload={}, updated_at=now
        )
    user.profile.refresh_from_db()
    return VerifyResult.OK


def mask_email(email):
    """a***@nur.example — экранда толық мекенжайды көрсетпеу үшін."""
    local, _, domain = email.partition("@")
    return f"{local[:1]}{'*' * max(1, min(len(local) - 1, 5))}@{domain}" if domain else email
