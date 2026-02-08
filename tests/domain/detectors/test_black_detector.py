import pytest
import sys
from pathlib import Path
import numpy as np

# Добавляем корень проекта в sys.path для импорта модулей приложения
sys.path.insert(0, str(Path(__file__).resolve().parents[3]))

from app.domain.detectors.black import BlackDetector
from tests.fixtures.image_utils import create_black_image, create_white_image

@pytest.fixture
def black_detector_config() -> dict:
    """Фикстура, предоставляющая конфигурацию для BlackDetector."""
    return {
        "mean_brightness_threshold": 10,
        "variance_threshold": 5,
        "temporal_frames_n": 2, # Должно быть 2 черных кадра
        "temporal_frames_m": 2, # среди последних 2-х кадров
    }

@pytest.fixture
def black_detector(black_detector_config: dict) -> BlackDetector:
    """Фикстура, создающая экземпляр BlackDetector."""
    return BlackDetector(black_detector_config)

def test_is_black_frame_on_black_image(black_detector: BlackDetector):
    """Тест: _is_black_frame должен вернуть True для черного изображения."""
    black_image = create_black_image()
    assert black_detector._is_black_frame(black_image)

def test_is_black_frame_on_white_image(black_detector: BlackDetector):
    """Тест: _is_black_frame должен вернуть False для белого изображения."""
    white_image = create_white_image()
    assert not black_detector._is_black_frame(white_image)

def test_detect_returns_none_for_normal_frames(black_detector: BlackDetector):
    """Тест: detect должен вернуть None, если все кадры нормальные."""
    current_frame = create_white_image()
    history_frames = [create_white_image(), create_white_image()]
    
    defect = black_detector.detect(current_frame, history_frames)
    assert defect is None

def test_detect_returns_none_if_temporal_condition_not_met(black_detector: BlackDetector):
    """Тест: detect должен вернуть None, если условие временной стабильности не выполнено."""
    current_frame = create_black_image()
    history_frames = [create_white_image(), create_white_image()] # Только 1 черный кадр из 3
    
    defect = black_detector.detect(current_frame, history_frames)
    assert defect is None

def test_detect_returns_defect_if_temporal_condition_is_met(black_detector: BlackDetector):
    """Тест: detect должен вернуть Defect, если условие временной стабильности выполнено."""
    current_frame = create_black_image()
    # Конфигурация требует 2 черных кадра из последних 2.
    # self.temporal_frames_m = 2, поэтому будет проверен current_frame и первый кадр истории.
    history_frames = [create_black_image(), create_white_image()]
    
    defect = black_detector.detect(current_frame, history_frames)
    
    assert defect is not None
    assert defect.type == "black_screen"
    assert defect.severity == "high"
    assert "2 из 2" in defect.description

def test_detect_respects_temporal_frames_m_limit(black_detector: BlackDetector):
    """Тест: Убедимся, что детектор смотрит только на M последних кадров."""
    current_frame = create_black_image()
    # Конфиг требует 2 из 2. Детектор должен посмотреть только на current_frame и history_frames[0].
    # history_frames[1] (черный) должен быть проигнорирован.
    history_frames = [create_white_image(), create_black_image()]
    
    defect = black_detector.detect(current_frame, history_frames)
    
    # Так как второй кадр (history_frames[0]) - белый, условие "2 из 2" не выполняется.
    assert defect is None
