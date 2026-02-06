import cv2
import numpy as np
import imagehash
from datetime import datetime
from typing import List, Optional, Dict, Any

from app.domain.detectors.base import Detector
from app.api.schemas.models import Defect
from PIL import Image # imagehash работает с Pillow Images

class FreezeDetector(Detector):
    """
    Детектор для обнаружения "замороженного кадра" с использованием pHash.
    Сравнивает pHash текущего кадра с pHash предыдущих кадров для выявления неподвижности.
    """
    def __init__(self, config: Dict[str, Any]):
        super().__init__(config)
        self.phash_threshold = self.config["phash_threshold"]
        self.temporal_frames_n = self.config["temporal_frames_n"]
        self.temporal_frames_m = self.config["temporal_frames_m"]

    def _calculate_phash(self, frame: np.ndarray) -> imagehash.ImageHash:
        """
        Вычисляет pHash для заданного кадра.
        Конвертирует кадр OpenCV в Pillow Image.
        """
        if len(frame.shape) == 3: # Если цветное изображение
            frame_rgb = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
            pil_image = Image.fromarray(frame_rgb)
        else: # Если оттенки серого
            pil_image = Image.fromarray(frame)
        return imagehash.phash(pil_image)

    def detect(self, current_frame: np.ndarray, history_frames: List[np.ndarray]) -> Optional[Defect]:
        """
        Обнаруживает дефект "замороженного кадра" с учетом временной стабильности.

        Args:
            current_frame (np.ndarray): Текущий кадр изображения.
            history_frames (List[np.ndarray]): Список предыдущих кадров.

        Returns:
            Optional[Defect]: Объект Defect, если дефект "замороженного кадра" подтвержден, иначе None.
        """
        
        # Берем текущий кадр и до M-1 предыдущих кадров
        relevant_frames = [current_frame] + history_frames[:self.temporal_frames_m - 1]
        
        if len(relevant_frames) < self.temporal_frames_n:
            # Недостаточно кадров для проверки временной стабильности
            return None

        # Вычисляем pHash для всех релевантных кадров
        phash_list = [self._calculate_phash(frame) for frame in relevant_frames]

        frozen_pairs_count = 0
        for i in range(1, len(phash_list)):
            # Сравниваем текущий кадр с предыдущим в последовательности
            if (phash_list[i-1] - phash_list[i]) <= self.phash_threshold:
                frozen_pairs_count += 1
        
        # Если количество "замороженных" пар >= N-1, это означает, что N последовательных кадров похожи
        if frozen_pairs_count >= (self.temporal_frames_n - 1):
            return Defect(
                type="freeze_frame",
                severity="high",
                description=f"Обнаружен замороженный кадр: {self.temporal_frames_n} из {len(relevant_frames)} последних кадров практически идентичны (phash).",
                details={
                    "phash_threshold": self.phash_threshold,
                    "temporal_frames_n": self.temporal_frames_n,
                    "temporal_frames_m": self.temporal_frames_m,
                    "frozen_pairs_count": frozen_pairs_count
                }
            )
        
        return None
