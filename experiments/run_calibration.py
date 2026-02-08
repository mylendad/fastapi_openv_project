import cv2
import numpy as np
import imagehash
from PIL import Image
import matplotlib.pyplot as plt
from pathlib import Path

# Создаем директорию для графиков, если она не существует
PLOTS_DIR = Path("experiments/plots")
PLOTS_DIR.mkdir(exist_ok=True)

# --- 1. Генерация Синтетических Данных (Изображений) ---

def create_synthetic_image(width=640, height=480, color=(128, 128, 128), noise_level=10):
    """Создает синтетическое изображение с шумом."""
    img = np.full((height, width, 3), color, dtype=np.uint8)
    noise = np.random.randint(-noise_level, noise_level, img.shape, dtype=np.int16)
    img = np.clip(img.astype(np.int16) + noise, 0, 255).astype(np.uint8)
    return img

# --- 2. Функции для расчета метрик ---

def get_brightness_metrics(frame: np.ndarray):
    """Расчет средней яркости и дисперсии."""
    gray = cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY)
    return np.mean(gray), np.var(gray)

def get_phash_distance(frame1: np.ndarray, frame2: np.ndarray):
    """Расчет pHash расстояния."""
    hash1 = imagehash.phash(Image.fromarray(cv2.cvtColor(frame1, cv2.COLOR_BGR2RGB)))
    hash2 = imagehash.phash(Image.fromarray(cv2.cvtColor(frame2, cv2.COLOR_BGR2RGB)))
    return hash1 - hash2

def get_projection_deviation(frame: np.ndarray):
    """Расчет относительного отклонения проекций."""
    gray = cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY)
    row_means = np.mean(gray, axis=1)
    col_means = np.mean(gray, axis=0)
    
    def calc_dev(projection):
        mean_val = np.mean(projection)
        if mean_val == 0: return 0
        return np.max(np.abs(projection - mean_val) / mean_val)
        
    return max(calc_dev(row_means), calc_dev(col_means))

def get_delta_e(frame: np.ndarray, ref_color_bgr=(128, 128, 128)):
    """Расчет Delta E 76."""
    ref_color_lab = cv2.cvtColor(np.uint8([[ref_color_bgr]]), cv2.COLOR_BGR2LAB)[0][0]
    frame_lab = cv2.cvtColor(frame, cv2.COLOR_BGR2LAB)
    mean_frame_lab = np.mean(frame_lab, axis=(0, 1))
    return np.linalg.norm(mean_frame_lab.astype(np.float64) - ref_color_lab.astype(np.float64))


# --- 3. Функции для генерации и отрисовки графиков ---

def plot_distribution(data_normal, data_defective, title, xlabel, config_threshold, plot_path):
    """Отрисовывает гистограмму распределения для нормальных и дефектных данных."""
    plt.figure(figsize=(10, 6))
    plt.hist(data_normal, bins=30, alpha=0.7, label="Нормальные кадры", color="green")
    plt.hist(data_defective, bins=30, alpha=0.7, label="Дефектные кадры", color="red")
    plt.axvline(config_threshold, color='blue', linestyle='--', linewidth=2, label=f"Порог в config.yml = {config_threshold}")
    plt.title(title)
    plt.xlabel(xlabel)
    plt.ylabel("Количество кадров")
    plt.legend()
    plt.grid(True)
    plt.savefig(PLOTS_DIR / plot_path)
    plt.close()
    print(f"График сохранен: {PLOTS_DIR / plot_path}")

def run_all_calibrations():
    """Запускает все калибровочные симуляции."""
    
    # --- Black Detector Calibration ---
    print("\n--- Калибровка BlackDetector ---")
    normal_brightness = [get_brightness_metrics(create_synthetic_image(color=(np.random.randint(50, 200),)*3))[0] for _ in range(100)]
    defective_brightness = [get_brightness_metrics(create_synthetic_image(color=(0,0,0), noise_level=5))[0] for _ in range(100)]
    plot_distribution(normal_brightness, defective_brightness, "Распределение средней яркости", "Средняя яркость", 10, "black_detector_brightness.png")
    
    normal_variance = [get_brightness_metrics(create_synthetic_image(color=(np.random.randint(50, 200),)*3))[1] for _ in range(100)]
    defective_variance = [get_brightness_metrics(create_synthetic_image(color=(0,0,0), noise_level=5))[1] for _ in range(100)]
    plot_distribution(normal_variance, defective_variance, "Распределение дисперсии яркости", "Дисперсия", 5, "black_detector_variance.png")

    # --- Freeze Detector Calibration ---
    print("\n--- Калибровка FreezeDetector ---")
    frame_a = create_synthetic_image()
    frame_b_different = create_synthetic_image(color=(150,150,150))
    normal_phash_dist = [get_phash_distance(create_synthetic_image(), create_synthetic_image()) for _ in range(100)]
    defective_phash_dist = [get_phash_distance(frame_a, create_synthetic_image(color=(128,128,128), noise_level=2)) for _ in range(100)] # Почти идентичные кадры
    plot_distribution(normal_phash_dist, defective_phash_dist, "Распределение pHash расстояний", "pHash расстояние Хэмминга", 6, "freeze_detector_phash.png")

    # --- Stripes Detector Calibration ---
    print("\n--- Калибровка StripesDetector ---")
    def create_stripes_image():
        img = create_synthetic_image()
        img[:, 100:120] = 0 # Черная вертикальная полоса
        return img
    normal_deviation = [get_projection_deviation(create_synthetic_image()) for _ in range(100)]
    defective_deviation = [get_projection_deviation(create_stripes_image()) for _ in range(100)]
    plot_distribution(normal_deviation, defective_deviation, "Распределение отклонения проекций", "Макс. относительное отклонение", 0.25, "stripes_detector_deviation.png")

    # --- Color Detector Calibration ---
    print("\n--- Калибровка ColorDetector ---")
    ref_color = (128, 128, 128)
    normal_delta_e = [get_delta_e(create_synthetic_image(color=ref_color), ref_color_bgr=ref_color) for _ in range(100)]
    defective_delta_e = [get_delta_e(create_synthetic_image(color=(120, 120, 200)), ref_color_bgr=ref_color) for _ in range(100)] # Сдвиг в синий
    plot_distribution(normal_delta_e, defective_delta_e, "Распределение Delta E", "Delta E (CIE76)", 12, "color_detector_delta_e.png")


if __name__ == "__main__":
    print("Запуск симуляции калибровки порогов...")
    print("Генерируются синтетические данные и создаются графики в папке 'experiments/plots/'.")
    run_all_calibrations()
    print("\nСимуляция калибровки завершена.")

