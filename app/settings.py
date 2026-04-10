from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    app_name: str = "Finance WhatsApp Bot"
    app_version: str = "0.2.0"
    app_env: str = "development"
    app_base_url: str = "http://127.0.0.1:8000"

    database_url: str = "sqlite:///./finance.db"

    evolution_base_url: str = ""
    evolution_api_key: str = ""
    evolution_instance: str = ""
    evolution_webhook_secret: str = ""
    evolution_auto_reply: bool = True
    evolution_webhook_events: tuple[str, ...] = ("MESSAGES_UPSERT",)

    @property
    def is_sqlite(self) -> bool:
        return self.database_url.startswith("sqlite")


settings = Settings()
