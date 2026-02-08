import asyncio
import os
import sys
from datetime import datetime
from pathlib import Path

# Добавляем корневую директорию проекта в sys.path
sys.path.append(".")

from app.api.schemas.models import Alert
from app.infrastructure import telegram


async def send_test_alert():
    """
    Отправляет тестовое оповещение в Telegram с прикрепленным изображением.
    """
    # Создаем временную директорию для изображения
    temp_image_dir = Path("temp_images")
    os.makedirs(temp_image_dir, exist_ok=True)

    # Создаем и сохраняем тестовое изображение
    # test_image_array = create_black_image()
    # image_path = save_image_to_temp_file(test_image_array, temp_image_dir, "test_alert_image.jpg")
    image_path = Path(
        "/home/mylendad/projects/fastapi_opencv_project/storage/1/2026-02-08/18-39-34-000.jpg"
    )

    test_alert = Alert(
        screen_id=999,
        timestamp=datetime.now(),
        type="test_alert",
        severity="info",
        description="Это тестовое сообщение от вашего бота с прикрепленным тестовым изображением!",
        thumb_path=str(image_path),
    )

    print(
        f"Попытка отправить тестовое оповещение в Telegram с изображением: {image_path}..."
    )
    await telegram.send_alert(test_alert, image_path=image_path)
    print("Тестовое оповещение отправлено (или попытка отправки завершена).")


if __name__ == "__main__":
    asyncio.run(send_test_alert())
