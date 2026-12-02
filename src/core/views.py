from django.db import connection
from django.http import JsonResponse
from django.shortcuts import render
from django.views.decorators.cache import never_cache
from django.views.decorators.http import require_GET


@require_GET
def home(request):
    from tickets.models import Status

    return render(
        request,
        "core/home.html",
        {"status_new": Status.NEW.label, "status_progress": Status.IN_PROGRESS.label, "status_solved": Status.SOLVED.label},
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
