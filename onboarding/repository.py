from contextlib import contextmanager
from datetime import datetime, timezone
import json
import os
from pathlib import Path
import sqlite3


def now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


@contextmanager
def database(write=False):
    path = Path(os.getenv("ONBOARDING_DB", "data/onboarding.db"))
    path.parent.mkdir(parents=True, exist_ok=True)
    connection = sqlite3.connect(path, timeout=15)
    try:
        with connection:
            connection.execute("CREATE TABLE IF NOT EXISTS cases (id TEXT PRIMARY KEY, record TEXT NOT NULL)")
            if write:
                connection.execute("BEGIN IMMEDIATE")
            yield connection
    finally:
        connection.close()


def read(connection, case_id: str) -> dict | None:
    row = connection.execute("SELECT record FROM cases WHERE id = ?", (case_id,)).fetchone()
    return json.loads(row[0]) if row else None


def save(connection, record: dict) -> None:
    connection.execute(
        """INSERT INTO cases (id, record) VALUES (?, ?)
           ON CONFLICT(id) DO UPDATE SET record = excluded.record""",
        (record["id"], json.dumps(record)),
    )


def log(record: dict, event: str, **details) -> None:
    record["timeline"].append({"at": now(), "event": event, **details})
