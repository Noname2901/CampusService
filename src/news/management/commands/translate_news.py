from django.core.management.base import BaseCommand

from news.models import NewsItem, NewsStatus
from news.translation import configured, translate_item


class Command(BaseCommand):
    help = "Translate published campus news that has no saved translations."

    def add_arguments(self, parser):
        parser.add_argument("--limit", type=int, default=25)

    def handle(self, *args, **options):
        if not configured():
            self.stdout.write("News translation skipped: AZURE_TRANSLATOR_KEY is unset.")
            return

        items = list(NewsItem.objects.filter(
            status=NewsStatus.PUBLISHED, translations={},
        ).order_by("-published_at", "-pk")[:max(0, options["limit"])])
        translated = sum(translate_item(item) for item in items)
        self.stdout.write(f"News translations: {translated}/{len(items)} completed.")
