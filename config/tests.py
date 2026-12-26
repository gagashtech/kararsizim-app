from pathlib import Path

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
