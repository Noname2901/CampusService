"""«Мансап» MVP (CR-04): құқықтар, жариялау және жариялаудан алу, мерзім (Астана уақыты), сүзгі, бос күй, сілтеме."""
from datetime import date, datetime, timezone as dt_timezone
from unittest import mock

from django.conf import settings
from django.core.exceptions import PermissionDenied
from django.test import TestCase
from django.urls import reverse

from accounts.models import Role
from careers import services
from careers.models import CareerOffer, OfferKind, OfferStatus

from .helpers import make_user

LIST = reverse("career_list")
MANAGE = reverse("career_manage")
CREATE = reverse("career_create")


def utc(*args):
    return datetime(*args, tzinfo=dt_timezone.utc)


class CareersBase(TestCase):
    def setUp(self):
        self.admin = make_user(Role.ADMIN, email="admin@nur.example")
        self.student = make_user(Role.STUDENT, email="student@nur.example")
        self.teacher = make_user(Role.TEACHER, email="teacher@nur.example")
        self.it = make_user(Role.IT_SPECIALIST, email="it@nur.example")

    def offer(self, title="Python практикасы", kind=OfferKind.INTERNSHIP, status=OfferStatus.PUBLISHED, **extra):
        data = {
            "kind": kind, "title": title, "company": "Тест компания", "location": "Астана, кеңсе",
            "summary": "Қысқаша сипаттама.", "deadline": None, "source_url": "https://jobs.example.com/1",
        }
        data.update(extra)
        offer = services.save_offer(self.admin, CareerOffer(), data, publish=status == OfferStatus.PUBLISHED)
        if status == OfferStatus.UNPUBLISHED:
            services.set_published(self.admin, offer, True)
            offer = services.set_published(self.admin, offer, False)
        return offer

    def form_data(self, **extra):
        data = {
            "kind": "vacancy", "title": "Junior әзірлеуші", "company": "Демо ЖШС", "location": "Қашықтан",
            "summary": "Django бойынша жұмыс.", "deadline": "", "source_url": "https://jobs.example.com/dev",
        }
        data.update(extra)
        return data

    def lang(self, code):
        self.client.cookies[settings.LANGUAGE_COOKIE_NAME] = code


class PermissionTests(CareersBase):
    def test_guest_is_sent_to_login(self):
        for url in (LIST, MANAGE, CREATE):
            response = self.client.get(url)
            self.assertEqual(response.status_code, 302, url)
            self.assertIn(reverse("login"), response["Location"])

    def test_teacher_and_it_cannot_open_student_page(self):
        for user in (self.teacher, self.it):
            self.client.force_login(user)
            self.assertEqual(self.client.get(LIST).status_code, 403)

    def test_non_admin_cannot_manage(self):
        offer = self.offer(status=OfferStatus.DRAFT)
        for user in (self.student, self.teacher, self.it):
            self.client.force_login(user)
            self.assertEqual(self.client.get(MANAGE).status_code, 403)
            self.assertEqual(self.client.get(CREATE).status_code, 403)
            self.assertEqual(self.client.post(CREATE, self.form_data(action="publish")).status_code, 403)
            self.assertEqual(self.client.get(reverse("career_edit", args=[offer.pk])).status_code, 403)
            self.assertEqual(self.client.post(reverse("career_edit", args=[offer.pk]),
                                              self.form_data(title="Бұзылған")).status_code, 403)
            self.assertEqual(self.client.post(reverse("career_publish", args=[offer.pk])).status_code, 403)
        offer.refresh_from_db()
        self.assertEqual(offer.status, OfferStatus.DRAFT)
        self.assertEqual(CareerOffer.objects.count(), 1)

    def test_non_admin_cannot_unpublish(self):
        offer = self.offer()
        self.client.force_login(self.student)
        self.assertEqual(self.client.post(reverse("career_unpublish", args=[offer.pk])).status_code, 403)
        offer.refresh_from_db()
        self.assertEqual(offer.status, OfferStatus.PUBLISHED)

    def test_service_layer_checks_role(self):
        offer = self.offer(status=OfferStatus.DRAFT)
        for user in (self.student, self.teacher, self.it):
            with self.assertRaises(PermissionDenied):
                services.set_published(user, offer, True)
            with self.assertRaises(PermissionDenied):
                services.save_offer(user, CareerOffer(), self.form_data(), publish=True)

    def test_publish_requires_post(self):
        offer = self.offer(status=OfferStatus.DRAFT)
        self.client.force_login(self.admin)
        self.assertEqual(self.client.get(reverse("career_publish", args=[offer.pk])).status_code, 405)

    def test_menu_items_per_role(self):
        self.client.force_login(self.student)
        page = self.client.get(reverse("dashboard"))
        self.assertContains(page, f'href="{LIST}"')
        self.assertNotContains(page, f'href="{MANAGE}"')
        self.client.force_login(self.admin)
        page = self.client.get(reverse("dashboard"))
        self.assertContains(page, f'href="{MANAGE}"')
        for user in (self.teacher, self.it):
            self.client.force_login(user)
            page = self.client.get(reverse("dashboard"))
            self.assertNotContains(page, f'href="{LIST}"')
            self.assertNotContains(page, f'href="{MANAGE}"')


class AdminFlowTests(CareersBase):
    def setUp(self):
        super().setUp()
        self.client.force_login(self.admin)

    def test_create_draft_then_publish_then_unpublish(self):
        response = self.client.post(CREATE, self.form_data(action="draft"))
        offer = CareerOffer.objects.get()
        self.assertRedirects(response, reverse("career_edit", args=[offer.pk]))
        self.assertEqual(offer.status, OfferStatus.DRAFT)
        self.assertEqual(offer.created_by, self.admin)
        self.assertNotIn(offer, services.visible_offers())

        self.client.post(reverse("career_publish", args=[offer.pk]), {"back": "list"})
        offer.refresh_from_db()
        self.assertEqual(offer.status, OfferStatus.PUBLISHED)
        self.assertIsNotNone(offer.published_at)
        self.assertIn(offer, services.visible_offers())

        response = self.client.post(reverse("career_unpublish", args=[offer.pk]), {"back": "list"})
        self.assertRedirects(response, MANAGE)
        offer.refresh_from_db()
        self.assertEqual(offer.status, OfferStatus.UNPUBLISHED)
        self.assertNotIn(offer, services.visible_offers())

    def test_create_and_publish_at_once(self):
        self.client.post(CREATE, self.form_data(action="publish"))
        offer = CareerOffer.objects.get()
        self.assertTrue(offer.is_published)
        self.client.force_login(self.student)
        self.assertContains(self.client.get(LIST), "Junior әзірлеуші")

    def test_edit_keeps_published_status(self):
        offer = self.offer()
        self.client.post(reverse("career_edit", args=[offer.pk]), self.form_data(title="Жаңартылған", action="save"))
        offer.refresh_from_db()
        self.assertEqual(offer.title, "Жаңартылған")
        self.assertEqual(offer.status, OfferStatus.PUBLISHED)
        self.assertEqual(offer.updated_by, self.admin)

    def test_required_fields_and_bad_urls(self):
        response = self.client.post(CREATE, {"kind": "vacancy", "action": "publish"})
        self.assertEqual(response.status_code, 400)
        for bad in ("javascript:alert(1)", "ftp://jobs.example.com", "jobs.example.com", "https://"):
            response = self.client.post(CREATE, self.form_data(source_url=bad, action="publish"))
            self.assertEqual(response.status_code, 400, bad)
            self.assertContains(response, "https://", status_code=400)
        self.assertFalse(CareerOffer.objects.exists())

    def test_invalid_kind_is_rejected(self):
        response = self.client.post(CREATE, self.form_data(kind="course", action="publish"))
        self.assertEqual(response.status_code, 400)
        self.assertFalse(CareerOffer.objects.exists())

    def test_publishing_expired_card_warns(self):
        offer = self.offer(status=OfferStatus.DRAFT, deadline=date(2020, 1, 1))
        response = self.client.post(reverse("career_publish", args=[offer.pk]), follow=True)
        self.assertContains(response, "Өтінім беру мерзімі өтіп кетті")
        self.assertContains(response, "Мерзімі өтті")

    def test_manage_list_filters_by_status(self):
        self.offer("Альфа практикасы")
        self.offer("Бета вакансиясы", status=OfferStatus.DRAFT)
        page = self.client.get(MANAGE + "?status=draft")
        self.assertContains(page, "Бета вакансиясы")
        self.assertNotContains(page, "Альфа практикасы")


class StudentVisibilityTests(CareersBase):
    def setUp(self):
        super().setUp()
        self.client.force_login(self.student)

    def test_only_published_cards_are_listed(self):
        self.offer("Жарияланған практика")
        self.offer("Жоба вакансия", kind=OfferKind.VACANCY, status=OfferStatus.DRAFT)
        self.offer("Алынған вакансия", kind=OfferKind.VACANCY, status=OfferStatus.UNPUBLISHED)
        page = self.client.get(LIST)
        self.assertContains(page, "Жарияланған практика")
        self.assertNotContains(page, "Жоба вакансия")
        self.assertNotContains(page, "Алынған вакансия")

    def test_card_shows_fields_and_source_link(self):
        self.offer(deadline=date(2099, 3, 15), source_url="https://jobs.example.com/p?id=7&lang=kk")
        page = self.client.get(LIST)
        for text in ("Python практикасы", "Тест компания", "Астана, кеңсе", "Қысқаша сипаттама.",
                     "15.03.2099", "Дереккөзді ашу", "Практика"):
            self.assertContains(page, text)
        self.assertContains(
            page,
            'href="https://jobs.example.com/p?id=7&amp;lang=kk" target="_blank" rel="noopener noreferrer nofollow"',
        )

    def test_card_without_deadline(self):
        self.offer()
        self.assertContains(self.client.get(LIST), "Мерзімсіз")

    def test_filter_by_type(self):
        self.offer("Практика А")
        self.offer("Вакансия Б", kind=OfferKind.VACANCY)
        page = self.client.get(LIST + "?type=internship")
        self.assertContains(page, "Практика А")
        self.assertNotContains(page, "Вакансия Б")
        page = self.client.get(LIST + "?type=vacancy")
        self.assertContains(page, "Вакансия Б")
        self.assertNotContains(page, "Практика А")
        self.assertContains(page, 'href="?type=vacancy" aria-current="page"')

    def test_unknown_type_shows_all(self):
        self.offer("Практика А")
        self.offer("Вакансия Б", kind=OfferKind.VACANCY)
        page = self.client.get(LIST + "?type=<script>")
        self.assertContains(page, "Практика А")
        self.assertContains(page, "Вакансия Б")

    def test_empty_states(self):
        page = self.client.get(LIST)
        self.assertContains(page, "Қазір ұсыныс жоқ")
        self.assertNotContains(page, "Барлық ұсыныстарды көрсету")
        self.offer("Вакансия Б", kind=OfferKind.VACANCY)
        page = self.client.get(LIST + "?type=internship")
        self.assertContains(page, "Қазір практика жоқ")
        self.assertContains(page, "Барлық ұсыныстарды көрсету")

    def test_text_is_escaped(self):
        self.offer("<script>alert(1)</script>")
        page = self.client.get(LIST)
        self.assertNotContains(page, "<script>alert(1)</script>")
        self.assertContains(page, "&lt;script&gt;")

    def test_languages(self):
        self.offer()
        for code, heading, button in (("kk", "Мансап", "Дереккөзді ашу"),
                                      ("ru", "Карьера", "Открыть источник"),
                                      ("en", "Career", "Open the source")):
            self.lang(code)
            page = self.client.get(LIST)
            self.assertContains(page, f"<h1>{heading}</h1>", html=False)
            self.assertContains(page, button)


class DeadlineTests(CareersBase):
    """Мерзім күні Астана уақытымен (UTC+5) аяқталғанша карточка көрінеді."""

    def test_visible_on_deadline_day_and_hidden_next_day(self):
        offer = self.offer(deadline=date(2026, 12, 10))
        self.assertIn(offer, services.visible_offers(on=date(2026, 12, 10)))
        self.assertNotIn(offer, services.visible_offers(on=date(2026, 12, 11)))

    def test_boundary_uses_astana_time(self):
        offer = self.offer(deadline=date(2026, 12, 10))
        self.client.force_login(self.student)
        # 10.12 23:59 Астана = 18:59 UTC — әлі көрінеді.
        with mock.patch("django.utils.timezone.now", return_value=utc(2026, 12, 10, 18, 59)):
            self.assertIn(offer, services.visible_offers())
            self.assertContains(self.client.get(LIST), offer.title)
        # 11.12 00:00 Астана = 19:00 UTC — жасырылады (UTC бойынша әлі 10.12 болса да).
        with mock.patch("django.utils.timezone.now", return_value=utc(2026, 12, 10, 19, 0)):
            self.assertNotIn(offer, services.visible_offers())
            self.assertNotContains(self.client.get(LIST), offer.title)

    def test_offer_without_deadline_never_expires(self):
        offer = self.offer()
        self.assertIn(offer, services.visible_offers(on=date(2099, 1, 1)))
        self.assertFalse(services.is_expired(offer))
