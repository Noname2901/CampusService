"""PostgreSQL резервтік көшірмелері және қалпына келтіруді тексеру (docs/adr/0003).

- backup: pg_dump (custom формат) → pg_restore --list арқылы тексеру → манифест
  (кестелердегі жолдар саны, SHA-256) → S3-үйлесімді қоймаға (Cloudflare R2) немесе жергілікті
  папкаға → сақтау мерзімінен (30 күн) ескі көшірмелерді жою.
- restore_check: соңғы көшірмені бөлек, бос дерекқорға қалпына келтіріп, манифестпен салыстырады.
  Жұмыс дерекқорына қалпына келтіруден бас тартады.
"""
import hashlib
import json
import os
import re
import shutil
import subprocess
import tempfile
import time
from dataclasses import dataclass
from datetime import datetime, timedelta
from datetime import timezone as dt_timezone
from pathlib import Path
from urllib.parse import unquote, urlparse

from django.conf import settings
from django.db import connection, transaction
from django.utils import timezone

DUMP_SUFFIX = ".dump"
MANIFEST_SUFFIX = ".json"


class BackupError(Exception):
    pass


# ---------- Байланыс параметрлері ----------


@dataclass
class Target:
    host: str
    port: str
    name: str
    user: str
    password: str

    @classmethod
    def from_settings(cls, alias_settings):
        return cls(
            host=alias_settings["HOST"] or "localhost",
            port=str(alias_settings["PORT"] or 5432),
            name=alias_settings["NAME"],
            user=alias_settings["USER"],
            password=alias_settings["PASSWORD"],
        )

    @classmethod
    def from_url(cls, url):
        parts = urlparse(url)
        if parts.scheme not in ("postgres", "postgresql") or not parts.path.strip("/"):
            raise BackupError("Target must be a postgresql://user:password@host:port/database URL.")
        return cls(
            host=parts.hostname or "localhost",
            port=str(parts.port or 5432),
            name=unquote(parts.path.lstrip("/")),
            user=unquote(parts.username or ""),
            password=unquote(parts.password or ""),
        )

    def env(self):
        env = dict(os.environ)
        env.update(
            {"PGHOST": self.host, "PGPORT": self.port, "PGUSER": self.user, "PGPASSWORD": self.password, "PGDATABASE": self.name}
        )
        return env

    def same_database(self, other):
        return (self.host, self.port, self.name) == (other.host, other.port, other.name)


def _run(args, env, what):
    result = subprocess.run(args, env=env, capture_output=True, text=True)
    if result.returncode != 0:
        raise BackupError(f"{what} failed (exit {result.returncode}): {result.stderr.strip()[-2000:]}")
    return result.stdout


def _sha256(path):
    digest = hashlib.sha256()
    with open(path, "rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def table_counts(cursor):
    cursor.execute(
        "SELECT table_name FROM information_schema.tables "
        "WHERE table_schema = 'public' AND table_type = 'BASE TABLE' ORDER BY table_name"
    )
    tables = [row[0] for row in cursor.fetchall()]
    counts = {}
    for table in tables:
        cursor.execute(f'SELECT count(*) FROM "{table}"')
        counts[table] = cursor.fetchone()[0]
    return counts


# ---------- Қоймалар ----------


class LocalStorage:
    def __init__(self, directory):
        self.root = Path(directory)
        self.root.mkdir(parents=True, exist_ok=True)

    def put(self, path, name):
        shutil.copyfile(path, self.root / name)
        return str(self.root / name)

    def list(self):
        return sorted(
            ((p.name, datetime.fromtimestamp(p.stat().st_mtime, tz=dt_timezone.utc)) for p in self.root.iterdir() if p.is_file()),
            key=lambda item: item[0],
        )

    def get(self, name, destination):
        shutil.copyfile(self.root / name, destination)

    def delete(self, name):
        (self.root / name).unlink(missing_ok=True)


class S3Storage:
    """S3-үйлесімді қойма (Cloudflare R2). Кілттер тек орта айнымалыларынан (NFR-06)."""

    def __init__(self):
        import boto3  # тек бұлтта қажет

        required = ["BACKUP_S3_ENDPOINT_URL", "BACKUP_S3_BUCKET", "BACKUP_S3_ACCESS_KEY_ID", "BACKUP_S3_SECRET_ACCESS_KEY"]
        missing = [name for name in required if not os.environ.get(name)]
        if missing:
            raise BackupError("Missing environment variables: " + ", ".join(missing))
        self.bucket = os.environ["BACKUP_S3_BUCKET"]
        self.prefix = os.environ.get("BACKUP_S3_PREFIX", "campusservice/").lstrip("/")
        self.client = boto3.client(
            "s3",
            endpoint_url=os.environ["BACKUP_S3_ENDPOINT_URL"],
            aws_access_key_id=os.environ["BACKUP_S3_ACCESS_KEY_ID"],
            aws_secret_access_key=os.environ["BACKUP_S3_SECRET_ACCESS_KEY"],
            region_name=os.environ.get("BACKUP_S3_REGION", "auto"),
        )

    def put(self, path, name):
        key = self.prefix + name
        self.client.upload_file(str(path), self.bucket, key)
        return f"s3://{self.bucket}/{key}"

    def list(self):
        items = []
        paginator = self.client.get_paginator("list_objects_v2")
        for page in paginator.paginate(Bucket=self.bucket, Prefix=self.prefix):
            for obj in page.get("Contents", []):
                items.append((obj["Key"][len(self.prefix):], obj["LastModified"]))
        return sorted(items, key=lambda item: item[0])

    def get(self, name, destination):
        self.client.download_file(self.bucket, self.prefix + name, str(destination))

    def delete(self, name):
        self.client.delete_object(Bucket=self.bucket, Key=self.prefix + name)


def storage_from_options(local_dir=None):
    return LocalStorage(local_dir) if local_dir else S3Storage()


# ---------- Көшірме жасау ----------


def create_backup(storage, retention_days=30, now=None):
    now = now or timezone.now()
    source = Target.from_settings(connection.settings_dict)
    stamp = now.strftime("%Y%m%dT%H%M%SZ")
    base = f"campusservice-{stamp}"
    started = time.monotonic()

    with tempfile.TemporaryDirectory() as tmp:
        dump_path = Path(tmp) / (base + DUMP_SUFFIX)
        # pg_dump пен манифесттегі жол сандары бір снапшоттан алынады: көшірме кезінде
        # жазба қосылса да, қалпына келтіру тексеруі нақты сәйкестікті талап ете алады.
        with transaction.atomic(), connection.cursor() as cursor:
            cursor.execute("SET TRANSACTION ISOLATION LEVEL REPEATABLE READ")
            cursor.execute("SELECT pg_export_snapshot()")
            snapshot = cursor.fetchone()[0]
            _run(
                [
                    "pg_dump", "--format=custom", "--no-owner", "--no-privileges",
                    f"--snapshot={snapshot}", "--file", str(dump_path),
                ],
                source.env(),
                "pg_dump",
            )
            counts = table_counts(cursor)
            cursor.execute("SHOW server_version")
            server_version = cursor.fetchone()[0]
        # Архив оқылатынын тексереміз: бұзылған көшірме «сәтті» деп саналмайды.
        _run(["pg_restore", "--list", str(dump_path)], source.env(), "pg_restore --list")
        manifest = {
            "created_at": now.isoformat(),
            "dump": dump_path.name,
            "size_bytes": dump_path.stat().st_size,
            "sha256": _sha256(dump_path),
            "server_version": server_version,
            "pg_dump_version": _run(["pg_dump", "--version"], source.env(), "pg_dump --version").strip(),
            "git_commit": os.environ.get("RENDER_GIT_COMMIT", ""),
            "tables": counts,
        }
        manifest_path = Path(tmp) / (base + MANIFEST_SUFFIX)
        manifest_path.write_text(json.dumps(manifest, ensure_ascii=False, indent=2), encoding="utf-8")

        location = storage.put(dump_path, dump_path.name)
        storage.put(manifest_path, manifest_path.name)

    deleted = prune(storage, retention_days, now)
    manifest.update(
        {"location": location, "deleted_old": deleted, "duration_seconds": round(time.monotonic() - started, 2)}
    )
    return manifest


def prune(storage, retention_days, now=None):
    """Сақтау мерзімінен ескі көшірмелерді жояды (NFR-08: 30 күн)."""
    now = now or timezone.now()
    border = now - timedelta(days=retention_days)
    deleted = []
    for name, modified in storage.list():
        if name.startswith("campusservice-") and modified < border:
            storage.delete(name)
            deleted.append(name)
    return deleted


# ---------- Қалпына келтіруді тексеру ----------


def _client_major():
    output = _run(["pg_restore", "--version"], dict(os.environ), "pg_restore --version")
    match = re.search(r"\(PostgreSQL\) (\d+)", output)
    if not match:
        raise BackupError(f"Unknown pg_restore version: {output.strip()}")
    return int(match.group(1))


def restore(dump_path, target, target_version):
    """Көшірмені бос дерекқорға қалпына келтіреді.

    pg_restore 17+ скрипттің басына «SET transaction_timeout» қосады; PostgreSQL 16 бұл параметрді
    білмейді. Сервер ескі болса, SQL скриптін psql арқылы орындап, тек осы жолды тақырыптан алып тастаймыз.
    """
    if target_version >= 170000 or _client_major() < 17:
        _run(
            ["pg_restore", "--no-owner", "--no-privileges", "--exit-on-error", "--dbname", target.name, str(dump_path)],
            target.env(),
            "pg_restore",
        )
        return
    script = _run(
        ["pg_restore", "--no-owner", "--no-privileges", "--file", "-", str(dump_path)], target.env(), "pg_restore"
    )
    lines = script.splitlines(keepends=True)
    header, body = lines[:100], lines[100:]
    header = [line for line in header if not line.startswith("SET transaction_timeout")]
    result = subprocess.run(
        ["psql", "--no-psqlrc", "--quiet", "-v", "ON_ERROR_STOP=1", "--single-transaction", "--dbname", target.name],
        input="".join(header + body),
        env=target.env(),
        capture_output=True,
        text=True,
    )
    if result.returncode != 0:
        raise BackupError(f"psql restore failed (exit {result.returncode}): {result.stderr.strip()[-2000:]}")


def latest_backup(storage):
    dumps = [name for name, _ in storage.list() if name.endswith(DUMP_SUFFIX)]
    if not dumps:
        raise BackupError("No backups found.")
    return dumps[-1]


def restore_check(storage, target_url, dump_name=None):
    target = Target.from_url(target_url)
    production = Target.from_settings(connection.settings_dict)
    if target.same_database(production):
        raise BackupError("Refusing to restore into the working database. Use a separate, empty database.")

    dump_name = dump_name or latest_backup(storage)
    manifest_name = dump_name[: -len(DUMP_SUFFIX)] + MANIFEST_SUFFIX
    started = time.monotonic()

    with tempfile.TemporaryDirectory() as tmp:
        dump_path = Path(tmp) / dump_name
        manifest_path = Path(tmp) / manifest_name
        storage.get(dump_name, dump_path)
        storage.get(manifest_name, manifest_path)
        manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
        if _sha256(dump_path) != manifest["sha256"]:
            raise BackupError("Checksum mismatch: the backup file is damaged.")

        import psycopg

        dsn = dict(host=target.host, port=target.port, dbname=target.name, user=target.user, password=target.password)
        with psycopg.connect(**dsn) as conn, conn.cursor() as cursor:
            cursor.execute(
                "SELECT count(*) FROM information_schema.tables WHERE table_schema = 'public'"
            )
            if cursor.fetchone()[0]:
                raise BackupError("The target database is not empty.")

        with psycopg.connect(**dsn) as conn, conn.cursor() as cursor:
            cursor.execute("SHOW server_version_num")
            target_version = int(cursor.fetchone()[0])
        restore(dump_path, target, target_version)

        with psycopg.connect(**dsn) as conn, conn.cursor() as cursor:
            restored = table_counts(cursor)

    expected = manifest["tables"]
    mismatches = {
        table: {"expected": expected.get(table), "restored": restored.get(table)}
        for table in sorted(set(expected) | set(restored))
        if expected.get(table) != restored.get(table)
    }
    return {
        "dump": dump_name,
        "backup_created_at": manifest["created_at"],
        "tables_checked": len(expected),
        "rows_checked": sum(expected.values()),
        "mismatches": mismatches,
        "ok": not mismatches,
        "restore_seconds": round(time.monotonic() - started, 2),
    }
