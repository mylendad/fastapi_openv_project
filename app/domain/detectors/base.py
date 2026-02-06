import abc
from abc import ABC, abstractmethod
import numpy as np
from typing import List, Optional, Dict, Any

from app.api.schemas.models import Defect

class Detector(ABC):
    """
    Абстрактный базовый класс для всех детекторов дефектов экрана.
    """
    def __init__(self, config: Dict[str, Any]):
        self.config = config

    @abstractmethod
    def detect(self, current_frame: np.ndarray, history_frames: List[np.ndarray]) -> Optional[Defect]:
        """
        Обнаруживает дефект на текущем кадре, используя историю предыдущих кадров для временной стабильности.

        Args:
            current_frame (np.ndarray): Текущий кадр изображения (OpenCV-формат).
            history_frames (List[np.ndarray]): Список предыдущих кадров для анализа временной стабильности.

        Returns:
            Optional[Defect]: Объект Defect, если дефект обнаружен, иначе None.
        """
        pass
