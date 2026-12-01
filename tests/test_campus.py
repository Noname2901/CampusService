"""2-кезең: «Нұр» анықтамалықтары және «корпус → қабат → аудитория» таңдауы (CS-03)."""
from django.conf import settings
from django.core.exceptions import ValidationError
from django.test import TestCase
from django.urls import reverse
from django.utils import translation

from campus import seed as seed_data
from campus.models import Building, Equipment, IssueCategory, Room, RoomType, Workstation

from .helpers import make_user


class DirectoryDataTests(TestCase):
    def test_seven_buildings_with_different_numbers_of_floors(self):
        buildings = list(Building.objects.all())

        self.assertEqual(len(buildings), 7)
        self.assertGreaterEqual(len({b.floors_count for b in buildings}), 5)
        for building in buildings:
            with self.subTest(building=building.code):
                self.assertTrue(building.name_kk and building.name_ru and building.name_en)
                self.assertTrue(building.rooms.exists())

    def test_rooms_stay_within_their_building_floors(self):
        for room in Room.objects.select_related("building"):
            with self.subTest(room=room.code):
                self.assertGreaterEqual(room.floor, 1)
                self.assertLessEqual(room.floor, room.building.floors_count)

    def test_all_room_types_are_present(self):
        self.assertEqual(set(Room.objects.values_list("room_type", flat=True)), set(RoomType.values))

    def test_lecture_hall_without_computers(self):
        room = Room.objects.get(building__code="A", number="101")
        types = set(room.equipment.values_list("equipment_type", flat=True))

        self.assertEqual(room.room_type, RoomType.LECTURE)
        self.assertNotIn("computer", types)
        self.assertIn("projector", types)
        self.assertFalse(room.workstations.exists())

    def test_computer_lab_with_separate_workstations(self):
        room = Room.objects.get(building__code="C", number="101")
        workstations = list(room.workstations.all())

        self.assertEqual(room.room_type, RoomType.COMPUTER_LAB)
        self.assertEqual(len(workstations), 16)
        for ws in workstations:
            with self.subTest(workstation=ws.label):
                self.assertEqual(
                    sorted(ws.equipment.values_list("equipment_type", flat=True)), ["computer", "monitor"]
                )
        self.assertEqual(len({ws.label for ws in workstations}), 16)

    def test_inventory_numbers_are_unique(self):
        numbers = list(Equipment.objects.values_list("inventory_number", flat=True))
        self.assertEqual(len(numbers), len(set(numbers)))

    def test_issue_categories_match_the_bagdar_plan(self):
        self.assertEqual(
            list(IssueCategory.objects.values_list("code", flat=True)),
            ["computer", "projector", "network", "audio", "printer", "other"],
        )

    def test_names_follow_interface_language(self):
        category = IssueCategory.objects.get(code="network")
        building = Building.objects.get(code="A")
        for lang, cat_name, building_name in (
            ("kk", "Желі және интернет", "Бас корпус"),
            ("ru", "Сеть и интернет", "Главный корпус"),
            ("en", "Network and internet", "Main Building"),
        ):
            with self.subTest(lang=lang), translation.override(lang):
                self.assertEqual(category.name, cat_name)
                self.assertEqual(building.name, building_name)

    def test_seed_is_idempotent(self):
        counts = [m.objects.count() for m in (Building, Room, Workstation, Equipment, IssueCategory)]

        seed_data.seed(Building, Room, Workstation, Equipment, IssueCategory)

        self.assertEqual(counts, [m.objects.count() for m in (Building, Room, Workstation, Equipment, IssueCategory)])

    def test_room_floor_cannot_exceed_building_floors(self):
        building = Building.objects.get(code="G")  # 1 қабат
        room = Room(building=building, floor=2, number="201", room_type=RoomType.SEMINAR, capacity=10)

        with self.assertRaises(ValidationError) as error:
            room.full_clean()
        self.assertIn("floor", error.exception.message_dict)

    def test_duplicate_room_number_in_building_is_rejected(self):
        room = Room(
            building=Building.objects.get(code="A"), floor=1, number="101", room_type=RoomType.SEMINAR, capacity=10
        )

        with self.assertRaises(ValidationError):
            room.full_clean()


class RoomPickerTests(TestCase):
    def setUp(self):
        self.client.force_login(make_user())
        self.url = reverse("room_picker")

    def test_first_step_lists_seven_buildings_only(self):
        response = self.client.get(self.url)

        self.assertEqual(len(response.context["buildings"]), 7)
        self.assertEqual(response.context["floors"], [])
        self.assertEqual(response.context["rooms"], [])

    def test_building_then_floor_then_room(self):
        response = self.client.get(self.url, {"building": "C"})
        self.assertEqual(response.context["floors"], [1, 2, 3])

        response = self.client.get(self.url, {"building": "C", "floor": "1"})
        self.assertEqual([r.code for r in response.context["rooms"]], ["C-101", "C-102"])

        room = Room.objects.get(building__code="C", number="102")
        response = self.client.get(self.url, {"building": "C", "floor": "1", "room": room.pk, "open": "1"})
        self.assertRedirects(response, reverse("room_detail", args=[room.pk]))

    def test_inconsistent_or_invalid_values_are_ignored(self):
        other_building_room = Room.objects.get(building__code="A", number="101")
        cases = [
            {"building": "Z"},
            {"building": "C", "floor": "9"},
            {"building": "C", "floor": "abc"},
            {"building": "C", "floor": "1", "room": other_building_room.pk, "open": "1"},
            {"building": "C", "floor": "1", "room": "not-a-number", "open": "1"},
        ]
        for params in cases:
            with self.subTest(params=params):
                response = self.client.get(self.url, params)
                self.assertEqual(response.status_code, 200)
                self.assertIsNone(response.context["room"])

    def test_inactive_entries_are_hidden(self):
        Building.objects.filter(code="G").update(is_active=False)
        room = Room.objects.get(building__code="C", number="102")
        room.is_active = False
        room.save()

        response = self.client.get(self.url, {"building": "C", "floor": "1"})

        self.assertNotIn("G", [b.code for b in response.context["buildings"]])
        self.assertEqual([r.code for r in response.context["rooms"]], ["C-101"])
        self.assertEqual(self.client.get(reverse("room_detail", args=[room.pk])).status_code, 404)

    def test_lecture_hall_page_says_there_are_no_computers(self):
        room = Room.objects.get(building__code="A", number="101")

        response = self.client.get(reverse("room_detail", args=[room.pk]))

        self.assertContains(response, "Бұл аудиторияда компьютер жоқ.")
        self.assertContains(response, "NUR-A101-PRJ01")

    def test_computer_lab_page_lists_workstations(self):
        room = Room.objects.get(building__code="C", number="101")

        response = self.client.get(reverse("room_detail", args=[room.pk]))

        self.assertNotContains(response, "Бұл аудиторияда компьютер жоқ.")
        self.assertContains(response, "PC-16")
        self.assertContains(response, "NUR-C101-PC16-PC")

    def test_picker_is_translated(self):
        for lang, label in (("kk", "Корпус"), ("ru", "Корпус"), ("en", "Building")):
            with self.subTest(lang=lang):
                self.client.cookies[settings.LANGUAGE_COOKIE_NAME] = lang
                response = self.client.get(self.url, {"building": "A"})
                self.assertContains(response, f'<html lang="{lang}">')
                self.assertContains(response, label)
        self.client.cookies[settings.LANGUAGE_COOKIE_NAME] = "ru"
        self.assertContains(self.client.get(self.url, {"building": "A"}), "Главный корпус")
