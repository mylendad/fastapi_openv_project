import cv2
import numpy as np
import yaml
from datetime import datetime, timedelta
from typing import List, Dict, Any, Type, Optional
import os

from app.api.schemas.models import Defect, ScreenStatus, Alert
from app.domain.detectors.base import Detector
from app.domain.detectors.black import BlackDetector
from app.domain.detectors.freeze import FreezeDetector
from app.domain.detectors.stripes import StripesDetector
from app.domain.detectors.dead_pixels import DeadPixelsDetector
from app.domain.detectors.color import ColorDetector
from app.infrastructure import storage, db, telegram # Импортируем модули инфраструктуры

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
        
        self.hysteresis_interval_minutes = self.config.get("telegram", {}).get("hysteresis_interval_minutes", 60)

        # Инициализируем базу данных при запуске сервиса
        db.initialize_db()

    def _load_config(self) -> Dict[str, Any]:
        """Загружает конфигурацию из YAML файла."""
        try:
            with open(self.config_path, "r") as f:
                return yaml.safe_load(f)
        except FileNotFoundError:
            print(f"Ошибка: Файл конфигурации '{self.config_path}' не найден.")
            exit(1)
        except yaml.YAMLError as e:
            print(f"Ошибка при парсинге файла конфигурации: {e}")
            exit(1)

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
                    print(f"Детектор '{detector_name}' инициализирован.")
                except Exception as e:
                    print(f"Ошибка инициализации детектора '{detector_name}': {e}")
            else:
                print(f"Конфигурация для детектора '{detector_name}' не найдена, детектор не будет инициализирован.")
        return detectors_list

    async def analyze_snapshot(self, screen_id: int, timestamp: datetime, image_path: str):
        """
        Анализирует снимок на наличие дефектов с помощью всех инициализированных детекторов.
        Применяет правила временной стабильности для оповещений.
        """
        print(f"Начинаю анализ снимка для screen_id={screen_id}, timestamp={timestamp}, path={image_path}")
        
        # 1. Чтение текущего кадра
        try:
            current_frame_bgr = cv2.imread(image_path)
            if current_frame_bgr is None:
                print(f"Ошибка: Не удалось загрузить изображение по пути {image_path}")
                return
        except Exception as e:
            print(f"Ошибка при чтении изображения {image_path}: {e}")
            return

        # 2. Чтение истории кадров
        history_frame_paths = await storage.get_previous_snapshots(screen_id, timestamp, self.alert_temporal_m -1)
        history_frames: List[np.ndarray] = []
        for path in history_frame_paths:
            try:
                frame = cv2.imread(str(path))
                if frame is not None:
                    history_frames.append(frame)
            except Exception as e:
                print(f"Ошибка при загрузке исторического кадра {path}: {e}")

        all_detected_defects: List[Defect] = []
        current_frame_flags: Dict[str, bool] = {}

        # 3. Запуск детекторов
        for detector in self.detectors:
            defect = detector.detect(current_frame_bgr, history_frames)
            # Устранение TODO: теперь у детекторов есть поле 'type' в конфиге
            detector_type = detector.config.get("type", detector.__class__.__name__.replace("Detector", "").lower())
            if defect:
                all_detected_defects.append(defect)
                current_frame_flags[detector_type] = True
                print(f"Детектор {detector.__class__.__name__} обнаружил дефект: {defect.description}")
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
            detected_defects=all_detected_defects
        )
        db.write_status(screen_id, timestamp, health_score, current_frame_flags)
        print(f"Статус экрана {screen_id} сохранен: health_score={health_score}, дефектов={len(all_detected_defects)}")

        # 6. Генерация и отправка оповещений с учетом гистерезиса
        if all_detected_defects:
            for defect in all_detected_defects:
                last_alert_data = db.get_last_alert_by_type_and_screen(screen_id, defect.type)
                send_new_alert = True

                if last_alert_data:
                    last_alert_ts_str = last_alert_data["ts"]
                    last_alert_ts = datetime.fromisoformat(last_alert_ts_str)
                    
                    # Проверяем интервал гистерезиса
                    if (timestamp - last_alert_ts) < timedelta(minutes=self.hysteresis_interval_minutes):
                        print(f"Оповещение типа '{defect.type}' для экрана {screen_id} пропущено из-за гистерезиса.")
                        send_new_alert = False
                
                if send_new_alert:
                    alert = Alert(
                        screen_id=screen_id,
                        timestamp=timestamp,
                        type=defect.type,
                        severity=defect.severity,
                        description=defect.description,
                        related_defects=[defect]
                    )
                    # Сохраняем alert в БД
                    db.write_alert(screen_id, timestamp, alert.type, alert.severity, str(image_path)) # Сохраняем путь к изображению
                    print(f"Сгенерировано новое оповещение: {alert.description}")
                    
                    # Отправляем в Telegram
                    await telegram.send_alert(alert, Path(image_path))
        
        print(f"Анализ снимка для screen_id={screen_id} завершен.")

# Инициализируем анализатор как синглтон, чтобы он был готов к использованию
analyzer_service = AnalyzerService()
