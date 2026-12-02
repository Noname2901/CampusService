import json

from django.core.management.base import BaseCommand, CommandError

from core.backup import BackupError, restore_check, storage_from_options


class Command(BaseCommand):
    help = (
        "Restores a backup (the latest by default) into a SEPARATE, EMPTY database given by "
        "--target-url and compares row counts with the backup manifest. Never touches the working database."
    )

    def add_arguments(self, parser):
        parser.add_argument("--target-url", required=True, help="postgresql://user:password@host:port/empty_db")
        parser.add_argument("--local-dir", help="Read backups from this directory instead of S3.")
        parser.add_argument("--dump", help="Backup file name (default: the latest).")

    def handle(self, target_url, local_dir=None, dump=None, **options):
        try:
            report = restore_check(storage_from_options(local_dir), target_url, dump)
        except BackupError as error:
            raise CommandError(str(error)) from error
        self.stdout.write(json.dumps({"restore_check": "ok" if report["ok"] else "FAILED", **report}, ensure_ascii=False))
        if not report["ok"]:
            raise CommandError("Restored data does not match the backup manifest.")
