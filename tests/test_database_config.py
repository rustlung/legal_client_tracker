import pytest

from app.config import Settings


def test_postgres_url_preserves_special_password_characters():
    password = "a@b:/?#% c"
    settings = Settings(_env_file=None, DATABASE_URL=None, POSTGRES_PASSWORD=password)

    url = settings.database_url

    assert url.drivername == "postgresql+psycopg"
    assert url.password == password
    assert url.database == "legal_client_tracker"


def test_missing_database_credentials_has_clear_error():
    settings = Settings(_env_file=None, DATABASE_URL=None, POSTGRES_PASSWORD="")

    with pytest.raises(ValueError, match="POSTGRES_PASSWORD или DATABASE_URL"):
        _ = settings.database_url


def test_legacy_bot_token_in_existing_env_is_ignored(tmp_path):
    env_file = tmp_path / "legacy.env"
    env_file.write_text("TELEGRAM_BOT_TOKEN=obsolete-test-value\n", encoding="utf-8")

    settings = Settings(_env_file=env_file)

    assert not hasattr(settings, "TELEGRAM_BOT_TOKEN")
    assert settings.TELEGRAM_GATEWAY_KEY == ""
