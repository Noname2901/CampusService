"""Жаңалықтарды басқару — тек осы модуль арқылы және тек әкімші (сервер жағында тексеріледі)."""
from django.core.exceptions import PermissionDenied
from django.db import transaction
from django.utils import timezone

from accounts.models import Role
from accounts.services import get_role

from .models import NewsItem, NewsKind, NewsStatus

HOME_LIMIT = 3
FEED_PAGE_SIZE = 20


def can_manage(user):
    return bool(user and user.is_authenticated) and get_role(user) == Role.ADMIN


def require_manager(user):
    if not can_manage(user):
        raise PermissionDenied


def _apply(item, data):
    original = (item.source_language, item.title, item.body, item.location)
    item.source_language = data.get("source_language") or item.source_language
    item.title = data["title"].strip()
    item.body = data["body"].strip()
    if item.kind == NewsKind.EVENT:
        item.starts_at = data["starts_at"]
        item.location = data["location"].strip()
    else:
        item.starts_at = None
        item.location = ""
    if original != (item.source_language, item.title, item.body, item.location):
        item.translations = {}


@transaction.atomic
def save_item(actor, item, data, publish=False):
    """Жаңа не бар жазбаны сақтау. publish=True — бірден жариялау; әйтпесе мәртебе өзгермейді
    (жаңа жазба — жоба)."""
    require_manager(actor)
    if item.pk:
        item = NewsItem.objects.select_for_update().get(pk=item.pk)
    else:
        item.created_by = actor
    _apply(item, data)
    item.updated_by = actor
    if publish:
        _publish(item)
    item.save()
    return item


def _publish(item):
    if item.status != NewsStatus.PUBLISHED:
        item.status = NewsStatus.PUBLISHED
        item.published_at = timezone.now()


@transaction.atomic
def set_published(actor, item, published):
    require_manager(actor)
    item = NewsItem.objects.select_for_update().get(pk=item.pk)
    if published:
        _publish(item)
    elif item.status == NewsStatus.PUBLISHED:
        item.status = NewsStatus.UNPUBLISHED
    item.updated_by = actor
    item.save()
    return item


# ---------- Оқу ----------


def published():
    return NewsItem.objects.filter(status=NewsStatus.PUBLISHED)


def announcements():
    """Жарияланған хабарландырулар — ең жаңасы бірінші (лента мен кабинет үшін)."""
    return published().filter(kind=NewsKind.ANNOUNCEMENT).order_by("-published_at", "-id")


def latest_announcements(limit=HOME_LIMIT):
    return list(announcements()[:limit])


def upcoming_events(limit=HOME_LIMIT, now=None):
    """Жарияланған, әлі басталмаған іс-шаралар — ең жақыны бірінші. Өткендері тізімге кірмейді.
    limit=None — барлығы (лента)."""
    now = now or timezone.now()
    events = published().filter(kind=NewsKind.EVENT, starts_at__gte=now).order_by("starts_at", "id")
    return list(events if limit is None else events[:limit])


def visible_item(user, pk):
    """Жеке бет: жарияланғанын бәрі көреді; жоба мен алынғанын тек әкімші (алдын ала қарау)."""
    qs = NewsItem.objects.all() if can_manage(user) else published()
    return qs.filter(pk=pk).first()
