from collections import Counter
from contextlib import closing
from datetime import date, datetime
import json
from pathlib import Path
import sqlite3
import sys
from tempfile import TemporaryDirectory
from threading import Thread
import unittest
from urllib.parse import urlencode
from urllib.request import ProxyHandler, build_opener

from activity_data import ActivityDatabase
from recorder import UsageSample, count_usage
from server import KeyboardServer


@unittest.skipUnless(sys.platform == "win32", "Windows input definitions")
class WindowsInputTests(unittest.TestCase):
    def test_same_physical_key_is_counted_once_until_release(self):
        from windows_activity import InputCounts, KEY_BREAK, KEY_E0, KEY_E1

        totals = Counter()
        counts = InputCounts(lambda category, name: totals.update([(category, name)]))
        counts.update_keyboard(1, 0x1D, 0, 0x11)
        counts.update_keyboard(1, 0x1D, 0, 0x11)
        counts.update_keyboard(1, 0x1D, KEY_E0, 0x11)
        counts.update_keyboard(2, 0x1D, 0, 0x11)
        counts.update_keyboard(1, 0x1D, KEY_BREAK, 0x11)
        counts.update_keyboard(1, 0x1D, 0, 0x11)
        counts.update_keyboard(1, 0x2A, KEY_E0, 0x10)
        counts.update_keyboard(1, 0x36, 0, 0x10)
        counts.update_keyboard(1, 0x45, KEY_E1, 0x13)
        counts.update_mouse(0x0001 | 0x0010 | 0x0008)
        self.assertEqual(totals, {
            ("key", "ControlLeft"): 3, ("key", "ControlRight"): 1,
            ("key", "ShiftRight"): 1, ("key", "Other"): 1,
            ("mouse", "left"): 1, ("mouse", "middle"): 1,
        })


class RecorderDatabaseTests(unittest.TestCase):
    def test_local_api_serves_totals_without_storing_individual_presses(self):
        with TemporaryDirectory() as folder:
            path = Path(folder) / "activity.db"
            database = ActivityDatabase(path, today=lambda: date(2026, 11, 22))
            database.initialize()
            database.save({
                ("2026-08-21", "key", "KeyA"): 9,
                ("2026-08-22", "key", "KeyA"): 3,
                ("2026-11-22", "key", "KeyA"): 12,
                ("2026-11-22", "mouse", "left"): 3,
            })
            server = KeyboardServer(0, database)
            with server:
                thread = Thread(target=server.serve_forever, daemon=True)
                thread.start()
                try:
                    opener = build_opener(ProxyHandler({}))
                    url = f"http://127.0.0.1:{server.server_port}/api/keyboard"
                    with opener.open(url, timeout=2) as response:
                        first = json.load(response)
                    self.assertTrue(first["reset"])
                    self.assertFalse(first["recording"])
                    self.assertEqual(first["counts"], {"KeyA": 15})
                    self.assertEqual(first["daily"]["2026-11-22"], {"KeyA": 12})

                    database.recording = True
                    database.save({("2026-11-22", "key", "KeyA"): 2})
                    with opener.open(url + "?" + urlencode({"cursor": first["cursor"]}), timeout=2) as response:
                        update = json.load(response)
                    self.assertFalse(update["reset"])
                    self.assertTrue(update["recording"])
                    self.assertEqual(update["counts"], {"KeyA": 17})
                    self.assertEqual(update["daily"]["2026-11-22"], {"KeyA": 14})
                finally:
                    server.shutdown()
                    thread.join()

            with closing(sqlite3.connect(path)) as connection:
                self.assertEqual(connection.execute("SELECT COUNT(*) FROM DailyActivity").fetchone()[0], 4)
                self.assertEqual(connection.execute("SELECT name FROM sqlite_master WHERE type = 'table'").fetchall(), [
                    ("DailyActivity",),
                ])

    def test_usage_splits_at_midnight_and_skips_time_after_sleep(self):
        totals = Counter()
        before = UsageSample(datetime(2026, 11, 21, 23, 59, 59, 500_000), 100.0, True, "editor.exe")
        after = UsageSample(datetime(2026, 11, 22, 0, 0, 0, 250_000), 100.75, True, "browser.exe")
        count_usage(totals, before, after)
        count_usage(totals, after, UsageSample(datetime(2026, 11, 22, 0, 30), 1900.5, True, "browser.exe"))
        self.assertEqual(totals, {
            ("2026-11-21", "usage", "computer"): 500, ("2026-11-21", "app", "editor.exe"): 500,
            ("2026-11-22", "usage", "computer"): 250, ("2026-11-22", "app", "editor.exe"): 250,
        })
