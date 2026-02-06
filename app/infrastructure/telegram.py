import telebot
import yaml
from pathlib import Path
from typing import Dict, Any, Optional

from app.api.schemas.models import Alert

# Загрузка конфигурации
try:
    with open("config.yml", "r") as f:
        config = yaml.safe_load(f)
except FileNotFoundError:
    print("config.yml не найден. Пожалуйста, создайте его.")
    exit(1)

TELEGRAM_BOT_TOKEN = config.get("telegram", {}).get("bot_token")
TELEGRAM_CHAT_ID = config.get("telegram", {}).get("chat_id")

# Инициализация бота
if TELEGRAM_BOT_TOKEN and TELEGRAM_CHAT_ID:
    bot = telebot.TeleBot(TELEGRAM_BOT_TOKEN)
else:
    bot = None
    print("Внимание: Настройки Telegram бота (токен или chat_id) не найдены в config.yml. Оповещения Telegram будут отключены.")


async def send_alert(alert: Alert, image_path: Optional[Path] = None):
    """
    Отправляет оповещение в Telegram.

    Args:
        alert (Alert): Объект оповещения.
        image_path (Optional[Path]): Путь к изображению для прикрепления.
    """
    if not bot or not TELEGRAM_CHAT_ID:
        print(f"Оповещение Telegram не отправлено: бот не настроен или chat_id отсутствует. Дефект: {alert.description}")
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
                bot.send_photo(TELEGRAM_CHAT_ID, photo, caption=message_text, parse_mode="Markdown")
            print(f"Оповещение с изображением отправлено в Telegram для экрана {alert.screen_id}")
        else:
            bot.send_message(TELEGRAM_CHAT_ID, message_text, parse_mode="Markdown")
            print(f"Оповещение без изображения отправлено в Telegram для экрана {alert.screen_id}")
    except Exception as e:
        print(f"Ошибка при отправке оповещения в Telegram: {e}")

