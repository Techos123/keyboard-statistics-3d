import sqlite3
import tempfile
import unittest
from datetime import date
from pathlib import Path

from keyboard_data import KeyboardDatabase


class KeyboardDatabaseTests(unittest.TestCase):
    today = date(2026, 11, 22)

    def make_database(self):
        handle = tempfile.NamedTemporaryFile(suffix=".db", delete=False)
        handle.close()
        path = Path(handle.name)
        connection = sqlite3.connect(path)
        connection.execute(
            "CREATE TABLE KeyPressRecords (Id INTEGER PRIMARY KEY AUTOINCREMENT, Key TEXT NOT NULL, PressTime TEXT NOT NULL)"
        )
        connection.executemany(
            "INSERT INTO KeyPressRecords (Key, PressTime) VALUES (?, ?)",
            [
                ("A", "2026-08-21T23:59:59.0000000"),
                ("A", "2026-08-22T00:00:00.0000000"),
                ("A", "2026-11-22T10:00:00.0000000"),
                ("Right Shift", "2026-11-22T10:00:01.0000000"),
                ("Unknown hardware key", "2026-11-22T10:00:02.0000000"),
                ("A", "2026-11-23T00:00:00.0000000"),
            ],
        )
        connection.commit()
        connection.close()
        return path

    def test_three_month_window_and_incremental_cursor(self):
        path = self.make_database()
        try:
            database = KeyboardDatabase(path, today=lambda: self.today)
            first = database.snapshot()
            self.assertEqual(first["status"], "ready")
            self.assertEqual(first["period"], {"start": "2026-08-22", "end": "2026-11-22"})
            self.assertEqual(first["counts"], {"A": 2, "Right Shift": 1, "Unknown hardware key": 1})
            self.assertEqual(first["presses"], {})
            self.assertTrue(first["reset"])

            second = database.snapshot(first["cursor"])
            self.assertEqual(second["counts"], first["counts"])
            self.assertEqual(second["presses"], {})
            self.assertFalse(second["reset"])

            connection = sqlite3.connect(path)
            connection.execute(
                "INSERT INTO KeyPressRecords (Key, PressTime) VALUES (?, ?)",
                ("A", "2026-11-22T10:00:03.0000000"),
            )
            connection.commit()
            connection.close()
            third = database.snapshot(second["cursor"])
            self.assertEqual(third["counts"], {"A": 3, "Right Shift": 1, "Unknown hardware key": 1})
            self.assertEqual(third["presses"], {"A": 1})
        finally:
            path.unlink(missing_ok=True)

    def test_missing_database_is_reported_without_creating_it(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "missing.db"
            database = KeyboardDatabase(path, today=lambda: self.today)
            self.assertEqual(database.snapshot()["status"], "missing")
            self.assertFalse(path.exists())


if __name__ == "__main__":
    unittest.main()
