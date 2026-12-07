"""«Мансап» карточкаларын басқару — тек осы модуль арқылы және тек әкімші (сервер жағында тексеріледі)."""
from django.core.exceptions import PermissionDenied
from django.db import transaction
from django.db.models import F
from django.utils import timezone

from accounts.models import Role
from accounts.services import get_role

from .models import CAREER_LANGUAGES, CareerOffer, OfferKind, OfferStatus

FIELDS = ("kind", "title", "company", "location", "summary", "deadline", "source_url")


def can_manage(user):
    return bool(user and user.is_authenticated) and get_role(user) == Role.ADMIN


def require_manager(user):
    if not can_manage(user):
        raise PermissionDenied


def today():
    """Бүгінгі күн жоба белдеуінде (TIME_ZONE = Asia/Almaty, Астана уақыты)."""
    return timezone.localdate()


def is_expired(offer, on=None):
    return offer.deadline is not None and offer.deadline < (on or today())


@transaction.atomic
def save_offer(actor, offer, data, publish=False):
    """Жаңа не бар карточканы сақтау. publish=True — бірден жариялау; әйтпесе мәртебе өзгермейді."""
    require_manager(actor)
    if offer.pk:
        offer = CareerOffer.objects.select_for_update().get(pk=offer.pk)
    else:
        offer.created_by = actor
    original = (offer.source_language, offer.title, offer.summary, offer.location)
    for field in FIELDS:
        value = data[field]
        setattr(offer, field, value.strip() if isinstance(value, str) else value)
    if data.get("source_language") in CAREER_LANGUAGES:
        offer.source_language = data["source_language"]
    # Түпнұсқа мәтін не тілі өзгерсе, ескі аударма көрсетілмейді; жаңасын careers.translation жасайды.
    if original != (offer.source_language, offer.title, offer.summary, offer.location):
        offer.translations = {}
    offer.updated_by = actor
    if publish:
        _publish(offer)
    offer.save()
    return offer


def _publish(offer):
    if offer.status != OfferStatus.PUBLISHED:
        offer.status = OfferStatus.PUBLISHED
        offer.published_at = timezone.now()


@transaction.atomic
def set_published(actor, offer, published):
    require_manager(actor)
    offer = CareerOffer.objects.select_for_update().get(pk=offer.pk)
    if published:
        _publish(offer)
    elif offer.status == OfferStatus.PUBLISHED:
        offer.status = OfferStatus.UNPUBLISHED
    offer.updated_by = actor
    offer.save()
    return offer


# ---------- Оқу ----------


def visible_offers(kind=None, on=None):
    """Студентке көрінетін карточкалар: жарияланған және мерзімі өтпеген (мерзім күні Астана
    уақытымен аяқталғанша көрінеді). Ең жаңа жарияланғаны бірінші."""
    qs = CareerOffer.objects.filter(status=OfferStatus.PUBLISHED)
    qs = qs.exclude(deadline__lt=on or today())
    if kind in OfferKind.values:
        qs = qs.filter(kind=kind)
    return qs.order_by(F("published_at").desc(nulls_last=True), "-id")
