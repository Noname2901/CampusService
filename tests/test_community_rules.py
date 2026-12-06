"""5-кезең: «Қауымдастық ережелері» — чатқа бірінші кіргенде қабылдау, нұсқа және уақыт, серверлік тексеру."""
from unittest import mock

from django.conf import settings
from django.test import TestCase
from django.urls import reverse

from accounts.models import Role
from community import rules, services
from community.models import ChatMessage, FriendRequest, FriendStatus, MessageReport, RulesAcceptance

from .helpers import make_user

CHAT = "community_chat"
RULES = "community_rules"


def seen():
    """Формадағы жасырын өріс: студент көрген (ағымдағы) нұсқа."""
    return {"version": rules.RULES_VERSION}


def student(email, first="Аружан", last="Серікова"):
    return make_user(Role.STUDENT, email=email, first_name=first, last_name=last)


class FirstEntryTests(TestCase):
    def setUp(self):
        self.aru = student("aru@nur.example")
        self.client.force_login(self.aru)

    def test_first_entry_shows_the_rules(self):
        response = self.client.get(reverse(CHAT))
        self.assertRedirects(response, reverse(RULES))
        self.assertContains(self.client.get(reverse(RULES)), f'action="{reverse(RULES)}"')
        for text in ("Be respectful", "No spam", "No bullying", "No personal data of others", "Report a message"):
            self.client.cookies[settings.LANGUAGE_COOKIE_NAME] = "en"
            self.assertContains(self.client.get(reverse(RULES)), text)

    def test_rules_screen_in_three_languages(self):
        for lang, title, button in (
            ("kk", "Қауымдастық ережелері", "Ережелерді қабылдау"),
            ("ru", "Правила сообщества", "Принять правила"),
            ("en", "Community rules", "Accept the rules"),
        ):
            with self.subTest(lang=lang):
                self.client.cookies[settings.LANGUAGE_COOKIE_NAME] = lang
                page = self.client.get(reverse(RULES))
                self.assertContains(page, title)
                self.assertContains(page, button)

    def test_accepting_opens_the_chat_and_saves_version_and_time(self):
        ChatMessage.objects.create(author=student("dan@nur.example", "Данияр", "Ахметов"), text="Сәлем бәріне")
        response = self.client.post(reverse(RULES), seen(), follow=True)
        self.assertRedirects(response, reverse(CHAT))
        self.assertContains(response, "Сәлем бәріне")
        record = RulesAcceptance.objects.get(user=self.aru)
        self.assertEqual(record.version, rules.RULES_VERSION)
        self.assertIsNotNone(record.accepted_at)

    def test_next_entry_opens_the_chat_directly(self):
        self.client.post(reverse(RULES), seen())
        self.client.logout()
        self.client.force_login(self.aru)
        self.assertEqual(self.client.get(reverse(CHAT)).status_code, 200)
        # Ережелер беті қабылданған күйді көрсетеді, қайта қабылдау жазба қоспайды.
        page = self.client.get(reverse(RULES))
        self.assertContains(page, reverse(CHAT))
        self.assertNotContains(page, f'action="{reverse(RULES)}"')
        first = RulesAcceptance.objects.get(user=self.aru).accepted_at
        self.client.post(reverse(RULES), seen())
        self.assertEqual(RulesAcceptance.objects.filter(user=self.aru).count(), 1)
        self.assertEqual(RulesAcceptance.objects.get(user=self.aru).accepted_at, first)

    def test_sending_a_message_after_accepting(self):
        self.client.post(reverse(RULES), seen())
        response = self.client.post(reverse(CHAT), {"text": "Ережелерді оқыдым, сәлем!"})
        self.assertRedirects(response, reverse(CHAT) + "#chat-end", fetch_redirect_response=False)
        self.assertTrue(ChatMessage.objects.filter(author=self.aru, text="Ережелерді оқыдым, сәлем!").exists())


class ServerCheckTests(TestCase):
    """Ережелер қабылданбаса, оқу да, жазу да, шағым да сервер жағында жабық."""

    def setUp(self):
        self.aru = student("aru@nur.example")
        self.dan = student("dan@nur.example", "Данияр", "Ахметов")
        rules.accept(self.dan)
        self.message = services.post_message(self.dan, "Құпия емес хабар")
        self.client.force_login(self.aru)

    def test_reading_is_blocked(self):
        response = self.client.get(reverse(CHAT))
        self.assertRedirects(response, reverse(RULES))
        partial = self.client.get(reverse(CHAT) + "?partial=1")
        self.assertEqual(partial.status_code, 403)
        self.assertNotContains(partial, "Құпия емес хабар", status_code=403)

    def test_posting_is_blocked(self):
        response = self.client.post(reverse(CHAT), {"text": "Ережесіз хабар"})
        self.assertRedirects(response, reverse(RULES))
        self.assertFalse(ChatMessage.objects.filter(author=self.aru).exists())
        with self.assertRaises(services.RulesNotAccepted):
            services.post_message(self.aru, "Тікелей сервис арқылы")
        self.assertFalse(ChatMessage.objects.filter(author=self.aru).exists())

    def test_reporting_is_blocked(self):
        response = self.client.post(reverse("chat_report", args=[self.message.pk]), {"reason": "x"})
        self.assertRedirects(response, reverse(RULES))
        with self.assertRaises(services.RulesNotAccepted):
            services.report_message(self.message, self.aru)
        self.assertFalse(MessageReport.objects.exists())

    def test_existing_chat_user_sees_rules_on_next_entry(self):
        # Ережелерге дейін чатқа жазған студент (ескі хабарламасы бар), бірақ қабылдау жазбасы жоқ.
        old = ChatMessage.objects.create(author=self.aru, text="Ескі хабарлама")
        self.assertRedirects(self.client.get(reverse(CHAT)), reverse(RULES))
        self.client.post(reverse(RULES), seen())
        page = self.client.get(reverse(CHAT))
        self.assertContains(page, "Ескі хабарлама")  # тарих сақталған
        self.assertTrue(ChatMessage.objects.filter(pk=old.pk).exists())

    def test_new_rules_version_needs_new_acceptance(self):
        rules.accept(self.aru)
        self.assertEqual(self.client.get(reverse(CHAT)).status_code, 200)
        with mock.patch.object(rules, "RULES_VERSION", rules.RULES_VERSION + 1):
            self.assertRedirects(self.client.get(reverse(CHAT)), reverse(RULES))
            self.client.post(reverse(RULES), seen())
            self.assertEqual(self.client.get(reverse(CHAT)).status_code, 200)
        versions = sorted(RulesAcceptance.objects.filter(user=self.aru).values_list("version", flat=True))
        self.assertEqual(versions, [rules.RULES_VERSION, rules.RULES_VERSION + 1])

    def test_rules_updated_while_page_was_open(self):
        self.client.cookies[settings.LANGUAGE_COOKIE_NAME] = "en"
        # Студент бетті v1 кезінде ашты: формада version=1.
        page = self.client.get(reverse(RULES))
        self.assertContains(page, f'name="version" value="{rules.RULES_VERSION}"')
        old = rules.RULES_VERSION
        with mock.patch.object(rules, "RULES_VERSION", old + 1):
            # «Қабылдау» басылғанда v2 әрекет етеді: қабылдау жазылмайды, v2 көрсетіледі.
            response = self.client.post(reverse(RULES), {"version": old})
            self.assertEqual(response.status_code, 409)
            self.assertContains(response, f'name="version" value="{old + 1}"', status_code=409)
            self.assertContains(response, f"Rules version {old + 1}.", status_code=409)
            self.assertContains(response, "The community rules have been updated", status_code=409)
            self.assertFalse(RulesAcceptance.objects.filter(user=self.aru).exists())
            self.assertRedirects(self.client.get(reverse(CHAT)), reverse(RULES))
            # Жаңа нұсқаны қайта растау → чат ашылады, v2 жазылады.
            self.assertRedirects(self.client.post(reverse(RULES), {"version": old + 1}), reverse(CHAT))
            self.assertEqual(self.client.get(reverse(CHAT)).status_code, 200)
        self.assertEqual(list(RulesAcceptance.objects.filter(user=self.aru).values_list("version", flat=True)), [old + 1])

    def test_missing_or_bad_version_is_not_accepted(self):
        for data in ({}, {"version": ""}, {"version": "abc"}, {"version": rules.RULES_VERSION + 5}):
            with self.subTest(data=data):
                self.assertEqual(self.client.post(reverse(RULES), data).status_code, 409)
        self.assertFalse(RulesAcceptance.objects.filter(user=self.aru).exists())

    def test_only_students_see_the_rules_page(self):
        for role in (Role.TEACHER, Role.IT_SPECIALIST, Role.ADMIN):
            with self.subTest(role=role):
                self.client.force_login(make_user(role))
                self.assertEqual(self.client.get(reverse(RULES)).status_code, 403)
                self.assertEqual(self.client.post(reverse(RULES)).status_code, 403)
        self.client.logout()
        self.assertIn(reverse("login"), self.client.get(reverse(RULES))["Location"])
        self.assertFalse(RulesAcceptance.objects.exclude(user=self.dan).exists())


class KeptFeaturesTests(TestCase):
    """Достық, профильдер және әкімші модерациясы ережелерге тәуелді емес."""

    def setUp(self):
        self.aru = student("aru@nur.example")
        self.dan = student("dan@nur.example", "Данияр", "Ахметов")
        rules.accept(self.dan)
        self.message = services.post_message(self.dan, "Дөрекі хабар")

    def test_friends_and_profiles_work_without_rules(self):
        self.client.force_login(self.aru)
        self.assertEqual(self.client.get(reverse("student_list")).status_code, 200)
        self.assertEqual(self.client.get(reverse("student_profile", args=[self.dan.pk])).status_code, 200)
        self.assertEqual(self.client.get(reverse("my_profile")).status_code, 200)
        self.client.post(reverse("friend_request_send", args=[self.dan.pk]))
        request = FriendRequest.objects.get(from_user=self.aru, to_user=self.dan)
        self.assertEqual(request.status, FriendStatus.PENDING)

    def test_admin_moderation_without_accepting_rules(self):
        admin = make_user(Role.ADMIN)
        self.client.force_login(admin)
        self.assertEqual(self.client.get(reverse("chat_moderation")).status_code, 200)
        self.client.post(reverse("chat_hide", args=[self.message.pk]))
        self.message.refresh_from_db()
        self.assertTrue(self.message.is_hidden)
        self.client.post(reverse("chat_restore", args=[self.message.pk]))
        self.message.refresh_from_db()
        self.assertFalse(self.message.is_hidden)
        self.assertFalse(RulesAcceptance.objects.filter(user=admin).exists())
