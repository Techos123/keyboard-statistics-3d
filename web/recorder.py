"""Visible Windows recorder for the local 3D keyboard project."""

import argparse
from collections import Counter
from dataclasses import dataclass
from datetime import datetime, time, timedelta
from hashlib import sha256
import os
from pathlib import Path
import sqlite3
import sys
from threading import Thread
from time import monotonic
import webbrowser

from activity_data import ACTIVITY_FILE, ActivityDatabase, migrate_legacy_activity
from server import DIST, KeyboardServer


PORT = 8766
REFRESH_MS = 750


@dataclass
class UsageSample:
    wall_time: datetime
    tick: float
    active: bool
    app: str | None


def count_usage(pending, previous, current):
    if previous is None or not previous.active:
        return
    elapsed = round((current.tick - previous.tick) * 1000)
    # Gaps after sleep or a stalled desktop are not active time.
    if not 0 < elapsed <= 2500:
        return

    day = current.wall_time.date()
    if day == previous.wall_time.date():
        portions = [(day.isoformat(), elapsed)]
    else:
        since_midnight = round((current.wall_time - datetime.combine(day, time.min)).total_seconds() * 1000)
        today = min(elapsed, since_midnight)
        portions = [(previous.wall_time.date().isoformat(), elapsed - today), (day.isoformat(), today)]

    for day, milliseconds in portions:
        if milliseconds > 0:
            pending[day, "usage", "computer"] += milliseconds
            if previous.app:
                pending[day, "app", previous.app] += milliseconds


def format_duration(milliseconds):
    minutes, seconds = divmod(milliseconds // 1000, 60)
    hours, minutes = divmod(minutes, 60)
    return f"{hours:02}:{minutes:02}:{seconds:02}"


class Recorder:
    def __init__(self, window, database, url, counter_type, foreground_activity):
        self.window = window
        self.database = database
        self.url = url
        self.foreground_activity = foreground_activity
        self.pending = Counter()
        self.previous_sample = None
        self.counter = counter_type(window.hwnd, self.increment)
        self.counter.start()
        self.sample()
        self.update_status()
        self.refresh()

    def increment(self, category, name):
        self.pending[datetime.now().date().isoformat(), category, name] += 1

    def sample(self):
        active, app = self.foreground_activity()
        current = UsageSample(datetime.now(), monotonic(), active, app)
        count_usage(self.pending, self.previous_sample, current)
        self.previous_sample = current

    def flush(self):
        try:
            self.database.save(self.pending)
        except sqlite3.Error:
            self.window.show_warning("数据库暂时无法写入，正在重试。")
            return False
        self.pending.clear()
        self.window.show_warning("")
        return True

    def refresh_totals(self):
        day = (datetime.now().date() - timedelta(days=self.window.selected_day())).isoformat()
        try:
            totals = Counter(self.database.day_totals(day))
        except sqlite3.Error:
            if not self.pending:
                self.window.show_warning("数据库暂时无法读取，正在重试。")
        else:
            for (pending_day, category, name), amount in self.pending.items():
                if pending_day == day:
                    totals[category, name] += amount
            self.show_totals(totals)

    def refresh(self):
        if self.counter.running:
            self.sample()
        self.flush()
        self.refresh_totals()

    def show_totals(self, totals):
        keys = sum(amount for (category, _), amount in totals.items() if category == "key")
        clicks = " / ".join(f"{totals['mouse', button]:,}" for button in ("left", "middle", "right"))
        duration = format_duration(totals["usage", "computer"])
        summary = f"按键 {keys:,} 次　　鼠标左 / 中 / 右 {clicks}　　电脑活跃 {duration}"

        apps = [(name, amount) for (category, name), amount in totals.items() if category == "app"]
        apps.sort(key=lambda entry: (-entry[1], entry[0]))
        rows = [(name, format_duration(amount)) for name, amount in apps]
        self.window.show_totals(summary, rows)

    def update_status(self):
        running = self.counter.running
        self.database.recording = running
        self.window.show_status(running)

    def pause(self):
        if self.counter.running:
            self.sample()
            self.counter.stop()
            self.previous_sample = None
        self.update_status()
        return self.flush()

    def toggle(self):
        if self.counter.running:
            self.pause()
            return
        try:
            self.counter.start()
        except OSError as error:
            self.window.alert("无法开始统计", str(error), error=True)
            return
        self.sample()
        self.update_status()

    def open_web(self):
        if not webbrowser.open(self.url):
            self.window.alert("3D 键盘统计", self.url)

    def exit(self):
        self.pause()
        self.window.exit()


def main():
    if sys.platform != "win32":
        raise SystemExit("The Python recorder requires Windows.")
    from recorder_window import RecorderWindow, alert
    from windows_activity import RawInputCounter, foreground_activity, recorder_lock

    parser = argparse.ArgumentParser(description="Windows recorder for the 3D keyboard")
    parser.add_argument("--db", type=Path, default=ACTIVITY_FILE, help="Path to the Python activity database")
    parser.add_argument("--startup", action="store_true", help="Start recording hidden in the system tray")
    parser.add_argument("--migrate-from", type=Path, help=argparse.SUPPRESS)
    args = parser.parse_args()

    if args.migrate_from:
        migrate_legacy_activity(args.db, args.migrate_from)
        return 0
    if args.db == ACTIVITY_FILE:
        migrate_legacy_activity()
    database = ActivityDatabase(args.db)
    db_digest = sha256(os.path.normcase(str(database.path)).encode("utf-8")).hexdigest()
    try:
        with recorder_lock("Local\\KeyboardStatistics-" + db_digest) as acquired:
            if not acquired:
                alert("键盘统计", "记录端已打开。")
                return 0
            if not (DIST / "index.html").is_file():
                raise FileNotFoundError("找不到网页构建结果。请在 web 目录执行 npm ci 和 npm run build。")
            database.initialize()
            try:
                server = KeyboardServer(PORT, database)
            except OSError as error:
                if getattr(error, "winerror", None) != 10048:  # WSAEADDRINUSE
                    raise
                server = KeyboardServer(0, database)

            with server:
                worker = Thread(target=server.serve_forever, daemon=True)
                worker.start()
                window = None
                try:
                    url = f"http://127.0.0.1:{server.server_port}/"
                    window = RecorderWindow()
                    recorder = Recorder(window, database, url, RawInputCounter, foreground_activity)
                    window.run(recorder, REFRESH_MS, background=args.startup)
                finally:
                    if window:
                        window.destroy()
                    server.shutdown()
    except (OSError, sqlite3.Error) as error:
        alert("键盘统计无法启动", str(error), error=True)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
