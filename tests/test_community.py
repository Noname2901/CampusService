"""7-кезең: студенттер қауымдастығы — ортақ чат және достар (product-plan.md, 4.4)."""
import threading

from django.conf import settings
from django.db import IntegrityError, connection, transaction
from django.test import TestCase, TransactionTestCase
from django.urls import reverse
from django.utils import timezone

from accounts.models import Role
from community import rules, services
from community.models import ChatMessage, FriendRequest, FriendStatus, MessageReport, ModerationLog
from community.services import FriendshipError

from .helpers import make_user


def student(email, first, last):
    return make_user(Role.STUDENT, email=email, first_name=first, last_name=last)


class Base(TestCase):
    def setUp(self):
        self.aru = student("aru@nur.example", "Аружан", "Серікова")
        self.dan = student("dan@nur.example", "Данияр", "Ахметов")
        # 5-кезең: чатты қолданатын студенттер ережелерді қабылдаған (тексеру — test_community_rules.py).
        rules.accept(self.aru)
        rules.accept(self.dan)


class ChatAccessTests(Base):
    def test_anonymous_cannot_read_or_write(self):
        ChatMessage.objects.create(author=self.aru, text="Сәлем")
        for method in ("get", "post"):
            response = getattr(self.client, method)(reverse("community_chat"), {"text": "x"})
            self.assertEqual(response.status_code, 302)
            self.assertIn(reverse("login"), response["Location"])
        self.assertEqual(ChatMessage.objects.count(), 1)

    def test_only_students_use_the_chat(self):
        for role in (Role.TEACHER, Role.IT_SPECIALIST, Role.ADMIN):
            with self.subTest(role=role):
                self.client.force_login(make_user(role))
                self.assertEqual(self.client.get(reverse("community_chat")).status_code, 403)
                self.assertEqual(self.client.post(reverse("community_chat"), {"text": "x"}).status_code, 403)
        self.assertFalse(ChatMessage.objects.exists())

    def test_two_students_who_are_not_friends_exchange_messages(self):
        self.assertEqual(services.relation(self.aru, self.dan), (None, None))
        self.client.force_login(self.aru)
        response = self.client.post(reverse("community_chat"), {"text": "Сәлем, кім C-101-де?"})
        self.assertRedirects(response, reverse("community_chat") + "#chat-end", fetch_redirect_response=False)

        self.client.force_login(self.dan)
        self.client.post(reverse("community_chat"), {"text": "Мен, PC-07 істемейді"})
        page = self.client.get(reverse("community_chat"))
        self.assertContains(page, "Сәлем, кім C-101-де?")
        self.assertContains(page, "Аружан Серікова")
        self.assertContains(page, "Мен, PC-07 істемейді")
        message = ChatMessage.objects.get(author=self.aru)
        self.assertContains(page, timezone.localtime(message.created_at).strftime("%d.%m %H:%M"))
        # Басқа студенттің email-і чатта көрсетілмейді (өз email-і тек профиль мәзірінде).
        self.assertNotContains(page, "aru@nur.example")

        self.client.force_login(self.aru)
        page = self.client.get(reverse("community_chat"))
        self.assertContains(page, "Данияр Ахметов")
        self.assertNotContains(page, "dan@nur.example")

    def test_partial_refresh_is_protected_too(self):
        self.assertEqual(self.client.get(reverse("community_chat") + "?partial=1").status_code, 302)
        self.client.force_login(self.aru)
        ChatMessage.objects.create(author=self.dan, text="Жаңа хабар")
        response = self.client.get(reverse("community_chat") + "?partial=1")
        self.assertContains(response, "Жаңа хабар")
        self.assertNotContains(response, "<html")

    def test_empty_and_too_long_messages_are_rejected(self):
        self.client.force_login(self.aru)
        self.assertEqual(self.client.post(reverse("community_chat"), {"text": "   "}).status_code, 400)
        self.assertEqual(self.client.post(reverse("community_chat"), {"text": "x" * 1001}).status_code, 400)
        self.assertFalse(ChatMessage.objects.exists())

    def test_name_without_email_fallback(self):
        nameless = make_user(Role.STUDENT, email="nameless@nur.example", first_name="", last_name="")
        ChatMessage.objects.create(author=nameless, text="Аты жоқ")
        self.client.force_login(self.aru)
        page = self.client.get(reverse("community_chat"))
        self.assertNotContains(page, "nameless@nur.example")

    def test_chat_in_three_languages(self):
        self.client.force_login(self.aru)
        for lang, title in (("kk", "Студенттер чаты"), ("ru", "Студенческий чат"), ("en", "Student chat")):
            with self.subTest(lang=lang):
                self.client.cookies[settings.LANGUAGE_COOKIE_NAME] = lang
                self.assertContains(self.client.get(reverse("community_chat")), title)


class ReportAndHideTests(Base):
    def setUp(self):
        super().setUp()
        self.admin = make_user(Role.ADMIN)
        self.message = ChatMessage.objects.create(author=self.dan, text="Дөрекі хабар")

    def test_student_reports_once(self):
        self.client.force_login(self.aru)
        url = reverse("chat_report", args=[self.message.pk])
        self.client.post(url, {"reason": "Спам"})
        self.client.post(url, {"reason": "Тағы"})
        report = MessageReport.objects.get()
        self.assertEqual((report.reporter, report.reason), (self.aru, "Спам"))
        self.assertContains(self.client.get(reverse("community_chat")), "Сіз бұл хабарламаға шағымдандыңыз.")

    def test_cannot_report_own_message(self):
        self.client.force_login(self.dan)
        self.client.post(reverse("chat_report", args=[self.message.pk]))
        self.assertFalse(MessageReport.objects.exists())

    def test_non_students_cannot_report(self):
        self.client.force_login(make_user(Role.TEACHER))
        self.assertEqual(self.client.post(reverse("chat_report", args=[self.message.pk])).status_code, 403)

    def test_admin_hides_and_restores_with_audit(self):
        services.report_message(self.message, self.aru, "Спам")
        self.client.force_login(self.admin)
        page = self.client.get(reverse("chat_moderation"))
        self.assertContains(page, "Дөрекі хабар")
        self.assertContains(page, "Спам")

        self.client.post(reverse("chat_hide", args=[self.message.pk]))
        self.message.refresh_from_db()
        self.assertTrue(self.message.is_hidden)
        self.assertEqual(self.message.hidden_by, self.admin)
        self.client.post(reverse("chat_restore", args=[self.message.pk]))
        self.message.refresh_from_db()
        self.assertFalse(self.message.is_hidden)
        self.assertEqual(
            list(ModerationLog.objects.order_by("id").values_list("action", "actor", "message")),
            [("hide", self.admin.pk, self.message.pk), ("restore", self.admin.pk, self.message.pk)],
        )

    def test_hidden_message_text_is_not_shown_to_students(self):
        services.set_hidden(self.message, self.admin, True)
        self.client.force_login(self.aru)
        page = self.client.get(reverse("community_chat"))
        self.assertNotContains(page, "Дөрекі хабар")
        self.assertContains(page, "Хабарламаны әкімші жасырды.")

    def test_only_admin_can_hide(self):
        for user in (self.aru, make_user(Role.IT_SPECIALIST), make_user(Role.TEACHER)):
            with self.subTest(user=user.email):
                self.client.force_login(user)
                self.assertEqual(self.client.post(reverse("chat_hide", args=[self.message.pk])).status_code, 403)
                self.assertEqual(self.client.get(reverse("chat_moderation")).status_code, 403)
        self.message.refresh_from_db()
        self.assertFalse(self.message.is_hidden)
        self.assertFalse(ModerationLog.objects.exists())


class FriendTests(Base):
    def send(self, user, other):
        self.client.force_login(user)
        return self.client.post(reverse("friend_request_send", args=[other.pk]))

    def test_request_and_accept(self):
        self.send(self.aru, self.dan)
        request = FriendRequest.objects.get()
        self.assertEqual((request.from_user, request.to_user, request.status), (self.aru, self.dan, FriendStatus.PENDING))
        self.assertContains(self.client.get(reverse("student_profile", args=[self.dan.pk])), "Сұрау жіберілді")

        self.client.force_login(self.dan)
        profile = self.client.get(reverse("my_profile"))
        self.assertContains(profile, "Аружан Серікова")
        self.client.post(reverse("friend_request_respond", args=[request.pk, "accept"]))
        request.refresh_from_db()
        self.assertEqual(request.status, FriendStatus.ACCEPTED)
        self.assertEqual(list(services.friends_of(self.dan)), [self.aru])
        self.assertEqual(list(services.friends_of(self.aru)), [self.dan])
        self.assertContains(self.client.get(reverse("student_profile", args=[self.aru.pk])), "Сіздер доссыздар.")

    def test_request_and_decline(self):
        self.send(self.aru, self.dan)
        request = FriendRequest.objects.get()
        self.client.force_login(self.dan)
        self.client.post(reverse("friend_request_respond", args=[request.pk, "decline"]))
        request.refresh_from_db()
        self.assertEqual(request.status, FriendStatus.DECLINED)
        self.assertEqual(list(services.friends_of(self.dan)), [])
        # Қабылданбағаннан кейін жаңа сұрау жіберуге болады.
        self.send(self.aru, self.dan)
        self.assertEqual(FriendRequest.objects.filter(status=FriendStatus.PENDING).count(), 1)

    def test_only_recipient_answers(self):
        self.send(self.aru, self.dan)
        request = FriendRequest.objects.get()
        for user in (self.aru, student("third@nur.example", "Үшінші", "Студент")):
            self.client.force_login(user)
            response = self.client.post(reverse("friend_request_respond", args=[request.pk, "accept"]))
            self.assertEqual(response.status_code, 404)
        request.refresh_from_db()
        self.assertEqual(request.status, FriendStatus.PENDING)

    def test_answered_request_cannot_be_answered_again(self):
        self.send(self.aru, self.dan)
        request = FriendRequest.objects.get()
        services.respond(request, self.dan, accept=False)
        with self.assertRaises(FriendshipError):
            services.respond(request, self.dan, accept=True)

    def test_no_request_to_self(self):
        with self.assertRaises(FriendshipError):
            services.send_friend_request(self.aru, self.aru)
        self.send(self.aru, self.aru)
        self.assertFalse(FriendRequest.objects.exists())
        with self.assertRaises(IntegrityError), transaction.atomic():
            FriendRequest.objects.create(from_user=self.aru, to_user=self.aru)

    def test_no_duplicate_or_counter_request(self):
        self.send(self.aru, self.dan)
        self.send(self.aru, self.dan)  # қайталау
        self.send(self.dan, self.aru)  # қарсы сұрау
        self.assertEqual(FriendRequest.objects.count(), 1)
        with self.assertRaises(FriendshipError):
            services.send_friend_request(self.dan, self.aru)

    def test_database_blocks_counter_request(self):
        FriendRequest.objects.create(from_user=self.aru, to_user=self.dan)
        with self.assertRaises(IntegrityError), transaction.atomic():
            FriendRequest.objects.create(from_user=self.dan, to_user=self.aru)

    def test_no_request_between_friends(self):
        request = services.send_friend_request(self.aru, self.dan)
        services.respond(request, self.dan, accept=True)
        with self.assertRaises(FriendshipError):
            services.send_friend_request(self.dan, self.aru)

    def test_profiles_are_for_students_only(self):
        teacher = make_user(Role.TEACHER)
        self.client.force_login(self.aru)
        self.assertEqual(self.client.get(reverse("student_profile", args=[teacher.pk])).status_code, 404)
        self.assertEqual(self.client.post(reverse("friend_request_send", args=[teacher.pk])).status_code, 404)
        self.client.force_login(teacher)
        self.assertEqual(self.client.get(reverse("student_profile", args=[self.aru.pk])).status_code, 403)
        self.client.logout()
        self.assertEqual(self.client.get(reverse("student_profile", args=[self.aru.pk])).status_code, 302)

    def test_profile_and_list_hide_email(self):
        self.client.force_login(self.aru)
        for url in (reverse("student_profile", args=[self.dan.pk]), reverse("student_list") + "?q=Дан"):
            response = self.client.get(url)
            self.assertContains(response, "Данияр Ахметов")
            self.assertNotContains(response, "dan@nur.example")

    def test_incoming_count_in_menu(self):
        self.send(self.aru, self.dan)
        self.client.force_login(self.dan)
        self.assertContains(self.client.get(reverse("dashboard")), 'title="Достыққа кіріс сұраулар">1<')


class ParallelFriendRequestTests(TransactionTestCase):
    """Екі студент бір уақытта бір-біріне сұрау жіберсе, тек біреуі сақталады."""

    def test_simultaneous_counter_requests(self):
        aru = student("aru@nur.example", "Аружан", "Серікова")
        dan = student("dan@nur.example", "Данияр", "Ахметов")
        barrier = threading.Barrier(2)
        outcomes = []

        def run(a, b):
            try:
                barrier.wait()
                services.send_friend_request(a, b)
                outcomes.append("ok")
            except FriendshipError:
                outcomes.append("rejected")
            finally:
                connection.close()

        threads = [threading.Thread(target=run, args=pair) for pair in ((aru, dan), (dan, aru))]
        for thread in threads:
            thread.start()
        for thread in threads:
            thread.join()
        self.assertEqual(sorted(outcomes), ["ok", "rejected"])
        self.assertEqual(FriendRequest.objects.count(), 1)
