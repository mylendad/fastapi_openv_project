import numpy as np
import cv2
from pathlib import Path

def create_test_image(width: int = 100, height: int = 100, color: tuple = (128, 128, 128)) -> np.ndarray:
    """
    Создает тестовое изображение (numpy array) заданного размера и цвета.
    """
    image = np.full((height, width, 3), color, dtype=np.uint8)
    return image

def create_black_image(width: int = 100, height: int = 100) -> np.ndarray:
    """Создает черное изображение."""
    return create_test_image(width, height, color=(0, 0, 0))

def create_white_image(width: int = 100, height: int = 100) -> np.ndarray:
    """Создает белое изображение."""
    return create_test_image(width, height, color=(255, 255, 255))

def create_image_with_vertical_stripe(width: int = 100, height: int = 100, stripe_width: int = 10) -> np.ndarray:
    """Создает изображение с черной вертикальной полосой."""
    image = create_white_image(width, height)
    stripe_start = (width // 2) - (stripe_width // 2)
    stripe_end = stripe_start + stripe_width
    image[:, stripe_start:stripe_end] = (0, 0, 0) # Черная полоса
    return image

def save_image_to_temp_file(image: np.ndarray, temp_path: Path, filename: str = "test_image.jpg") -> Path:
    """
    Сохраняет numpy-изображение во временный файл.
    `temp_path` обычно предоставляется фикстурой `tmp_path` в pytest.
    """
    file_path = temp_path / filename
    cv2.imwrite(str(file_path), image)
    return file_path
