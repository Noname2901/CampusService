"""Құпиясөзді қалпына келтіру: бір реттік, мерзімі шектеулі сілтеме расталған email-ге (outbox арқылы).

- Сілтеме Django default_token_generator токенімен жасалады: ол құпиясөз хэшіне, соңғы кіру уақытына
  және email-ге байланған, сондықтан құпиясөз ауысқаннан кейін (бір рет қолданылғаннан кейін) жарамсыз,
  ал мерзімі settings.PASSWORD_RESET_TIMEOUT (1 сағат) өткенде де жарамсыз.
- Хат тек белсенді аккаунттың расталған email-іне жіберіледі. Басқа жағдайда — ештеңе жасалмайды,
  бірақ пайдаланушы бәрібір бірдей жауап көреді (email бар-жоғы ашылмайды).
- Сұрау жиілігі шектеледі: бір email — сағатына 3, бір IP — сағатына 10. Есептегіштер LoginThrottle
  кестесінде (тек SHA-256 хэші, NFR-09), кіру есептегіштерімен араласпайды.
- Хаттағы сілтеме жіберілгеннен кейін outbox payload-ынан өшіріледі (mailer.outbox.SECRET_KINDS).
"""
import hashlib
import uuid
from datetime import timedelta

from django.conf import settings
from django.contrib.auth import get_user_model
from django.contrib.auth.tokens import default_token_generator
from django.db import transaction
from django.urls import reverse
from django.utils import timezone
from django.utils.encoding import force_bytes
from django.utils.http import urlsafe_base64_encode

from mailer.models import MessageKind
from mailer.outbox import absolute_url, enqueue

from .models import AccountStatus, LoginThrottle, Profile
from .throttle import normalize_email

WINDOW = timedelta(hours=1)
LIMITS = {"reset_account": 3, "reset_ip": 10}


def ttl_minutes():
    return settings.PASSWORD_RESET_TIMEOUT // 60


def _key(scope, value):
    return hashlib.sha256(f"{scope}:{value}".encode()).hexdigest()


@transaction.atomic
def allow_request(email, ip, now=None):
    """Сұрауды есепке алады. Шектен асса — False (хат жіберілмейді, жауап бәрібір бірдей)."""
    now = now or timezone.now()
    keys = {}
    email = normalize_email(email)
    if email:
        keys["reset_account"] = _key("reset_account", email)
    if ip:
        keys["reset_ip"] = _key("reset_ip", ip)
    allowed = True
    rows = []
    for scope, key in keys.items():
        row, _created = LoginThrottle.objects.select_for_update().get_or_create(
            key=key, defaults={"scope": scope, "window_started_at": now}
        )
        if now - row.window_started_at > WINDOW:
            row.window_started_at = now
            row.failures = 0
        if row.failures >= LIMITS[scope]:
            allowed = False
        rows.append(row)
    for row in rows:
        if allowed:
            row.failures += 1
        row.save()
    return allowed


def eligible(user):
    """Сілтеме тек белсенді аккаунттың расталған email-іне жіберіледі."""
    if user is None or not user.is_active or not user.email or not user.has_usable_password():
        return False
    profile = Profile.objects.filter(user=user).select_related("user").first()
    return bool(profile and profile.status == AccountStatus.ACTIVE and profile.email_verified)


def find_user(email):
    email = normalize_email(email)
    if not email:
        return None
    return get_user_model().objects.filter(email__iexact=email, is_active=True).order_by("pk").first()


def reset_path(user):
    uid = urlsafe_base64_encode(force_bytes(user.pk))
    token = default_token_generator.make_token(user)
    return reverse("password_reset_confirm", kwargs={"uidb64": uid, "token": token})


def queue_link(user, language="", by_admin=False):
    """Хатты outbox-қа қояды (шақырушының транзакциясында). Аккаунт жарамсыз болса — None."""
    if not eligible(user):
        return None
    return enqueue(
        MessageKind.PASSWORD_RESET,
        user.email,
        f"password_reset:u{user.pk}:{uuid.uuid4().hex}",
        language=language,
        payload={
            "url": absolute_url(reset_path(user)),
            "minutes": ttl_minutes(),
            "name": user.get_full_name(),
            "by_admin": by_admin,
        },
    )


def request_link(email, ip, language):
    """«Құпиясөзді ұмыттыңыз ба?» формасы. Нәтиже сыртқа көрсетілмейді."""
    if not allow_request(email, ip):
        return False
    with transaction.atomic():
        return queue_link(find_user(email), language) is not None
