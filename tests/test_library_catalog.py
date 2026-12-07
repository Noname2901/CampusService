"""«Кітапхана», 1-кеңейту (CR-05): CSV импорт, тақырып/тіл сүзгілері, «Сақтау» және «Сақталғандар»."""
import csv
import io
import tempfile
from pathlib import Path

from django.conf import settings
from django.core.management import CommandError, call_command
from django.test import TestCase
from django.urls import reverse

from accounts.models import Role
from library import services
from library.management.commands.import_library import DEFAULT_CSV
from library.models import ItemKind, ItemSource, ItemStatus, LibraryItem, SavedItem, Topic

from .helpers import make_user

CATALOG = reverse("library_catalog")
SAVED = reverse("library_saved")
HEADER = ["kind", "topic", "language", "title", "author", "summary", "read_url"]


def write_csv(rows):
    fh = tempfile.NamedTemporaryFile("w", suffix=".csv", delete=False, encoding="utf-8", newline="")
    writer = csv.writer(fh)
    writer.writerow(HEADER)
    writer.writerows(rows)
    fh.close()
    return fh.name


def run(*args):
    out, err = io.StringIO(), io.StringIO()
    call_command("import_library", *args, stdout=out, stderr=err)
    return out.getvalue(), err.getvalue()


ROWS = [
    ["book", "programming", "en", "Think Python", "Allen B. Downey", "Python негіздері.", "https://books.example.com/think-python/"],
    ["resource", "databases", "ru", "Основы SQL", "Е. П. Моргунов", "SQL оқулығы.", "https://books.example.com/sql"],
    ["resource", "ai", "kk", "Жасанды интеллект", "Б. Қойшыбай", "Қазақша курс.", "https://books.example.com/ai"],
]


class Base(TestCase):
    def setUp(self):
        self.admin = make_user(Role.ADMIN, email="admin@nur.example")
        self.student = make_user(Role.STUDENT, email="student@nur.example")
        self.student2 = make_user(Role.STUDENT, email="student2@nur.example")
        self.teacher = make_user(Role.TEACHER, email="teacher@nur.example")
        self.it = make_user(Role.IT_SPECIALIST, email="it@nur.example")

    def item(self, title, author="Автор", topic="", language="", status=ItemStatus.PUBLISHED, **extra):
        data = {"kind": ItemKind.BOOK, "title": title, "author": author, "summary": "", "location": "",
                "read_url": "", "topic": topic, "language": language, **extra}
        item = services.save_item(self.admin, LibraryItem(), data, publish=status != ItemStatus.DRAFT)
        if status == ItemStatus.UNPUBLISHED:
            item = services.set_published(self.admin, item, False)
        return item


class ImportCommandTests(Base):
    def test_dry_run_writes_nothing(self):
        out, _err = run(write_csv(ROWS), "--dry-run")
        self.assertIn("would be imported: 3", out)
        self.assertIn("Dry run: nothing was written.", out)
        self.assertIn("[programming/en] Think Python — Allen B. Downey", out)
        self.assertEqual(LibraryItem.objects.count(), 0)

    def test_import_publishes_with_topic_language_and_source(self):
        out, _err = run(write_csv(ROWS))
        self.assertIn("imported: 3; skipped as duplicates: 0; rejected: 0", out)
        item = LibraryItem.objects.get(title="Think Python")
        self.assertEqual((item.topic, item.language, item.source, item.status),
                         (Topic.PROGRAMMING, "en", ItemSource.IMPORT, ItemStatus.PUBLISHED))
        self.assertEqual(item.created_by, self.admin)
        self.assertIsNotNone(item.published_at)

    def test_rerun_skips_duplicates_and_keeps_manual_entries(self):
        manual = self.item("Think Python", "Allen B. Downey", summary="Қолмен жазылған сипаттама", location="Оқу залы")
        manual_url = self.item("Қолмен енгізілген", "Кітапханашы", read_url="https://books.example.com/SQL/")
        path = write_csv(ROWS)
        out, _err = run(path)
        # «Think Python» атауы+авторы бойынша, «Основы SQL» сілтемесі бойынша (регистр мен «/» ескерілмейді) өткізілді.
        self.assertIn("imported: 1; skipped as duplicates: 2", out)
        out, _err = run(path)
        self.assertIn("imported: 0; skipped as duplicates: 3", out)
        manual.refresh_from_db()
        manual_url.refresh_from_db()
        self.assertEqual((manual.summary, manual.location, manual.source), ("Қолмен жазылған сипаттама", "Оқу залы", ItemSource.MANUAL))
        self.assertEqual(manual_url.title, "Қолмен енгізілген")
        self.assertEqual(LibraryItem.objects.count(), 3)

    def test_unpublished_manual_entry_is_not_republished(self):
        hidden = self.item("Think Python", "Allen B. Downey", status=ItemStatus.UNPUBLISHED)
        run(write_csv(ROWS))
        hidden.refresh_from_db()
        self.assertEqual(hidden.status, ItemStatus.UNPUBLISHED)

    def test_duplicates_inside_csv_and_bad_rows(self):
        rows = ROWS + [
            ["book", "programming", "en", "think python", "allen b. downey", "", ""],
            ["book", "programming", "en", "Қауіпті сілтеме", "Автор", "", "http://books.example.com/x"],
            ["book", "", "en", "Тақырыпсыз", "Автор", "", "https://books.example.com/y"],
            ["book", "cooking", "en", "Бөтен тақырып", "Автор", "", "https://books.example.com/z"],
            ["book", "programming", "de", "Бөтен тіл", "Автор", "", "https://books.example.com/w"],
        ]
        out, err = run(write_csv(rows))
        self.assertIn("imported: 3; skipped as duplicates: 1; rejected: 4", out)
        self.assertIn("line 6: read_url", err)
        self.assertIn("line 7: topic and language are required", err)
        self.assertFalse(LibraryItem.objects.filter(read_url__startswith="http://").exists())

    def test_actor_must_be_admin(self):
        with self.assertRaisesMessage(CommandError, "is not an active administrator"):
            run(write_csv(ROWS), "--as", "student@nur.example")
        out, _err = run(write_csv(ROWS), "--as", "ADMIN@nur.example", "--draft")
        self.assertIn("imported: 3", out)
        self.assertFalse(LibraryItem.objects.filter(status=ItemStatus.PUBLISHED).exists())

    def test_no_admin(self):
        self.admin.profile.role = Role.STUDENT
        self.admin.profile.save()
        with self.assertRaisesMessage(CommandError, "No active administrator"):
            run(write_csv(ROWS))

    def test_missing_file_and_columns(self):
        with self.assertRaisesMessage(CommandError, "CSV file not found"):
            run("/nonexistent.csv")
        fh = tempfile.NamedTemporaryFile("w", suffix=".csv", delete=False)
        fh.write("title,author\nA,B\n")
        fh.close()
        with self.assertRaisesMessage(CommandError, "missing columns"):
            run(fh.name)

    def test_bundled_catalog_is_valid(self):
        """Репозиторийдегі CSV: ~100 бірегей жазба, бәрі https, тақырып пен тіл бар, бос қатесіз импортталады."""
        with Path(DEFAULT_CSV).open(encoding="utf-8") as fh:
            rows = list(csv.DictReader(fh))
        self.assertGreaterEqual(len(rows), 100)
        self.assertEqual(len({services.normalize_url(r["read_url"]) for r in rows}), len(rows))
        self.assertEqual({r["topic"] for r in rows}, set(Topic.values))
        self.assertEqual({r["language"] for r in rows}, {"kk", "ru", "en"})
        out, err = run()
        self.assertEqual(err, "")
        self.assertIn(f"imported: {len(rows)}; skipped as duplicates: 0; rejected: 0", out)
        out, _err = run()
        self.assertIn(f"imported: 0; skipped as duplicates: {len(rows)}", out)


class FilterTests(Base):
    def setUp(self):
        super().setUp()
        self.item("Python негіздері", topic=Topic.PROGRAMMING, language="kk")
        self.item("Python Crash", topic=Topic.PROGRAMMING, language="en")
        self.item("SQL для всех", topic=Topic.DATABASES, language="ru")
        self.item("Python для анализа", topic=Topic.ANALYTICS, language="ru")
        self.item("Жасырын Python", topic=Topic.PROGRAMMING, language="kk", status=ItemStatus.DRAFT)
        self.client.force_login(self.student)

    def titles(self, **params):
        return sorted(i.title for i in self.client.get(CATALOG, params).context["page"].object_list)

    def test_topic_language_and_search_combine(self):
        self.assertEqual(self.titles(topic="programming"), ["Python Crash", "Python негіздері"])
        self.assertEqual(self.titles(lang="ru"), ["Python для анализа", "SQL для всех"])
        self.assertEqual(self.titles(topic="programming", lang="kk"), ["Python негіздері"])
        self.assertEqual(self.titles(q="python", lang="ru"), ["Python для анализа"])
        self.assertEqual(self.titles(q="python", topic="databases"), [])

    def test_unknown_values_are_ignored(self):
        self.assertEqual(len(self.titles(topic="cooking", lang="de")), 4)

    def test_search_form_and_chips_keep_other_filters(self):
        page = self.client.get(CATALOG, {"q": "python", "topic": "programming", "lang": "kk"})
        self.assertContains(page, '<input type="hidden" name="topic" value="programming">', html=True)
        self.assertContains(page, '<input type="hidden" name="lang" value="kk">', html=True)
        # Тіл чипі тақырып пен іздеуді сақтайды, тақырып чипі тіл мен іздеуді сақтайды.
        self.assertContains(page, 'href="?q=python&amp;topic=programming&amp;lang=ru"')
        self.assertContains(page, 'href="?q=python&amp;topic=databases&amp;lang=kk"')
        self.assertContains(page, 'href="?q=python&amp;lang=kk" ')  # «Барлық тақырыптар»
        self.assertContains(page, "Сүзгілер мен іздеуді тазалау")

    def test_pagination_keeps_filters(self):
        for n in range(services.PAGE_SIZE + 2):
            self.item(f"Курс {n:02d}", topic=Topic.AI, language="en")
        first = self.client.get(CATALOG, {"q": "курс", "topic": "ai", "lang": "en"})
        self.assertContains(first, "?q=%D0%BA%D1%83%D1%80%D1%81&amp;topic=ai&amp;lang=en&amp;page=2")
        second = self.client.get(CATALOG, {"q": "курс", "topic": "ai", "lang": "en", "page": 2})
        self.assertEqual(len(second.context["page"].object_list), 2)
        self.assertEqual(second.context["page"].paginator.count, services.PAGE_SIZE + 2)

    def test_card_shows_topic_and_language(self):
        page = self.client.get(CATALOG, {"lang": "en"})
        self.assertContains(page, '<span class="library-tag">Бағдарламалау</span>', html=True)
        self.assertContains(page, '<h2 class="library-title" lang="en">Python Crash</h2>', html=True)

    def test_empty_filter_result(self):
        page = self.client.get(CATALOG, {"topic": "networks"})
        self.assertContains(page, "Таңдалған сүзгілерге сәйкес жазба әзірге жоқ.")


class SavedTests(Base):
    def setUp(self):
        super().setUp()
        self.a = self.item("Алгоритмдер", topic=Topic.PROGRAMMING, language="kk")
        self.b = self.item("Деректер қоры", topic=Topic.DATABASES, language="ru")
        self.draft = self.item("Жоба", status=ItemStatus.DRAFT)

    def save(self, item, **extra):
        return self.client.post(reverse("library_save", args=[item.pk]), extra)

    def test_save_twice_keeps_one_row(self):
        self.client.force_login(self.student)
        first = self.save(self.a, next="/library/?topic=programming&page=1")
        self.assertRedirects(first, f"/library/?topic=programming&page=1#item-{self.a.pk}", fetch_redirect_response=False)
        second = self.client.post(reverse("library_save", args=[self.a.pk]), follow=True)
        self.assertContains(second, "Бұл жазба «Сақталғандар» тізімінде бар.")
        self.assertEqual(SavedItem.objects.filter(user=self.student, item=self.a).count(), 1)

    def test_each_account_sees_only_its_own_list(self):
        self.client.force_login(self.student)
        self.save(self.a)
        self.client.force_login(self.student2)
        self.save(self.b)
        self.assertEqual([i.title for i in self.client.get(SAVED).context["page"].object_list], ["Деректер қоры"])
        self.client.force_login(self.student)
        page = self.client.get(SAVED)
        self.assertEqual([i.title for i in page.context["page"].object_list], ["Алгоритмдер"])
        self.assertNotContains(page, "Деректер қоры")
        # Каталогта да «Сақталды» белгісі тек өз жазбасында.
        catalog = self.client.get(CATALOG)
        self.assertEqual(catalog.context["saved"], {self.a.pk})

    def test_list_belongs_to_account_not_session(self):
        self.client.force_login(self.student)
        self.save(self.a)
        self.client.logout()
        other_device = self.client_class()
        other_device.force_login(self.student)
        self.assertEqual([i.pk for i in other_device.get(SAVED).context["page"].object_list], [self.a.pk])

    def test_unpublished_item_disappears_from_catalog_and_saved(self):
        self.client.force_login(self.student)
        self.save(self.a)
        services.set_published(self.admin, self.a, False)
        self.assertNotContains(self.client.get(CATALOG), "Алгоритмдер")
        page = self.client.get(SAVED)
        self.assertEqual(list(page.context["page"].object_list), [])
        self.assertEqual(page.context["saved_count"], 0)
        services.set_published(self.admin, self.a, True)
        self.assertEqual([i.pk for i in self.client.get(SAVED).context["page"].object_list], [self.a.pk])

    def test_cannot_save_draft_or_missing(self):
        self.client.force_login(self.student)
        self.assertEqual(self.save(self.draft).status_code, 404)
        self.assertEqual(self.client.post(reverse("library_save", args=[99999])).status_code, 404)
        self.assertFalse(SavedItem.objects.exists())

    def test_unsave(self):
        self.client.force_login(self.student)
        self.save(self.a)
        response = self.client.post(reverse("library_unsave", args=[self.a.pk]), {"next": "/library/saved/"})
        self.assertRedirects(response, f"/library/saved/#item-{self.a.pk}", fetch_redirect_response=False)
        self.assertFalse(SavedItem.objects.exists())
        # Қайта басу — қате емес.
        self.assertEqual(self.client.post(reverse("library_unsave", args=[self.a.pk])).status_code, 302)

    def test_foreign_next_is_ignored(self):
        self.client.force_login(self.student)
        response = self.save(self.a, next="https://evil.example.com/")
        self.assertEqual(response["Location"], f"{CATALOG}#item-{self.a.pk}")

    def test_roles_and_methods(self):
        self.client.force_login(self.it)
        self.assertEqual(self.client.get(SAVED).status_code, 403)
        self.assertEqual(self.save(self.a).status_code, 403)
        for user in (self.teacher, self.admin):
            self.client.force_login(user)
            self.assertEqual(self.save(self.a).status_code, 302)
            self.assertEqual(self.client.get(SAVED).status_code, 200)
        self.assertEqual(self.client.get(reverse("library_save", args=[self.a.pk])).status_code, 405)
        self.client.logout()
        self.assertEqual(self.client.get(SAVED).status_code, 302)

    def test_button_state_and_counter(self):
        self.client.force_login(self.student)
        page = self.client.get(CATALOG)
        self.assertContains(page, 'library-save" type="submit" aria-pressed="false"', count=2)
        self.save(self.a)
        page = self.client.get(CATALOG)
        self.assertContains(page, 'library-save is-saved" type="submit" aria-pressed="true"', count=1)
        self.assertContains(page, '<span class="library-count">1</span>', html=True)

    def test_empty_saved_page(self):
        self.client.force_login(self.student)
        self.assertContains(self.client.get(SAVED), "Әзірге ештеңе сақталмаған.")


class LanguageTests(Base):
    def test_kk_ru_en(self):
        self.item("Think Python", topic=Topic.PROGRAMMING, language="en")
        self.client.force_login(self.student)
        for code, topic, save, saved in (("kk", "Бағдарламалау", "Сақтау", "Сақталғандар"),
                                         ("ru", "Программирование", "Сохранить", "Сохранённые"),
                                         ("en", "Programming", "Save", "Saved")):
            self.client.cookies[settings.LANGUAGE_COOKIE_NAME] = code
            page = self.client.get(CATALOG)
            self.assertContains(page, topic)
            self.assertContains(page, save)
            self.assertContains(self.client.get(SAVED), saved)
