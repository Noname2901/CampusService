"""1-кезең: басты бет, тілдер (NFR-10), денсаулық тексеруі және PostgreSQL."""
import re
from pathlib import Path

from django.conf import settings
from django.db import connection
from django.test import TestCase
from django.urls import reverse
from django.utils import translation

LOCALE_DIR = Path(settings.LOCALE_PATHS[0])

KK_HEADLINE = "Аудиториядағы техникалық ақаулар туралы өтінімдер — бір жерде"
RU_HEADLINE = "Заявки о технических неполадках в аудиториях — в одном месте"
EN_HEADLINE = "Technical issues in classrooms, reported in one place"


def read_po(lang):
    """django.po файлынан (msgid, [msgstr...], fuzzy) жазбаларын оқиды.

    Көпше түрлері бар жазбаларда msgstr[0], msgstr[1] ... бірнеше мән болады.
    """
    text = (LOCALE_DIR / lang / "LC_MESSAGES" / "django.po").read_text(encoding="utf-8")
    entries = []
    for block in text.split("\n\n"):
        fuzzy = "#, fuzzy" in block
        parts = re.findall(r'^(msgid|msgid_plural|msgstr(?:\[\d+\])?) ((?:".*"\n?)+)', block, re.M)
        if not parts:
            continue
        values = {key: "".join(re.findall(r'"(.*)"', raw)) for key, raw in parts}
        msgid = values.get("msgid", "")
        if not msgid:  # тақырып жазбасы
            continue
        strings = [value for key, value in values.items() if key.startswith("msgstr")]
        entries.append((msgid, strings, fuzzy, "msgid_plural" in values))
    return entries


class HomePageLanguageTests(TestCase):
    def test_home_is_kazakh_by_default(self):
        response = self.client.get(reverse("home"))

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, '<html lang="kk">')
        self.assertContains(response, KK_HEADLINE)
        self.assertEqual(response["Content-Language"], "kk")

    def test_browser_language_does_not_override_kazakh_default(self):
        response = self.client.get(reverse("home"), HTTP_ACCEPT_LANGUAGE="ru-RU,ru;q=0.9,en;q=0.8")

        self.assertContains(response, KK_HEADLINE)

    def test_selected_language_is_used(self):
        for lang, headline in (("ru", RU_HEADLINE), ("en", EN_HEADLINE), ("kk", KK_HEADLINE)):
            with self.subTest(lang=lang):
                self.client.cookies[settings.LANGUAGE_COOKIE_NAME] = lang
                response = self.client.get(reverse("home"))
                self.assertContains(response, f'<html lang="{lang}">')
                self.assertContains(response, headline)

    def test_unknown_language_falls_back_to_kazakh(self):
        self.client.cookies[settings.LANGUAGE_COOKIE_NAME] = "de"

        response = self.client.get(reverse("home"))

        self.assertContains(response, KK_HEADLINE)

    def test_language_switcher_sets_cookie_and_redirects_back(self):
        response = self.client.post(reverse("set_language"), {"language": "ru", "next": "/"})

        self.assertRedirects(response, "/", fetch_redirect_response=False)
        self.assertEqual(response.cookies[settings.LANGUAGE_COOKIE_NAME].value, "ru")
        self.assertContains(self.client.get("/"), RU_HEADLINE)

    def test_switcher_offers_three_languages(self):
        response = self.client.get(reverse("home"))

        for lang in ("kk", "ru", "en"):
            self.assertContains(response, f'name="language" value="{lang}"')


class TranslationCatalogTests(TestCase):
    """NFR-10: аударылмаған мәтін саны 0."""

    def test_catalogs_have_no_missing_or_fuzzy_entries(self):
        for lang in ("kk", "ru", "en"):
            with self.subTest(lang=lang):
                entries = read_po(lang)
                self.assertTrue(entries)
                missing = [
                    msgid for msgid, strings, fuzzy, _ in entries if fuzzy or not strings or not all(strings)
                ]
                self.assertEqual(missing, [])

    def test_compiled_catalogs_are_loaded(self):
        for lang in ("kk", "ru"):
            for msgid, strings, _, plural in read_po(lang):
                if plural:
                    continue
                with self.subTest(lang=lang, msgid=msgid), translation.override(lang):
                    self.assertEqual(translation.gettext(msgid), strings[0])


class InfrastructureTests(TestCase):
    def test_database_is_postgresql(self):
        self.assertEqual(connection.vendor, "postgresql")

    def test_health_endpoint_reports_database(self):
        response = self.client.get(reverse("health"))

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json(), {"status": "ok", "database": "postgresql"})
