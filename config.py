from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8", extra="ignore")

    BOT_TOKEN: str
    REMNAWAVE_BASE_URL: str
    REMNAWAVE_TOKEN: str

    SUPPORT_USERNAME: str = "support"
    SUPPORT_URL: str | None = None
    PERSONAL_CABINET_URL: str | None = None


settings = Settings()
