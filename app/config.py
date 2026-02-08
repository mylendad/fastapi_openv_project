from functools import lru_cache
from pydantic_settings import BaseSettings, SettingsConfigDict

class Settings(BaseSettings):
    """
    Класс для управления настройками приложения, загружаемыми из .env файла.
    """
    LOG_LEVEL: str = "INFO"
    API_SECRET_KEY: str
    TELEGRAM_BOT_TOKEN: str
    TELEGRAM_CHAT_ID: str
    TELEGRAM_HYSTERESIS_INTERVAL_MINUTES: int = 60

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

@lru_cache
def get_settings() -> Settings:
    """
    Возвращает кэшированный экземпляр настроек.
    Использование lru_cache предотвращает многократное чтение .env файла.
    """
    return Settings()

# Экземпляр для удобного импорта в других модулях
settings = get_settings()
