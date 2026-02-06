import cv2
import numpy as np
from datetime import datetime
from typing import List, Optional, Dict, Any

from app.domain.detectors.base import Detector
from app.api.schemas.models import Defect

class ColorDetector(Detector):
    """
    Детектор для обнаружения цветового сдвига или затемнения.
    Анализирует изображение в цветовом пространстве LAB и сравнивает Delta E
    со средним цветом кадра относительно калиброванного эталона.
    """
    def __init__(self, config: Dict[str, Any]):
        super().__init__(config)
        self.delta_e_threshold = self.config["delta_e_threshold"]
        self.temporal_frames_n = self.config["temporal_frames_n"]
        self.temporal_frames_m = self.config["temporal_frames_m"]
        self.reference_color_lab = np.array(self.config.get("reference_color_lab", [50, 0, 0]), dtype=np.float32)

    def _calculate_delta_e(self, current_lab_color: np.ndarray) -> float:
        """
        Вычисляет Delta E (CIE76) между текущим цветом LAB и эталонным цветом LAB.
        """
        # Delta E (CIE76) - это просто евклидово расстояние в пространстве LAB
        return np.linalg.norm(current_lab_color - self.reference_color_lab)

    def _has_color_shift(self, frame: np.ndarray) -> bool:
        """
        Проверяет, есть ли цветовой сдвиг в одном кадре.
        """
        if frame.shape[2] != 3: # Должно быть цветным изображением
            # Если входной кадр не цветной, возвращаем False.
            # В реальной системе нужно гарантировать, что сюда приходят цветные кадры.
            return False 
        
        # Конвертируем в LAB
        lab_frame = cv2.cvtColor(frame, cv2.COLOR_BGR2LAB)
        
        # Вычисляем средний цвет LAB
        mean_lab_color = np.mean(lab_frame, axis=(0, 1))
        
        delta_e = self._calculate_delta_e(mean_lab_color)
        
        return delta_e > self.delta_e_threshold

    def detect(self, current_frame: np.ndarray, history_frames: List[np.ndarray]) -> Optional[Defect]:
        """
        Обнаруживает дефект "цветового сдвига/затемнения" с учетом временной стабильности.
        """
        
        recent_frames = [current_frame] + history_frames
        
        color_shift_count = 0
        for i, frame in enumerate(recent_frames):
            if i >= self.temporal_frames_m:
                break
            if self._has_color_shift(frame):
                color_shift_count += 1
        
        if color_shift_count >= self.temporal_frames_n:
            return Defect(
                type="color_shift",
                severity="medium",
                description=f"Обнаружен цветовой сдвиг/затемнение: Delta E превышает порог в {color_shift_count} из {min(len(recent_frames), self.temporal_frames_m)} последних кадров.",
                details={
                    "delta_e_threshold": self.delta_e_threshold,
                    "reference_color_lab": self.reference_color_lab.tolist(),
                    "temporal_frames_n": self.temporal_frames_n,
                    "temporal_frames_m": self.temporal_frames_m,
                    "frames_with_color_shift": color_shift_count
                }
            )
            
        return None
