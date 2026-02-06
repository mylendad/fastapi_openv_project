from fastapi import APIRouter, UploadFile, File, Form, BackgroundTasks
from datetime import datetime
from typing import Annotated

from app.infrastructure import storage
from app.services.analyzer import analyzer_service # Импортируем синглтон AnalyzerService

router = APIRouter(
    prefix="/api/v1", # Добавим префикс для версионирования API
    tags=["snapshots"], # Теги для группировки в документации
)

async def process_snapshot_background(screen_id: int, timestamp: datetime, file_path: str):
    """
    Background task to trigger further analysis.
    """
    print(f"Snapshot saved to: {file_path}. Triggering analysis for screen_id: {screen_id}...")
    await analyzer_service.analyze_snapshot(screen_id, timestamp, file_path)
    print(f"Analysis completed for screen_id: {screen_id}, timestamp: {timestamp}")

@router.post("/upload", status_code=202)
async def upload_snapshot(
    background_tasks: BackgroundTasks,
    screen_id: Annotated[int, Form()],
    timestamp: Annotated[datetime, Form()],
    file: UploadFile = File(...)
):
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
    background_tasks.add_task(process_snapshot_background, screen_id, timestamp, str(file_path))

    return {
        "message": "Snapshot received and queued for processing",
        "screen_id": screen_id,
        "timestamp": timestamp.isoformat(),
        "filename": file.filename
    }

