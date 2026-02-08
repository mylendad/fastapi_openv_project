import yaml
from pathlib import Path
from datetime import datetime, timezone
from typing import List, Optional
import aiofiles
import logging
import sys
import numpy as np

logger = logging.getLogger(__name__)

# Загрузка конфигурации
try:
    with open("config.yml", "r") as f:
        config = yaml.safe_load(f)
except FileNotFoundError:
    logger.critical("config.yml не найден. Пожалуйста, создайте его.")
    sys.exit(1)
except yaml.YAMLError as e:
    logger.critical(f"Ошибка при парсинге config.yml: {e}")
    sys.exit(1)

STORAGE_BASE_DIR = Path(config.get("storage", {}).get("base_dir", "storage"))

async def save_snapshot(screen_id: int, timestamp: datetime, file_content: bytes) -> Path:
    """
    Сохраняет снимок JPEG в директорию для хранения.
    Формат пути: storage/<screen_id>/<YYYY-MM-DD>/<timestamp>.jpg
    """
    date_str = timestamp.strftime("%Y-%m-%d")
    time_str = timestamp.strftime("%H-%M-%S-%f")[:-3] # Миллисекунды до 3 знаков
    
    screen_dir = STORAGE_BASE_DIR / str(screen_id) / date_str
    screen_dir.mkdir(parents=True, exist_ok=True)
    
    file_path = screen_dir / f"{time_str}.jpg"
    
    async with aiofiles.open(file_path, "wb") as out_file:
        await out_file.write(file_content)
        
    return file_path

async def get_previous_snapshots(screen_id: int, current_timestamp: datetime, count: int = 5) -> List[Path]:
    """
    Возвращает пути к 'count' последним снимкам для указанного screen_id,
    предшествующим current_timestamp.
    """
    screen_dir_base = STORAGE_BASE_DIR / str(screen_id)
    
    all_snapshots = []
    # Итерация по возможным директориям с датами в обратном хронологическом порядке.
    # Это упрощение; более надежное решение будет итерироваться по существующим датам.
    # Пока что просто соберем все и отсортируем.
    
    if not screen_dir_base.exists():
        logger.debug(f"Директория для screen_id {screen_id} не найдена: {screen_dir_base}")
        return []

    # Проходим по всем директориям для поиска файлов изображений
    for date_dir in sorted(screen_dir_base.iterdir(), reverse=True):
        if date_dir.is_dir():
            for img_file in sorted(date_dir.glob("*.jpg"), reverse=True):
                try:
                    # Извлекаем временную метку из имени файла (ЧЧ-ММ-СС-мс.jpg)
                    time_str_parts = img_file.stem.split('-')
                    if len(time_str_parts) == 4: # ЧЧ-ММ-СС-мс
                        extracted_time_str = ":".join(time_str_parts[:3]) + "." + time_str_parts[3]
                    else: # Запасной вариант для старых форматов, если таковые имеются
                        extracted_time_str = ":".join(time_str_parts)
                    
                    img_timestamp_str = f"{date_dir.name} {extracted_time_str}"
                    naive_img_timestamp = datetime.strptime(img_timestamp_str, "%Y-%m-%d %H:%M:%S.%f")
                    img_timestamp = naive_img_timestamp.replace(tzinfo=timezone.utc)


                    if img_timestamp < current_timestamp:
                        all_snapshots.append((img_timestamp, img_file))
                except ValueError:
                    logger.warning(f"Пропущен файл с некорректным именем времени: {img_file.name}")
                    continue
    
    # Сортируем по временной метке в убывающем порядке и возвращаем пути
    all_snapshots.sort(key=lambda x: x[0], reverse=True)
    return [path for _, path in all_snapshots[:count]]

def save_homography_matrix(screen_id: int, matrix: np.ndarray):
    """
    Сохраняет матрицу гомографии для экрана в .npy файл.
    """
    calibration_dir = STORAGE_BASE_DIR / "calibrations"
    calibration_dir.mkdir(parents=True, exist_ok=True)
    file_path = calibration_dir / f"{screen_id}.npy"
    
    np.save(file_path, matrix)
    logger.info(f"Матрица гомографии для экрана {screen_id} сохранена в {file_path}")

def get_homography_matrix(screen_id: int) -> Optional[np.ndarray]:
    """
    Загружает матрицу гомографии для экрана, если она существует.
    """
    calibration_dir = STORAGE_BASE_DIR / "calibrations"
    file_path = calibration_dir / f"{screen_id}.npy"
    
    if file_path.exists():
        logger.debug(f"Найдена матрица гомографии для экрана {screen_id}")
        return np.load(file_path)
    
    logger.debug(f"Матрица гомографии для экрана {screen_id} не найдена.")
    return None

