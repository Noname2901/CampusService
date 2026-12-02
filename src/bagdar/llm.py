"""Модель провайдері: OpenAI-үйлесімді Chat Completions API (Ollama, Groq, Gemini OpenAI endpoint т.б.).

Кілт тек серверде (BAGDAR_LLM_API_KEY орта айнымалысы). Браузерге ештеңе берілмейді.
"""
import json
import logging
import urllib.error
import urllib.request

from django.conf import settings

log = logging.getLogger("bagdar")


class ModelUnavailable(Exception):
    pass


def configured():
    return bool(settings.BAGDAR_LLM_BASE_URL and settings.BAGDAR_LLM_MODEL)


def complete(messages, max_tokens=400):
    """Жауап мәтінін қайтарады; кез келген ақауда ModelUnavailable (себебі журналда, мәтінсіз)."""
    if not configured():
        raise ModelUnavailable("not configured")
    url = settings.BAGDAR_LLM_BASE_URL.rstrip("/") + "/chat/completions"
    body = json.dumps(
        {"model": settings.BAGDAR_LLM_MODEL, "messages": messages, "temperature": 0.3, "max_tokens": max_tokens}
    ).encode()
    headers = {"Content-Type": "application/json", "User-Agent": "CampusService-Bagdar/1.0"}
    if settings.BAGDAR_LLM_API_KEY:
        headers["Authorization"] = f"Bearer {settings.BAGDAR_LLM_API_KEY}"
    request = urllib.request.Request(url, data=body, headers=headers, method="POST")
    try:
        with urllib.request.urlopen(request, timeout=settings.BAGDAR_LLM_TIMEOUT) as response:
            data = json.loads(response.read(1_000_000))
        text = data["choices"][0]["message"]["content"]
    except urllib.error.HTTPError as error:
        log.warning("bagdar model HTTP %s", error.code)
        raise ModelUnavailable(f"http {error.code}") from None
    except (urllib.error.URLError, TimeoutError, OSError, ValueError, KeyError, IndexError, TypeError) as error:
        log.warning("bagdar model unavailable: %s", type(error).__name__)
        raise ModelUnavailable(type(error).__name__) from None
    text = (text or "").strip()
    if not text:
        raise ModelUnavailable("empty")
    return text[:2000]
