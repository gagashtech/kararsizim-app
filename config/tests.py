import json
import os
import subprocess
import sys
from pathlib import Path

from django.conf import settings
from django.test import SimpleTestCase

from .database import database_config


class DatabaseConfigTests(SimpleTestCase):
    def test_sqlite_without_url(self):
        for url in (None, ""):
            config = database_config(url, Path("/proje"))
            self.assertEqual(config["ENGINE"], "django.db.backends.sqlite3")
            self.assertEqual(config["NAME"], "/proje/db.sqlite3")
            self.assertNotIn("prepare_threshold", config.get("OPTIONS", {}))

    def test_postgres_settings_for_pooler(self):
        url = "postgresql://postgres.ref:p%40ss%23@host.pooler.supabase.com:6543/postgres"
        config = database_config(url, Path("/proje"))
        self.assertEqual(config["ENGINE"], "django.db.backends.postgresql")
        self.assertEqual((config["PORT"], config["PASSWORD"]), (6543, "p@ss#"))
        self.assertEqual(config["CONN_MAX_AGE"], 0)
        self.assertTrue(config["DISABLE_SERVER_SIDE_CURSORS"])
        self.assertEqual(config["OPTIONS"], {"sslmode": "require", "prepare_threshold": None})


class ProductionSettingsTests(SimpleTestCase):
    def load_settings(self, debug):
        """Ayarları ayrı bir süreçte, verilen DEBUG değeriyle yükler."""
        code = (
            "import json; from config import settings as s; print(json.dumps("
            "[s.SESSION_COOKIE_SECURE, s.CSRF_COOKIE_SECURE, list(s.SECURE_PROXY_SSL_HEADER)]))"
        )
        env = {**os.environ, "DEBUG": debug, "SECRET_KEY": "test", "DATABASE_URL": ""}
        output = subprocess.run(
            [sys.executable, "-c", code], cwd=settings.BASE_DIR, env=env,
            capture_output=True, text=True, check=True,
        ).stdout
        return json.loads(output)

    def test_secure_cookies_only_in_production(self):
        header = ["HTTP_X_FORWARDED_PROTO", "https"]
        self.assertEqual(self.load_settings("False"), [True, True, header])
        self.assertEqual(self.load_settings("True"), [False, False, header])

    def test_static_root(self):
        self.assertEqual(Path(settings.STATIC_ROOT), settings.BASE_DIR / "staticfiles")
