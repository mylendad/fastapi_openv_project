import sys
from datetime import datetime, timedelta
from pathlib import Path

import pytest

# Добавляем корень проекта в sys.path для импорта модулей приложения
sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from app.api.schemas.models import Alert
from app.services.analyzer import AnalyzerService
from tests.fixtures.image_utils import (
    create_black_image,
    create_white_image,
    save_image_to_temp_file,
)

# Перезагружаем сервис анализатора, чтобы он использовал тестовую конфигурацию из моков


# Это важный трюк, чтобы управлять поведением через mocker
@pytest.fixture
def analyzer_service(mocker) -> AnalyzerService:
    # Мокаем загрузку конфига, чтобы управлять параметрами в тестах
    mocker.patch(
        "app.services.analyzer.yaml.safe_load",
        return_value={
            "detectors": {
                "black": {
                    "mean_brightness_threshold": 10,
                    "variance_threshold": 5,
                    "temporal_frames_n": 2,
                    "temporal_frames_m": 2,
                }
            },
            "telegram": {"hysteresis_interval_minutes": 60},
        },
    )
    # Пересоздаем сервис с мокнутым конфигом
    return AnalyzerService()


@pytest.mark.asyncio
async def test_analyze_snapshot_normal_image(
    analyzer_service: AnalyzerService, mocker, tmp_path: Path
):
    """
    Тест: анализ нормального изображения не должен генерировать оповещения.
    """
    # Мокаем все внешние зависимости
    mocker.patch("app.infrastructure.storage.get_previous_snapshots", return_value=[])
    mocker.patch("app.infrastructure.storage.get_homography_matrix", return_value=None)
    mock_write_status = mocker.patch("app.infrastructure.db.write_status")
    mock_write_alert = mocker.patch("app.infrastructure.db.write_alert")
    mock_send_alert = mocker.patch("app.infrastructure.telegram.send_alert")

    # Создаем и сохраняем "нормальное" изображение
    white_image = create_white_image()
    image_path = save_image_to_temp_file(white_image, tmp_path)

    # Запускаем анализ
    await analyzer_service.analyze_snapshot(
        screen_id=1, timestamp=datetime.now(), image_path=image_path
    )

    # Проверяем, что оповещения не отправлялись
    mock_write_alert.assert_not_called()
    mock_send_alert.assert_not_called()
    # Проверяем, что статус был записан
    mock_write_status.assert_called_once()


@pytest.mark.asyncio
async def test_analyze_snapshot_defective_image_sends_alert(
    analyzer_service: AnalyzerService, mocker, tmp_path: Path
):
    """
    Тест: анализ дефектного изображения должен сгенерировать оповещение.
    """
    # Мокаем зависимости
    mocker.patch("app.infrastructure.storage.get_homography_matrix", return_value=None)
    mock_write_status = mocker.patch("app.infrastructure.db.write_status")
    mock_write_alert = mocker.patch("app.infrastructure.db.write_alert")
    # Мокаем get_last_alert, чтобы симулировать отсутствие недавних алертов
    mocker.patch(
        "app.infrastructure.db.get_last_alert_by_type_and_screen", return_value=None
    )
    mock_send_alert = mocker.patch("app.infrastructure.telegram.send_alert")

    # Создаем дефектное изображение и историю
    black_image = create_black_image()
    image_path = save_image_to_temp_file(black_image, tmp_path, "current.jpg")

    # Мокаем get_previous_snapshots, чтобы он возвращал пути к мок-файлам истории
    history_image_path = save_image_to_temp_file(black_image, tmp_path, "history_1.jpg")
    mocker.patch(
        "app.infrastructure.storage.get_previous_snapshots",
        return_value=[history_image_path],
    )

    # Запускаем анализ
    await analyzer_service.analyze_snapshot(
        screen_id=1, timestamp=datetime.now(), image_path=image_path
    )

    # Проверяем, что оповещения были отправлены
    mock_write_alert.assert_called_once()
    mock_send_alert.assert_called_once()

    # Проверяем, что в Telegram было отправлено оповещение нужного типа
    call_args = mock_send_alert.call_args[0]
    sent_alert_object = call_args[0]
    assert isinstance(sent_alert_object, Alert)
    assert sent_alert_object.type == "black_screen"


@pytest.mark.asyncio
async def test_analyze_snapshot_defective_image_with_hysteresis(
    analyzer_service: AnalyzerService, mocker, tmp_path: Path
):
    """
    Тест: оповещение не должно отправляться повторно, если не прошел интервал гистерезиса.
    """
    # Мокаем зависимости
    mocker.patch("app.infrastructure.storage.get_homography_matrix", return_value=None)
    mock_write_status = mocker.patch("app.infrastructure.db.write_status")
    mock_write_alert = mocker.patch("app.infrastructure.db.write_alert")
    mock_send_alert = mocker.patch("app.infrastructure.telegram.send_alert")

    # Мокаем get_last_alert, чтобы симулировать НАЛИЧИЕ недавнего алерта
    recent_alert_time = datetime.now() - timedelta(minutes=10)  # 10 минут назад
    mocker.patch(
        "app.infrastructure.db.get_last_alert_by_type_and_screen",
        return_value={"ts": recent_alert_time.isoformat()},
    )

    # Создаем дефектное изображение и историю
    black_image = create_black_image()
    image_path = save_image_to_temp_file(black_image, tmp_path, "current.jpg")
    history_image_path = save_image_to_temp_file(black_image, tmp_path, "history_1.jpg")
    mocker.patch(
        "app.infrastructure.storage.get_previous_snapshots",
        return_value=[history_image_path],
    )

    # Запускаем анализ
    await analyzer_service.analyze_snapshot(
        screen_id=1, timestamp=datetime.now(), image_path=image_path
    )

    # Проверяем, что оповещения НЕ отправлялись из-за гистерезиса
    mock_write_alert.assert_not_called()
    mock_send_alert.assert_not_called()
    # Статус все равно должен быть записан
    mock_write_status.assert_called_once()
