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
