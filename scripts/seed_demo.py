"""Fill a database with a week of demo records.

Synthetic data, for the demo video and screenshots only. Every record is a real
judgement from the engine — only the timestamps are backdated.

    python3 scripts/seed_demo.py var/demo.db
"""

from __future__ import annotations

import pathlib
import random
import sys
from datetime import datetime, timedelta

ROOT = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from rightbin.engine import Catalog, Judge  # noqa: E402
from rightbin.store import KST, Store  # noqa: E402

HOUSEHOLD = [
    ("pet-water", {}),
    ("pet-water", {}),
    ("pet-soda", {}),
    ("paper-milk", {"q_soiled": "clean"}),
    ("box-delivery", {"q_soiled": "clean"}),
    ("can-beer", {"q_soiled": "clean"}),
    ("can-soda", {"q_soiled": "clean"}),
    ("vinyl-bag", {"q_soiled": "clean"}),
    ("tray-fruit", {"q_soiled": "clean"}),
    ("glass-soju", {"q_broken": "no"}),
    ("battery-aa", {}),
    ("capsule-coffee", {}),
    ("food-scrap", {}),
    ("box-styro", {"q_soiled": "clean"}),
    ("toothbrush", {}),
    ("vinyl-snack", {}),
    ("paper-newspaper", {"q_soiled": "clean"}),
    ("pan-frying", {"q_soiled": "clean"}),
    ("glass-jar", {"q_broken": "yes"}),
    ("desk", {"q_size": "large"}),
]


def seed(db_path: str | pathlib.Path, days: int = 7, per_day: int = 4, seed_value: int = 20261211) -> int:
    catalog = Catalog()
    judge = Judge(catalog)
    store = Store(db_path)
    rng = random.Random(seed_value)
    today = datetime.now(KST)
    written = 0
    for offset in range(days - 1, -1, -1):
        day = today - timedelta(days=offset)
        count = per_day if offset else max(2, per_day - 1)
        for _ in range(count):
            item_id, answers = rng.choice(HOUSEHOLD)
            result = judge.judge(item_id, answers, catalog.default_overrides())
            verdict = result["verdict"]
            at = day.replace(
                hour=rng.choice([8, 9, 12, 19, 20, 21, 22]),
                minute=rng.randrange(0, 59),
                second=0,
                microsecond=0,
            )
            store.log(
                item_id=result["item"]["id"],
                item_name=result["item"]["name"],
                route=verdict["route"],
                bin_label=verdict["bin"],
                weight_g=verdict["impact"]["weightG"],
                diverted_g=verdict["impact"]["divertedG"],
                co2e_g=verdict["impact"]["co2eG"],
                answers=result["answers"],
                at=at,
            )
            written += 1
    return written


if __name__ == "__main__":
    target = sys.argv[1] if len(sys.argv) > 1 else ROOT / "var" / "demo.db"
    count = seed(target)
    print(f"seeded {count} records into {target}")
