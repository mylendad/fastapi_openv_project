import pytest
from fastapi.testclient import TestClient
import sys
from pathlib import Path

# Добавляем корневую директорию проекта в sys.path для корректного импорта 'app'
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app.api.main import app

@pytest.fixture(scope="module")
def client() -> TestClient:
    """
    Pytest фикстура для создания TestClient для FastAPI приложения.
    """
    with TestClient(app) as test_client:
        yield test_client
