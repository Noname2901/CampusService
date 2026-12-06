"""Профиль: аты-жөні, никнейм (NFKC + casefold, PostgreSQL бірегейлігі), аватар."""
import io
import shutil
import tempfile
import threading

from django.conf import settings
from django.contrib.auth import get_user_model
from django.core.files.uploadedfile import SimpleUploadedFile
from django.db import IntegrityError, connection, transaction
from django.test import TestCase, TransactionTestCase, override_settings
from django.urls import reverse
from PIL import Image

from accounts.models import Profile, Role
from accounts.profile import nickname_key
from accounts.services import NicknameTaken, update_profile
from community import rules as community_rules
from community.models import ChatMessage

from .helpers import PASSWORD, make_user

MEDIA = tempfile.mkdtemp(prefix="campus-test-media-")
AVATAR_STORAGES = {
    **settings.STORAGES,
    "avatars": {"BACKEND": "django.core.files.storage.FileSystemStorage", "OPTIONS": {"location": MEDIA}},
}


def image_file(fmt="PNG", size=(200, 160), name=None, color=(31, 79, 216)):
    buffer = io.BytesIO()
    Image.new("RGB", size, color).save(buffer, fmt)
    ext = {"JPEG": "jpg", "PNG": "png", "WEBP": "webp", "GIF": "gif", "BMP": "bmp"}[fmt]
    return SimpleUploadedFile(name or f"photo.{ext}", buffer.getvalue(), content_type=f"image/{ext}")


def tearDownModule():
    shutil.rmtree(MEDIA, ignore_errors=True)


class NicknameKeyTests(TestCase):
    def test_nfkc_and_casefold(self):
        self.assertEqual(nickname_key("Nur_07"), nickname_key("nur_07"))
        self.assertEqual(nickname_key("ＮＵＲ_07"), "nur_07")  # толық енді әріптер (NFKC)
        self.assertEqual(nickname_key("Әйгерім"), nickname_key("әЙГЕРІМ"))
        self.assertIsNone(nickname_key(""))
        self.assertIsNone(nickname_key("   "))


class ProfileEditTests(TestCase):
    def setUp(self):
        self.user = make_user(Role.STUDENT, email="aru@nur.example", first_name="Аружан", last_name="Серікова")
        self.other = make_user(Role.STUDENT, email="dan@nur.example", first_name="Данияр", last_name="Ахметов")
        community_rules.accept(self.user)
        community_rules.accept(self.other)
        self.client.force_login(self.user)

    def save(self, **data):
        payload = {"first_name": "Аружан", "last_name": "Серікова", "nickname": ""}
        payload.update(data)
        return self.client.post(reverse("profile_edit"), payload)

    def test_menu_has_edit_profile_for_every_role(self):
        for role in Role.values:
            with self.subTest(role=role):
                self.client.force_login(make_user(role, email=f"menu-{role}@nur.example"))
                response = self.client.get(reverse("dashboard"))
                self.assertContains(response, reverse("profile_edit"))
                self.assertEqual(self.client.get(reverse("profile_edit")).status_code, 200)

    def test_anonymous_cannot_edit(self):
        self.client.logout()
        for url in (reverse("profile_edit"), reverse("avatar_delete")):
            response = self.client.post(url, {"first_name": "X", "last_name": "Y"})
            self.assertEqual(response.status_code, 302)
            self.assertIn(reverse("login"), response["Location"])

    def test_user_edits_only_own_profile(self):
        # Бөтен пайдаланушының id-сі жіберілсе де, тек өз профилі өзгереді.
        response = self.save(first_name="Әйгерім", last_name="Бекова", nickname="aigerim", user_id=self.other.pk, id=self.other.pk)
        self.assertRedirects(response, reverse("profile_edit"))
        self.user.refresh_from_db()
        self.other.refresh_from_db()
        self.assertEqual((self.user.first_name, self.user.last_name, self.user.profile.nickname), ("Әйгерім", "Бекова", "aigerim"))
        self.assertEqual((self.other.first_name, self.other.profile.nickname), ("Данияр", ""))

    def test_email_role_and_login_are_kept(self):
        self.save(first_name="Әйгерім", nickname="aigerim")
        self.user.refresh_from_db()
        self.assertEqual((self.user.email, self.user.username, self.user.profile.role), ("aru@nur.example", "aru@nur.example", Role.STUDENT))
        self.client.logout()
        self.assertTrue(self.client.login(username="aru@nur.example", password=PASSWORD))

    def test_names_are_required(self):
        response = self.save(first_name=" ", last_name="")
        self.assertEqual(response.status_code, 400)
        self.user.refresh_from_db()
        self.assertEqual(self.user.first_name, "Аружан")

    def test_nickname_differs_only_in_case(self):
        self.client.force_login(self.other)
        self.save(first_name="Данияр", last_name="Ахметов", nickname="Nur_07")
        self.client.force_login(self.user)
        for taken in ("nur_07", "NUR_07", "ＮＵＲ_07"):
            with self.subTest(taken=taken):
                response = self.save(nickname=taken)
                self.assertEqual(response.status_code, 400)
                self.assertContains(response, "Бұл никнейм бос емес. Басқасын таңдаңыз.", status_code=400)
        self.assertEqual(Profile.objects.filter(nickname_key="nur_07").count(), 1)

    def test_own_nickname_can_change_case(self):
        self.save(nickname="nur_07")
        self.assertRedirects(self.save(nickname="Nur_07"), reverse("profile_edit"))
        self.assertEqual(Profile.objects.get(user=self.user).nickname, "Nur_07")

    def test_allowed_and_rejected_characters(self):
        for good in ("Әйгерім_2006", "Даня", "nur_07", "Қуаныш"):
            with self.subTest(good=good):
                self.assertRedirects(self.save(nickname=good), reverse("profile_edit"))
        for bad in ("no", "nur-07", "nur 07", "nur.07", "Nur😀", "a" * 33, "Nurдан"):
            with self.subTest(bad=bad):
                self.assertEqual(self.save(nickname=bad).status_code, 400)

    def test_many_users_can_have_empty_nickname(self):
        self.save(nickname="")
        self.client.force_login(self.other)
        self.assertRedirects(self.save(first_name="Данияр", last_name="Ахметов", nickname=""), reverse("profile_edit"))
        self.assertEqual(Profile.objects.filter(nickname="", nickname_key__isnull=True).count(), Profile.objects.count())

    def test_database_blocks_same_key(self):
        Profile.objects.filter(user=self.other).update(nickname="Nur_07", nickname_key="nur_07")
        with self.assertRaises(IntegrityError), transaction.atomic():
            Profile.objects.filter(user=self.user).update(nickname="nur_07", nickname_key="nur_07")

    def test_conflict_after_validation_shows_error(self):
        """Тексеруден кейін біреу сол никнеймді сақтап үлгерсе — 500 емес, түсінікті қате."""
        from accounts import views

        original = views.update_profile

        def racing(user, *args):
            Profile.objects.filter(user=self.other).update(nickname="Nur_07", nickname_key="nur_07")
            return original(user, *args)

        views.update_profile = racing
        try:
            response = self.save(nickname="nur_07")
        finally:
            views.update_profile = original
        self.assertContains(response, "Бұл никнейм бос емес", status_code=400)

    def test_nickname_shown_in_chat_list_and_profile_email_hidden(self):
        self.save(nickname="Aru_07")
        ChatMessage.objects.create(author=self.user, text="Сәлем")
        self.client.force_login(self.other)
        for url in (
            reverse("community_chat"),
            reverse("student_list"),
            reverse("student_profile", args=[self.user.pk]),
        ):
            with self.subTest(url=url):
                response = self.client.get(url)
                self.assertContains(response, "Aru_07")
                self.assertNotContains(response, "aru@nur.example")

    def test_name_shown_when_nickname_empty(self):
        ChatMessage.objects.create(author=self.user, text="Сәлем")
        self.client.force_login(self.other)
        self.assertContains(self.client.get(reverse("community_chat")), "Аружан Серікова")

    def test_search_by_nickname_ignores_case(self):
        self.save(nickname="Aru_07")
        self.client.force_login(self.other)
        for query in ("aru_07", "ARU", "ару"):
            with self.subTest(query=query):
                response = self.client.get(reverse("student_list"), {"q": query})
                if query == "ару":
                    self.assertContains(response, "Aru_07")  # аты бойынша («Аружан»)
                else:
                    self.assertContains(response, "Aru_07")


@override_settings(STORAGES=AVATAR_STORAGES, AVATARS_ENABLED=True)
class AvatarTests(TestCase):
    def setUp(self):
        self.user = make_user(Role.STUDENT, email="aru@nur.example", first_name="Аружан", last_name="Серікова")
        self.other = make_user(Role.STUDENT, email="dan@nur.example", first_name="Данияр", last_name="Ахметов")
        community_rules.accept(self.user)
        community_rules.accept(self.other)
        self.client.force_login(self.user)

    def upload(self, file):
        with self.captureOnCommitCallbacks(execute=True):
            return self.client.post(reverse("avatar_upload"), {"avatar": file})

    def profile(self):
        return Profile.objects.get(user=self.user)

    def test_upload_jpeg_png_webp(self):
        for fmt in ("JPEG", "PNG", "WEBP"):
            with self.subTest(fmt=fmt):
                self.assertRedirects(self.upload(image_file(fmt)), reverse("profile_edit"))
                stored = self.profile().avatar
                self.assertTrue(stored.name.startswith(f"{self.user.pk}/") and stored.name.endswith(".webp"))
                with stored.open("rb") as handle, Image.open(handle) as image:
                    self.assertEqual((image.format, image.size), ("WEBP", (512, 512)))

    def test_replace_deletes_old_file_and_delete_shows_initials(self):
        self.upload(image_file("PNG"))
        first = self.profile().avatar.name
        storage = self.profile().avatar.storage
        self.upload(image_file("JPEG", color=(200, 30, 30)))
        second = self.profile().avatar.name
        self.assertNotEqual(first, second)
        self.assertFalse(storage.exists(first))
        self.assertTrue(storage.exists(second))

        with self.captureOnCommitCallbacks(execute=True):
            self.assertRedirects(self.client.post(reverse("avatar_delete")), reverse("profile_edit"))
        self.assertFalse(self.profile().avatar)
        self.assertFalse(storage.exists(second))
        page = self.client.get(reverse("profile_edit"))
        self.assertContains(page, ">АС</span>")
        self.assertNotContains(page, reverse("avatar", args=[self.user.pk]))

    def test_rejects_wrong_content_type_and_size(self):
        cases = {
            "fake.png": SimpleUploadedFile("fake.png", b"<?php echo 1; ?>", content_type="image/png"),
            "text.jpg": SimpleUploadedFile("text.jpg", b"GIF89a not really", content_type="image/jpeg"),
            "anim.gif": image_file("GIF"),
            "bitmap.bmp": image_file("BMP"),
            "huge.png": image_file("PNG", size=(4097, 100)),
            "tiny.png": image_file("PNG", size=(40, 40)),
            "big.png": SimpleUploadedFile("big.png", b"\x89PNG" + b"0" * (5 * 1024 * 1024), content_type="image/png"),
        }
        for name, file in cases.items():
            with self.subTest(name=name):
                response = self.upload(file)
                self.assertEqual(response.status_code, 400)
                self.assertContains(response, 'class="field-error"', status_code=400)
                self.assertFalse(self.profile().avatar)

    def test_change_photo_button_with_preview_hooks(self):
        page = self.client.get(reverse("profile_edit"))
        # Стандартты өріс жасырылған, оның орнына «Суретті өзгерту» батырмасы (label).
        self.assertContains(page, 'class="visually-hidden avatar-input" type="file" name="avatar" id="id_avatar"')
        self.assertContains(page, 'class="btn btn-secondary avatar-pick" for="id_avatar"')
        self.assertContains(page, "Суретті өзгерту")
        self.assertContains(page, "data-avatar-preview")
        self.assertContains(page, "JPEG, PNG не WebP · 5 МБ дейін")
        response = self.upload(image_file("GIF"))
        self.assertContains(response, 'id="id_avatar_error"', status_code=400)
        self.assertContains(response, 'aria-invalid="true"', status_code=400)

    def test_avatar_shown_to_signed_in_users_only(self):
        self.upload(image_file("PNG"))
        url = reverse("avatar", args=[self.user.pk])
        self.client.force_login(self.other)
        response = self.client.get(url)
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response["Content-Type"], "image/webp")
        self.assertEqual(response["X-Content-Type-Options"], "nosniff")
        ChatMessage.objects.create(author=self.user, text="Сәлем")
        self.assertContains(self.client.get(reverse("community_chat")), url + "?v=")
        self.client.logout()
        self.assertEqual(self.client.get(url).status_code, 302)
        self.client.force_login(self.other)
        self.assertEqual(self.client.get(reverse("avatar", args=[self.other.pk])).status_code, 404)

    def test_cannot_change_another_users_avatar(self):
        self.client.force_login(self.other)
        self.upload(image_file("PNG"))
        self.client.force_login(self.user)
        with self.captureOnCommitCallbacks(execute=True):
            self.client.post(reverse("avatar_delete"), {"user_id": self.other.pk})
        self.assertTrue(Profile.objects.get(user=self.other).avatar)

    @override_settings(AVATARS_ENABLED=False)
    def test_upload_disabled_without_storage(self):
        self.assertEqual(self.upload(image_file("PNG")).status_code, 403)
        self.assertContains(self.client.get(reverse("profile_edit")), "Аватар жүктеу бұл серверде әлі бапталмаған.")


class OldAccountTests(TestCase):
    def test_account_from_before_the_migration(self):
        """Миграцияға дейінгі аккаунт: профилі жоқ не бос өрістермен — бірден жұмыс істейді."""
        User = get_user_model()
        old = User.objects.create_user(username="old@nur.example", email="old@nur.example", password=PASSWORD,
                                       first_name="Ескі", last_name="Аккаунт")
        Profile.objects.filter(user=old).delete()  # ескі деректер: профиль жолы жоқ
        self.assertTrue(self.client.login(username="old@nur.example", password=PASSWORD))
        self.assertEqual(self.client.get(reverse("dashboard")).status_code, 200)
        profile = Profile.objects.get(user=old)
        self.assertEqual((profile.role, profile.nickname, profile.nickname_key, bool(profile.avatar)), (Role.STUDENT, "", None, False))

        ChatMessage.objects.create(author=old, text="Мен бұрыннан бармын")
        # 5-кезең: бұрынғы чат қолданушысы келесі кіргенде алдымен ережелерді қабылдайды.
        self.assertRedirects(self.client.get(reverse("community_chat")), reverse("community_rules"))
        self.client.post(reverse("community_rules"), {"version": community_rules.RULES_VERSION})
        self.assertContains(self.client.get(reverse("community_chat")), "Ескі Аккаунт")
        self.assertContains(self.client.get(reverse("profile_edit")), 'value="Ескі"')
        self.assertRedirects(
            self.client.post(reverse("profile_edit"), {"first_name": "Ескі", "last_name": "Аккаунт", "nickname": "old_one"}),
            reverse("profile_edit"),
        )


class ParallelNicknameTests(TransactionTestCase):
    def test_simultaneous_saves_of_one_nickname(self):
        a = make_user(Role.STUDENT, email="a@nur.example", first_name="А", last_name="А")
        b = make_user(Role.STUDENT, email="b@nur.example", first_name="Б", last_name="Б")
        barrier = threading.Barrier(2)
        outcomes = []

        def run(user, nick):
            try:
                barrier.wait()
                update_profile(user, user.first_name, user.last_name, nick)
                outcomes.append("ok")
            except NicknameTaken:
                outcomes.append("taken")
            finally:
                connection.close()

        threads = [threading.Thread(target=run, args=(a, "Nur_07")), threading.Thread(target=run, args=(b, "nur_07"))]
        for thread in threads:
            thread.start()
        for thread in threads:
            thread.join()
        self.assertEqual(sorted(outcomes), ["ok", "taken"])
        self.assertEqual(Profile.objects.filter(nickname_key="nur_07").count(), 1)
