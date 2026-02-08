import logging
import secrets

from app.config import settings
from fastapi import HTTPException, Security, status
from fastapi.security import APIKeyHeader

logger = logging.getLogger(__name__)

API_KEY = settings.API_SECRET_KEY
API_KEY_NAME = "X-API-Key"

api_key_header = APIKeyHeader(name=API_KEY_NAME, auto_error=True)


async def get_api_key(api_key: str = Security(api_key_header)):
    if not API_KEY:
        logger.critical(
            "API Key не настроен в .env файле (API_SECRET_KEY). Завершение работы."
        )
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="API Key не настроен на сервере",
        )

    if secrets.compare_digest(
        api_key, API_KEY
    ):  # безопасное сравнение строк, которое защищает от timing-атак при проверке секретных ключей
        logger.debug("API Key успешно проверен.")
        return api_key

    logger.warning(f"Попытка доступа с неверным API Key: '{api_key[:4]}...'")
    raise HTTPException(
        status_code=status.HTTP_403_FORBIDDEN,
        detail="Неверный или отсутствующий API Key",
    )
