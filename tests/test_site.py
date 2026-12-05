"""1-кезең: басты бет, тілдер (NFR-10), денсаулық тексеруі және PostgreSQL."""
import re
from pathlib import Path

from django.conf import settings
from django.db import connection
from django.test import TestCase
from django.urls import reverse
from django.utils import translation

LOCALE_DIR = Path(settings.LOCALE_PATHS[0])

KK_HEADLINE = "Аудиториядағы ақауды хабарлаңыз"
RU_HEADLINE = "Сообщите о неисправности в аудитории"
EN_HEADLINE = "Report a problem in a classroom"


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


class CampusPhotoHomeTests(TestCase):
    """Басты бет: фото-hero (desktop — кең, телефон — тік кадр) және «Нұр кампусы» карточкалары."""

    def test_hero_photo_has_wide_and_tall_frames(self):
        html = self.client.get(reverse("home")).content.decode()
        # Статика хэшпен беріледі (ManifestStaticFilesStorage), сондықтан атаудың басы тексеріледі.
        self.assertRegex(html, r'media="\(max-width: 719px\)" srcset="/static/img/campus/main-building-tall-780\.[\w.]*webp"')
        self.assertRegex(html, r'<img src="/static/img/campus/main-building-wide-1600\.[\w.]*webp"')
        self.assertIn('alt="«Нұр» университетінің бас корпусы"', html)
        # Тақырып пен батырмалар — суреттің үстіндегі HTML.
        hero = html[html.index('class="home-hero"'):html.index('id="campus"')]
        self.assertIn("<h1", hero)
        self.assertIn('href="#campus">Кампусты ашу</a>', hero)
        self.assertIn('href="/accounts/login/">Кіру</a>', hero)

    def test_campus_cards_use_existing_routes_only(self):
        html = self.client.get(reverse("home")).content.decode()
        campus = html[html.index('id="campus"'):html.index('class="home-steps"')]
        self.assertIn("«Нұр» кампусы", campus)
        for image in ("courtyard-800", "library-800", "it-lab-800"):
            with self.subTest(image=image):
                self.assertRegex(campus, rf"img/campus/{image}\.[\w.]*webp")
        # Тек IT зертханасының бар беті бар (аудиториялар); аула мен кітапхана — батырмасыз.
        self.assertEqual(campus.count('class="btn'), 1)
        self.assertIn(f'href="{reverse("room_picker")}"', campus)

    def test_campus_texts_in_three_languages(self):
        for lang, texts in (
            ("ru", ("Открыть кампус", "Кампус «Нұр»", "Библиотека")),
            ("en", ("Explore the campus", "Nur campus", "IT lab")),
        ):
            with self.subTest(lang=lang):
                self.client.cookies[settings.LANGUAGE_COOKIE_NAME] = lang
                response = self.client.get(reverse("home"))
                for text in texts:
                    self.assertContains(response, text)


class DigitalCampusHomeTests(TestCase):
    """Басты бет: екі баған, кампус картасы, өтінім үлгісі, үш қадам және «Бағдар»."""

    def test_guest_sees_login_and_register(self):
        response = self.client.get(reverse("home"))
        self.assertContains(response, 'class="btn btn-lg home-btn-ghost" href="/accounts/login/"')
        self.assertContains(response, 'class="btn home-btn-accent" href="/accounts/register/"')  # тақырыпта
        self.assertNotContains(response, "Өтінім беру келесі кезеңде қосылады")
        self.assertNotContains(response, 'role="status"')

    def test_signed_in_user_goes_to_cabinet(self):
        from accounts.models import Role

        from .helpers import make_user

        self.client.force_login(make_user(Role.STUDENT))
        response = self.client.get(reverse("home"))
        self.assertContains(response, "Кабинетке өту")
        self.assertContains(response, reverse("dashboard"))
        self.assertNotContains(response, 'href="/accounts/register/"')
        self.assertContains(response, "data-bagdar-ai")  # кірген пайдаланушыға — ИИ-көмекші

    def test_map_example_steps_and_bagdar(self):
        response = self.client.get(reverse("home"))
        for text in (
            "data-campus-map",
            "Өтінім үлгісі",
            "Проектор істемейді",
            "Жаңа", "Жұмыста", "Шешілді",
            "Ақауды хабарлаңыз", "Жұмысты бақылаңыз", "Шешімді растаңыз",
            "БАҒДАР",
            "img/bagdar/robot-96",
            'aria-controls="bagdar-bubble"',
            "data-map-pause",
        ):
            with self.subTest(text=text):
                self.assertContains(response, text)

    def test_home_in_three_languages(self):
        for lang, texts in (
            ("ru", ("Пример заявки", "Не работает проектор", "Подтвердите решение")),
            ("en", ("Example request", "The projector is not working", "Confirm the solution")),
        ):
            with self.subTest(lang=lang):
                self.client.cookies[settings.LANGUAGE_COOKIE_NAME] = lang
                response = self.client.get(reverse("home"))
                for text in texts:
                    self.assertContains(response, text)

    def test_bagdar_has_inline_slot_under_actions_on_phones(self):
        """Телефонда облачко батырмалардың астында, бет ағынында ашылады (батырмаларды жаппайды)."""
        response = self.client.get(reverse("home"))
        html = response.content.decode()
        self.assertIn("data-bagdar-slot", html)
        self.assertLess(html.index('class="home-actions"'), html.index("data-bagdar-slot"))
