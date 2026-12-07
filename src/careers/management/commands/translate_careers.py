from django.core.management.base import BaseCommand

from careers import services
from careers.translation import configured, needs_translation, translate_offer


class Command(BaseCommand):
    help = ("Translate career cards that students can see now (published, deadline not passed) and that "
            "have no up-to-date saved translations. Cards with saved translations are skipped.")

    def add_arguments(self, parser):
        parser.add_argument("--limit", type=int, default=50, help="Maximum number of cards sent to Gemini.")
        parser.add_argument("--dry-run", action="store_true", help="Only list cards that need translation.")

    def handle(self, *args, **options):
        offers = [offer for offer in services.visible_offers() if needs_translation(offer)]
        pending = offers[:max(0, options["limit"])]
        self.stdout.write(f"Career cards needing translation: {len(offers)}; this run: {len(pending)}.")
        if options["dry_run"]:
            for offer in pending:
                self.stdout.write(f"  #{offer.pk} [{offer.source_language}] {offer.title}")
            return
        if not configured():
            self.stdout.write("Career translation skipped: GEMINI_API_KEY is unset.")
            return
        translated = sum(translate_offer(offer) for offer in pending)
        self.stdout.write(f"Career translations: {translated}/{len(pending)} completed.")
