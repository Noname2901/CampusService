"""«Кампус жаңалықтары» лентасы (CR-02 кеңейтуі): студент мәзірі, /news/ беті, кабинеттегі ықшам блок.

Тек жарияланған жазбалар көрінеді; жоба мен жариялаудан алынған жазба студентке ешбір жерде,
тікелей сілтемемен де көрінбейді.
"""
from datetime import timedelta

from django.conf import settings
from django.test import TestCase
from django.urls import reverse
from django.utils import timezone

from accounts.models import Role
from news import services
from news.models import NewsItem, NewsKind, NewsStatus

from .helpers import make_user

FEED = reverse("news_feed")
CABINET = reverse("dashboard")


class FeedBase(TestCase):
    def setUp(self):
        self.admin = make_user(Role.ADMIN, email="admin@nur.example")
        self.student = make_user(Role.STUDENT, email="student@nur.example")
        self.now = timezone.now()

    def item(self, kind, title, status=NewsStatus.PUBLISHED, published_days_ago=None, starts_in_days=None, **extra):
        published_at = None
        if status != NewsStatus.DRAFT:
            published_at = self.now - timedelta(days=published_days_ago or 0)
        return NewsItem.objects.create(
            kind=kind, title=title, body=extra.pop("body", f"{title}: мәтін."), status=status,
            published_at=published_at,
            starts_at=self.now + timedelta(days=starts_in_days) if kind == NewsKind.EVENT else None,
            location="Бас ғимарат" if kind == NewsKind.EVENT else "",
            created_by=self.admin, updated_by=self.admin, **extra,
        )

    def ann(self, title, days_ago=0, **kw):
        return self.item(NewsKind.ANNOUNCEMENT, title, published_days_ago=days_ago, **kw)

    def event(self, title, in_days=3, **kw):
        return self.item(NewsKind.EVENT, title, starts_in_days=in_days, **kw)

    def as_student(self, language=None):
        self.client.force_login(self.student)
        if language:
            self.client.cookies[settings.LANGUAGE_COOKIE_NAME] = language


class MenuTests(FeedBase):
    def test_student_menu_has_campus_news(self):
        self.as_student()
        page = self.client.get(CABINET)
        self.assertContains(page, f'href="{FEED}"')
        self.assertContains(page, "Кампус жаңалықтары")

    def test_menu_item_is_marked_current_on_feed(self):
        self.as_student()
        self.assertContains(self.client.get(FEED), f'<a href="{FEED}" aria-current="page"')

    def test_other_roles_keep_their_menu(self):
        for role in (Role.TEACHER, Role.IT_SPECIALIST):
            with self.subTest(role=role):
                self.client.force_login(make_user(role, email=f"{role}@nur.example"))
                self.assertNotContains(self.client.get(CABINET), f'href="{FEED}"')
        # Әкімшіде «Әкімшілік» → «Кампус жаңалықтары» басқару беті қалады.
        self.client.force_login(self.admin)
        page = self.client.get(CABINET)
        self.assertContains(page, reverse("news_manage"))
        self.assertNotContains(page, f'href="{FEED}"')


class FeedPageTests(FeedBase):
    def test_guest_is_sent_to_login(self):
        response = self.client.get(FEED)
        self.assertRedirects(response, f"{reverse('login')}?next={FEED}", fetch_redirect_response=False)

    def test_shows_only_published_and_sorted(self):
        self.ann("Ескі хабарландыру", days_ago=10)
        self.ann("Жаңа хабарландыру", days_ago=1)
        self.ann("Жоба хабарландыру", status=NewsStatus.DRAFT)
        self.ann("Алынған хабарландыру", days_ago=2, status=NewsStatus.UNPUBLISHED)
        self.event("Алыс іс-шара", in_days=20)
        self.event("Жақын іс-шара", in_days=2)
        self.event("Өткен іс-шара", in_days=-1)
        self.event("Жоба іс-шара", in_days=4, status=NewsStatus.DRAFT)
        self.event("Алынған іс-шара", in_days=5, status=NewsStatus.UNPUBLISHED)
        self.as_student()
        page = self.client.get(FEED)
        self.assertEqual(page.status_code, 200)
        self.assertEqual([a.title for a in page.context["page"].object_list], ["Жаңа хабарландыру", "Ескі хабарландыру"])
        self.assertEqual([e.title for e in page.context["events"]], ["Жақын іс-шара", "Алыс іс-шара"])
        for hidden in ("Жоба хабарландыру", "Алынған хабарландыру", "Өткен іс-шара", "Жоба іс-шара", "Алынған іс-шара"):
            self.assertNotContains(page, hidden)
        body = page.content.decode()
        self.assertLess(body.index("Жаңа хабарландыру"), body.index("Ескі хабарландыру"))
        self.assertLess(body.index("Жақын іс-шара"), body.index("Алыс іс-шара"))

    def test_admin_sees_the_same_public_feed(self):
        self.ann("Жарияланған")
        self.ann("Жоба", status=NewsStatus.DRAFT)
        self.client.force_login(self.admin)
        page = self.client.get(FEED)
        self.assertContains(page, "Жарияланған")
        self.assertNotContains(page, "Жоба</a>")

    def test_empty_state(self):
        self.ann("Жоба", status=NewsStatus.DRAFT)
        self.as_student()
        page = self.client.get(FEED)
        self.assertContains(page, "Әзірге хабарландыру жоқ.")
        self.assertContains(page, "Әзірге алдағы іс-шаралар жоқ.")
        self.assertNotContains(page, "news-feed-list")

    def test_announcements_are_paginated(self):
        for i in range(services.FEED_PAGE_SIZE + 2):
            self.ann(f"Хабар {i:02d}", days_ago=i)
        self.as_student()
        first = self.client.get(FEED)
        self.assertEqual(len(first.context["page"].object_list), services.FEED_PAGE_SIZE)
        self.assertContains(first, "?page=2")
        second = self.client.get(FEED + "?page=2")
        self.assertEqual([a.title for a in second.context["page"].object_list], ["Хабар 20", "Хабар 21"])
        self.assertEqual(self.client.get(FEED + "?page=abc").status_code, 200)

    def test_three_languages_use_translations(self):
        ann = self.ann("Кітапхана сенбіде жабық", body="Санитарлық күн.")
        ann.translations = {"ru": {"title": "Библиотека закрыта в субботу", "body": "Санитарный день."},
                            "en": {"title": "Library closed on Saturday", "body": "Cleaning day."}}
        ann.save()
        for language, heading, title in (
            ("kk", "Кампус жаңалықтары", "Кітапхана сенбіде жабық"),
            ("ru", "Новости кампуса", "Библиотека закрыта в субботу"),
            ("en", "Campus news", "Library closed on Saturday"),
        ):
            with self.subTest(language=language):
                self.as_student(language)
                page = self.client.get(FEED)
                self.assertContains(page, f'<html lang="{language}"')
                self.assertContains(page, heading)
                self.assertContains(page, title)


class DirectLinkTests(FeedBase):
    def test_hidden_entries_are_404_for_student_and_guest(self):
        for status in (NewsStatus.DRAFT, NewsStatus.UNPUBLISHED):
            for kind in (NewsKind.ANNOUNCEMENT, NewsKind.EVENT):
                item = self.item(kind, f"{status}-{kind}", status=status, starts_in_days=3)
                url = reverse("news_detail", args=[item.pk])
                with self.subTest(status=status, kind=kind):
                    self.as_student()
                    self.assertEqual(self.client.get(url).status_code, 404)
                    self.client.logout()
                    self.assertEqual(self.client.get(url).status_code, 404)

    def test_admin_keeps_preview(self):
        draft = self.ann("Алдын ала қарау", status=NewsStatus.DRAFT)
        self.client.force_login(self.admin)
        self.assertContains(self.client.get(reverse("news_detail", args=[draft.pk])), "Алдын ала қарау")

    def test_detail_breadcrumb_leads_to_feed_for_signed_in_user(self):
        item = self.ann("Ашық хабар")
        url = reverse("news_detail", args=[item.pk])
        self.as_student()
        self.assertContains(self.client.get(url), f'href="{FEED}"')
        self.client.logout()
        guest = self.client.get(url)
        self.assertContains(guest, f'href="{reverse("home")}#news"')
        self.assertNotContains(guest, f'href="{FEED}"')


class CabinetBlockTests(FeedBase):
    def test_compact_block_latest_announcements_and_upcoming_events(self):
        for i in range(4):
            self.ann(f"Хабарландыру {i}", days_ago=i)
        self.ann("Жоба хабар", status=NewsStatus.DRAFT)
        self.event("Үшінші", in_days=9)
        self.event("Бірінші", in_days=1)
        self.event("Екінші", in_days=4)
        self.event("Төртінші", in_days=12)
        self.event("Алынған", in_days=2, status=NewsStatus.UNPUBLISHED)
        self.as_student()
        page = self.client.get(CABINET)
        self.assertContains(page, 'id="campus-news-title"')
        self.assertContains(page, f'href="{FEED}"')
        self.assertEqual([a.title for a in page.context["latest_announcements"]], ["Хабарландыру 0", "Хабарландыру 1", "Хабарландыру 2"])
        self.assertEqual([e.title for e in page.context["upcoming_events"]], ["Бірінші", "Екінші", "Үшінші"])
        for hidden in ("Хабарландыру 3", "Жоба хабар", "Төртінші", "Алынған"):
            self.assertNotContains(page, hidden)

    def test_compact_block_empty_state_still_links_to_feed(self):
        self.as_student()
        page = self.client.get(CABINET)
        self.assertContains(page, "Әзірге хабарландыру жоқ.")
        self.assertContains(page, "Әзірге алдағы іс-шаралар жоқ.")
        self.assertContains(page, f'href="{FEED}"')

    def test_block_only_for_students(self):
        self.ann("Барлығына")
        for user in (self.admin, make_user(Role.TEACHER, email="t@nur.example"), make_user(Role.IT_SPECIALIST, email="it@nur.example")):
            with self.subTest(role=user.profile.role):
                self.client.force_login(user)
                self.assertNotContains(self.client.get(CABINET), 'id="campus-news-title"')


class HomePageUnchangedTests(FeedBase):
    def test_home_still_shows_three_latest_for_guest(self):
        for i in range(4):
            self.ann(f"Басты {i}", days_ago=i)
        self.ann("Жоба басты", status=NewsStatus.DRAFT)
        page = self.client.get(reverse("home"))
        self.assertContains(page, 'id="news"')
        for i in range(3):
            self.assertContains(page, f"Басты {i}")
        self.assertNotContains(page, "Басты 3")
        self.assertNotContains(page, "Жоба басты")
