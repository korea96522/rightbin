"""SQLite persistence for the household's disposal ledger and settings."""

from __future__ import annotations

import json
import sqlite3
from datetime import date, datetime, timedelta, timezone
from pathlib import Path
from typing import Any

KST = timezone(timedelta(hours=9))

SCHEMA = """
CREATE TABLE IF NOT EXISTS verdicts (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    item_id TEXT NOT NULL,
    item_name TEXT NOT NULL,
    route TEXT NOT NULL,
    bin TEXT NOT NULL,
    weight_g REAL NOT NULL,
    diverted_g REAL NOT NULL,
    co2e_g REAL NOT NULL,
    answers TEXT NOT NULL,
    created_at TEXT NOT NULL,
    day TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_verdicts_day ON verdicts(day);

CREATE TABLE IF NOT EXISTS settings (
    key TEXT PRIMARY KEY,
    value TEXT NOT NULL
);
"""


class Store:
    def __init__(self, path: str | Path) -> None:
        self.path = Path(path)
        self.path.parent.mkdir(parents=True, exist_ok=True)
        with self._connect() as conn:
            conn.executescript(SCHEMA)

    def _connect(self) -> sqlite3.Connection:
        conn = sqlite3.connect(self.path)
        conn.row_factory = sqlite3.Row
        return conn

    # -- ledger ----------------------------------------------------------
    def log(
        self,
        *,
        item_id: str,
        item_name: str,
        route: str,
        bin_label: str,
        weight_g: float,
        diverted_g: float,
        co2e_g: float,
        answers: dict[str, str],
        at: datetime | None = None,
    ) -> dict[str, Any]:
        now = at or datetime.now(KST)
        if now.tzinfo is None:
            now = now.replace(tzinfo=KST)
        with self._connect() as conn:
            cur = conn.execute(
                """INSERT INTO verdicts
                   (item_id, item_name, route, bin, weight_g, diverted_g, co2e_g, answers, created_at, day)
                   VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
                (
                    item_id,
                    item_name,
                    route,
                    bin_label,
                    weight_g,
                    diverted_g,
                    co2e_g,
                    json.dumps(answers, ensure_ascii=False),
                    now.isoformat(timespec="seconds"),
                    now.date().isoformat(),
                ),
            )
            row_id = cur.lastrowid
        return {"id": row_id}

    def recent(self, limit: int = 8) -> list[dict[str, Any]]:
        with self._connect() as conn:
            rows = conn.execute(
                "SELECT * FROM verdicts ORDER BY id DESC LIMIT ?", (limit,)
            ).fetchall()
        return [
            {
                "id": row["id"],
                "itemId": row["item_id"],
                "itemName": row["item_name"],
                "route": row["route"],
                "bin": row["bin"],
                "weightG": row["weight_g"],
                "divertedG": row["diverted_g"],
                "co2eG": row["co2e_g"],
                "createdAt": row["created_at"],
            }
            for row in rows
        ]

    def stats(self, days: int = 7) -> dict[str, Any]:
        today = datetime.now(KST).date()
        start = today - timedelta(days=days - 1)
        with self._connect() as conn:
            totals = conn.execute(
                """SELECT COUNT(*) AS n,
                          COALESCE(SUM(diverted_g), 0) AS diverted,
                          COALESCE(SUM(co2e_g), 0) AS co2e,
                          COALESCE(SUM(CASE WHEN route = 'RECYCLE' THEN 1 ELSE 0 END), 0) AS recycled
                   FROM verdicts"""
            ).fetchone()
            by_day = {
                row["day"]: row
                for row in conn.execute(
                    """SELECT day, COUNT(*) AS n,
                              COALESCE(SUM(diverted_g), 0) AS diverted,
                              COALESCE(SUM(co2e_g), 0) AS co2e
                       FROM verdicts WHERE day >= ? GROUP BY day""",
                    (start.isoformat(),),
                )
            }
            by_route = {
                row["route"]: row["n"]
                for row in conn.execute(
                    "SELECT route, COUNT(*) AS n FROM verdicts GROUP BY route"
                )
            }
            top_items = [
                {"itemId": row["item_id"], "itemName": row["item_name"], "count": row["n"]}
                for row in conn.execute(
                    """SELECT item_id, item_name, COUNT(*) AS n FROM verdicts
                       GROUP BY item_id ORDER BY n DESC LIMIT 5"""
                )
            ]

        series = []
        for offset in range(days):
            day = start + timedelta(days=offset)
            row = by_day.get(day.isoformat())
            series.append(
                {
                    "date": day.isoformat(),
                    "label": "일월화수목금토"[day.weekday()],
                    "count": row["n"] if row else 0,
                    "divertedG": round(row["diverted"] if row else 0, 1),
                    "co2eG": round(row["co2e"] if row else 0, 2),
                }
            )

        total = totals["n"] or 0
        week_diverted = sum(day["divertedG"] for day in series)
        week_co2e = sum(day["co2eG"] for day in series)
        return {
            "totalVerdicts": total,
            "divertedG": round(totals["diverted"], 1),
            "co2eG": round(totals["co2e"], 2),
            "recycledCount": totals["recycled"],
            "recycledShare": round(totals["recycled"] / total, 3) if total else 0,
            "series": series,
            "byRoute": by_route,
            "topItems": top_items,
            "streakDays": self._streak(),
            "week": {"divertedG": round(week_diverted, 1), "co2eG": round(week_co2e, 2)},
            "projection": {
                "divertedG": round(week_diverted * 52, 1),
                "co2eG": round(week_co2e * 52, 2),
            },
        }

    def _streak(self) -> int:
        with self._connect() as conn:
            rows = conn.execute(
                "SELECT DISTINCT day FROM verdicts ORDER BY day DESC LIMIT 400"
            ).fetchall()
        days = {row["day"] for row in rows}
        today = datetime.now(KST).date()
        cursor = today
        if cursor.isoformat() not in days:
            cursor = today - timedelta(days=1)
            if cursor.isoformat() not in days:
                return 0
        streak = 0
        while cursor.isoformat() in days:
            streak += 1
            cursor -= timedelta(days=1)
        return streak

    # -- settings --------------------------------------------------------
    def settings(self) -> dict[str, Any]:
        with self._connect() as conn:
            rows = conn.execute("SELECT key, value FROM settings").fetchall()
        out: dict[str, Any] = {}
        for row in rows:
            try:
                out[row["key"]] = json.loads(row["value"])
            except json.JSONDecodeError:
                out[row["key"]] = row["value"]
        return out

    def save_settings(self, values: dict[str, Any]) -> dict[str, Any]:
        with self._connect() as conn:
            for key, value in values.items():
                conn.execute(
                    "INSERT INTO settings(key, value) VALUES(?, ?) "
                    "ON CONFLICT(key) DO UPDATE SET value = excluded.value",
                    (key, json.dumps(value, ensure_ascii=False)),
                )
        return self.settings()


def today_kst() -> date:
    return datetime.now(KST).date()
