import logging
from datetime import datetime
from pathlib import Path
from typing import Annotated

from app.api.schemas.models import UploadSuccessResponse
from app.api.security import get_api_key
from app.infrastructure import storage
from fastapi import APIRouter, BackgroundTasks, Depends, File, Form, UploadFile

from fastapi_opencv_project.app.services.analyzer import analyzer_service

logger = logging.getLogger(__name__)

router = APIRouter(
    prefix="/api/v1",
    tags=["snapshots"],
)


async def process_snapshot_background(
    screen_id: int, timestamp: datetime, file_path: Path
):
    """
    Фоновая задача для запуска дальнейшего анализа.
    """
    logger.info(
        f"Снимок сохранен: {file_path}. Запускаю анализ для screen_id: {screen_id}..."
    )
    # TODO: Реализовать analyzer_service.analyze_snapshot
    await analyzer_service.analyze_snapshot(screen_id, timestamp, file_path)
    logger.info(f"Анализ для screen_id: {screen_id}, timestamp: {timestamp}")


@router.post("/upload", status_code=202, response_model=UploadSuccessResponse)
async def upload_snapshot(
    background_tasks: BackgroundTasks,
    screen_id: Annotated[int, Form()],
    timestamp: Annotated[datetime, Form()],
    file: Annotated[UploadFile, File()],
    api_key: str = Depends(get_api_key),  # Добавляем зависимость для проверки API ключа
) -> UploadSuccessResponse:  # Указываем тип возвращаемого значения
    """
    Принимает снимок в формате JPEG с камеры, а также screen_id и timestamp.

    Фактическое сохранение изображения и его последующая обработка делегируются фоновой задаче,
    чтобы API не блокировался и отвечал мгновенно.
    """
    # Мы не передаем все содержимое файла в фоновую задачу,
    # чтобы уменьшить потребление памяти. Сначала сохраняем, потом передаем путь.
    file_content = await file.read()
    file_path = await storage.save_snapshot(screen_id, timestamp, file_content)

    # В фоновую задачу передаем только путь к файлу и метаданные
    background_tasks.add_task(
        process_snapshot_background, screen_id, timestamp, file_path
    )

    return UploadSuccessResponse(
        message="Снимок получен и поставлен в очередь на обработку",
        screen_id=screen_id,
        timestamp=timestamp,
        file_path=str(file_path),  # Возвращаем строковое представление пути
    )
