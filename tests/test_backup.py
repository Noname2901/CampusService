"""4-кезең: күнделікті көшірме, 30 күн сақтау және бөлек дерекқорда қалпына келтіру (NFR-08, ADR-0003).

pg_dump/pg_restore орнатылған ортада ғана іске қосылады (Docker образы, CI).
"""
import json
import os
import shutil
import tempfile
import time
from datetime import timedelta
from pathlib import Path
from unittest import mock, skipUnless

from django.core.management import call_command
from django.db import connection
from django.test import SimpleTestCase, TransactionTestCase
from django.utils import timezone

from accounts.models import Role
from campus.models import IssueCategory, Room
from core import backup
from tickets import services

from .helpers import make_user

HAS_PG_TOOLS = bool(shutil.which("pg_dump") and shutil.which("pg_restore"))


def target_url(name):
    db = connection.settings_dict
    return f"postgresql://{db['USER']}:{db['PASSWORD']}@{db['HOST'] or 'localhost'}:{db['PORT'] or 5432}/{name}"


@skipUnless(HAS_PG_TOOLS, "pg_dump/pg_restore not installed")
class BackupAndRestoreTests(TransactionTestCase):
    serialized_rollback = True  # «Нұр» анықтамалықтары миграциядан келеді

    def setUp(self):
        self.dir = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, self.dir, True)
        student = make_user(Role.STUDENT)
        services.create_ticket(
            student, Room.objects.get(building__code="C", number="101"), IssueCategory.objects.get(code="computer"), "Тест"
        )
        self.check_db = f"{connection.settings_dict['NAME']}_restore_check"
        self._drop_check_db()
        self.addCleanup(self._drop_check_db)

    def _drop_check_db(self):
        with connection.cursor() as cursor:
            cursor.execute(f'DROP DATABASE IF EXISTS "{self.check_db}"')

    def _create_check_db(self):
        with connection.cursor() as cursor:
            cursor.execute(f'CREATE DATABASE "{self.check_db}"')

    def test_backup_creates_dump_and_manifest(self):
        call_command("backup_db", local_dir=self.dir, stdout=open(os.devnull, "w"))

        files = sorted(os.listdir(self.dir))
        self.assertEqual(len(files), 2)
        manifest = json.loads((Path(self.dir) / files[1]).read_text())
        self.assertTrue(files[0].endswith(".dump"))
        self.assertEqual(manifest["tables"]["tickets_ticket"], 1)
        self.assertEqual(manifest["tables"]["campus_building"], 7)
        self.assertEqual(len(manifest["sha256"]), 64)
        self.assertGreater(manifest["size_bytes"], 0)

    def test_restore_into_separate_database_matches_manifest(self):
        backup.create_backup(backup.LocalStorage(self.dir))
        self._create_check_db()

        report = backup.restore_check(backup.LocalStorage(self.dir), target_url(self.check_db))

        self.assertTrue(report["ok"], report["mismatches"])
        self.assertGreater(report["rows_checked"], 0)

    def test_restore_check_detects_damaged_backup(self):
        backup.create_backup(backup.LocalStorage(self.dir))
        dump = next(Path(self.dir).glob("*.dump"))
        dump.write_bytes(dump.read_bytes()[:-10] + b"0123456789")
        self._create_check_db()

        with self.assertRaisesRegex(backup.BackupError, "Checksum"):
            backup.restore_check(backup.LocalStorage(self.dir), target_url(self.check_db))

    def test_refuses_to_restore_into_working_database(self):
        backup.create_backup(backup.LocalStorage(self.dir))
        with self.assertRaisesRegex(backup.BackupError, "working database"):
            backup.restore_check(backup.LocalStorage(self.dir), target_url(connection.settings_dict["NAME"]))

    def test_refuses_non_empty_target(self):
        backup.create_backup(backup.LocalStorage(self.dir))
        self._create_check_db()
        backup.restore_check(backup.LocalStorage(self.dir), target_url(self.check_db))
        with self.assertRaisesRegex(backup.BackupError, "not empty"):
            backup.restore_check(backup.LocalStorage(self.dir), target_url(self.check_db))


class RetentionTests(SimpleTestCase):
    def test_backups_older_than_30_days_are_deleted(self):
        directory = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, directory, True)
        storage = backup.LocalStorage(directory)
        now = time.time()
        for days, name in ((31, "campusservice-old.dump"), (29, "campusservice-recent.dump"), (40, "unrelated.txt")):
            path = Path(directory) / name
            path.write_text("x")
            os.utime(path, (now - days * 86400, now - days * 86400))

        deleted = backup.prune(storage, retention_days=30, now=timezone.now())

        self.assertEqual(deleted, ["campusservice-old.dump"])
        self.assertEqual(sorted(os.listdir(directory)), ["campusservice-recent.dump", "unrelated.txt"])

    def test_s3_storage_requires_configuration(self):
        with mock.patch.dict(os.environ, {}, clear=False):
            for key in ("BACKUP_S3_ENDPOINT_URL", "BACKUP_S3_BUCKET", "BACKUP_S3_ACCESS_KEY_ID", "BACKUP_S3_SECRET_ACCESS_KEY"):
                os.environ.pop(key, None)
            with self.assertRaisesRegex(backup.BackupError, "BACKUP_S3_BUCKET"):
                backup.S3Storage()

    def test_s3_storage_lists_and_deletes_by_prefix(self):
        env = {
            "BACKUP_S3_ENDPOINT_URL": "https://example.r2.cloudflarestorage.com",
            "BACKUP_S3_BUCKET": "backups",
            "BACKUP_S3_ACCESS_KEY_ID": "test",
            "BACKUP_S3_SECRET_ACCESS_KEY": "test",
        }
        old = timezone.now() - timedelta(days=31)
        new = timezone.now() - timedelta(days=1)
        client = mock.Mock()
        client.get_paginator.return_value.paginate.return_value = [
            {"Contents": [
                {"Key": "campusservice/campusservice-a.dump", "LastModified": old},
                {"Key": "campusservice/campusservice-b.dump", "LastModified": new},
            ]}
        ]
        with mock.patch.dict(os.environ, env), mock.patch("boto3.client", return_value=client):
            storage = backup.S3Storage()
            deleted = backup.prune(storage, retention_days=30)
        self.assertEqual(deleted, ["campusservice-a.dump"])
        client.delete_object.assert_called_once_with(Bucket="backups", Key="campusservice/campusservice-a.dump")
