"""«Мансап» карточкаларының автоматты аудармасы (CR-04, 1-кеңейту).

Gemini тек жариялау не жарияланған мәтінді өңдеу кезінде шақырылады; бетті ашу мен тілді ауыстыру
сыртқы сұрау жібермейді. Компания атауы, мерзім және сілтеме аударылмайды.
"""
import json
from datetime import date
from io import BytesIO, StringIO
from unittest.mock import patch
from urllib.error import HTTPError, URLError

from django.conf import settings
from django.core.management import call_command
from django.test import TestCase, override_settings
from django.urls import reverse

from accounts.models import Role
from careers import services
from careers.models import CareerOffer, OfferKind, OfferStatus
from careers.translation import translate_offer

from .helpers import make_user

LIST = reverse("career_list")
CREATE = reverse("career_create")
GEMINI = "core.gemini.urlopen"

KK = {"title": "Python-әзірлеуші практикасы", "summary": "Жазғы практика: Django және PostgreSQL.",
      "location": "Астана, кеңсе"}
RU = {"title": "Стажировка Python-разработчика", "summary": "Летняя стажировка: Django и PostgreSQL.",
      "location": "Астана, офис"}
EN = {"title": "Python developer internship", "summary": "Summer internship: Django and PostgreSQL.",
      "location": "Astana, office"}


def gemini_reply(ru=RU, en=EN):
    return BytesIO(json.dumps({"candidates": [{
        "finishReason": "STOP",
        "content": {"parts": [{"thought": True, "text": "plan"}, {"text": json.dumps({"ru": ru, "en": en})}]},
    }]}).encode())


def no_network(*args, **kwargs):
    raise AssertionError("Gemini must not be called here")


@override_settings(GEMINI_API_KEY="translator-test-key")
class CareerTranslationTests(TestCase):
    def setUp(self):
        self.admin = make_user(Role.ADMIN, email="admin@nur.example")
        self.student = make_user(Role.STUDENT, email="student@nur.example")

    def form_data(self, **extra):
        data = {"source_language": "kk", "kind": "internship", "company": "Алатау Софт ЖШС",
                "deadline": "2099-03-15", "source_url": "https://jobs.example.com/python?id=7", **KK}
        data.update(extra)
        return data

    def publish_via_form(self, reply=None, **extra):
        self.client.force_login(self.admin)
        with patch(GEMINI, return_value=reply or gemini_reply()) as request:
            response = self.client.post(CREATE, self.form_data(action="publish", **extra), follow=True)
        return CareerOffer.objects.get(), request, response

    def student_page(self, language):
        self.client.force_login(self.student)
        self.client.cookies[settings.LANGUAGE_COOKIE_NAME] = language
        return self.client.get(LIST)

    def test_new_publication_is_translated_once_and_kept_fields_are_not_sent(self):
        offer, request, _ = self.publish_via_form()
        self.assertEqual(request.call_count, 1)
        sent = request.call_args.args[0]
        self.assertEqual(sent.get_header("X-goog-api-key"), "translator-test-key")
        self.assertNotIn("translator-test-key", sent.full_url)
        body = json.loads(sent.data)
        self.assertEqual(json.loads(body["contents"][0]["parts"][0]["text"]), KK)
        self.assertEqual(body["generationConfig"]["responseJsonSchema"]["required"], ["ru", "en"])
        self.assertIn("from kk", body["systemInstruction"]["parts"][0]["text"])
        for kept in ("Алатау Софт", "jobs.example.com", "2099"):
            self.assertNotIn(kept, sent.data.decode())
        self.assertEqual(offer.translations, {"ru": RU, "en": EN})

    def test_kk_ru_en_pages_show_saved_text_without_calling_gemini(self):
        self.publish_via_form()
        with patch(GEMINI, side_effect=no_network):
            for language, texts in (("kk", KK), ("ru", RU), ("en", EN), ("kk", KK)):
                page = self.student_page(language)
                for value in texts.values():
                    self.assertContains(page, value)
                # Компания, мерзім және сілтеме әр тілде бірдей.
                self.assertContains(page, "Алатау Софт ЖШС")
                self.assertContains(page, "15.03.2099")
                self.assertContains(page, 'href="https://jobs.example.com/python?id=7"')
                self.assertContains(page, f'lang="{language}"')

    def test_existing_published_card_is_backfilled_and_rerun_skips_it(self):
        with self.settings(GEMINI_API_KEY=""):
            offer = services.save_offer(self.admin, CareerOffer(), self.form_data(deadline=None), publish=True)
        self.assertEqual(offer.translations, {})
        self.assertContains(self.student_page("en"), KK["title"])

        out = StringIO()
        with patch(GEMINI, side_effect=no_network):
            call_command("translate_careers", "--dry-run", stdout=out)
        self.assertIn(f"#{offer.pk} [kk]", out.getvalue())
        offer.refresh_from_db()
        self.assertEqual(offer.translations, {})

        with patch(GEMINI, return_value=gemini_reply()) as request:
            call_command("translate_careers", stdout=StringIO())
            out = StringIO()
            call_command("translate_careers", stdout=out)
        self.assertEqual(request.call_count, 1)
        self.assertIn("needing translation: 0", out.getvalue())
        offer.refresh_from_db()
        self.assertEqual(offer.translations["en"], EN)
        self.assertContains(self.student_page("en"), EN["title"])

    def test_backfill_skips_drafts_unpublished_and_expired_cards(self):
        with self.settings(GEMINI_API_KEY=""):
            services.save_offer(self.admin, CareerOffer(), self.form_data(title="Жоба"))
            gone = services.save_offer(self.admin, CareerOffer(), self.form_data(title="Алынған"), publish=True)
            services.set_published(self.admin, gone, False)
            services.save_offer(self.admin, CareerOffer(), self.form_data(title="Өткен", deadline=date(2020, 1, 1)),
                                publish=True)
        out = StringIO()
        with patch(GEMINI, side_effect=no_network):
            call_command("translate_careers", stdout=out)
        self.assertIn("needing translation: 0", out.getvalue())

    def test_backfill_without_key_does_not_call_gemini(self):
        with self.settings(GEMINI_API_KEY=""):
            services.save_offer(self.admin, CareerOffer(), self.form_data(), publish=True)
            out = StringIO()
            with patch(GEMINI, side_effect=no_network):
                call_command("translate_careers", stdout=out)
        self.assertIn("GEMINI_API_KEY is unset", out.getvalue())

    def test_editing_description_refreshes_translations(self):
        offer, _, _ = self.publish_via_form()
        new_ru = {**RU, "summary": "Стажировка на 8 недель."}
        new_en = {**EN, "summary": "An 8-week internship."}
        with patch(GEMINI, return_value=gemini_reply(new_ru, new_en)) as request:
            self.client.post(reverse("career_edit", args=[offer.pk]),
                             self.form_data(summary="8 апталық практика.", action="save"))
        self.assertEqual(request.call_count, 1)
        self.assertEqual(json.loads(json.loads(request.call_args.args[0].data)["contents"][0]["parts"][0]["text"])
                         ["summary"], "8 апталық практика.")
        offer.refresh_from_db()
        self.assertEqual(offer.translations["en"]["summary"], "An 8-week internship.")
        self.assertContains(self.student_page("ru"), "Стажировка на 8 недель.")

    def test_saving_unchanged_text_keeps_translations_without_request(self):
        offer, _, _ = self.publish_via_form()
        with patch(GEMINI, side_effect=no_network):
            self.client.post(reverse("career_edit", args=[offer.pk]),
                             self.form_data(deadline="2099-04-01", company="Жаңа компания", action="save"))
        offer.refresh_from_db()
        self.assertEqual(offer.translations["ru"], RU)
        self.assertEqual(offer.company, "Жаңа компания")

    def test_failed_edit_never_shows_stale_translation(self):
        offer, _, _ = self.publish_via_form()
        with patch(GEMINI, side_effect=URLError("offline")):
            response = self.client.post(reverse("career_edit", args=[offer.pk]),
                                        self.form_data(summary="Жаңа сипаттама.", action="save"), follow=True)
        self.assertContains(response, "Автоматты аударма қолжетімсіз")
        offer.refresh_from_db()
        self.assertEqual(offer.translations, {})
        page = self.student_page("ru")
        self.assertContains(page, "Жаңа сипаттама.")
        self.assertNotContains(page, RU["summary"])
        self.assertContains(page, 'lang="kk"')

    def test_api_failures_keep_card_published_with_original_text(self):
        failures = [
            URLError("offline"),
            HTTPError("https://example.invalid", 503, "Unavailable", {}, None),
            TimeoutError("slow"),
        ]
        for n, failure in enumerate(failures):
            CareerOffer.objects.all().delete()
            self.client.force_login(self.admin)
            with patch(GEMINI, side_effect=failure):
                response = self.client.post(CREATE, self.form_data(action="publish"), follow=True)
            self.assertEqual(response.status_code, 200, n)
            offer = CareerOffer.objects.get()
            self.assertEqual(offer.status, OfferStatus.PUBLISHED)
            self.assertEqual(offer.translations, {})
            self.assertContains(self.student_page("en"), KK["title"])

    def test_blocked_or_incomplete_answer_is_rejected(self):
        blocked = BytesIO(b'{"candidates":[],"promptFeedback":{"blockReason":"SAFETY"}}')
        offer, _, _ = self.publish_via_form(reply=blocked)
        self.assertEqual(offer.translations, {})
        with patch(GEMINI, return_value=gemini_reply(ru={**RU, "title": " "})):
            self.assertFalse(translate_offer(offer))
        offer.refresh_from_db()
        self.assertEqual(offer.translations, {})

    def test_drafts_are_not_sent_to_gemini(self):
        self.client.force_login(self.admin)
        with patch(GEMINI, side_effect=no_network):
            self.client.post(CREATE, self.form_data(action="draft"))
        self.assertEqual(CareerOffer.objects.get().translations, {})

    def test_publishing_a_draft_translates_it(self):
        self.client.force_login(self.admin)
        with patch(GEMINI, side_effect=no_network):
            self.client.post(CREATE, self.form_data(action="draft"))
        offer = CareerOffer.objects.get()
        with patch(GEMINI, return_value=gemini_reply()) as request:
            self.client.post(reverse("career_publish", args=[offer.pk]))
        self.assertEqual(request.call_count, 1)
        offer.refresh_from_db()
        self.assertEqual(offer.translations["ru"], RU)

    def test_stale_answer_is_not_saved_over_newer_text(self):
        offer, _, _ = self.publish_via_form()
        CareerOffer.objects.filter(pk=offer.pk).update(translations={})
        offer.refresh_from_db()
        CareerOffer.objects.filter(pk=offer.pk).update(summary="Басқа мәтін.")
        with patch(GEMINI, return_value=gemini_reply()):
            self.assertFalse(translate_offer(offer))
        offer.refresh_from_db()
        self.assertEqual(offer.translations, {})

    def test_russian_original_is_translated_to_kazakh_and_english(self):
        reply = BytesIO(json.dumps({"candidates": [{"finishReason": "STOP", "content": {"parts": [
            {"text": json.dumps({"kk": KK, "en": EN})}]}}]}).encode())
        self.client.force_login(self.admin)
        with patch(GEMINI, return_value=reply) as request:
            self.client.post(CREATE, self.form_data(source_language="ru", action="publish", **RU))
        body = json.loads(request.call_args.args[0].data)
        self.assertEqual(body["generationConfig"]["responseJsonSchema"]["required"], ["kk", "en"])
        self.assertContains(self.student_page("kk"), KK["title"])
        self.assertContains(self.student_page("ru"), RU["title"])

    def test_manage_list_marks_cards_without_translation(self):
        with self.settings(GEMINI_API_KEY=""):
            services.save_offer(self.admin, CareerOffer(), self.form_data(), publish=True)
        self.client.force_login(self.admin)
        self.assertContains(self.client.get(reverse("career_manage")), "Аударма әлі жоқ")

    def test_kind_choices_unchanged(self):
        self.assertEqual(OfferKind.values, ["internship", "vacancy"])
