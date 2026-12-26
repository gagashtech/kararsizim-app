import dj_database_url


def database_config(url, base_dir):
    """DATABASE_URL boşsa SQLite; PostgreSQL ise Supabase pooler'a uygun ayarlar."""
    if not url:
        return dj_database_url.parse(f"sqlite:///{base_dir / 'db.sqlite3'}")

    config = dj_database_url.parse(url)
    if config["ENGINE"] != "django.db.backends.postgresql":
        return config

    config = dj_database_url.parse(
        url, conn_max_age=0, ssl_require=True, disable_server_side_cursors=True
    )
    # Transaction pooler (6543) prepared statement desteklemiyor.
    config.setdefault("OPTIONS", {})["prepare_threshold"] = None
    return config
