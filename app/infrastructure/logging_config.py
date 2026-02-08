import logging
import logging.config
from pathlib import Path

from app.config import settings # Импортируем новый Pydantic-конфиг

LOGS_DIR = Path("logs")
LOGS_DIR.mkdir(exist_ok=True) # Создаем директорию для логов

def setup_logging():
    log_level = settings.LOG_LEVEL.upper()

    logging_config = {
        "version": 1,
        "disable_existing_loggers": False,
        "formatters": {
            "standard": {
                "format": "[%(asctime)s] [%(process)d] [%(levelname)s] %(name)s: %(message)s",
                "datefmt": "%Y-%m-%d %H:%M:%S"
            },
        },
        "handlers": {
            "console": {
                "class": "logging.StreamHandler",
                "formatter": "standard",
                "level": log_level,
            },
            "file": {
                "class": "logging.handlers.RotatingFileHandler",
                "formatter": "standard",
                "level": log_level,
                "filename": LOGS_DIR / "app.log",
                "maxBytes": 10485760, # 10 MB
                "backupCount": 5,
                "encoding": "utf8"
            },
            "error_file": {
                "class": "logging.handlers.RotatingFileHandler",
                "formatter": "standard",
                "level": "ERROR", # Только ошибки
                "filename": LOGS_DIR / "error.log",
                "maxBytes": 10485760, # 10 MB
                "backupCount": 5,
                "encoding": "utf8"
            }
        },
        "root": {
            "handlers": ["console", "file", "error_file"],
            "level": log_level,
        },
        "loggers": {
            "uvicorn.error": {
                "level": log_level,
            },
            "uvicorn.access": {
                "handlers": ["console", "file"],
                "level": log_level,
                "propagate": False
            },
        }
    }
    logging.config.dictConfig(logging_config)

