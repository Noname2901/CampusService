"""Кіру әрекеттерін шектеу (brute-force қорғанысы, docs/adr/0003).

Үш есептегіш (settings.LOGIN_THROTTLE):

- account_ip — бір email + бір IP: 5 қате 15 минутта → 15 минутқа бұғат;
- account — бір email, кез келген IP: 10 қате → бұғат (IP ауыстыру арқылы айналып өтуге қарсы);
- ip — бір IP, кез келген email: 30 қате → бұғат (құпиясөз «себу» шабуылына қарсы).

Бұғат кезінде дұрыс құпиясөз де қабылданбайды. Сәтті кіру account_ip және account
есептегіштерін тазалайды. Дерекқорда email мен IP ашық сақталмайды — тек SHA-256 хэші (NFR-09).
Есептегіштер PostgreSQL-де, сондықтан бірнеше gunicorn процесі мен инстанс арасында ортақ.
"""
import hashlib
import ipaddress
import math
from datetime import timedelta

from django.conf import settings
from django.db import transaction
from django.utils import timezone

from .models import LoginThrottle

SCOPES = ("account_ip", "account", "ip")


def normalize_email(value):
    return (value or "").strip().lower()


def client_ip(request):
    """Клиенттің IP мекенжайы. Тақырып жарамсыз болса, REMOTE_ADDR қолданылады."""
    if request is None:
        return ""
    header = getattr(settings, "CLIENT_IP_HEADER", "")
    if header:
        raw = request.META.get("HTTP_" + header.upper().replace("-", "_"), "")
        candidate = raw.split(",")[0].strip()
        try:
            return str(ipaddress.ip_address(candidate))
        except ValueError:
            pass
    return request.META.get("REMOTE_ADDR", "") or ""


def _digest(scope, value):
    return hashlib.sha256(f"{scope}:{value}".encode()).hexdigest()


def _keys(email, ip):
    email = normalize_email(email)
    keys = {}
    if email:
        keys["account"] = _digest("account", email)
        keys["account_ip"] = _digest("account_ip", f"{email}|{ip}")
    if ip:
        keys["ip"] = _digest("ip", ip)
    return keys


def lock_seconds(email, ip, now=None):
    """Бұғаттың қалған уақыты (секунд). Бұғат жоқ болса — 0."""
    now = now or timezone.now()
    keys = list(_keys(email, ip).values())
    if not keys:
        return 0
    until = (
        LoginThrottle.objects.filter(key__in=keys, locked_until__gt=now)
        .order_by("-locked_until")
        .values_list("locked_until", flat=True)
        .first()
    )
    return math.ceil((until - now).total_seconds()) if until else 0


@transaction.atomic
def register_failure(email, ip, now=None):
    now = now or timezone.now()
    config = settings.LOGIN_THROTTLE
    window = timedelta(minutes=config["window_minutes"])
    lock = timedelta(minutes=config["lock_minutes"])
    for scope, key in _keys(email, ip).items():
        row, _ = LoginThrottle.objects.select_for_update().get_or_create(
            key=key, defaults={"scope": scope, "window_started_at": now}
        )
        if row.locked_until and row.locked_until > now:
            continue  # бұғат кезіндегі әрекеттер мерзімді ұзартпайды
        if now - row.window_started_at > window:
            row.window_started_at = now
            row.failures = 0
        row.failures += 1
        if row.failures >= config["limits"][scope]:
            row.locked_until = now + lock
            row.failures = 0
            row.window_started_at = now
        row.save()
    # Ескі жазбаларды тазалау: бір тәуліктен асқан, бұғаты жоқ есептегіштер.
    LoginThrottle.objects.filter(updated_at__lt=now - timedelta(days=1), locked_until__lt=now).delete()
    LoginThrottle.objects.filter(updated_at__lt=now - timedelta(days=1), locked_until__isnull=True).delete()


def register_success(email, ip):
    keys = _keys(email, ip)
    LoginThrottle.objects.filter(key__in=[keys[s] for s in ("account", "account_ip") if s in keys]).delete()
