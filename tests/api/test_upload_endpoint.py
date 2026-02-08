import pytest
from fastapi.testclient import TestClient
from datetime import datetime
import io

from app.api.main import app
from app.api.security import get_api_key

# conftest.py обеспечивает фикстуру client
# sys.path также настраивается в conftest.py

def test_upload_snapshot_success(client: TestClient, mocker):
    """
    Тест успешной загрузки снимка с валидным API ключом.
    """
    # Мокаем зависимости, которые не относятся к API
    mock_save_snapshot = mocker.patch('app.infrastructure.storage.save_snapshot', return_value="/fake/path.jpg")
    mock_add_task = mocker.patch('fastapi.BackgroundTasks.add_task')
    
    # Переопределяем зависимость security с помощью встроенного механизма FastAPI
    def override_get_api_key():
        return "test_key"
    
    app.dependency_overrides[get_api_key] = override_get_api_key

    # Готовим данные для multipart/form-data
    timestamp = datetime.now()
    form_data = {
        'screen_id': '1',
        'timestamp': timestamp.isoformat(),
    }
    # Создаем "фейковый" файл в памяти
    fake_image_bytes = b"fake image data"
    files = {'file': ('test.jpg', io.BytesIO(fake_image_bytes), 'image/jpeg')}

    # Отправляем запрос
    response = client.post(
        "/api/v1/upload",
        data=form_data,
        files=files,
        headers={"X-API-Key": "test_key"}
    )

    # Убираем переопределение после теста, чтобы не влиять на другие тесты
    del app.dependency_overrides[get_api_key]

    # Проверяем результат
    assert response.status_code == 202
    response_data = response.json()
    assert response_data["screen_id"] == 1
    assert response_data["message"] == "Снимок получен и поставлен в очередь на обработку"
    
    # Проверяем, что наши моки были вызваны
    mock_save_snapshot.assert_called_once()
    mock_add_task.assert_called_once()

def test_upload_snapshot_missing_api_key(client: TestClient):
    """
    Тест: запрос без API ключа должен вернуть ошибку 403.
    """
    form_data = {
        'screen_id': '1',
        'timestamp': datetime.now().isoformat(),
    }
    fake_image_bytes = b"fake image data"
    files = {'file': ('test.jpg', io.BytesIO(fake_image_bytes), 'image/jpeg')}

    response = client.post(
        "/api/v1/upload",
        data=form_data,
        files=files,
        # Заголовка X-API-Key нет
    )
    
    # FastAPI security зависимости автоматически вернут 403
    assert response.status_code == 403
    assert "Not authenticated" in response.json()["detail"]


def test_upload_snapshot_invalid_api_key(client: TestClient, mocker):
    """
    Тест: запрос с неверным API ключом должен вернуть ошибку 403.
    """
    # Мокаем реальную логику проверки ключа
    mocker.patch('app.config.settings.API_SECRET_KEY', 'real_secret_key')

    form_data = {
        'screen_id': '1',
        'timestamp': datetime.now().isoformat(),
    }
    fake_image_bytes = b"fake image data"
    files = {'file': ('test.jpg', io.BytesIO(fake_image_bytes), 'image/jpeg')}

    response = client.post(
        "/api/v1/upload",
        data=form_data,
        files=files,
        headers={"X-API-Key": "invalid_key"} # Неверный ключ
    )
    
    assert response.status_code == 403
    assert "Неверный или отсутствующий API Key" in response.json()["detail"]
