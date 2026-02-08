import logging
import sys
from datetime import datetime, timedelta
from pathlib import Path
from typing import Any, Dict, List, Type

import cv2
import numpy as np
import yaml
from app.api.schemas.models import Alert, Defect, ScreenStatus
from app.domain.detectors.base import Detector
from app.domain.detectors.black import BlackDetector
from app.domain.detectors.color import ColorDetector
from app.domain.detectors.dead_pixels import DeadPixelsDetector
from app.domain.detectors.freeze import FreezeDetector
from app.domain.detectors.stripes import StripesDetector
from app.infrastructure import (  # Импортируем модули инфраструктуры
    db,
    storage,
    telegram,
)

logger = logging.getLogger(__name__)

# Карта детекторов
DETECTOR_MAP: Dict[str, Type[Detector]] = {
    "black": BlackDetector,
    "freeze": FreezeDetector,
    "stripes": StripesDetector,
    "dead_pixels": DeadPixelsDetector,
    "color": ColorDetector,
}


class AnalyzerService:
    def __init__(self, config_path: str = "config.yml"):
        """
        Инициализирует сервис анализатора, загружает конфигурацию и детекторы.
        """
        self.config_path = config_path
        self.config: Dict[str, Any] = self._load_config()
        self.detectors: List[Detector] = self._initialize_detectors()

        self.hysteresis_interval_minutes = self.config.get("telegram", {}).get(
            "hysteresis_interval_minutes", 60
        )
        self.historical_frames_count = self.config.get("analyzer", {}).get(
            "historical_frames_count", 3
        )

        # Инициализируем базу данных при запуске сервиса
        db.initialize_db()

    def _load_config(self) -> Dict[str, Any]:
        """
        Загружает конфигурацию из YAML файла.
        """
        try:
            with open(self.config_path, "r") as f:
                return yaml.safe_load(f)
        except FileNotFoundError:
            logger.critical(
                f"Ошибка: Файл конфигурации '{self.config_path}' не найден."
            )
            sys.exit(1)
        except yaml.YAMLError as e:
            logger.critical(
                f"Ошибка при парсинге файла конфигурации '{self.config_path}': {e}"
            )
            sys.exit(1)

    def _initialize_detectors(self) -> List[Detector]:
        """
        Инициализирует все детекторы на основе конфигурации.
        """
        detectors_list = []
        detectors_config = self.config.get("detectors", {})

        for detector_name, detector_class in DETECTOR_MAP.items():
            if detector_name in detectors_config:
                detector_config = detectors_config[detector_name]
                try:
                    # Добавляем имя детектора в его конфигурацию для удобства (например, для флагов)
                    detector_config["type"] = detector_name
                    detector_instance = detector_class(detector_config)
                    detectors_list.append(detector_instance)
                    logger.info(f"Детектор '{detector_name}' инициализирован.")
                except Exception as e:
                    logger.error(
                        f"Ошибка инициализации детектора '{detector_name}': {e}"
                    )
            else:
                logger.warning(
                    f"Конфигурация для детектора '{detector_name}' не найдена, детектор не будет инициализирован."
                )
        return detectors_list

    async def analyze_snapshot(
        self, screen_id: int, timestamp: datetime, image_path: Path
    ):  # Используем Path для image_path
        """
        Анализирует снимок на наличие дефектов с помощью всех инициализированных детекторов.
        Применяет правила временной стабильности для оповещений.
        """
        logger.info(
            f"Начинаю анализ снимка для screen_id={screen_id}, timestamp={timestamp}, path={image_path}"
        )

        # 1. Чтение текущего кадра
        try:
            current_frame_bgr = cv2.imread(
                str(image_path)
            )  # cv2.imread принимает str, не Path
            if current_frame_bgr is None:
                logger.error(
                    f"Ошибка: Не удалось загрузить изображение по пути {image_path}"
                )
                return
        except Exception as e:
            logger.error(f"Ошибка при чтении изображения {image_path}: {e}")
            return

        # 2. Чтение истории кадров
        history_frame_paths = await storage.get_previous_snapshots(
            screen_id, timestamp, count=self.historical_frames_count
        )
        history_frames: List[np.ndarray] = []
        for path in history_frame_paths:
            try:
                frame = cv2.imread(str(path))
                if frame is not None:
                    history_frames.append(frame)
            except Exception as e:
                logger.error(f"Ошибка при загрузке исторического кадра {path}: {e}")
        
        # 2.5. Коррекция перспективы (Гомография)
        homography_matrix = storage.get_homography_matrix(screen_id)
        if homography_matrix is not None:
            output_dims = (1920, 1080) # TODO: Вынести в конфиг
            try:
                logger.debug(f"Применяю гомографию для экрана {screen_id}")
                # Выравниваем текущий кадр
                current_frame_bgr = cv2.warpPerspective(current_frame_bgr, homography_matrix, output_dims)
                # Выравниваем исторические кадры
                warped_history = []
                for hist_frame in history_frames:
                    warped_history.append(cv2.warpPerspective(hist_frame, homography_matrix, output_dims))
                history_frames = warped_history
            except cv2.error as e:
                logger.error(f"Ошибка применения гомографии для экрана {screen_id}: {e}")
                # Продолжаем с невыровненными кадрами в случае ошибки
                pass 

        all_detected_defects: List[Defect] = []
        current_frame_flags: Dict[str, bool] = {}

        # 3. Запуск детекторов
        for detector in self.detectors:
            defect = detector.detect(current_frame_bgr, history_frames)
            # Устранение TODO: теперь у детекторов есть поле 'type' в конфиге
            detector_type = detector.config.get(
                "type", detector.__class__.__name__.replace("Detector", "").lower()
            )
            if defect:
                all_detected_defects.append(defect)
                current_frame_flags[detector_type] = True
                logger.info(
                    f"Детектор {detector.__class__.__name__} обнаружил дефект: {defect.description}"
                )
            else:
                current_frame_flags[detector_type] = False

        # 4. Оценка здоровья (простой пример: 100 - 10 * число_дефектов)
        health_score = max(0, 100 - len(all_detected_defects) * 10)

        # 5. Сохранение статуса экрана
        screen_status = ScreenStatus(
            screen_id=screen_id,
            timestamp=timestamp,
            health_score=health_score,
            flags=current_frame_flags,
            detected_defects=all_detected_defects,
        )
        db.write_status(screen_id, timestamp, health_score, current_frame_flags)
        logger.info(
            f"Статус экрана {screen_id} сохранен: health_score={health_score}, дефектов={len(all_detected_defects)}"
        )

        # 6. Генерация и отправка оповещений с учетом гистерезиса
        if all_detected_defects:
            for defect in all_detected_defects:
                last_alert_data = db.get_last_alert_by_type_and_screen(
                    screen_id, defect.type
                )
                send_new_alert = True

                if last_alert_data:
                    last_alert_ts_str = last_alert_data["ts"]
                    last_alert_ts = datetime.fromisoformat(last_alert_ts_str)

                    # Проверяем интервал гистерезиса
                    if (timestamp - last_alert_ts) < timedelta(
                        minutes=self.hysteresis_interval_minutes
                    ):
                        logger.info(
                            f"Оповещение типа '{defect.type}' для экрана {screen_id} пропущено из-за гистерезиса."
                        )
                        send_new_alert = False

                if send_new_alert:
                    alert = Alert(
                        screen_id=screen_id,
                        timestamp=timestamp,
                        type=defect.type,
                        severity=defect.severity,
                        description=defect.description,
                        related_defects=[defect],
                    )
                    # Сохраняем alert в БД
                    db.write_alert(
                        screen_id,
                        timestamp,
                        alert.type,
                        alert.severity,
                        str(image_path),
                    )  # Сохраняем путь к изображению
                    logger.info(f"Сгенерировано новое оповещение: {alert.description}")

                    # Отправляем в Telegram
                    await telegram.send_alert(alert, Path(image_path))

        logger.info(f"Анализ снимка для screen_id={screen_id} завершен.")


# Инициализируем анализатор как синглтон, чтобы он был готов к использованию
analyzer_service = AnalyzerService()
