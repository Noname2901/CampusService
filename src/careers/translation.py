"""«Мансап» карточкасын аудару және дайын мәтінді сақтау (Gemini шақыруы — core.gemini).

Аударылады: лауазым атауы, қысқаша сипаттама, қала не жұмыс форматы. Компания атауы, мерзім
және дереккөз сілтемесі өзгермейді. Gemini қолжетімсіз болса, карточка түпнұсқа мәтінмен көрінеді.
"""
import logging
from urllib.error import HTTPError, URLError

from core.gemini import configured, translate_fields

from .models import CAREER_LANGUAGES, TRANSLATED_FIELDS, CareerOffer, OfferStatus

logger = logging.getLogger(__name__)
KEEP = ", and keep company names, product names and abbreviations unchanged"

__all__ = ["configured", "needs_translation", "translate_offer"]


def needs_translation(offer):
    return bool(offer.missing_translations)


def translate_offer(offer):
    """Дайын аударма бар болса, сыртқы сұрау жіберілмейді. True — аударма сақтаулы."""
    targets = [language for language in CAREER_LANGUAGES if language != offer.source_language]
    if not needs_translation(offer):
        return True
    if not offer.is_published or not configured():
        return False

    original = {field: getattr(offer, field) for field in TRANSLATED_FIELDS}
    try:
        translations = translate_fields(original, offer.source_language, targets, keep=KEEP)
    except HTTPError as error:
        logger.warning("Career translation failed for offer %s: HTTP %s", offer.pk, error.code)
        return False
    except (URLError, OSError, ValueError, KeyError, IndexError, TypeError, AttributeError) as error:
        logger.warning("Career translation failed for offer %s: %s", offer.pk, type(error).__name__)
        return False

    # Сұрау кезінде мәтін өзгертілсе не карточка жариялаудан алынса, ескі аударма жазылмайды.
    updated = CareerOffer.objects.filter(
        pk=offer.pk, status=OfferStatus.PUBLISHED, source_language=offer.source_language, **original,
    ).update(translations=translations)
    if updated:
        offer.translations = translations
    return bool(updated)
