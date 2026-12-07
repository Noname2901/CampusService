"""«Кітапхана» каталогын CSV-ден толтыру (CR-05, 1-кеңейту).

    python manage.py import_library --dry-run        # не қосылатынын көрсетеді, ештеңе жазбайды
    python manage.py import_library                  # жаңа жазбаларды қосып, бірден жариялайды
    python manage.py import_library path.csv --as admin@nur.edu.kz --draft

Жазбалар library.services арқылы және әкімші атынан сақталады (рөл тексерілетін бір жол).
Бар жазба ешқашан өзгертілмейді: сілтемесі не «атауы + авторы» сәйкес келсе, жол өткізіледі.
Сондықтан қайта іске қосу қауіпсіз және әкімші қолмен енгізген жазбалар сақталады.
"""
import csv
from pathlib import Path

from django.contrib.auth import get_user_model
from django.core.exceptions import PermissionDenied, ValidationError
from django.core.management.base import BaseCommand, CommandError
from django.db import transaction

from accounts.models import Role
from accounts.services import get_role
from library import services
from library.forms import ItemForm

DEFAULT_CSV = Path(__file__).resolve().parents[2] / "data" / "catalog.csv"
COLUMNS = ("kind", "topic", "language", "title", "author", "summary", "read_url")


class Command(BaseCommand):
    help = "Import library entries from CSV through library.services. Existing entries are never changed."

    def add_arguments(self, parser):
        parser.add_argument("csv_path", nargs="?", default=str(DEFAULT_CSV))
        parser.add_argument("--dry-run", action="store_true", help="Show what would be imported without writing.")
        parser.add_argument("--as", dest="actor", default="", help="Administrator email (default: the first active administrator).")
        parser.add_argument("--draft", action="store_true", help="Save new entries as drafts instead of publishing them.")

    def handle(self, csv_path, dry_run, actor, draft, **options):
        rows = self._read(Path(csv_path))
        user = self._actor(actor)
        seen = services.existing_keys()
        new, skipped, errors = [], 0, []
        for line, row in rows:
            form = ItemForm({**row, "location": ""})
            if not form.is_valid():
                errors.append((line, "; ".join(f"{k}: {' '.join(v)}" for k, v in form.errors.items())))
                continue
            data = form.cleaned_data
            if not (data["topic"] and data["language"]):
                errors.append((line, "topic and language are required for imported entries"))
                continue
            probe = services.LibraryItem(title=data["title"], author=data["author"], read_url=data["read_url"])
            keys = services.duplicate_keys(probe)
            if keys & seen:
                skipped += 1
                continue
            seen |= keys
            new.append((line, data))

        if dry_run:
            for line, data in new:
                self.stdout.write(f"  + line {line}: [{data['topic'] or '-'}/{data['language'] or '-'}] {data['title']} — {data['author']}")
        else:
            with transaction.atomic():
                for _line, data in new:
                    try:
                        services.import_item(user, data, publish=not draft)
                    except (ValidationError, PermissionDenied) as exc:
                        raise CommandError(f"Import stopped, nothing was saved: {exc}") from exc
        for line, message in errors:
            self.stderr.write(f"  ! line {line}: {message}")
        verb = "would be imported" if dry_run else "imported"
        self.stdout.write(self.style.SUCCESS(
            f"Library CSV: {len(rows)} rows; {verb}: {len(new)}; skipped as duplicates: {skipped}; rejected: {len(errors)}."
            + (" Dry run: nothing was written." if dry_run else "")))

    def _read(self, path):
        if not path.is_file():
            raise CommandError(f"CSV file not found: {path}")
        with path.open(encoding="utf-8-sig", newline="") as fh:
            reader = csv.DictReader(fh)
            missing = [c for c in COLUMNS if c not in (reader.fieldnames or [])]
            if missing:
                raise CommandError(f"CSV is missing columns: {', '.join(missing)}")
            return [(n, {c: (row.get(c) or "").strip() for c in COLUMNS}) for n, row in enumerate(reader, start=2)]

    def _actor(self, email):
        users = get_user_model().objects.filter(is_active=True).order_by("id")
        if email:
            user = users.filter(email__iexact=email).first()
            if user is None or get_role(user) != Role.ADMIN:
                raise CommandError(f"{email} is not an active administrator.")
            return user
        user = users.filter(profile__role=Role.ADMIN).first()
        if user is not None:
            return user
        raise CommandError("No active administrator found. Pass --as with an administrator email.")
