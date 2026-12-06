"""4-кезең: Render конфигурациясы, HTTPS баптаулары, /health/ және DATABASE_URL (docs/adr/0003)."""
import os
import re
import secrets
import subprocess
import sys
from pathlib import Path
from unittest import mock

from django.test import SimpleTestCase, TestCase, override_settings
from django.urls import reverse

from config.settings import database_from_env

ROOT = Path(__file__).resolve().parent.parent

HTTPS_SETTINGS = {
    "SECURE_PROXY_SSL_HEADER": ("HTTP_X_FORWARDED_PROTO", "https"),
    "SECURE_SSL_REDIRECT": True,
    "SECURE_REDIRECT_EXEMPT": [r"^health/$"],
    "SECURE_HSTS_SECONDS": 2592000,
    "SECURE_HSTS_INCLUDE_SUBDOMAINS": True,
    "SESSION_COOKIE_SECURE": True,
    "CSRF_COOKIE_SECURE": True,
}


def run_manage(*args, **env):
    """manage.py командасын жеке процесте басқа орта айнымалыларымен орындайды."""
    full_env = {**os.environ, **env}
    return subprocess.run(
        [sys.executable, str(ROOT / "manage.py"), *args], env=full_env, capture_output=True, text=True, cwd=ROOT
    )


@override_settings(**HTTPS_SETTINGS)
class HttpsTests(TestCase):
    def test_http_is_redirected_to_https(self):
        response = self.client.get(reverse("home"))
        self.assertEqual(response.status_code, 301)
        self.assertTrue(response["Location"].startswith("https://"))

    def test_https_behind_proxy_gets_hsts(self):
        response = self.client.get(reverse("home"), HTTP_X_FORWARDED_PROTO="https")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response["Strict-Transport-Security"], "max-age=2592000; includeSubDomains")
        self.assertEqual(response["X-Frame-Options"], "DENY")
        self.assertEqual(response["X-Content-Type-Options"], "nosniff")

    def test_health_check_works_over_internal_http(self):
        response = self.client.get(reverse("health"))
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json(), {"status": "ok", "database": "postgresql"})


class HealthFailureTests(TestCase):
    def test_health_reports_database_failure(self):
        with mock.patch("core.views.connection.cursor", side_effect=Exception("db down")):
            response = self.client.get(reverse("health"))
        self.assertEqual(response.status_code, 503)
        self.assertEqual(response.json()["database"], "unavailable")


class ProductionSettingsTests(SimpleTestCase):
    def test_deploy_check_has_no_warnings(self):
        result = run_manage(
            "check", "--deploy", "--fail-level", "WARNING",
            DJANGO_HTTPS="1", DJANGO_DEBUG="0", DJANGO_SECRET_KEY=secrets.token_urlsafe(50),
            RENDER_EXTERNAL_HOSTNAME="campusservice.onrender.com",
        )
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)

    def test_render_hostname_is_allowed_and_trusted(self):
        code = "from django.conf import settings as s; print(s.ALLOWED_HOSTS, s.CSRF_TRUSTED_ORIGINS)"
        result = run_manage("shell", "-c", code, RENDER_EXTERNAL_HOSTNAME="campusservice.onrender.com")
        self.assertIn("'campusservice.onrender.com'", result.stdout)
        self.assertIn("'https://campusservice.onrender.com'", result.stdout)

    def test_database_url_is_parsed(self):
        url = "postgresql://campus%40user:p%40ss@dpg-abc-a:5432/campusservice"
        with mock.patch.dict(os.environ, {"DATABASE_URL": url}):
            self.assertEqual(
                database_from_env(),
                {"NAME": "campusservice", "USER": "campus@user", "PASSWORD": "p@ss", "HOST": "dpg-abc-a", "PORT": "5432"},
            )

    def test_postgres_variables_are_used_without_database_url(self):
        env = {"POSTGRES_DB": "db1", "POSTGRES_USER": "u1", "POSTGRES_PASSWORD": "p1", "POSTGRES_HOST": "h1", "POSTGRES_PORT": "6543"}
        with mock.patch.dict(os.environ, env):
            os.environ.pop("DATABASE_URL", None)
            self.assertEqual(database_from_env(), {"NAME": "db1", "USER": "u1", "PASSWORD": "p1", "HOST": "h1", "PORT": "6543"})


class RenderBlueprintTests(SimpleTestCase):
    """render.yaml мазмұнын қарапайым мәтін ретінде тексеру (YAML кітапханасыз)."""

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.text = (ROOT / "render.yaml").read_text(encoding="utf-8")

    def test_one_region_for_all_resources(self):
        self.assertEqual(set(re.findall(r"^\s+region: (\S+)", self.text, re.M)), {"frankfurt"})
        self.assertEqual(len(re.findall(r"^\s+region: ", self.text, re.M)), 3)

    def test_web_service_settings(self):
        for line in (
            "healthCheckPath: /health/",
            "preDeployCommand: docker/predeploy.sh",
            "plan: 0.5c-512mb",
            "autoDeployTrigger: checksPass",
            "key: DJANGO_HTTPS",
            "generateValue: true",
        ):
            with self.subTest(line=line):
                self.assertIn(line, self.text)

    def test_commands_have_no_shell_operators(self):
        # Docker сервисінде Render командаларды shell-сіз береді: `&&`, `;`, `|` аргументке айналады.
        commands = re.findall(r"^\s+(?:preDeployCommand|dockerCommand|startCommand): (.+)$", self.text, re.M)
        self.assertTrue(commands)
        for command in commands:
            with self.subTest(command=command):
                self.assertNotRegex(command.split(" #")[0], r"&&|\|\||;|\|")

    def test_predeploy_script_is_in_the_image(self):
        script = (ROOT / "docker" / "predeploy.sh").read_text(encoding="utf-8")
        self.assertIn("set -e", script)
        self.assertIn("python manage.py migrate --noinput", script)
        self.assertIn("python manage.py translate_news", script)
        self.assertTrue(os.access(ROOT / "docker" / "predeploy.sh", os.X_OK))
        dockerfile = ROOT / "Dockerfile"  # образ ішінде Dockerfile жоқ, тек репозиторийде тексеріледі
        if dockerfile.exists():
            self.assertIn("docker/predeploy.sh", dockerfile.read_text(encoding="utf-8").split("COPY src")[0])

    def test_database_and_backup_job(self):
        for line in (
            "plan: 0.1c-256mb",
            "diskSizeGB: 1",
            'postgresMajorVersion: "16"',
            "ipAllowList: []",
            'schedule: "30 21 * * *"',
            "dockerCommand: python manage.py backup_db",
            'value: "30"',
        ):
            with self.subTest(line=line):
                self.assertIn(line, self.text)

    def test_no_secret_values_in_blueprint(self):
        for key in (
            "BACKUP_S3_ACCESS_KEY_ID", "BACKUP_S3_SECRET_ACCESS_KEY", "BACKUP_S3_ENDPOINT_URL", "BACKUP_S3_BUCKET",
            "AVATAR_S3_ACCESS_KEY_ID", "AVATAR_S3_SECRET_ACCESS_KEY", "AVATAR_S3_ENDPOINT_URL", "AVATAR_S3_BUCKET",
            "BAGDAR_LLM_API_KEY", "BAGDAR_LLM_BASE_URL", "BAGDAR_LLM_MODEL",
        ):
            with self.subTest(key=key):
                self.assertRegex(self.text, rf"key: {key}[^\n]*\n\s+sync: false")
        self.assertNotRegex(self.text, r"(?i)password\s*:")
