import cv2
import numpy as np
from datetime import datetime
from typing import List, Optional, Dict, Any

from app.domain.detectors.base import Detector
from app.api.schemas.models import Defect

class StripesDetector(Detector):
    """
    Детектор для обнаружения полос или дефектов квадрантов на экране.
    Анализирует проекции яркости по строкам и столбцам на предмет значительных отклонений.
    """
    def __init__(self, config: Dict[str, Any]):
        super().__init__(config)
        self.deviation_threshold = self.config["deviation_threshold"]
        self.temporal_frames_n = self.config["temporal_frames_n"]
        self.temporal_frames_m = self.config["temporal_frames_m"]

    def _has_stripes(self, frame: np.ndarray) -> bool:
        """
        Проверяет наличие полос в одном кадре путем анализа проекций яркости.
        """
        if len(frame.shape) == 3:
            gray_frame = cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY)
        else:
            gray_frame = frame

        h, w = gray_frame.shape

        # Горизонтальная проекция (средняя яркость по каждой строке)
        row_means = np.mean(gray_frame, axis=1)
        # Вертикальная проекция (средняя яркость по каждому столбцу)
        col_means = np.mean(gray_frame, axis=0)

        def check_deviation(projection: np.ndarray, threshold: float) -> bool:
            if len(projection) == 0:
                return False
            mean_val = np.mean(projection)
            if mean_val == 0: # Избегаем деления на ноль, если изображение полностью черное
                return False
            # Вычисляем относительное отклонение
            max_relative_deviation = np.max(np.abs(projection - mean_val) / mean_val)
            return max_relative_deviation > threshold

        has_horizontal_stripes = check_deviation(row_means, self.deviation_threshold)
        has_vertical_stripes = check_deviation(col_means, self.deviation_threshold)
        
        return has_horizontal_stripes or has_vertical_stripes

    def detect(self, current_frame: np.ndarray, history_frames: List[np.ndarray]) -> Optional[Defect]:
        """
        Обнаруживает дефект "полос" с учетом временной стабильности.
        """
        
        recent_frames = [current_frame] + history_frames
        
        stripes_count = 0
        for i, frame in enumerate(recent_frames):
            if i >= self.temporal_frames_m:
                break
            if self._has_stripes(frame):
                stripes_count += 1
        
        if stripes_count >= self.temporal_frames_n:
            return Defect(
                type="stripes",
                severity="medium",
                description=f"Обнаружены полосы: значительные отклонения в проекциях яркости в {stripes_count} из {min(len(recent_frames), self.temporal_frames_m)} последних кадров.",
                details={
                    "deviation_threshold": self.deviation_threshold,
                    "temporal_frames_n": self.temporal_frames_n,
                    "temporal_frames_m": self.temporal_frames_m,
                    "frames_with_stripes": stripes_count
                }
            )
            
        return None
