from datetime import datetime
from typing import Any, Dict, List, Optional

from pydantic import BaseModel


class Defect(BaseModel):
    """
    Базовая модель для обнаруженных дефектов
    """

    type: str  # Тип дефекта ("black", "freeze", "stripes")
    severity: str  # Степень серьезности ("low", "medium", "high")
    description: str  # Описание дефекта
    detection_time: datetime = datetime.now()
    # Дополнительные поля могут быть добавлены конкретными детекторами
    details: Optional[Dict[str, Any]] = None  # Для специфичных деталей детектора


class ScreenStatus(BaseModel):
    """
    Модель для статуса экрана в определенный момент времени
    """

    screen_id: int
    timestamp: datetime
    health_score: Optional[int] = None  # Общий балл
    flags: Dict[
        str, Any
    ] = {}  # Флаги, установленные детекторами (например, {"black_detected": True})
    detected_defects: List[Defect] = []  # Список обнаруженных дефектов


class Alert(BaseModel):
    """
    Модель для оповещения о дефекте
    """

    alert_id: Optional[int] = None  # Будет заполняться БД
    screen_id: int
    timestamp: datetime
    type: str  # Тип оповещения (например, "persistent_black_screen")
    severity: str
    description: str
    thumb_path: Optional[str] = None  # Путь к миниатюре изображения, если доступно
    related_defects: List[Defect] = []  # Дефекты, которые привели к оповещению


class UploadSuccessResponse(BaseModel):
    """
    Модель для успешного ответа после загрузки файла.
    """

    message: str = "Snapshot uploaded successfully"
    screen_id: int
    timestamp: datetime
    file_path: str
