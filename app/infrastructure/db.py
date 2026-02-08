import sqlite3
import yaml
from pathlib import Path
from datetime import datetime
import json
from typing import Dict, Any, List, Optional
import logging
import sys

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

DB_PATH = Path(config.get("database", {}).get("path", "data/monitor.db"))

def get_db_connection():
    """Устанавливает соединение с базой данных SQLite."""
    DB_PATH.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row # Позволяет обращаться к столбцам по имени
    return conn

def initialize_db():
    """Инициализирует базу данных, создавая таблицы, если они не существуют."""
    conn = get_db_connection()
    cursor = conn.cursor()

    cursor.execute("""
        CREATE TABLE IF NOT EXISTS status (
            screen_id INTEGER NOT NULL,
            ts TEXT NOT NULL,
            health_score INTEGER,
            flags_json TEXT,
            PRIMARY KEY (screen_id, ts)
        );
    """)

    cursor.execute("""
        CREATE TABLE IF NOT EXISTS alerts (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            screen_id INTEGER NOT NULL,
            ts TEXT NOT NULL,
            type TEXT NOT NULL,
            severity TEXT,
            thumb_path TEXT
        );
    """)
    conn.commit()
    conn.close()
    logger.info(f"База данных SQLite инициализирована: {DB_PATH}")

def write_status(screen_id: int, ts: datetime, health_score: int, flags: Dict[str, Any]):
    """Записывает статус экрана в базу данных."""
    conn = get_db_connection()
    cursor = conn.cursor()
    try:
        cursor.execute(
            "INSERT OR REPLACE INTO status (screen_id, ts, health_score, flags_json) VALUES (?, ?, ?, ?)",
            (screen_id, ts.isoformat(), health_score, json.dumps(flags))
        )
        conn.commit()
        logger.debug(f"Статус экрана {screen_id} @ {ts} записан: health_score={health_score}")
    except sqlite3.Error as e:
        logger.error(f"Ошибка при записи статуса экрана {screen_id} в БД: {e}")
    finally:
        conn.close()

def write_alert(screen_id: int, ts: datetime, alert_type: str, severity: str, thumb_path: Path):
    """Записывает оповещение в базу данных."""
    conn = get_db_connection()
    cursor = conn.cursor()
    try:
        cursor.execute(
            "INSERT INTO alerts (screen_id, ts, type, severity, thumb_path) VALUES (?, ?, ?, ?, ?)",
            (screen_id, ts.isoformat(), alert_type, severity, str(thumb_path))
        )
        conn.commit()
        logger.info(f"Оповещение '{alert_type}' для экрана {screen_id} @ {ts} записано в БД.")
    except sqlite3.Error as e:
        logger.error(f"Ошибка при записи оповещения '{alert_type}' для экрана {screen_id} в БД: {e}")
    finally:
        conn.close()

def get_last_n_statuses(screen_id: int, n: int) -> List[Dict[str, Any]]:
    """Получает последние N записей о статусе для указанного screen_id."""
    conn = get_db_connection()
    cursor = conn.cursor()
    rows = []
    try:
        cursor.execute(
            "SELECT screen_id, ts, health_score, flags_json FROM status WHERE screen_id = ? ORDER BY ts DESC LIMIT ?",
            (screen_id, n)
        )
        rows = cursor.fetchall()
    except sqlite3.Error as e:
        logger.error(f"Ошибка при получении последних {n} статусов для экрана {screen_id} из БД: {e}")
    finally:
        conn.close()
    
    results = []
    for row in rows:
        status_dict = dict(row)
        if status_dict['flags_json']:
            try:
                status_dict['flags_json'] = json.loads(status_dict['flags_json'])
            except json.JSONDecodeError as e:
                logger.error(f"Ошибка при парсинге flags_json для статуса экрана {screen_id}: {e}")
                status_dict['flags_json'] = {}
        results.append(status_dict)
    return results

def get_last_alert_by_type_and_screen(screen_id: int, alert_type: str) -> Optional[Dict[str, Any]]:
    """
    Получает последнее оповещение определенного типа для заданного экрана.
    Возвращает словарь с данными оповещения или None, если не найдено.
    """
    conn = get_db_connection()
    cursor = conn.cursor()
    row = None
    try:
        cursor.execute(
            "SELECT id, screen_id, ts, type, severity, thumb_path FROM alerts "
            "WHERE screen_id = ? AND type = ? ORDER BY ts DESC LIMIT 1",
            (screen_id, alert_type)
        )
        row = cursor.fetchone()
    except sqlite3.Error as e:
        logger.error(f"Ошибка при получении последнего оповещения '{alert_type}' для экрана {screen_id} из БД: {e}")
    finally:
        conn.close()
    
    if row:
        return dict(row)
    return None

# Вызываем initialize_db при импорте модуля, чтобы убедиться, что таблицы существуют
initialize_db()

