"""Жарияланған жаңалықты аудару және дайын мәтінді сақтау (Gemini шақыруы — core.gemini)."""
import logging
from urllib.error import HTTPError, URLError

from core.gemini import configured, translate_fields

from .models import NEWS_LANGUAGES, NewsItem, NewsStatus

logger = logging.getLogger(__name__)
TEXT_FIELDS = ("title", "body", "location")

__all__ = ["configured", "translate_item"]


def translate_item(item):
    """Дайын аударма бар болса, сыртқы сұрау жіберілмейді."""
    targets = [language for language in NEWS_LANGUAGES if language != item.source_language]
    if all(language in item.translations for language in targets):
        return True
    if not item.is_published or not configured():
        return False

    original = {field: getattr(item, field) for field in TEXT_FIELDS}
    fields = {field: value for field, value in original.items() if value}
    try:
        translations = translate_fields(fields, item.source_language, targets)
    except HTTPError as error:
        logger.warning("News translation failed for item %s: HTTP %s", item.pk, error.code)
        return False
    except (URLError, OSError, ValueError, KeyError, IndexError, TypeError, AttributeError) as error:
        logger.warning("News translation failed for item %s: %s", item.pk, type(error).__name__)
        return False

    # Ескі сұрау өзгертілген не жариялаудан алынған жазбаның аудармасын үстінен жазбайды.
    return bool(NewsItem.objects.filter(
        pk=item.pk,
        status=NewsStatus.PUBLISHED,
        source_language=item.source_language,
        **original,
    ).update(translations=translations))
