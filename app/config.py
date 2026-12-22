from pydantic_settings import BaseSettings, SettingsConfigDict
from sqlalchemy.engine import URL, make_url
from sqlalchemy.exc import ArgumentError


class Settings(BaseSettings):
    APP_NAME: str = "Legal Client Tracker"
    DEBUG: bool = False
    DEMO_MODE: bool = False
    DATABASE_URL: str | None = None
    POSTGRES_HOST: str = "localhost"
    POSTGRES_PORT: int = 5432
    POSTGRES_DB: str = "legal_client_tracker"
    POSTGRES_USER: str = "legal_client_tracker"
    POSTGRES_PASSWORD: str = ""
    TELEGRAM_GATEWAY_URL: str = "https://gateway.vsigaev-cloud.ru/legal-client-tracker/botgateway/sendMessage"
    TELEGRAM_GATEWAY_KEY: str = ""
    TELEGRAM_CHAT_ID: str = ""
    RESEND_API_KEY: str = ""
    NOTIFICATION_EMAIL_FROM: str = ""
    NOTIFICATION_EMAIL_TO: str = ""

    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8", extra="ignore")

    @property
    def database_url(self) -> URL:
        if self.DATABASE_URL:
            try:
                return make_url(self.DATABASE_URL)
            except ArgumentError:
                raise ValueError("Некорректный DATABASE_URL") from None

        if not self.POSTGRES_PASSWORD:
            raise ValueError("Укажите POSTGRES_PASSWORD или DATABASE_URL")

        return URL.create(
            "postgresql+psycopg",
            username=self.POSTGRES_USER,
            password=self.POSTGRES_PASSWORD,
            host=self.POSTGRES_HOST,
            port=self.POSTGRES_PORT,
            database=self.POSTGRES_DB,
        )


settings = Settings()
