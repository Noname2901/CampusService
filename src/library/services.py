"""«Кітапхана» жазбаларын басқару — тек осы модуль арқылы және тек әкімші (сервер жағында тексеріледі)."""
from django.core.exceptions import PermissionDenied, ValidationError
from django.core.validators import URLValidator
from django.db import IntegrityError, transaction
from django.db.models import Q
from django.utils import timezone
from django.utils.translation import gettext_lazy as _

from accounts.models import Role
from accounts.services import get_role

from .models import MATERIAL_LANGUAGES, ItemKind, ItemSource, ItemStatus, LibraryItem, SavedItem, Topic

FIELDS = ("kind", "title", "author", "summary", "location", "read_url", "topic", "language")
LANGUAGE_CODES = tuple(code for code, _name in MATERIAL_LANGUAGES)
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
    if item.topic and item.topic not in Topic.values:
        raise ValidationError(_("Select a valid topic."))
    if item.language and item.language not in LANGUAGE_CODES:
        raise ValidationError(_("Select a valid language."))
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


def clean_topic(raw):
    return raw if raw in Topic.values else ""


def clean_language(raw):
    return raw if raw in LANGUAGE_CODES else ""


def catalog(query="", topic="", language=""):
    """Каталог: тек жарияланған жазбалар; тақырып пен материал тілі бойынша сүзгі; атауы бойынша әліпби ретімен."""
    qs = LibraryItem.objects.filter(status=ItemStatus.PUBLISHED)
    if clean_topic(topic):
        qs = qs.filter(topic=topic)
    if clean_language(language):
        qs = qs.filter(language=language)
    return search(qs, query).order_by("title", "id")


# ---------- «Сақталғандар» ----------
# Тізім аккаунтқа байланған (SavedItem), сондықтан телефонда сақталғаны компьютерде де көрінеді.
# Жариялаудан алынған жазба каталогтан да, «Сақталғандар»-дан да жасырылады (сілтеме жойылмайды:
# қайта жарияланса, тізімге қайтып оралады).


def save_for(user, item_id):
    """Жарияланған жазбаны пайдаланушының тізіміне қосу. Қайта басу — қате емес, екінші жол жасалмайды."""
    item = LibraryItem.objects.filter(pk=item_id, status=ItemStatus.PUBLISHED).first()
    if item is None:
        return None, False
    try:
        with transaction.atomic():
            _saved, created = SavedItem.objects.get_or_create(user=user, item=item)
    except IntegrityError:  # екі сұрау қатар келсе — бірегейлік шектеуі екіншісін тоқтатады
        created = False
    return item, created


def unsave_for(user, item_id):
    return SavedItem.objects.filter(user=user, item_id=item_id).delete()[0] > 0


def saved_items(user):
    """Пайдаланушының өз тізімі: тек жарияланған жазбалар, соңғы сақталғаны бірінші."""
    return (LibraryItem.objects.filter(status=ItemStatus.PUBLISHED, saved_by__user=user)
            .order_by("-saved_by__created_at", "-id"))


def saved_ids(user, items=None):
    qs = SavedItem.objects.filter(user=user, item__status=ItemStatus.PUBLISHED)
    if items is not None:
        qs = qs.filter(item__in=[item.pk for item in items])
    return set(qs.values_list("item_id", flat=True))


# ---------- CSV импорт (import_library) ----------


def normalize_url(url):
    """Қайталануды табу үшін: регистр, соңғы «/» және фрагмент ескерілмейді."""
    url = (url or "").strip().split("#", 1)[0]
    return url.rstrip("/").lower()


def duplicate_keys(item):
    keys = {("title", item.title.casefold().strip(), item.author.casefold().strip())}
    if item.read_url:
        keys.add(("url", normalize_url(item.read_url)))
    return keys


def existing_keys():
    keys = set()
    for item in LibraryItem.objects.only("title", "author", "read_url"):
        keys |= duplicate_keys(item)
    return keys


def import_item(actor, data, publish=True):
    """Бір CSV жолынан жаңа жазба. Бар жазбаны өзгертпейді — оны шақыратын команда қайталануды өзі өткізеді."""
    return save_item(actor, LibraryItem(source=ItemSource.IMPORT), data, publish=publish)
