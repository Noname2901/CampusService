import json
import time

from django.core.management.base import BaseCommand
from django.db.models import Count

from mailer.models import OutboxMessage
from mailer.outbox import process_outbox, requeue_failed


class Command(BaseCommand):
    help = (
        "Sends due emails from the outbox (one pass by default). Safe to run in parallel with the "
        "in-process worker: messages are claimed with SELECT ... FOR UPDATE SKIP LOCKED."
    )

    def add_arguments(self, parser):
        parser.add_argument("--loop", type=int, metavar="SECONDS", help="Repeat every SECONDS until stopped.")
        parser.add_argument("--batch", type=int, default=50)
        parser.add_argument("--requeue-failed", action="store_true", help="Move failed messages back to pending.")
        parser.add_argument("--stats", action="store_true", help="Print counts by status and exit.")

    def handle(self, loop=None, batch=50, requeue_failed=False, stats=False, **options):
        if stats:
            counts = dict(OutboxMessage.objects.values_list("status").annotate(n=Count("id")))
            self.stdout.write(json.dumps(counts))
            return
        if requeue_failed:
            self.stdout.write(json.dumps({"requeued": requeue_failed_messages()}))
        while True:
            self.stdout.write(json.dumps(process_outbox(batch=batch)))
            if not loop:
                return
            time.sleep(loop)


def requeue_failed_messages():
    return requeue_failed()
