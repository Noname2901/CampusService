"""«Кампус жаңалықтары»: басқару (тек әкімші), жоба → жариялау → басты бет және студент кабинеті → алу."""
import json
from datetime import timedelta, timezone as dt_timezone
from io import BytesIO
from unittest.mock import patch
from urllib.error import URLError

from django.conf import settings
from django.core.exceptions import PermissionDenied
from django.core.management import call_command
from django.test import TestCase, override_settings
from django.urls import reverse
from django.utils import timezone

from accounts.models import Role
from news import services
from news.models import NewsItem, NewsKind, NewsStatus

from .helpers import make_user


def local_input(dt):
    """datetime-local өрісінің мәні жоба белдеуінде (Asia/Almaty)."""
    return timezone.localtime(dt).strftime("%Y-%m-%dT%H:%M")


def event_data(title="Хакатон «Нұр-2026»", days=5, location="Бас ғимарат, мәжіліс залы", **extra):
    return {"title": title, "body": "Командалар 3–5 адамнан.", "starts_at": local_input(timezone.now() + timedelta(days=days)),
            "location": location, **extra}


def announcement_data(title="Кітапхана сенбіде жабық", **extra):
    return {"title": title, "body": "Санитарлық күн. Дүйсенбіден бастап әдеттегідей.", **extra}


class Base(TestCase):
    def setUp(self):
        self.admin = make_user(Role.ADMIN, email="admin@nur.example")
        self.student = make_user(Role.STUDENT, email="student@nur.example")
        self.client.force_login(self.admin)

    def create(self, kind, data, action="draft"):
        response = self.client.post(reverse("news_create", args=[kind]), {**data, "action": action})
        self.assertEqual(response.status_code, 302, getattr(response, "context", None) and response.context["form"].errors)
        return NewsItem.objects.latest("id")

    def guest_home(self):
        self.client.logout()
        page = self.client.get(reverse("home"))
        self.client.force_login(self.admin)
        return page


class ScenarioTests(Base):
    def test_draft_publish_visible_then_unpublish(self):
        # 1. Жоба
        event = self.create(NewsKind.EVENT, event_data())
        ann = self.create(NewsKind.ANNOUNCEMENT, announcement_data())
        self.assertEqual((event.status, ann.status), (NewsStatus.DRAFT, NewsStatus.DRAFT))
        self.assertIsNone(event.published_at)
        home = self.guest_home()
        self.assertNotContains(home, "Хакатон")
        self.assertNotContains(home, "Кітапхана сенбіде жабық")
        for user in (None, self.student):
            with self.subTest(user=user):
                self.client.logout()
                if user:
                    self.client.force_login(user)
                self.assertEqual(self.client.get(reverse("news_detail", args=[event.pk])).status_code, 404)
        self.client.force_login(self.student)
        self.assertNotContains(self.client.get(reverse("dashboard")), "Хакатон")

        # 2. Жариялау
        self.client.force_login(self.admin)
        self.client.post(reverse("news_publish", args=[event.pk]))
        self.client.post(reverse("news_publish", args=[ann.pk]))
        event.refresh_from_db()
        self.assertEqual(event.status, NewsStatus.PUBLISHED)
        self.assertIsNotNone(event.published_at)

        # 3. Басты бетте (кірусіз) және студент кабинетінде
        home = self.guest_home()
        self.assertContains(home, "Хакатон «Нұр-2026»")
        self.assertContains(home, "Бас ғимарат, мәжіліс залы")
        self.assertContains(home, "Кітапхана сенбіде жабық")
        self.assertContains(home, reverse("news_detail", args=[event.pk]))
        self.client.logout()
        self.assertContains(self.client.get(reverse("news_detail", args=[event.pk])), "Командалар 3–5 адамнан.")
        self.client.force_login(self.student)
        dashboard = self.client.get(reverse("dashboard"))
        self.assertContains(dashboard, 'id="upcoming-events-title"')
        self.assertContains(dashboard, "Хакатон «Нұр-2026»")

        # 4. Жариялаудан алу
        self.client.force_login(self.admin)
        self.client.post(reverse("news_unpublish", args=[event.pk]))
        event.refresh_from_db()
        self.assertEqual(event.status, NewsStatus.UNPUBLISHED)
        self.assertNotContains(self.guest_home(), "Хакатон")
        self.client.logout()
        self.assertEqual(self.client.get(reverse("news_detail", args=[event.pk])).status_code, 404)
        self.client.force_login(self.student)
        self.assertNotContains(self.client.get(reverse("dashboard")), "Хакатон")
        self.assertEqual(self.client.get(reverse("news_detail", args=[event.pk])).status_code, 404)

    def test_publish_directly_from_the_form_and_edit(self):
        ann = self.create(NewsKind.ANNOUNCEMENT, announcement_data(), action="publish")
        self.assertEqual(ann.status, NewsStatus.PUBLISHED)
        response = self.client.post(reverse("news_edit", args=[ann.pk]), {**announcement_data(title="Кітапхана жексенбіде жабық"), "action": "save"})
        self.assertRedirects(response, reverse("news_edit", args=[ann.pk]))
        ann.refresh_from_db()
        self.assertEqual((ann.title, ann.status), ("Кітапхана жексенбіде жабық", NewsStatus.PUBLISHED))
        self.assertContains(self.guest_home(), "Кітапхана жексенбіде жабық")

    def test_admin_can_preview_a_draft(self):
        ann = self.create(NewsKind.ANNOUNCEMENT, announcement_data())
        page = self.client.get(reverse("news_detail", args=[ann.pk]))
        self.assertEqual(page.status_code, 200)
        self.assertContains(page, "Кітапхана сенбіде жабық")

    def test_republish_after_unpublish(self):
        ann = self.create(NewsKind.ANNOUNCEMENT, announcement_data(), action="publish")
        self.client.post(reverse("news_unpublish", args=[ann.pk]))
        self.client.post(reverse("news_publish", args=[ann.pk]))
        ann.refresh_from_db()
        self.assertEqual(ann.status, NewsStatus.PUBLISHED)
        self.assertContains(self.guest_home(), "Кітапхана сенбіде жабық")


@override_settings(GEMINI_API_KEY="translator-test-key")
class TranslationTests(Base):
    def translated_event(self):
        translations = {
            "ru": {"title": "Хакатон университета", "body": "Команды из 3–5 человек.", "location": "Главный корпус"},
            "en": {"title": "University hackathon", "body": "Teams of 3–5 people.", "location": "Main building"},
        }
        return BytesIO(json.dumps({"candidates": [{
            "finishReason": "STOP",
            "content": {"parts": [
                {"thought": True, "text": "Translate the campus announcement."},
                {"text": json.dumps(translations)},
            ]},
        }]}).encode())

    def test_published_event_uses_saved_translations_on_all_reader_pages(self):
        with patch("news.translation.urlopen", return_value=self.translated_event()) as request:
            event = self.create(NewsKind.EVENT, event_data(), action="publish")

        self.assertEqual(request.call_count, 1)
        sent = request.call_args.args[0]
        self.assertTrue(sent.full_url.endswith("/gemini-3.1-flash-lite:generateContent"))
        self.assertEqual(sent.get_header("X-goog-api-key"), "translator-test-key")
        self.assertNotIn("translator-test-key", sent.full_url)
        body = json.loads(sent.data)
        self.assertEqual(body["generationConfig"]["responseJsonSchema"]["required"], ["ru", "en"])
        self.assertIn("from kk", body["systemInstruction"]["parts"][0]["text"])
        self.assertEqual(json.loads(body["contents"][0]["parts"][0]["text"])["title"], event.title)
        self.client.logout()
        self.client.cookies[settings.LANGUAGE_COOKIE_NAME] = "ru"
        home = self.client.get(reverse("home"))
        self.assertContains(home, "Хакатон университета")
        self.assertContains(home, "Главный корпус")
        self.client.force_login(self.student)
        self.assertContains(self.client.get(reverse("dashboard")), "Хакатон университета")
        self.client.cookies[settings.LANGUAGE_COOKIE_NAME] = "en"
        self.assertContains(self.client.get(reverse("news_detail", args=[event.pk])), "Teams of 3–5 people.")
        self.client.cookies[settings.LANGUAGE_COOKIE_NAME] = "kk"
        self.assertContains(self.client.get(reverse("news_detail", args=[event.pk])), event.title)

    def test_existing_entries_can_be_backfilled_and_unchanged_text_is_reused(self):
        with self.settings(GEMINI_API_KEY=""):
            event = self.create(NewsKind.EVENT, event_data(), action="publish")
        self.assertEqual(event.translations, {})

        with patch("news.translation.urlopen", return_value=self.translated_event()) as request:
            call_command("translate_news")
            call_command("translate_news")
        self.assertEqual(request.call_count, 1)
        event.refresh_from_db()
        self.assertEqual(event.translations["en"]["title"], "University hackathon")

    def test_drafts_stay_local_and_a_failed_edit_never_serves_stale_translation(self):
        with patch("news.translation.urlopen") as request:
            event = self.create(NewsKind.EVENT, event_data())
        request.assert_not_called()
        with patch("news.translation.urlopen", return_value=self.translated_event()):
            self.client.post(reverse("news_publish", args=[event.pk]))
        with patch("news.translation.urlopen", side_effect=URLError("offline")):
            self.client.post(reverse("news_edit", args=[event.pk]), {
                **event_data(title="Жаңа тақырып"), "action": "save",
            })
        event.refresh_from_db()
        self.assertEqual(event.translations, {})
        self.client.logout()
        self.client.cookies[settings.LANGUAGE_COOKIE_NAME] = "ru"
        self.assertContains(self.client.get(reverse("home")), "Жаңа тақырып")

    def test_blocked_gemini_response_leaves_the_published_original_visible(self):
        blocked = BytesIO(b'{"candidates":[],"promptFeedback":{"blockReason":"SAFETY"}}')
        with patch("news.translation.urlopen", return_value=blocked):
            event = self.create(NewsKind.EVENT, event_data(), action="publish")
        self.assertEqual(event.status, NewsStatus.PUBLISHED)
        self.assertEqual(event.translations, {})
        self.assertContains(self.guest_home(), event.title)


class HomeListTests(Base):
    def test_three_latest_announcements_and_three_nearest_events(self):
        for i in range(4):
            item = self.create(NewsKind.ANNOUNCEMENT, announcement_data(title=f"Хабарландыру №{i}"), action="publish")
            NewsItem.objects.filter(pk=item.pk).update(published_at=timezone.now() - timedelta(hours=10 - i))
        for days in (9, 2, 6, 4):
            self.create(NewsKind.EVENT, event_data(title=f"Іс-шара {days} күн", days=days), action="publish")
        anns = services.latest_announcements()
        self.assertEqual([a.title for a in anns], ["Хабарландыру №3", "Хабарландыру №2", "Хабарландыру №1"])
        events = services.upcoming_events()
        self.assertEqual([e.title for e in events], ["Іс-шара 2 күн", "Іс-шара 4 күн", "Іс-шара 6 күн"])
        home = self.guest_home().content.decode()
        self.assertNotIn("Хабарландыру №0", home)
        self.assertNotIn("Іс-шара 9 күн", home)
        self.assertLess(home.index("Іс-шара 2 күн"), home.index("Іс-шара 6 күн"))

    def test_past_events_are_not_listed(self):
        past = self.create(NewsKind.EVENT, event_data(title="Өткен семинар"), action="publish")
        NewsItem.objects.filter(pk=past.pk).update(starts_at=timezone.now() - timedelta(minutes=1))
        self.create(NewsKind.EVENT, event_data(title="Келесі семинар", days=1), action="publish")
        self.assertEqual([e.title for e in services.upcoming_events()], ["Келесі семинар"])
        self.assertNotContains(self.guest_home(), "Өткен семинар")
        self.client.force_login(self.student)
        self.assertNotContains(self.client.get(reverse("dashboard")), "Өткен семинар")
        # Жарияланған өткен іс-шараның беті ашылады, бірақ «өтіп кетті» деп жазылады.
        self.client.cookies[settings.LANGUAGE_COOKIE_NAME] = "en"
        self.assertContains(self.client.get(reverse("news_detail", args=[past.pk])), "This event has already taken place.")

    def test_empty_states(self):
        home = self.guest_home()
        self.assertContains(home, 'id="news"')
        self.client.force_login(self.student)
        self.client.cookies[settings.LANGUAGE_COOKIE_NAME] = "kk"
        self.assertContains(self.client.get(reverse("dashboard")), "Әзірге алдағы іс-шаралар жоқ.")


class EventTimeTests(Base):
    def test_time_is_entered_and_shown_in_project_time_zone(self):
        start = (timezone.now() + timedelta(days=3)).astimezone(timezone.get_default_timezone()).replace(
            hour=18, minute=30, second=0, microsecond=0)
        item = self.create(NewsKind.EVENT, {**event_data(), "starts_at": start.strftime("%Y-%m-%dT%H:%M")}, action="publish")
        self.assertEqual(settings.TIME_ZONE, "Asia/Almaty")
        self.assertEqual(item.starts_at.astimezone(dt_timezone.utc).hour, 13)  # 18:30 Almaty (UTC+5) = 13:30 UTC
        self.assertContains(self.guest_home(), "18:30")
        self.assertContains(self.client.get(reverse("news_edit", args=[item.pk])), start.strftime("%Y-%m-%dT18:30"))


class ValidationTests(Base):
    def test_event_requires_date_and_location(self):
        response = self.client.post(reverse("news_create", args=["event"]), {"title": "Т", "body": "Б", "action": "draft"})
        self.assertEqual(response.status_code, 400)
        self.assertIn("starts_at", response.context["form"].errors)
        self.assertIn("location", response.context["form"].errors)
        self.assertFalse(NewsItem.objects.exists())

    def test_event_cannot_start_in_the_past(self):
        data = event_data()
        data["starts_at"] = local_input(timezone.now() - timedelta(hours=2))
        response = self.client.post(reverse("news_create", args=["event"]), {**data, "action": "publish"})
        self.assertEqual(response.status_code, 400)
        self.assertFalse(NewsItem.objects.exists())

    def test_announcement_has_no_date_or_place(self):
        item = self.create(NewsKind.ANNOUNCEMENT, {**announcement_data(), "starts_at": local_input(timezone.now()), "location": "X"})
        self.assertEqual((item.starts_at, item.location), (None, ""))

    def test_title_and_text_required_and_errors_translated(self):
        url = reverse("news_create", args=["announcement"])
        for lang, required, title in (("kk", "Кампус жаңалықтары", "Жаңа хабарландыру"), ("ru", "Новости кампуса", "Новое объявление"),
                                      ("en", "Campus news", "New announcement")):
            with self.subTest(lang=lang):
                self.client.cookies[settings.LANGUAGE_COOKIE_NAME] = lang
                response = self.client.post(url, {"title": "", "body": "x" * 4001, "action": "draft"})
                self.assertEqual(response.status_code, 400)
                self.assertContains(response, title, status_code=400)
                self.assertContains(response, required, status_code=400)
                errors = response.context["form"].errors
                self.assertIn("title", errors)
                self.assertIn("body", errors)
        self.client.cookies[settings.LANGUAGE_COOKIE_NAME] = "ru"
        response = self.client.post(url, {"title": "", "body": "x" * 4001, "action": "draft"})
        self.assertContains(response, "Текст слишком длинный", status_code=400)

    def test_unknown_kind_is_404(self):
        self.assertEqual(self.client.get(reverse("news_create", args=["poll"])).status_code, 404)


class PermissionTests(Base):
    def setUp(self):
        super().setUp()
        self.item = self.create(NewsKind.ANNOUNCEMENT, announcement_data())

    def urls(self):
        return [
            ("get", reverse("news_manage")),
            ("get", reverse("news_create", args=["event"])),
            ("post", reverse("news_create", args=["announcement"])),
            ("get", reverse("news_edit", args=[self.item.pk])),
            ("post", reverse("news_edit", args=[self.item.pk])),
            ("post", reverse("news_publish", args=[self.item.pk])),
            ("post", reverse("news_unpublish", args=[self.item.pk])),
        ]

    def test_student_teacher_and_it_get_403(self):
        for role in (Role.STUDENT, Role.TEACHER, Role.IT_SPECIALIST):
            self.client.force_login(make_user(role, email=f"{role}-x@nur.example"))
            for method, url in self.urls():
                with self.subTest(role=role, url=url):
                    data = {**announcement_data(title="Хакер"), "action": "publish"} if method == "post" else None
                    self.assertEqual(getattr(self.client, method)(url, data).status_code, 403)
        self.item.refresh_from_db()
        self.assertEqual((self.item.status, NewsItem.objects.count()), (NewsStatus.DRAFT, 1))
        self.assertFalse(NewsItem.objects.filter(title="Хакер").exists())

    def test_guest_is_sent_to_login(self):
        self.client.logout()
        for method, url in self.urls():
            with self.subTest(url=url):
                response = getattr(self.client, method)(url)
                self.assertEqual(response.status_code, 302)
                self.assertIn(reverse("login"), response["Location"])
        self.item.refresh_from_db()
        self.assertEqual(self.item.status, NewsStatus.DRAFT)

    def test_services_check_the_role(self):
        with self.assertRaises(PermissionDenied):
            services.set_published(self.student, self.item, True)
        with self.assertRaises(PermissionDenied):
            services.save_item(self.student, NewsItem(kind=NewsKind.ANNOUNCEMENT), announcement_data())
        self.item.refresh_from_db()
        self.assertEqual(self.item.status, NewsStatus.DRAFT)

    def test_menu_link_only_for_admin(self):
        self.assertContains(self.client.get(reverse("dashboard")), reverse("news_manage"))
        self.client.force_login(self.student)
        self.assertNotContains(self.client.get(reverse("dashboard")), reverse("news_manage"))


class DashboardTests(Base):
    def test_student_block_keeps_existing_blocks(self):
        self.create(NewsKind.EVENT, event_data(), action="publish")
        self.client.force_login(self.student)
        page = self.client.get(reverse("dashboard"))
        self.assertContains(page, 'id="mine-title"')  # «Менің өтінімдерім» сақталды
        self.assertContains(page, 'data-metric="open"')
        self.assertContains(page, 'id="upcoming-events-title"')

    def test_teacher_cabinet_has_no_events_block(self):
        self.client.force_login(make_user(Role.TEACHER, email="t@nur.example"))
        self.assertNotContains(self.client.get(reverse("dashboard")), 'id="upcoming-events-title"')

    def test_block_in_three_languages(self):
        self.client.force_login(self.student)
        for lang, title in (("kk", "Алдағы іс-шаралар"), ("ru", "Ближайшие мероприятия"), ("en", "Upcoming events")):
            with self.subTest(lang=lang):
                self.client.cookies[settings.LANGUAGE_COOKIE_NAME] = lang
                self.assertContains(self.client.get(reverse("dashboard")), title)
