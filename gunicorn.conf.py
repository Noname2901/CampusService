"""Gunicorn баптауы (жұмыс каталогынан автоматты түрде оқылады).

Әр жұмыс процесі іске қосылғанда email outbox өңдеушісін фондық ағын ретінде бастайды
(src/mailer/worker.py, OUTBOX_WORKER=1 болса).
"""


def post_worker_init(worker):
    from mailer.worker import start_background_worker

    start_background_worker()
