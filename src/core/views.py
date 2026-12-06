from django.db import connection
from django.http import JsonResponse
from django.shortcuts import render
from django.views.decorators.cache import never_cache
from django.utils.translation import get_language
from django.utils.translation import gettext as _
from django.views.decorators.http import require_GET


@require_GET
def home(request):
    from news import services as news
    from tickets.models import Status

    return render(
        request,
        "core/home.html",
        {
            "status_new": Status.NEW.label,
            "status_progress": Status.IN_PROGRESS.label,
            "status_solved": Status.SOLVED.label,
            # «Кампус жаңалықтары»: тек жарияланғандар; өткен іс-шаралар тізімге кірмейді.
            "news_announcements": news.latest_announcements(),
            "news_events": news.upcoming_events(),
        },
    )


# Қазақстанның шұғыл қызметтері: gov.kz «Қазақстан туралы» бетінің «Пайдалы телефондар» бөлімі бойынша
# тексерілген (https://www.gov.kz/article/19305, 05.12.2026). Нөмір өзгерсе, дереккөзді қайта тексеріп жаңартыңыз.
EMERGENCY_SOURCE_URL = "https://www.gov.kz/article/19305"
EMERGENCY_CHECKED = "05.12.2026"


@require_GET
def safety_support(request):
    """«Қауіпсіздік және қолдау»: жалпыға ашық бет, кіруді талап етпейді."""
    numbers = [
        ("112", _("Unified emergency dispatch service"), _("Any emergency: fire, accident, threat to life.")),
        ("102", _("Police"), _("Crime, violence, public order.")),
        ("101", _("Firefighting service"), _("Fire, smoke, the smell of burning.")),
        ("103", _("Emergency medical care"), _("Injury, loss of consciousness, a sudden illness.")),
        ("104", _("Gas emergency service"), _("The smell of gas or a gas leak.")),
        ("150", _("Psychological assistance service"), _("When you need to talk to a psychologist.")),
    ]
    lang = (get_language() or "kk")[:2]
    return render(
        request,
        "core/safety_support.html",
        {
            "numbers": numbers,
            "source_url": f"{EMERGENCY_SOURCE_URL}?lang={lang if lang in ('kk', 'ru', 'en') else 'kk'}",
            "checked": EMERGENCY_CHECKED,
        },
    )


@never_cache
@require_GET
def health(request):
    """Сервис пен дерекқордың күйі. Мониторинг үшін (NFR-04)."""
    try:
        with connection.cursor() as cursor:
            cursor.execute("SELECT 1")
            cursor.fetchone()
    except Exception:  # noqa: BLE001 — кез келген дерекқор қатесі «қолжетімсіз» дегенді білдіреді
        return JsonResponse({"status": "error", "database": "unavailable"}, status=503)
    return JsonResponse({"status": "ok", "database": connection.vendor})
