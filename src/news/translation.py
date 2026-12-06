"""Жарияланған жаңалықты аудару және дайын мәтінді сақтау."""
import json
import logging
from urllib.error import HTTPError, URLError
from urllib.parse import urlencode
from urllib.request import Request, urlopen

from django.conf import settings

from .models import NEWS_LANGUAGES, NewsItem, NewsStatus

logger = logging.getLogger(__name__)
ENDPOINT = "https://api.cognitive.microsofttranslator.com/translate"
TEXT_FIELDS = ("title", "body", "location")


def configured():
    return bool(settings.AZURE_TRANSLATOR_KEY)


def _translate(fields, source, targets):
    params = urlencode({"api-version": "3.0", "from": source, "to": targets}, doseq=True)
    headers = {
        "Content-Type": "application/json; charset=utf-8",
        "Ocp-Apim-Subscription-Key": settings.AZURE_TRANSLATOR_KEY,
    }
    if settings.AZURE_TRANSLATOR_REGION:
        headers["Ocp-Apim-Subscription-Region"] = settings.AZURE_TRANSLATOR_REGION
    request = Request(
        f"{ENDPOINT}?{params}",
        data=json.dumps([{"Text": text} for text in fields.values()], ensure_ascii=False).encode(),
        headers=headers,
        method="POST",
    )
    with urlopen(request, timeout=5) as response:
        rows = json.load(response)
    if not isinstance(rows, list) or len(rows) != len(fields):
        raise ValueError("Unexpected number of translations")

    result = {language: {} for language in targets}
    for field, row in zip(fields, rows, strict=True):
        texts = {value["to"]: value["text"].strip() for value in row["translations"]}
        for language in targets:
            value = texts[language]
            if not value:
                raise ValueError("Empty translation")
            result[language][field] = value
    return result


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
        translations = _translate(fields, item.source_language, targets)
    except HTTPError as error:
        logger.warning("News translation failed for item %s: HTTP %s", item.pk, error.code)
        return False
    except (URLError, OSError, ValueError, KeyError, TypeError, AttributeError) as error:
        logger.warning("News translation failed for item %s: %s", item.pk, type(error).__name__)
        return False

    # Ескі сұрау өзгертілген не жариялаудан алынған жазбаның аудармасын үстінен жазбайды.
    return bool(NewsItem.objects.filter(
        pk=item.pk,
        status=NewsStatus.PUBLISHED,
        source_language=item.source_language,
        **original,
    ).update(translations=translations))
