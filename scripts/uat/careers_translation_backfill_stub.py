# Локальный стенд: ключа Gemini нет, поэтому ответ Gemini подменён заглушкой (переводы ниже написаны вручную).
# Запускается настоящая команда translate_careers: выбор карточек, запись в БД, пропуск при повторе.
import json
from io import BytesIO, StringIO
from unittest.mock import patch
from django.core.management import call_command
from django.test import override_settings
STUB = {
 "ДЕМО · UX/UI дизайн практикасы": (
   {"title": "ДЕМО · Стажировка по UX/UI-дизайну", "summary": "Проектирование интерфейса мобильного приложения, Figma. Нужно портфолио.", "location": "Алматы, гибрид"},
   {"title": "DEMO · UX/UI design internship", "summary": "Designing a mobile app interface in Figma. A portfolio is required.", "location": "Almaty, hybrid"}),
 "ДЕМО · Python-әзірлеуші практикасы": (
   {"title": "ДЕМО · Стажировка Python-разработчика", "summary": "Летняя стажировка на 8 недель: Django, PostgreSQL, код-ревью. Для студентов 3–4 курсов.", "location": "Астана, офис"},
   {"title": "DEMO · Python developer internship", "summary": "An 8-week summer internship: Django, PostgreSQL, code review. For 3rd–4th year students.", "location": "Astana, office"}),
 "ДЕМО · IT-қолдау маманы": (
   {"title": "ДЕМО · Специалист IT-поддержки", "summary": "Поддержка пользователей, настройка оборудования. Возможна вечерняя смена.", "location": "Астана, офис"},
   {"title": "DEMO · IT support specialist", "summary": "Helping users and setting up equipment. Evening shifts are possible.", "location": "Astana, office"}),
}
calls = []
def fake_urlopen(request, timeout):
    fields = json.loads(json.loads(request.data)["contents"][0]["parts"][0]["text"])
    calls.append(fields["title"])
    ru, en = STUB[fields["title"]]
    return BytesIO(json.dumps({"candidates": [{"finishReason": "STOP", "content": {"parts": [{"text": json.dumps({"ru": ru, "en": en})}]}}]}).encode())
with override_settings(GEMINI_API_KEY="local-stub"), patch("core.gemini.urlopen", fake_urlopen):
    for args in (["--dry-run"], [], []):
        out = StringIO(); call_command("translate_careers", *args, stdout=out); print("translate_careers", *args, "->", out.getvalue().strip().replace("\n", " | "))
print("Gemini stub calls:", len(calls))
