import argparse
import sys
import numpy as np
import cv2

# Добавляем корневую директорию проекта в sys.path, чтобы можно было импортировать app
# Это необходимо для запуска скрипта из командной строки
sys.path.append('.') 
from app.infrastructure import storage

def main():
    """
    Основная функция для вычисления и сохранения матрицы гомографии.
    """
    parser = argparse.ArgumentParser(
        description="Вычисляет и сохраняет матрицу гомографии для экрана.",
        formatter_class=argparse.RawTextHelpFormatter,
        epilog="""
Пример использования:
python experiments/run_calibration.py 1 --points "560,340;1830,400;1815,1280;550,1370"

Как получить точки:
1. Откройте калибровочное изображение экрана в любом графическом редакторе (например, GIMP, Photoshop, Paint).
2. Наведите курсор на четыре угловые точки вашего экрана на изображении.
3. Запишите их X, Y координаты в порядке: верхний левый, верхний правый, нижний правый, нижний левый.
4. Передайте их в аргумент --points, разделяя точки точкой с запятой, а координаты - запятой.
"""
    )
    
    parser.add_argument(
        "screen_id", 
        type=int, 
        help="ID экрана для калибровки."
    )
    parser.add_argument(
        "--points", 
        type=str, 
        required=True, 
        help="Координаты 4-х точек на искаженном изображении. 
Формат: 'x1,y1;x2,y2;x3,y3;x4,y4'"
    )
    parser.add_argument(
        "--width",
        type=int,
        default=1920,
        help="Целевая ширина изображения после коррекции."
    )
    parser.add_argument(
        "--height",
        type=int,
        default=1080,
        help="Целевая высота изображения после коррекции."
    )
    
    args = parser.parse_args()
    
    # --- Парсинг точек ---
    try:
        src_points_list = [list(map(int, p.split(','))) for p in args.points.split(';')]
        if len(src_points_list) != 4:
            raise ValueError("Нужно указать ровно 4 точки.")
        src_points = np.float32(src_points_list)
    except Exception as e:
        print(f"Ошибка: Неверный формат точек. Убедитесь, что вы используете формат 'x1,y1;x2,y2;x3,y3;x4,y4'.")
        print(f"Детали ошибки: {e}")
        sys.exit(1)
        
    # --- Определение целевых точек ---
    dst_points = np.float32([
        [0, 0],                         # Верхний левый
        [args.width, 0],                # Верхний правый
        [args.width, args.height],      # Нижний правый
        [0, args.height]                # Нижний левый
    ])
    
    # --- Вычисление и сохранение матрицы ---
    try:
        print(f"Вычисление матрицы гомографии для экрана ID={args.screen_id}...")
        homography_matrix, _ = cv2.findHomography(src_points, dst_points, cv2.RANSAC, 5.0)
        
        if homography_matrix is None:
            print("Ошибка: Не удалось вычислить матрицу гомографии. Проверьте правильность и порядок точек.")
            sys.exit(1)
            
        storage.save_homography_matrix(args.screen_id, homography_matrix)
        
        print("\nПроверка:")
        print("Исходные точки:\n", src_points)
        print("\nЦелевые точки:\n", dst_points)
        print("\nРассчитанная матрица гомографии (H):\n", homography_matrix)
        print(f"\nУспешно! Матрица для экрана {args.screen_id} сохранена.")
        
    except ImportError:
        print("\n---")
        print("Ошибка: Не удалось импортировать модуль 'app.infrastructure.storage'.")
        print("Убедитесь, что вы запускаете скрипт из корневой директории проекта (`fastapi_opencv_project`).")
        print("---\n")
        sys.exit(1)
    except Exception as e:
        print(f"Произошла непредвиденная ошибка: {e}")
        sys.exit(1)

if __name__ == "__main__":
    main()