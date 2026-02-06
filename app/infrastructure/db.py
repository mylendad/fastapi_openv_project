import sqlite3
import yaml
from pathlib import Path
from datetime import datetime
import json
from typing import Dict, Any, List

# Load configuration
try:
    with open("config.yml", "r") as f:
        config = yaml.safe_load(f)
except FileNotFoundError:
    print("config.yml not found. Please create it.")
    exit(1)

DB_PATH = Path(config.get("database", {}).get("path", "data/monitor.db"))

def get_db_connection():
    """Establishes a connection to the SQLite database."""
    DB_PATH.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row # Allows accessing columns by name
    return conn

def initialize_db():
    """Initializes the database by creating tables if they don't exist."""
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

def write_status(screen_id: int, ts: datetime, health_score: int, flags: Dict[str, Any]):
    """Writes a screen status entry to the database."""
    conn = get_db_connection()
    cursor = conn.cursor()
    cursor.execute(
        "INSERT OR REPLACE INTO status (screen_id, ts, health_score, flags_json) VALUES (?, ?, ?, ?)",
        (screen_id, ts.isoformat(), health_score, json.dumps(flags))
    )
    conn.commit()
    conn.close()

def write_alert(screen_id: int, ts: datetime, alert_type: str, severity: str, thumb_path: Path):
    """Writes an alert entry to the database."""
    conn = get_db_connection()
    cursor = conn.cursor()
    cursor.execute(
        "INSERT INTO alerts (screen_id, ts, type, severity, thumb_path) VALUES (?, ?, ?, ?, ?)",
        (screen_id, ts.isoformat(), alert_type, severity, str(thumb_path))
    )
    conn.commit()
    conn.close()

def get_last_n_statuses(screen_id: int, n: int) -> List[Dict[str, Any]]:
    """Retrieves the last N status entries for a given screen_id."""
    conn = get_db_connection()
    cursor = conn.cursor()
    cursor.execute(
        "SELECT screen_id, ts, health_score, flags_json FROM status WHERE screen_id = ? ORDER BY ts DESC LIMIT ?",
        (screen_id, n)
    )
    rows = cursor.fetchall()
    conn.close()
    
    results = []
    for row in rows:
        status_dict = dict(row)
        if status_dict['flags_json']:
            status_dict['flags_json'] = json.loads(status_dict['flags_json'])
        results.append(status_dict)
    return results

# Call initialize_db when this module is imported to ensure tables exist
initialize_db()

