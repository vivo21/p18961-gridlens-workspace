"""Deterministic synthetic demo data for GridLens.

Every name, serial and number is generated from a fixed seed and fixed formulas.
No real company, customer, phone number or production measurement is used.
"""
from __future__ import annotations

import random
from datetime import datetime, timedelta, timezone

from sqlalchemy.engine import Engine

from . import db

SEED = 18961
DEMO_SITES = 16
DEMO_DEVICES_PER_SITE = 6
DEMO_DAYS = 30
DEMO_ALARMS = 1200
START = datetime(2026, 3, 1, 0, 0, 0, tzinfo=timezone.utc)

SITE_NAMES = [
    "北岭光伏站", "南谷光伏站", "东湾光伏站", "西垣光伏站",
    "云台光伏站", "松涛光伏站", "河清光伏站", "沙洲光伏站",
    "石门光伏站", "竹溪光伏站", "梅坞光伏站", "柳岸光伏站",
    "枫林光伏站", "荷塘光伏站", "兰亭光伏站", "桂峰光伏站",
]
REGIONS = ["华东", "华北", "华南", "西北"]
OFFSETS = [480, 480, -300, 330, 0, 60, 540, -480]
MODELS = ["GLX-5K", "GLX-10K", "GLX-15K"]
RATED = [5, 10, 15]
MESSAGES = [
    "逆变器温度过高",
    "风机转速超限",
    "直流母线电压异常",
    "通信中断超过阈值",
    "绝缘阻抗偏低",
    "组串电流不平衡",
    "冷却泵负载超过 80%",
    "温度传感器_通道离线",
    "机柜\\回路 告警复现",
    "汇流箱电流偏差",
]


def _iso(dt: datetime) -> str:
    return dt.strftime("%Y-%m-%dT%H:%M:%SZ")


def generate_demo() -> dict[str, list[tuple]]:
    rng = random.Random(SEED)
    sites: list[tuple] = []
    devices: list[tuple] = []
    readings: list[tuple] = []
    alarms: list[tuple] = []

    device_id = 0
    reading_id = 0
    for site_index in range(1, DEMO_SITES + 1):
        sites.append(
            (
                site_index,
                SITE_NAMES[site_index - 1],
                REGIONS[(site_index - 1) % len(REGIONS)],
                OFFSETS[(site_index - 1) % len(OFFSETS)],
            )
        )
        for d in range(1, DEMO_DEVICES_PER_SITE + 1):
            device_id += 1
            devices.append(
                (
                    device_id,
                    site_index,
                    f"SN-{site_index:02d}{d:02d}",
                    MODELS[(site_index + d) % len(MODELS)],
                    RATED[(site_index + d) % len(RATED)],
                )
            )
            for hour in range(DEMO_DAYS * 24):
                ts = START + timedelta(hours=hour)
                base = 180 + rng.randrange(0, 160) + (site_index % 5) * 7
                power = 600 + rng.randrange(0, 420)
                if 6 <= (hour % 24) <= 17:
                    energy = base
                    power += 300
                else:
                    energy = max(10, base // 8)
                    power = max(40, power // 5)
                reading_id += 1
                readings.append((reading_id, device_id, _iso(ts), int(energy), int(power)))

    for alarm_index in range(1, DEMO_ALARMS + 1):
        device = (alarm_index * 37) % device_id + 1
        if alarm_index % 9 == 0:
            severity = "critical"
        elif alarm_index % 3 == 0:
            severity = "warning"
        else:
            severity = "info"
        rest = alarm_index % 5
        if rest in (0, 1):
            status = "open"
        elif rest in (2, 3):
            status = "acked"
        else:
            status = "resolved"
        opened = START + timedelta(minutes=alarm_index * 35)
        acked_at = None if status == "open" else _iso(opened + timedelta(hours=2))
        alarms.append(
            (
                alarm_index,
                device,
                severity,
                f"E-{100 + alarm_index % 50}",
                MESSAGES[alarm_index % len(MESSAGES)],
                status,
                _iso(opened),
                acked_at,
            )
        )

    return {"sites": sites, "devices": devices, "readings": readings, "alarms": alarms}


def seed_demo(engine: Engine, reset: bool = False) -> None:
    data = generate_demo()
    with engine.begin() as conn:
        if reset:
            for table in ("alarms", "readings", "devices", "sites"):
                conn.exec_driver_sql(f"DELETE FROM {table}")
        conn.exec_driver_sql(
            "INSERT INTO sites (id, name, region, tz_offset_minutes) VALUES (?, ?, ?, ?)",
            data["sites"],
        )
        conn.exec_driver_sql(
            "INSERT INTO devices (id, site_id, serial, model, rated_kw) VALUES (?, ?, ?, ?, ?)",
            data["devices"],
        )
        conn.exec_driver_sql(
            "INSERT INTO readings (id, device_id, ts, energy_wh, power_w) VALUES (?, ?, ?, ?, ?)",
            data["readings"],
        )
        conn.exec_driver_sql(
            "INSERT INTO alarms (id, device_id, severity, code, message, status, opened_at, acked_at) "
            "VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
            data["alarms"],
        )


def seed_if_empty(engine: Engine) -> None:
    with engine.connect() as conn:
        count = conn.exec_driver_sql("SELECT COUNT(*) FROM sites").scalar_one()
    if count == 0:
        seed_demo(engine)


def main() -> None:
    import argparse

    parser = argparse.ArgumentParser(description="Generate the deterministic GridLens demo database")
    parser.add_argument("--db", default=str(db.default_db_path()))
    parser.add_argument("--reset", action="store_true")
    args = parser.parse_args()
    engine = db.make_engine(args.db)
    db.ensure_schema(engine)
    seed_demo(engine, reset=args.reset)
    print(f"seeded {args.db}")


if __name__ == "__main__":
    main()
