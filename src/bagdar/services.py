"""«Бағдар» жауабы: жиілікті шектеу → өтінім мәртебесі (сервер, құқық тексеріледі) → модель → кеңестер.

Қол жеткізу тек оқуға: «Бағдар» өтінімді жасамайды, өзгертпейді.
"""
import re
from datetime import timedelta

from django.conf import settings
from django.urls import reverse
from django.utils import formats, timezone, translation
from django.utils.translation import gettext as _

from . import llm
from .knowledge import DEFAULT_HINT, FACTS, LANGUAGE_NAMES, SYSTEM_PROMPT, TOPICS
from .models import AnswerSource, BagdarCall

TICKET_RE = re.compile(r"\bNUR[-\s]?(\d{4})[-\s]?(\d{1,5})\b", re.IGNORECASE)
MY_REQUESTS_KEYS = ("менің өтінім", "мои заявк", "моих заявок", "my request", "моя заявк", "моей заявк")
SESSION_KEY = "bagdar_dialog"
DIALOG_LIMIT = 20


class RateLimited(Exception):
    pass


# ---------- Диалог сессияда (беттер арасында сақталады, шыққанда өшеді) ----------


def dialog(session):
    return list(session.get(SESSION_KEY, []))


def remember(session, *items):
    messages = dialog(session) + list(items)
    session[SESSION_KEY] = messages[-DIALOG_LIMIT:]


def reset(session):
    session.pop(SESSION_KEY, None)


# ---------- Шектеу ----------


def check_rate(user, now=None):
    now = now or timezone.now()
    recent = BagdarCall.objects.filter(user=user)
    if recent.filter(created_at__gte=now - timedelta(minutes=1)).count() >= settings.BAGDAR_RATE_PER_MINUTE:
        raise RateLimited(_("Too many questions in a minute. Wait a little and ask again."))
    if recent.filter(created_at__gte=now - timedelta(days=1)).count() >= settings.BAGDAR_RATE_PER_DAY:
        raise RateLimited(_("The daily limit of questions to Bagdar is reached. Try again tomorrow."))


# ---------- Өтінімдер (тек оқу, құқық сервер жағында) ----------


def _ticket_line(ticket):
    when = formats.date_format(timezone.localtime(ticket.updated_at), "d.m.Y H:i")
    return _("%(number)s · %(room)s · %(category)s — status: %(status)s (updated %(when)s).") % {
        "number": ticket.number,
        "room": ticket.room.code,
        "category": ticket.category.name,
        "status": ticket.get_status_display(),
        "when": when,
    }


def ticket_answer(user, text):
    """Өтінім нөмірі не «менің өтінімдерім» болса — дерекқордан жауап. Әйтпесе None."""
    from tickets.services import visible_tickets

    match = TICKET_RE.search(text)
    if match:
        number = f"NUR-{match.group(1)}-{int(match.group(2)):05d}"
        # Карточкадағы құқықтар: студент пен оқытушы — тек өз өтінімдері (бөтен өтінім «табылмады»).
        ticket = visible_tickets(user).filter(number=number).first()
        if ticket is None:
            return {
                "text": _("I did not find request %(number)s among the requests you can open. Check the number in “My requests”.") % {"number": number},
                "link": {"url": reverse("my_tickets"), "label": _("My requests")},
            }
        return {
            "text": _ticket_line(ticket),
            "link": {"url": reverse("ticket_detail", args=[ticket.pk]), "label": _("Open the request")},
        }
    lowered = text.lower()
    if any(key in lowered for key in MY_REQUESTS_KEYS):
        own = list(visible_tickets(user).filter(author=user).order_by("-created_at")[:3])
        if not own:
            return {"text": _("You have no requests yet."), "link": {"url": reverse("ticket_create"), "label": _("Report a problem")}}
        lines = "\n".join(_ticket_line(ticket) for ticket in own)
        return {"text": _("Your latest requests:") + "\n" + lines, "link": {"url": reverse("my_tickets"), "label": _("My requests")}}
    return None


# ---------- Кірістірілген кеңестер ----------


def builtin_answer(text):
    lowered = text.lower()
    for topic in TOPICS:
        if any(key in lowered for key in topic["keys"]):
            link = None
            if topic["link"]:
                name, label = topic["link"]
                link = {"url": reverse(name), "label": str(label)}
            return {"text": str(topic["text"]), "link": link}
    return {"text": str(DEFAULT_HINT), "link": None}


# ---------- Жауап ----------


def answer(user, text, session):
    """Жауап сөздігі: text, source, link, fallback. Диалог сессияға жазылады."""
    check_rate(user)
    language = translation.get_language() or settings.LANGUAGE_CODE
    result = ticket_answer(user, text)
    source = AnswerSource.TICKET
    model_failed = False
    if result is None:
        try:
            result = {"text": _ask_model(text, language, dialog(session)), "link": None}
            source = AnswerSource.MODEL
        except llm.ModelUnavailable:
            model_failed = llm.configured()
            result = builtin_answer(text)
            source = AnswerSource.BUILTIN
    BagdarCall.objects.create(user=user, source=source, model_failed=model_failed)
    BagdarCall.objects.filter(created_at__lt=timezone.now() - timedelta(days=2)).delete()
    reply = {"role": "bot", "text": result["text"], "source": source, "link": result.get("link")}
    if source == AnswerSource.BUILTIN:
        reply["note"] = _("The AI model is unavailable now, so this is a built-in hint.") if model_failed else _("Built-in hint.")
    question = {"role": "user", "text": text}
    if source == AnswerSource.TICKET:
        question["source"] = AnswerSource.TICKET  # өтінім туралы сұрақ та модельге жіберілмейді
    remember(session, question, reply)
    return reply


def _ask_model(text, language, history):
    messages = [
        {"role": "system", "content": SYSTEM_PROMPT.format(language=LANGUAGE_NAMES.get(language, "Kazakh"), facts=FACTS)}
    ]
    # Тек соңғы бірнеше хабарлама; өтінім деректері модельге жіберілмейді.
    for item in history[-6:]:
        if item.get("source") == AnswerSource.TICKET:
            continue
        messages.append({"role": "assistant" if item["role"] == "bot" else "user", "content": item["text"]})
    messages.append({"role": "user", "content": text})
    return llm.complete(messages)
