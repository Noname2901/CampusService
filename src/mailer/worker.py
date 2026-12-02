"""Outbox өңдеушісі веб-сервис ішінде (gunicorn процесіндегі фондық ағын).

Render-де бөлек ақылы cron қажет етпейді: gunicorn.conf.py әр жұмыс процесінде бір ағын іске қосады.
Бірнеше ағын бір уақытта жұмыс істесе де, хаттарды SKIP LOCKED бөледі — көшірме жіберілмейді.
OUTBOX_WORKER=0 болса, ағын іске қосылмайды (онда `manage.py send_outbox` қолданылады).
"""
import logging
import random
import threading
import time

from django.conf import settings
from django.db import close_old_connections

log = logging.getLogger("mailer")
_started = False
_lock = threading.Lock()


def _loop(interval):
    while True:
        time.sleep(interval + random.uniform(0, interval / 2))
        try:
            close_old_connections()
            from .outbox import process_outbox

            result = process_outbox()
            if any(result.values()):
                log.info("outbox: %s", result)
        except Exception:  # noqa: BLE001 — ағын тоқтамауы керек
            log.exception("outbox worker iteration failed")
        finally:
            close_old_connections()


def start_background_worker():
    global _started
    with _lock:
        if _started or not settings.OUTBOX_WORKER:
            return False
        thread = threading.Thread(target=_loop, args=(settings.OUTBOX_POLL_SECONDS,), name="outbox-worker", daemon=True)
        thread.start()
        _started = True
        log.info("outbox worker started (every ~%ss)", settings.OUTBOX_POLL_SECONDS)
        return True
