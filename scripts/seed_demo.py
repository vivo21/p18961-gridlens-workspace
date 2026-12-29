"""Create (or reset) the deterministic demo database used by the visible app.

Usage (from the repository root):
    .venv/Scripts/python.exe scripts/seed_demo.py --db data/gridlens_demo.sqlite3 --reset
"""
from __future__ import annotations

import pathlib
import sys

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "backend"))

from app import db  # noqa: E402
from app.seed import seed_demo  # noqa: E402


def main() -> None:
    import argparse

    parser = argparse.ArgumentParser()
    parser.add_argument("--db", default=str(ROOT / "data" / "gridlens_demo.sqlite3"))
    parser.add_argument("--reset", action="store_true")
    args = parser.parse_args()
    engine = db.make_engine(args.db)
    db.ensure_schema(engine)
    seed_demo(engine, reset=args.reset)
    print("seeded", args.db)


if __name__ == "__main__":
    main()
