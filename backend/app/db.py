"""Database engine, schema and index definitions for GridLens."""
from __future__ import annotations

import os
from pathlib import Path

from sqlalchemy import create_engine
from sqlalchemy.engine import Engine

SCHEMA_STATEMENTS: tuple[str, ...] = (
    """
    CREATE TABLE IF NOT EXISTS sites (
        id INTEGER PRIMARY KEY,
        name TEXT NOT NULL,
        region TEXT NOT NULL,
        tz_offset_minutes INTEGER NOT NULL
    )
    """,
    """
    CREATE TABLE IF NOT EXISTS devices (
        id INTEGER PRIMARY KEY,
        site_id INTEGER NOT NULL REFERENCES sites(id),
        serial TEXT NOT NULL UNIQUE,
        model TEXT NOT NULL,
        rated_kw INTEGER NOT NULL
    )
    """,
    """
    CREATE TABLE IF NOT EXISTS readings (
        id INTEGER PRIMARY KEY,
        device_id INTEGER NOT NULL REFERENCES devices(id),
        ts TEXT NOT NULL,
        energy_wh INTEGER NOT NULL,
        power_w INTEGER NOT NULL
    )
    """,
    """
    CREATE TABLE IF NOT EXISTS alarms (
        id INTEGER PRIMARY KEY,
        device_id INTEGER NOT NULL REFERENCES devices(id),
        severity TEXT NOT NULL CHECK (severity IN ('critical', 'warning', 'info')),
        code TEXT NOT NULL,
        message TEXT NOT NULL,
        status TEXT NOT NULL CHECK (status IN ('open', 'acked', 'resolved')),
        opened_at TEXT NOT NULL,
        acked_at TEXT
    )
    """,
)

# Baseline ships only the implicit primary-key and UNIQUE indexes.
INDEX_STATEMENTS: tuple[str, ...] = ()


def default_db_path() -> Path:
    env = os.environ.get("GRIDLENS_DB")
    if env:
        return Path(env)
    return Path(__file__).resolve().parents[2] / "data" / "gridlens_demo.sqlite3"


def make_engine(db_path: str | Path) -> Engine:
    path = Path(db_path)
    path.parent.mkdir(parents=True, exist_ok=True)
    url = "sqlite:///" + path.resolve().as_posix()
    return create_engine(url, future=True, connect_args={"timeout": 20})


def ensure_schema(engine: Engine) -> None:
    with engine.begin() as conn:
        for statement in SCHEMA_STATEMENTS:
            conn.exec_driver_sql(statement)
        for statement in INDEX_STATEMENTS:
            conn.exec_driver_sql(statement)
