"""«Кітапхана» жазбаларын басқару — тек осы модуль арқылы және тек әкімші (сервер жағында тексеріледі)."""
from django.core.exceptions import PermissionDenied, ValidationError
from django.core.validators import URLValidator
from django.db import transaction
from django.db.models import Q
from django.utils import timezone
from django.utils.translation import gettext_lazy as _

from accounts.models import Role
from accounts.services import get_role

from .models import ItemKind, ItemStatus, LibraryItem

FIELDS = ("kind", "title", "author", "summary", "location", "read_url")
PAGE_SIZE = 12
QUERY_MAX = 100
BAD_URL = _("Enter a full link that starts with https://.")
_https = URLValidator(schemes=["https"])


def can_manage(user):
    return bool(user and user.is_authenticated) and get_role(user) == Role.ADMIN


def require_manager(user):
    if not can_manage(user):
        raise PermissionDenied


def validate_read_url(value):
    """Оқуға сілтеме бос не тек https:// болуы керек (javascript:, http:, ftp: т.б. қабылданбайды)."""
    if not value:
        return ""
    try:
        _https(value)
    except ValidationError:
        raise ValidationError(BAD_URL, code="bad_url") from None
    return value


@transaction.atomic
def save_item(actor, item, data, publish=False):
    """Жаңа не бар жазбаны сақтау. publish=True — бірден жариялау; әйтпесе мәртебе өзгермейді."""
    require_manager(actor)
    if item.pk:
        item = LibraryItem.objects.select_for_update().get(pk=item.pk)
    else:
        item.created_by = actor
    for field in FIELDS:
        value = data.get(field, "")
        setattr(item, field, value.strip() if isinstance(value, str) else value)
    if item.kind not in ItemKind.values:
        raise ValidationError(_("Select a valid type."))
    item.read_url = validate_read_url(item.read_url)
    item.updated_by = actor
    if publish:
        _publish(item)
    item.save()
    return item


def _publish(item):
    if item.status != ItemStatus.PUBLISHED:
        item.status = ItemStatus.PUBLISHED
        item.published_at = timezone.now()


@transaction.atomic
def set_published(actor, item, published):
    require_manager(actor)
    item = LibraryItem.objects.select_for_update().get(pk=item.pk)
    if published:
        _publish(item)
    elif item.status == ItemStatus.PUBLISHED:
        item.status = ItemStatus.UNPUBLISHED
    item.updated_by = actor
    item.save()
    return item


# ---------- Оқу ----------


def clean_query(raw):
    return " ".join((raw or "").split())[:QUERY_MAX]


def search(qs, query):
    """Атауы не авторы бойынша іздеу: әр сөз атауда не авторда кездесуі керек (регистрге тәуелсіз)."""
    for word in clean_query(query).split():
        qs = qs.filter(Q(title__icontains=word) | Q(author__icontains=word))
    return qs


def catalog(query=""):
    """Каталог: тек жарияланған жазбалар, атауы бойынша әліпби ретімен."""
    qs = LibraryItem.objects.filter(status=ItemStatus.PUBLISHED)
    return search(qs, query).order_by("title", "id")
