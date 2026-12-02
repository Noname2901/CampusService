from django.conf import settings

from . import llm, services


def assistant(request):
    """Кірген пайдаланушыға «Бағдар» диалогы (сессиядан) — әр бетте бірдей."""
    user = getattr(request, "user", None)
    if not settings.BAGDAR_ENABLED or user is None or not user.is_authenticated:
        return {"bagdar_enabled": False}
    return {"bagdar_enabled": True, "bagdar_messages": services.dialog(request.session), "bagdar_model": llm.configured()}
