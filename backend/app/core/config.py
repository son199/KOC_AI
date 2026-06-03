import os
from pydantic_settings import BaseSettings, SettingsConfigDict

class Settings(BaseSettings):
    DATABASE_URL: str
    REDIS_URL: str
    SECRET_KEY: str
    GEMINI_API_KEY: str
    OMNIVOICE_API_KEY: str
    STORAGE_BASE_PATH: str = "/app/data/kocs"
    GOOGLE_SESSION_FILE: str
    GROK_SESSION_FILE: str
    GOOGLE_FLOW_CDP_URL: str | None = None
    PLAYWRIGHT_HEADLESS: bool = True
    ACCESS_TOKEN_EXPIRE_MINUTES: int = 30

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore"
    )

settings = Settings()
