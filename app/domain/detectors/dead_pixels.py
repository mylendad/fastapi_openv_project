import cv2
import numpy as np
from datetime import datetime
from typing import List, Optional, Dict, Any

from app.domain.detectors.base import Detector
from app.api.schemas.models import Defect

class DeadPixelsDetector(Detector):
    """
    Детектор для обнаружения битых пикселей или их кластеров.
    Использует медианную фильтрацию, анализ разницы от локального окружения
    и анализ связанных компонент.
    """
    def __init__(self, config: Dict[str, Any]):
        super().__init__(config)
        self.cluster_min_size = self.config["cluster_min_size"]
        self.temporal_frames_n = self.config["temporal_frames_n"]
        self.temporal_frames_m = self.config["temporal_frames_m"]
        self.pixel_deviation_threshold = self.config.get("pixel_deviation_threshold", 30) # Порог отклонения пикселя от медианы локального окружения
        self.median_blur_ksize = self.config.get("median_blur_ksize", 5) # Размер ядра медианного фильтра (должен быть нечетным)

        if self.median_blur_ksize % 2 == 0:
            raise ValueError("median_blur_ksize должен быть нечетным.")

    def _find_dead_pixel_clusters(self, frame: np.ndarray) -> List[Dict[str, Any]]:
        """
        Находит кластеры "битых пикселей" в одном кадре.
        """
        if len(frame.shape) == 3:
            gray_frame = cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY)
        else:
            gray_frame = frame

        # Применяем медианный фильтр для сглаживания и получения локального фона
        blurred_frame = cv2.medianBlur(gray_frame, self.median_blur_ksize)

        # Вычисляем абсолютную разницу между оригиналом и сглаженным изображением
        diff_frame = cv2.absdiff(gray_frame, blurred_frame)

        # Бинаризуем изображение разницы
        _, binary_diff = cv2.threshold(diff_frame, self.pixel_deviation_threshold, 255, cv2.THRESH_BINARY)

        # Морфологическое открытие для удаления шума (опционально, но полезно)
        kernel = np.ones((3,3), np.uint8)
        binary_diff = cv2.morphologyEx(binary_diff, cv2.MORPH_OPEN, kernel)

        # Анализ связанных компонент
        num_labels, labels, stats, centroids = cv2.connectedComponentsWithStats(binary_diff, 8, cv2.CV_32S)

        # stats: [x, y, width, height, area] для каждой компоненты
        # labels: массив с метками компонент
        
        found_clusters = []
        for i in range(1, num_labels): # Игнорируем фон (метка 0)
            area = stats[i, cv2.CC_STAT_AREA]
            if area >= self.cluster_min_size:
                x = stats[i, cv2.CC_STAT_LEFT]
                y = stats[i, cv2.CC_STAT_TOP]
                w = stats[i, cv2.CC_STAT_WIDTH]
                h = stats[i, cv2.CC_STAT_HEIGHT]
                centroid = centroids[i]

                found_clusters.append({
                    "area": area,
                    "bbox": (x, y, w, h),
                    "centroid": (centroid[0], centroid[1])
                })
        return found_clusters

    def detect(self, current_frame: np.ndarray, history_frames: List[np.ndarray]) -> Optional[Defect]:
        """
        Обнаруживает дефект "битых пикселей" или кластеров с учетом временной стабильности.
        """
        
        recent_frames = [current_frame] + history_frames
        
        frames_with_clusters = 0
        all_detected_clusters = []

        for i, frame in enumerate(recent_frames):
            if i >= self.temporal_frames_m:
                break
            clusters = self._find_dead_pixel_clusters(frame)
            if clusters:
                frames_with_clusters += 1
                all_detected_clusters.extend(clusters) # Собираем все обнаруженные кластеры

        if frames_with_clusters >= self.temporal_frames_n:
            return Defect(
                type="dead_pixels",
                severity="high",
                description=f"Обнаружены кластеры битых пикселей в {frames_with_clusters} из {min(len(recent_frames), self.temporal_frames_m)} последних кадров.",
                details={
                    "cluster_min_size": self.cluster_min_size,
                    "pixel_deviation_threshold": self.pixel_deviation_threshold,
                    "median_blur_ksize": self.median_blur_ksize,
                    "temporal_frames_n": self.temporal_frames_n,
                    "temporal_frames_m": self.temporal_frames_m,
                    "frames_with_clusters_detected": frames_with_clusters,
                    "detected_clusters_details": all_detected_clusters[:5] # Ограничим детали для лога
                }
            )
            
        return None
