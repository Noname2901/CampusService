"""«Кітапхана» MVP (CR-05): рөлдер, жобалардың көрінуі, жариялау/алу, іздеу, беттеу, HTTPS сілтемелер."""
from django.conf import settings
from django.core.exceptions import PermissionDenied, ValidationError
from django.test import TestCase
from django.urls import reverse

from accounts.models import Role
from library import services
from library.models import ItemKind, ItemStatus, LibraryItem

from .helpers import make_user

CATALOG = reverse("library_catalog")
MANAGE = reverse("library_manage")
CREATE = reverse("library_create")


class LibraryBase(TestCase):
    def setUp(self):
        self.admin = make_user(Role.ADMIN, email="admin@nur.example")
        self.student = make_user(Role.STUDENT, email="student@nur.example")
        self.teacher = make_user(Role.TEACHER, email="teacher@nur.example")
        self.it = make_user(Role.IT_SPECIALIST, email="it@nur.example")

    def item(self, title="Алгоритмдер негіздері", author="Т. Кормен", status=ItemStatus.PUBLISHED, **extra):
        data = {"kind": ItemKind.BOOK, "title": title, "author": author, "summary": "", "location": "", "read_url": ""}
        data.update(extra)
        item = services.save_item(self.admin, LibraryItem(), data, publish=status == ItemStatus.PUBLISHED)
        if status == ItemStatus.UNPUBLISHED:
            services.set_published(self.admin, item, True)
            item = services.set_published(self.admin, item, False)
        return item

    def form_data(self, **extra):
        data = {"kind": "book", "title": "Python тілінде бағдарламалау", "author": "М. Лутц",
                "summary": "", "location": "", "read_url": ""}
        data.update(extra)
        return data


class PermissionTests(LibraryBase):
    def test_guest_is_sent_to_login(self):
        for url in (CATALOG, MANAGE, CREATE):
            response = self.client.get(url)
            self.assertEqual(response.status_code, 302, url)
            self.assertIn(reverse("login"), response["Location"])

    def test_student_teacher_admin_open_catalog_it_does_not(self):
        for user in (self.student, self.teacher, self.admin):
            self.client.force_login(user)
            self.assertEqual(self.client.get(CATALOG).status_code, 200)
        self.client.force_login(self.it)
        self.assertEqual(self.client.get(CATALOG).status_code, 403)

    def test_non_admin_cannot_manage(self):
        item = self.item(status=ItemStatus.DRAFT)
        for user in (self.student, self.teacher, self.it):
            self.client.force_login(user)
            self.assertEqual(self.client.get(MANAGE).status_code, 403)
            self.assertEqual(self.client.get(CREATE).status_code, 403)
            self.assertEqual(self.client.post(CREATE, self.form_data(action="publish")).status_code, 403)
            self.assertEqual(self.client.get(reverse("library_edit", args=[item.pk])).status_code, 403)
            self.assertEqual(self.client.post(reverse("library_edit", args=[item.pk]),
                                              self.form_data(title="Бұзылған")).status_code, 403)
            self.assertEqual(self.client.post(reverse("library_publish", args=[item.pk])).status_code, 403)
        item.refresh_from_db()
        self.assertEqual(item.status, ItemStatus.DRAFT)
        self.assertEqual(LibraryItem.objects.count(), 1)

    def test_non_admin_cannot_unpublish(self):
        item = self.item()
        for user in (self.student, self.teacher):
            self.client.force_login(user)
            self.assertEqual(self.client.post(reverse("library_unpublish", args=[item.pk])).status_code, 403)
        item.refresh_from_db()
        self.assertEqual(item.status, ItemStatus.PUBLISHED)

    def test_service_layer_checks_role(self):
        item = self.item(status=ItemStatus.DRAFT)
        for user in (self.student, self.teacher, self.it):
            with self.assertRaises(PermissionDenied):
                services.set_published(user, item, True)
            with self.assertRaises(PermissionDenied):
                services.save_item(user, LibraryItem(), self.form_data(), publish=True)

    def test_publish_requires_post(self):
        item = self.item(status=ItemStatus.DRAFT)
        self.client.force_login(self.admin)
        self.assertEqual(self.client.get(reverse("library_publish", args=[item.pk])).status_code, 405)

    def test_menu_items_per_role(self):
        for user in (self.student, self.teacher):
            self.client.force_login(user)
            page = self.client.get(reverse("dashboard"))
            self.assertContains(page, f'href="{CATALOG}"')
            self.assertNotContains(page, f'href="{MANAGE}"')
        self.client.force_login(self.admin)
        self.assertContains(self.client.get(reverse("dashboard")), f'href="{MANAGE}"')
        self.client.force_login(self.it)
        page = self.client.get(reverse("dashboard"))
        self.assertNotContains(page, f'href="{CATALOG}"')
        self.assertNotContains(page, f'href="{MANAGE}"')


class VisibilityTests(LibraryBase):
    def test_only_published_entries_in_catalog(self):
        self.item("Жарияланған кітап")
        self.item("Жоба кітап", status=ItemStatus.DRAFT)
        self.item("Алынған кітап", status=ItemStatus.UNPUBLISHED)
        for user in (self.student, self.teacher, self.admin):
            self.client.force_login(user)
            page = self.client.get(CATALOG)
            self.assertContains(page, "Жарияланған кітап")
            self.assertNotContains(page, "Жоба кітап")
            self.assertNotContains(page, "Алынған кітап")

    def test_drafts_are_listed_only_for_admin(self):
        draft = self.item("Жоба кітап", status=ItemStatus.DRAFT)
        self.client.force_login(self.admin)
        self.assertContains(self.client.get(MANAGE), "Жоба кітап")
        self.assertEqual(self.client.get(reverse("library_edit", args=[draft.pk])).status_code, 200)
        self.client.force_login(self.student)
        self.assertNotContains(self.client.get(CATALOG + "?q=Жоба"), "Жоба кітап")

    def test_card_fields_and_optional_parts(self):
        self.item("Толық жазба", summary="Қысқаша сипаттама.", location="2-корпус, оқу залы, 14-сөре",
                  read_url="https://library.example.com/book?id=1&lang=kk")
        self.item("Қысқа жазба", author="А. Автор")
        self.client.force_login(self.student)
        page = self.client.get(CATALOG)
        for text in ("Толық жазба", "Т. Кормен", "Қысқаша сипаттама.", "2-корпус, оқу залы, 14-сөре",
                     "Қысқа жазба", "А. Автор", "Кітап"):
            self.assertContains(page, text)
        self.assertContains(
            page, 'href="https://library.example.com/book?id=1&amp;lang=kk" target="_blank" rel="noopener noreferrer nofollow"')
        self.assertContains(page, "Оқуға ашу", count=1)

    def test_text_is_escaped(self):
        self.item("<script>alert(1)</script>")
        self.client.force_login(self.student)
        page = self.client.get(CATALOG)
        self.assertNotContains(page, "<script>alert(1)</script>")
        self.assertContains(page, "&lt;script&gt;")


class AdminFlowTests(LibraryBase):
    def setUp(self):
        super().setUp()
        self.client.force_login(self.admin)

    def test_draft_publish_unpublish(self):
        response = self.client.post(CREATE, self.form_data(action="draft"))
        item = LibraryItem.objects.get()
        self.assertRedirects(response, reverse("library_edit", args=[item.pk]))
        self.assertEqual(item.status, ItemStatus.DRAFT)
        self.assertEqual(item.created_by, self.admin)
        self.assertNotIn(item, services.catalog())

        self.client.post(reverse("library_publish", args=[item.pk]), {"back": "list"})
        item.refresh_from_db()
        self.assertEqual(item.status, ItemStatus.PUBLISHED)
        self.assertIsNotNone(item.published_at)
        self.assertIn(item, services.catalog())

        response = self.client.post(reverse("library_unpublish", args=[item.pk]), {"back": "list"})
        self.assertRedirects(response, MANAGE)
        item.refresh_from_db()
        self.assertEqual(item.status, ItemStatus.UNPUBLISHED)
        self.assertNotIn(item, services.catalog())
        self.client.force_login(self.student)
        self.assertNotContains(self.client.get(CATALOG), "Python тілінде бағдарламалау")

    def test_create_and_publish_at_once(self):
        self.client.post(CREATE, self.form_data(action="publish"))
        self.assertTrue(LibraryItem.objects.get().is_published)
        self.client.force_login(self.teacher)
        self.assertContains(self.client.get(CATALOG), "Python тілінде бағдарламалау")

    def test_edit_keeps_published_status(self):
        item = self.item()
        self.client.post(reverse("library_edit", args=[item.pk]), self.form_data(title="Жаңартылған", action="save"))
        item.refresh_from_db()
        self.assertEqual(item.title, "Жаңартылған")
        self.assertEqual(item.status, ItemStatus.PUBLISHED)

    def test_title_and_author_required(self):
        response = self.client.post(CREATE, {"kind": "book", "title": " ", "author": "", "action": "publish"})
        self.assertEqual(response.status_code, 400)
        self.assertFalse(LibraryItem.objects.exists())

    def test_optional_fields_can_be_empty(self):
        self.client.post(CREATE, self.form_data(action="publish"))
        item = LibraryItem.objects.get()
        self.assertEqual((item.summary, item.location, item.read_url), ("", "", ""))

    def test_manage_list_filters_and_searches(self):
        self.item("Альфа кітабы")
        self.item("Бета кітабы", status=ItemStatus.DRAFT)
        page = self.client.get(MANAGE + "?status=draft")
        self.assertContains(page, "Бета кітабы")
        self.assertNotContains(page, "Альфа кітабы")
        page = self.client.get(MANAGE + "?q=альфа")
        self.assertContains(page, "Альфа кітабы")
        self.assertNotContains(page, "Бета кітабы")


class ReadUrlValidationTests(LibraryBase):
    def setUp(self):
        super().setUp()
        self.client.force_login(self.admin)

    def test_only_https_links_are_accepted_by_form(self):
        for bad in ("javascript:alert(1)", "http://library.example.com/book", "ftp://library.example.com/b",
                    "library.example.com/book", "https://", "data:text/html,hi"):
            response = self.client.post(CREATE, self.form_data(read_url=bad, action="publish"))
            self.assertEqual(response.status_code, 400, bad)
            self.assertContains(response, "https://", status_code=400)
        self.assertFalse(LibraryItem.objects.exists())

    def test_https_link_is_accepted(self):
        self.client.post(CREATE, self.form_data(read_url="  https://library.example.com/b/1  ", action="publish"))
        self.assertEqual(LibraryItem.objects.get().read_url, "https://library.example.com/b/1")

    def test_service_rejects_bad_link_even_without_form(self):
        with self.assertRaises(ValidationError):
            services.save_item(self.admin, LibraryItem(), self.form_data(read_url="javascript:alert(1)"))
        with self.assertRaises(ValidationError):
            services.save_item(self.admin, LibraryItem(), self.form_data(read_url="http://library.example.com/"))
        self.assertFalse(LibraryItem.objects.exists())

    def test_edit_rejects_bad_link(self):
        item = self.item(read_url="https://library.example.com/ok")
        response = self.client.post(reverse("library_edit", args=[item.pk]),
                                    self.form_data(read_url="javascript:alert(1)", action="save"))
        self.assertEqual(response.status_code, 400)
        item.refresh_from_db()
        self.assertEqual(item.read_url, "https://library.example.com/ok")


class SearchTests(LibraryBase):
    def setUp(self):
        super().setUp()
        self.item("Алгоритмдер негіздері", "Т. Кормен")
        self.item("Деректер қоры жүйелері", "К. Дейт", kind=ItemKind.RESOURCE)
        self.item("Python тілінде бағдарламалау", "М. Лутц")
        self.item("Жасырын алгоритм", "Жоба Автор", status=ItemStatus.DRAFT)
        self.client.force_login(self.student)

    def titles(self, q):
        return [i.title for i in self.client.get(CATALOG, {"q": q}).context["page"].object_list]

    def test_search_by_title_case_insensitive(self):
        self.assertEqual(self.titles("алгоритм"), ["Алгоритмдер негіздері"])
        self.assertEqual(self.titles("PYTHON"), ["Python тілінде бағдарламалау"])

    def test_search_by_author(self):
        self.assertEqual(self.titles("Дейт"), ["Деректер қоры жүйелері"])

    def test_all_words_must_match(self):
        self.assertEqual(self.titles("python лутц"), ["Python тілінде бағдарламалау"])
        self.assertEqual(self.titles("python дейт"), [])

    def test_search_never_shows_drafts(self):
        self.assertEqual(self.titles("Жасырын"), [])
        self.assertEqual(self.titles("Жоба Автор"), [])

    def test_empty_states(self):
        page = self.client.get(CATALOG, {"q": "жоқ-сөз"})
        self.assertContains(page, "«жоқ-сөз» бойынша ештеңе табылмады")
        self.assertContains(page, "Бүкіл каталогты көрсету")
        LibraryItem.objects.all().delete()
        page = self.client.get(CATALOG)
        self.assertContains(page, "Каталог әзірге бос")
        self.assertNotContains(page, "Бүкіл каталогты көрсету")

    def test_found_counter(self):
        self.assertContains(self.client.get(CATALOG, {"q": "Кормен"}), "«Кормен» бойынша 1 жазба табылды.")

    def test_query_is_trimmed_and_limited(self):
        self.assertEqual(self.titles("   кормен   "), ["Алгоритмдер негіздері"])
        self.assertEqual(len(services.clean_query("а" * 500)), services.QUERY_MAX)


class PaginationTests(LibraryBase):
    def test_pages_and_query_kept(self):
        for n in range(services.PAGE_SIZE + 3):
            self.item(f"Оқулық {n:02d}", "Ортақ автор")
        self.client.force_login(self.student)
        first = self.client.get(CATALOG, {"q": "Ортақ"})
        self.assertEqual(len(first.context["page"].object_list), services.PAGE_SIZE)
        self.assertContains(first, "?q=%D0%9E%D1%80%D1%82%D0%B0%D2%9B&amp;page=2")
        second = self.client.get(CATALOG, {"q": "Ортақ", "page": 2})
        self.assertEqual(len(second.context["page"].object_list), 3)
        self.assertEqual(self.client.get(CATALOG, {"page": "999"}).context["page"].number, 2)
        self.assertEqual(self.client.get(CATALOG, {"page": "abc"}).context["page"].number, 1)


class LanguageTests(LibraryBase):
    def test_kk_ru_en(self):
        self.item(read_url="https://library.example.com/b")
        self.client.force_login(self.student)
        for code, heading, button in (("kk", "Кітапхана", "Оқуға ашу"),
                                      ("ru", "Библиотека", "Открыть для чтения"),
                                      ("en", "Library", "Open for reading")):
            self.client.cookies[settings.LANGUAGE_COOKIE_NAME] = code
            page = self.client.get(CATALOG)
            self.assertContains(page, f"<h1>{heading}</h1>")
            self.assertContains(page, button)
