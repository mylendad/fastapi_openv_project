import telebot
from pathlib import Path
from typing import Optional
from fastapi.concurrency import run_in_threadpool
import logging

from app.api.schemas.models import Alert
from app.config import settings # Импортируем новый Pydantic-конфиг

logger = logging.getLogger(__name__)

TELEGRAM_BOT_TOKEN = settings.TELEGRAM_BOT_TOKEN
TELEGRAM_CHAT_ID = settings.TELEGRAM_CHAT_ID

# Инициализация бота
if TELEGRAM_BOT_TOKEN and "YOUR_TELEGRAM" not in TELEGRAM_BOT_TOKEN and TELEGRAM_CHAT_ID:
    bot = telebot.TeleBot(TELEGRAM_BOT_TOKEN)
else:
    bot = None
    logger.warning("Внимание: Настройки Telegram бота (TELEGRAM_BOT_TOKEN или TELEGRAM_CHAT_ID) не найдены в .env или не изменены. Оповещения Telegram будут отключены.")


async def send_alert(alert: Alert, image_path: Optional[Path] = None):
    """
    Отправляет оповещение в Telegram.

    Args:
        alert (Alert): Объект оповещения.
        image_path (Optional[Path]): Путь к изображению для прикрепления.
    """
    if not bot or not TELEGRAM_CHAT_ID:
        logger.warning(f"Оповещение Telegram не отправлено: бот не настроен или chat_id отсутствует. Дефект: {alert.description}")
        return

    message_text = f"🚨 **Оповещение о дефекте!** 🚨\n\n" \
                   f"**Экран ID:** {alert.screen_id}\n" \
                   f"**Тип дефекта:** {alert.type}\n" \
                   f"**Серьезность:** {alert.severity}\n" \
                   f"**Описание:** {alert.description}\n" \
                   f"**Время:** {alert.timestamp.strftime('%Y-%m-%d %H:%M:%S')}"
    
    try:
        if image_path and image_path.exists():
            with open(image_path, "rb") as photo:
                await run_in_threadpool(
                    bot.send_photo, TELEGRAM_CHAT_ID, photo, caption=message_text, parse_mode="Markdown"
                )
            logger.info(f"Оповещение с изображением отправлено в Telegram для экрана {alert.screen_id}")
        else:
            await run_in_threadpool(
                bot.send_message, TELEGRAM_CHAT_ID, message_text, parse_mode="Markdown"
            )
            logger.info(f"Оповещение без изображения отправлено в Telegram для экрана {alert.screen_id}")
    except Exception as e:
        logger.error(f"Ошибка при отправке оповещения в Telegram: {e}")
