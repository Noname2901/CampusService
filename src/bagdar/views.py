import json

from django.conf import settings
from django.http import JsonResponse
from django.utils.translation import gettext as _
from django.views.decorators.http import require_GET, require_POST

from accounts.permissions import role_required

from . import llm, services


def _payload(request):
    if request.content_type == "application/json":
        try:
            return json.loads(request.body or b"{}")
        except ValueError:
            return {}
    return request.POST


@role_required()
@require_POST
def ask(request):
    text = str(_payload(request).get("message", "")).strip()
    if not text:
        return JsonResponse({"error": _("Write your question.")}, status=400)
    if len(text) > settings.BAGDAR_MAX_INPUT:
        return JsonResponse({"error": _("The question is too long: at most %(n)s characters.") % {"n": settings.BAGDAR_MAX_INPUT}}, status=400)
    try:
        reply = services.answer(request.user, text, request.session)
    except services.RateLimited as error:
        return JsonResponse({"error": str(error)}, status=429)
    return JsonResponse({"reply": reply})


@role_required()
@require_GET
def dialog(request):
    return JsonResponse({"messages": services.dialog(request.session), "model": llm.configured()})


@role_required()
@require_POST
def reset(request):
    services.reset(request.session)
    return JsonResponse({"ok": True})
