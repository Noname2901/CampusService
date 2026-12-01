"""2-кезең: төрт рөлдің және кірмеген пайдаланушының құқықтар матрицасы (NFR-05).

Әр бет пен әрекет үшін оң және теріс жағдайлар тексеріледі.
"""
from django.test import TestCase
from django.urls import reverse

from accounts.models import Role, RoleChange
from campus.models import Building, Room

from .helpers import make_all_roles, make_user

ANON = "anonymous"
ALL = [ANON, *Role.values]
LOGIN = "login"
ADMIN_LOGIN = "admin_login"
FORBIDDEN = 403
OK = 200


class PermissionMatrixTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.users = make_all_roles()
        cls.room = Room.objects.get(building__code="A", number="101")

    def client_for(self, who):
        self.client.logout()
        if who != ANON:
            self.client.force_login(self.users[who])
        return self.client

    def check(self, url, expected, method="get", data=None):
        for who in ALL:
            with self.subTest(url=url, who=who, method=method):
                client = self.client_for(who)
                response = getattr(client, method)(url, data or {})
                want = expected[who]
                if want == LOGIN:
                    self.assertEqual(response.status_code, 302)
                    self.assertTrue(response["Location"].startswith(reverse("login")))
                elif want == ADMIN_LOGIN:
                    self.assertEqual(response.status_code, 302)
                    self.assertTrue(response["Location"].startswith(reverse("admin:login")))
                else:
                    self.assertEqual(response.status_code, want)

    def test_home_is_public(self):
        self.check(reverse("home"), {who: OK for who in ALL})

    def test_cabinet_and_classrooms_require_login_for_every_role(self):
        expected = {ANON: LOGIN, **{role: OK for role in Role.values}}
        for url in (
            reverse("dashboard"),
            reverse("room_picker"),
            reverse("room_detail", args=[self.room.pk]),
        ):
            self.check(url, expected)

    def test_users_page_is_admin_only(self):
        expected = {
            ANON: LOGIN,
            Role.STUDENT: FORBIDDEN,
            Role.TEACHER: FORBIDDEN,
            Role.IT_SPECIALIST: FORBIDDEN,
            Role.ADMIN: OK,
        }
        self.check(reverse("user_list"), expected)

    def test_role_change_is_admin_only(self):
        target = make_user(email="target@nur.example")
        url = reverse("change_role", args=[target.pk])
        expected = {
            ANON: LOGIN,
            Role.STUDENT: FORBIDDEN,
            Role.TEACHER: FORBIDDEN,
            Role.IT_SPECIALIST: FORBIDDEN,
            Role.ADMIN: 302,
        }
        for who in ALL:
            with self.subTest(who=who):
                target.profile.role = Role.STUDENT
                target.profile.save()
                client = self.client_for(who)
                response = client.post(url, {"role": Role.IT_SPECIALIST})
                target.profile.refresh_from_db()
                if expected[who] == LOGIN:
                    self.assertTrue(response["Location"].startswith(reverse("login")))
                else:
                    self.assertEqual(response.status_code, expected[who])
                if who == Role.ADMIN:
                    self.assertEqual(target.profile.role, Role.IT_SPECIALIST)
                else:
                    self.assertEqual(target.profile.role, Role.STUDENT)
        self.assertEqual(RoleChange.objects.filter(user=target).count(), 1)

    def test_django_admin_is_open_to_administrators_only(self):
        expected = {
            ANON: ADMIN_LOGIN,
            Role.STUDENT: ADMIN_LOGIN,
            Role.TEACHER: ADMIN_LOGIN,
            Role.IT_SPECIALIST: ADMIN_LOGIN,
            Role.ADMIN: OK,
        }
        self.check(reverse("admin:index"), expected)
        self.check(reverse("admin:campus_building_changelist"), expected)

    def test_administrator_manages_directories_but_not_accounts_in_django_admin(self):
        client = self.client_for(Role.ADMIN)

        for name in (
            "admin:campus_building_add",
            "admin:campus_room_add",
            "admin:campus_equipment_add",
            "admin:campus_issuecategory_add",
            "admin:accounts_rolechange_changelist",
        ):
            with self.subTest(name=name):
                self.assertEqual(client.get(reverse(name)).status_code, OK)

        # Пайдаланушылар мен рөлдерді admin арқылы өзгертуге болмайды: тек «Пайдаланушылар» беті (аудитпен).
        self.assertEqual(client.get(reverse("admin:auth_user_changelist")).status_code, FORBIDDEN)
        self.assertEqual(client.get(reverse("admin:accounts_rolechange_add")).status_code, FORBIDDEN)

        # Анықтамалық жазбалар жойылмайды, белсенді емес күйге ауыстырылады (CS-03).
        building = Building.objects.get(code="G")
        delete_url = reverse("admin:campus_building_delete", args=[building.pk])
        self.assertEqual(client.post(delete_url, {"post": "yes"}).status_code, FORBIDDEN)
        self.assertTrue(Building.objects.filter(pk=building.pk).exists())

    def test_audit_log_cannot_be_changed_or_deleted(self):
        target = make_user(email="audit@nur.example")
        client = self.client_for(Role.ADMIN)
        client.post(reverse("change_role", args=[target.pk]), {"role": Role.TEACHER})
        entry = RoleChange.objects.get(user=target)

        change = client.post(reverse("admin:accounts_rolechange_change", args=[entry.pk]), {"new_role": "admin"})
        delete = client.post(reverse("admin:accounts_rolechange_delete", args=[entry.pk]), {"post": "yes"})

        self.assertEqual(change.status_code, FORBIDDEN)
        self.assertEqual(delete.status_code, FORBIDDEN)
        entry.refresh_from_db()
        self.assertEqual(entry.new_role, Role.TEACHER)

    def test_admin_sees_admin_links_and_others_do_not(self):
        for who in Role.values:
            with self.subTest(who=who):
                response = self.client_for(who).get(reverse("dashboard"))
                if who == Role.ADMIN:
                    self.assertContains(response, reverse("user_list"))
                else:
                    self.assertNotContains(response, reverse("user_list"))
