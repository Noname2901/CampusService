import json
import os

from django.core.management.base import BaseCommand, CommandError

from core.backup import BackupError, create_backup, storage_from_options


class Command(BaseCommand):
    help = (
        "Creates a PostgreSQL backup (pg_dump, custom format) with a manifest, stores it in "
        "S3-compatible storage (BACKUP_S3_* variables) or --local-dir, and deletes backups older "
        "than the retention period. Runs daily as a Render cron job (docs/adr/0003)."
    )

    def add_arguments(self, parser):
        parser.add_argument("--local-dir", help="Store backups in this directory instead of S3.")
        parser.add_argument(
            "--retention-days", type=int, default=int(os.environ.get("BACKUP_RETENTION_DAYS", "30"))
        )

    def handle(self, local_dir=None, retention_days=30, **options):
        try:
            result = create_backup(storage_from_options(local_dir), retention_days)
        except BackupError as error:
            raise CommandError(str(error)) from error
        summary = {k: result[k] for k in ("dump", "size_bytes", "location", "deleted_old", "duration_seconds")}
        summary["rows"] = sum(result["tables"].values())
        self.stdout.write(json.dumps({"backup": "ok", **summary}, ensure_ascii=False))
