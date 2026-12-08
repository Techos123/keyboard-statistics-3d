"""Daily keyboard, mouse, and active-time totals for the Python recorder."""

from collections import Counter
from contextlib import closing
from datetime import date, timedelta
import os
from pathlib import Path
import sqlite3
from uuid import uuid4

from keyboard_data import three_months_before


def default_activity_path():
    appdata = os.getenv("APPDATA")
    folder = Path(appdata) if appdata else Path.home() / "AppData" / "Roaming"
    return folder / "KeyboardStatistics" / "activity.db"


ACTIVITY_FILE = default_activity_path()
LEGACY_ACTIVITY_FILE = Path(__file__).resolve().parent / "data" / "activity.db"


def migrate_legacy_activity(target=ACTIVITY_FILE, source=LEGACY_ACTIVITY_FILE):
    target = Path(target).resolve()
    source = Path(source).resolve()
    if target.exists() or not source.is_file():
        return False

    target.parent.mkdir(parents=True, exist_ok=True)
    temporary = target.with_name(f"{target.name}.{uuid4().hex}.migrating")
    try:
        with closing(sqlite3.connect(source.as_uri() + "?mode=ro", uri=True)) as old, \
                closing(sqlite3.connect(temporary)) as new:
            old.backup(new)
        if target.exists():
            temporary.unlink(missing_ok=True)
            return False
        temporary.replace(target)
    except Exception:
        temporary.unlink(missing_ok=True)
        raise
    return True


class ActivityDatabase:
    def __init__(self, path=ACTIVITY_FILE, *, today=date.today):
        self.path = path.resolve()
        self._read_only_uri = self.path.as_uri() + "?mode=ro"
        self._today = today
        self._generation = uuid4().hex
        self.recording = False

    def initialize(self):
        self.path.parent.mkdir(parents=True, exist_ok=True)
        with closing(sqlite3.connect(self.path, timeout=0.25)) as connection, connection:
            connection.execute("PRAGMA journal_mode = WAL")
            connection.execute(
                """CREATE TABLE IF NOT EXISTS DailyActivity (
                    Day TEXT NOT NULL,
                    Category TEXT NOT NULL,
                    Name TEXT NOT NULL,
                    Amount INTEGER NOT NULL CHECK (Amount >= 0),
                    PRIMARY KEY (Day, Category, Name)
                ) WITHOUT ROWID"""
            )

    def save(self, pending):
        if not pending:
            return
        rows = [(day, category, name, amount) for (day, category, name), amount in pending.items()]
        with closing(sqlite3.connect(self.path, timeout=0.25)) as connection, connection:
            connection.executemany(
                """INSERT INTO DailyActivity (Day, Category, Name, Amount) VALUES (?, ?, ?, ?)
                   ON CONFLICT (Day, Category, Name) DO UPDATE SET Amount = Amount + excluded.Amount""",
                rows,
            )

    def _open_read_only(self):
        return closing(sqlite3.connect(self._read_only_uri, uri=True, timeout=0.25))

    def day_totals(self, day):
        with self._open_read_only() as connection:
            return {
                (category, name): amount
                for category, name, amount in connection.execute(
                    "SELECT Category, Name, Amount FROM DailyActivity WHERE Day = ?", (day,)
                )
            }

    def snapshot(self, cursor=None):
        today = self._today()
        end = today.isoformat()
        start = three_months_before(today).isoformat()
        yesterday = (today - timedelta(days=1)).isoformat()
        period = {"start": start, "end": end}
        totals = Counter()
        daily = {yesterday: {}, end: {}}
        try:
            with self._open_read_only() as connection:
                for day, name, amount in connection.execute(
                    """SELECT Day, Name, Amount FROM DailyActivity
                       WHERE Category = 'key' AND Day BETWEEN ? AND ?""",
                    (start, end),
                ):
                    totals[name] += amount
                    if day in daily:
                        daily[day][name] = amount
        except sqlite3.Error as error:
            code = getattr(error, "sqlite_errorcode", 0) & 0xFF
            status = "busy" if code in (sqlite3.SQLITE_BUSY, sqlite3.SQLITE_LOCKED) else "error"
            return {"source": "python", "status": status, "period": period}

        return {
            "source": "python",
            "status": "ready",
            "recording": self.recording,
            "period": period,
            "counts": totals,
            "daily": daily,
            "cursor": self._generation,
            "reset": cursor != self._generation,
        }
