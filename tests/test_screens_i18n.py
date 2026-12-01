"""NFR-10: алты негізгі экран — кіру, өтінім беру, кезек, өтінім карточкасы, хабарлама, есеп —
kk (әдепкі), ru, en тілдерінде; басқару элементтері мен қате мәтіндері аударылған.

Каталогтардың толықтығын (аударылмаған мәтін саны 0) test_site.TranslationCatalogTests тексереді.
"""
from django.conf import settings
from django.test import TestCase
from django.urls import reverse

from accounts.models import Role
from campus.models import IssueCategory, Room
from tickets import services

from .helpers import make_user

# Экран → әр тілдегі тексерілетін басқару элементтері (батырма, өріс, тақырып).
EXPECTED = {
    "login": {
        "kk": ["CampusService жүйесіне кіру", "Құпиясөз", ">Кіру</button>"],
        "ru": ["Вход в CampusService", "Пароль", ">Войти</button>"],
        "en": ["Log in to CampusService", "Password", ">Log in</button>"],
    },
    "create": {
        "kk": ["Ақау туралы хабарлау", "Ақау түрі", "Өтінімді жіберу"],
        "ru": ["Сообщить о неисправности", "Тип неисправности", "Отправить заявку"],
        "en": ["Report a problem", "Problem type", "Send request"],
    },
    "queue": {
        "kk": ["Өтінімдер кезегі", "Сүзгілерді қолдану", "Жауапты"],
        "ru": ["Очередь заявок", "Применить фильтры", "Ответственный"],
        "en": ["Request queue", "Apply filters", "Assignee"],
    },
    "card": {
        "kk": ["Тарих", "Түсініктеме қосу", "Жаңа"],
        "ru": ["История", "Добавить комментарий", "Новая"],
        "en": ["History", "Add a comment", "New"],
    },
    "notifications": {
        "kk": ["Хабарламалар", "тіркелді. Мәртебесі: Жаңа."],
        "ru": ["Уведомления", "зарегистрирована. Статус: Новая."],
        "en": ["Notifications", "is registered. Status: New."],
    },
    "report": {
        "kk": ["Базалық есеп", "Тағайындаудың орташа уақыты", "Есепті көрсету"],
        "ru": ["Базовый отчёт", "Среднее время назначения", "Показать отчёт"],
        "en": ["Basic report", "Average time to assign", "Show report"],
    },
}

ERRORS = {
    "create": {
        "kk": "Аудиторияны таңдаңыз.",
        "ru": "Выберите аудиторию.",
        "en": "Choose a classroom.",
    },
    "card": {
        "kk": "Түсініктеме бос.",
        "ru": "Комментарий пустой.",
        "en": "The comment is empty.",
    },
    "report": {
        "kk": "Аяқталу күні басталу күнінен бұрын болмауы керек.",
        "ru": "Дата окончания не может быть раньше даты начала.",
        "en": "The end date cannot be earlier than the start date.",
    },
    "login": {
        "kk": "Email немесе құпиясөз қате.",
        "ru": "Неверный email или пароль.",
        "en": "Incorrect email or password.",
    },
}


class SixScreensTests(TestCase):
    def setUp(self):
        self.student = make_user(Role.STUDENT)
        self.admin = make_user(Role.ADMIN)
        room = Room.objects.get(building__code="C", number="101")
        self.ticket = services.create_ticket(self.student, room, IssueCategory.objects.get(code="computer"), "Тест")

    def screen(self, name):
        """(пайдаланушы, URL) жұбы."""
        return {
            "login": (None, reverse("login")),
            "create": (self.student, reverse("ticket_create")),
            "queue": (self.admin, reverse("queue")),
            "card": (self.student, reverse("ticket_detail", args=[self.ticket.pk])),
            "notifications": (self.student, reverse("notifications")),
            "report": (self.admin, reverse("report")),
        }[name]

    def open(self, name, lang):
        user, url = self.screen(name)
        self.client.logout()
        self.client.cookies.clear()
        if user:
            self.client.force_login(user)
        if lang:
            self.client.cookies[settings.LANGUAGE_COOKIE_NAME] = lang
        # Браузер орысша сұраса да, тіл таңдалмаса — қазақша (5.1).
        return self.client.get(url, HTTP_ACCEPT_LANGUAGE="ru,en;q=0.8")

    def test_kazakh_is_default_on_all_six_screens(self):
        for name in EXPECTED:
            with self.subTest(screen=name):
                response = self.open(name, None)
                self.assertContains(response, '<html lang="kk">')
                for text in EXPECTED[name]["kk"]:
                    self.assertContains(response, text)

    def test_all_six_screens_in_three_languages(self):
        for name, languages in EXPECTED.items():
            for lang, texts in languages.items():
                with self.subTest(screen=name, lang=lang):
                    response = self.open(name, lang)
                    self.assertEqual(response.status_code, 200)
                    self.assertContains(response, f'<html lang="{lang}">')
                    for text in texts:
                        self.assertContains(response, text)

    def test_error_messages_in_three_languages(self):
        def as_user(user, lang):
            # logout() cookie-лерді тазалайды, сондықтан тіл кейін орнатылады.
            self.client.logout()
            if user:
                self.client.force_login(user)
            self.client.cookies[settings.LANGUAGE_COOKIE_NAME] = lang

        for lang in ("kk", "ru", "en"):
            with self.subTest(screen="login", lang=lang):
                as_user(None, lang)
                response = self.client.post(reverse("login"), {"username": "x@nur.example", "password": "wrong"})
                self.assertContains(response, ERRORS["login"][lang])
            with self.subTest(screen="create", lang=lang):
                as_user(self.student, lang)
                response = self.client.post(reverse("ticket_create"), {"building": "C", "floor": "1", "description": "x"})
                self.assertContains(response, ERRORS["create"][lang])
            with self.subTest(screen="card", lang=lang):
                as_user(self.student, lang)
                response = self.client.post(reverse("ticket_comment", args=[self.ticket.pk]), {"text": ""})
                self.assertContains(response, ERRORS["card"][lang], status_code=422)
            with self.subTest(screen="report", lang=lang):
                as_user(self.admin, lang)
                response = self.client.get(reverse("report"), {"date_from": "2026-12-02", "date_to": "2026-12-01"})
                self.assertContains(response, ERRORS["report"][lang])

    def test_status_names_in_three_languages(self):
        names = {"kk": "Жабылды", "ru": "Закрыта", "en": "Closed"}
        for lang, text in names.items():
            with self.subTest(lang=lang):
                self.client.force_login(self.admin)
                self.client.cookies[settings.LANGUAGE_COOKIE_NAME] = lang
                self.assertContains(self.client.get(reverse("report")), text)
