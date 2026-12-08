"""Read the append-only XAssistant keyboard database without modifying it."""

from calendar import monthrange
from collections import Counter
from contextlib import closing
from datetime import date, timedelta
from pathlib import Path
import sqlite3
from stat import S_ISREG
from threading import Lock
from uuid import uuid4


READ_BATCH_SIZE = 25_000


def three_months_before(day):
    year, month_index = divmod(day.year * 12 + day.month - 1 - 3, 12)
    month = month_index + 1
    return day.replace(year=year, month=month, day=min(day.day, monthrange(year, month)[1]))


def count_keys(connection, start, end, after, through):
    counts = Counter()
    while after < through:
        # The upstream schema only indexes Id. Bound each read so that the
        # recorder can commit between batches, even with a large history.
        batch = connection.execute(
            """SELECT Id FROM KeyPressRecords WHERE Id > ? AND Id <= ?
               ORDER BY Id LIMIT 1 OFFSET ?""",
            (after, through, READ_BATCH_SIZE - 1),
        ).fetchone()
        batch_end = batch[0] if batch else through
        counts.update(dict(connection.execute(
            """SELECT Key, COUNT(*) FROM KeyPressRecords
               WHERE Id > ? AND Id <= ? AND PressTime >= ? AND PressTime < ?
               GROUP BY Key""",
            (after, batch_end, start, end),
        ).fetchall()))
        after = batch_end
    return counts


class KeyboardDatabase:
    def __init__(self, path: Path, *, today=date.today):
        self.path = path.resolve()
        self._uri = self.path.as_uri() + "?mode=ro"
        self._today = today
        self._lock = Lock()
        self._reset(None)

    def _reset(self, identity):
        self._identity = identity
        self._generation = uuid4().hex
        self._window = None
        self._through = 0
        self._counts = Counter()

    def _read_cursor(self, cursor, through):
        generation, _, number = (cursor or "").partition(":")
        if generation != self._generation:
            return None
        if len(number) > 19 or not (number.isascii() and number.isdecimal()):
            return None
        after = int(number)
        return after if after <= through else None

    def snapshot(self, cursor=None):
        with self._lock:
            today = self._today()
            start = three_months_before(today).isoformat()
            end = (today + timedelta(days=1)).isoformat()
            period = {"start": start, "end": today.isoformat()}
            try:
                info = self.path.stat()
                if not S_ISREG(info.st_mode):
                    return {"status": "error", "period": period}
                identity = (info.st_dev, info.st_ino, getattr(info, "st_birthtime_ns", None))
                if identity != self._identity:
                    self._reset(identity)

                with closing(sqlite3.connect(self._uri, uri=True, timeout=0.25, isolation_level=None)) as connection:
                    through = connection.execute("SELECT COALESCE(MAX(Id), 0) FROM KeyPressRecords").fetchone()[0]
                    if through < self._through:
                        self._reset(identity)

                    window = (start, end)
                    same_window = window == self._window
                    after_counts = self._through if same_window else 0
                    added = count_keys(connection, start, end, after_counts, through)
                    counts = self._counts + added if same_window else added

                    after = self._read_cursor(cursor, through)
                    presses = {}
                    if after == after_counts:
                        presses = added
                    elif after is not None:
                        presses = count_keys(connection, start, end, after, through)

                self._counts = counts
                self._window = window
                self._through = through
                return {
                    "status": "ready",
                    "period": period,
                    "counts": counts,
                    "presses": presses,
                    "cursor": f"{self._generation}:{through}",
                    "reset": after is None,
                }
            except FileNotFoundError:
                if self._identity is not None:
                    self._reset(None)
                return {"status": "missing", "period": period}
            except sqlite3.Error as error:
                code = getattr(error, "sqlite_errorcode", 0) & 0xFF
                if code in (sqlite3.SQLITE_BUSY, sqlite3.SQLITE_LOCKED):
                    return {"status": "busy", "period": period}
                self._reset(None)
                return {"status": "error", "period": period}
            except OSError:
                self._reset(None)
                return {"status": "error", "period": period}
