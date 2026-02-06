import cv2
import numpy as np
from datetime import datetime
from typing import List, Optional, Dict, Any

from app.domain.detectors.base import Detector
from app.api.schemas.models import Defect

class BlackDetector(Detector):
    """
    Детектор для обнаружения "черного экрана" или отсутствия подсветки.
    Обнаруживает кадры с низкой средней яркостью и низкой дисперсией.
    """

    def __init__(self, config: Dict[str, Any]):
        super().__init__(config)
        self.mean_brightness_threshold = self.config[
            "mean_brightness_threshold"
        ]  # средний порог яркости
        self.variance_threshold = self.config["variance_threshold"]  # порог дисперсии
        self.temporal_frames_n = self.config["temporal_frames_n"]  # N временных кадров
        self.temporal_frames_m = self.config["temporal_frames_m"]  # M временных кадров

    def _is_black_frame(self, frame: np.ndarray) -> bool:
        """
        Проверяет, является ли кадр черным на основе средней яркости и дисперсии.
        """
        if (
            len(frame.shape) == 3
        ):  # Если цветное изображение, конвертируем в оттенки серого
            gray_frame = cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY)
        else:
            gray_frame = frame

        mean_brightness = np.mean(gray_frame)
        variance = np.var(gray_frame)

        return (
            mean_brightness < self.mean_brightness_threshold
            and variance < self.variance_threshold
        )

    def detect(
        self, current_frame: np.ndarray, history_frames: List[np.ndarray]
    ) -> Optional[Defect]:
        """
        Обнаруживает дефект "черного экрана" с учетом временной стабильности.

        Args:
            current_frame (np.ndarray): Текущий кадр изображения.
            history_frames (List[np.ndarray]): Список предыдущих кадров.

        Returns:
            Optional[Defect]: Объект Defect, если дефект "черного экрана" подтвержден, иначе None.
        """

        recent_frames = [current_frame] + history_frames

        black_frame_count = 0
        for i, frame in enumerate(recent_frames):
            if i >= self.temporal_frames_m:  # Проверяем только последние M кадров
                break
            if self._is_black_frame(frame):
                black_frame_count += 1

        if black_frame_count >= self.temporal_frames_n:
            return Defect(
                type="black_screen",
                severity="high",
                description=f"Обнаружен черный экран: средняя яркость и дисперсия ниже пороговых значений в {black_frame_count} из {min(len(recent_frames), self.temporal_frames_m)} последних кадров.",
                details={
                    "mean_brightness_threshold": self.mean_brightness_threshold,
                    "variance_threshold": self.variance_threshold,
                    "temporal_frames_n": self.temporal_frames_n,
                    "temporal_frames_m": self.temporal_frames_m,
                    "black_frames_detected": black_frame_count,
                },
            )

        return None
