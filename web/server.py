"""Serve the built 3D keyboard and its read-only data API on loopback."""

import argparse
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
import mimetypes
import os
from pathlib import Path
import re
from urllib.parse import parse_qs
from urllib.request import ProxyHandler, Request, build_opener
import webbrowser

from keyboard_data import KeyboardDatabase


PORT = 8765
DIST = Path(__file__).resolve().parent / "dist"
APP_HEADER = "X-Keyboard-Stats"
ASSET_NAME = re.compile(r"[a-zA-Z0-9_][a-zA-Z0-9_.-]*")
ASSET_TYPES = {".js": "text/javascript", ".css": "text/css"}


class KeyboardHandler(BaseHTTPRequestHandler):
    def do_GET(self):
        self._serve()

    def do_HEAD(self):
        self._serve()

    def _serve(self):
        hosts = (f"127.0.0.1:{self.server.server_port}", f"localhost:{self.server.server_port}")
        if self.headers.get("Host") not in hosts:
            self.send_error(403)
            return

        path, _, query = self.path.partition("?")
        if path == "/api/keyboard":
            cursor = parse_qs(query).get("cursor", [None])[0]
            snapshot = self.server.database.snapshot(cursor)
            body = json.dumps(snapshot, ensure_ascii=False).encode("utf-8")
            self._respond(body, "application/json; charset=utf-8")
            return

        if path == "/":
            file = self.server.dist / "index.html"
            cache = "no-store"
        elif path.startswith("/assets/") and ASSET_NAME.fullmatch(path.removeprefix("/assets/")):
            file = self.server.dist / "assets" / path.removeprefix("/assets/")
            cache = "public, max-age=31536000, immutable"
        else:
            self.send_error(404)
            return

        try:
            file = file.resolve()
            if not file.is_relative_to(self.server.dist):
                self.send_error(404)
                return
            body = file.read_bytes()
        except OSError:
            self.send_error(404)
            return

        media_type = ASSET_TYPES.get(file.suffix) or mimetypes.guess_type(file)[0] or "application/octet-stream"
        self._respond(body, media_type, cache)

    def _respond(self, body, media_type, cache="no-store"):
        try:
            self.send_response(200)
            self.send_header(APP_HEADER, "1")
            self.send_header("Content-Type", media_type)
            self.send_header("Content-Length", str(len(body)))
            self.send_header("Cache-Control", cache)
            self.send_header("X-Content-Type-Options", "nosniff")
            self.send_header("Cross-Origin-Resource-Policy", "same-origin")
            self.end_headers()
            if self.command != "HEAD":
                self.wfile.write(body)
        except ConnectionError:
            pass

    def log_request(self, code="-", size="-"):
        pass


class KeyboardServer(ThreadingHTTPServer):
    def __init__(self, port, database, dist=DIST):
        self.database = database
        self.dist = dist.resolve()
        super().__init__(("127.0.0.1", port), KeyboardHandler)


def default_database_path():
    appdata = os.getenv("APPDATA")
    folder = Path(appdata) if appdata else Path.home() / "AppData" / "Roaming"
    installed = folder / "XAssistant" / "key_data.db"
    development = folder / "XAssistant_Dev" / "key_data.db"
    return installed if installed.exists() or not development.exists() else development


def is_keyboard_server(url):
    try:
        opener = build_opener(ProxyHandler({}))
        with opener.open(Request(url, method="HEAD"), timeout=1) as response:
            return response.headers.get(APP_HEADER) == "1"
    except OSError:
        return False


def main():
    parser = argparse.ArgumentParser(description="3D keyboard statistics for XAssistant")
    parser.add_argument("--db", type=Path, help="Path to an XAssistant key_data.db")
    parser.add_argument("--port", type=int, default=PORT, help=f"Loopback port (default: {PORT})")
    parser.add_argument("--open", dest="open_browser", action="store_true", help="Open the page in your browser")
    args = parser.parse_args()
    if not 1 <= args.port <= 65535:
        parser.error("--port must be between 1 and 65535.")
    if not (DIST / "index.html").is_file():
        parser.exit(1, "Web build missing. Run npm ci and npm run build in the web folder.\n")

    url = f"http://127.0.0.1:{args.port}/"
    database = KeyboardDatabase(args.db or default_database_path())
    try:
        server = KeyboardServer(args.port, database)
    except OSError as error:
        if args.open_browser and args.db is None and is_keyboard_server(url):
            webbrowser.open(url)
            return
        parser.exit(1, f"Cannot listen on {url} ({error}). Use --port to select another port.\n")

    with server:
        print(f"Keyboard statistics: {url}", flush=True)
        print(f"XAssistant database: {database.path}", flush=True)
        print("Press Ctrl+C to stop.", flush=True)
        if args.open_browser:
            webbrowser.open(url)
        try:
            server.serve_forever()
        except KeyboardInterrupt:
            pass


if __name__ == "__main__":
    main()
