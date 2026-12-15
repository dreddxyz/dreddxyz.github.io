"""Local organizer desk for the Fiber Doorlist workshop."""

from contextlib import closing
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
import os
from pathlib import Path
import sqlite3
from urllib.error import URLError

from doorlist import open_tickets, scan


PORT = int(os.environ.get("DOORLIST_DESK_PORT", "18240"))
HOSTS = {f"127.0.0.1:{PORT}", f"localhost:{PORT}"}
FILES = {"/": ("organizer.html", "text/html"),
         "/desk.css": ("desk.css", "text/css"), "/desk.js": ("desk.js", "text/javascript")}


class Desk(BaseHTTPRequestHandler):
    hosts = HOSTS
    files = FILES
    actions = {"/check-in"}
    serves_attendance = True

    @staticmethod
    def attendance(db):
        return db.execute("SELECT COUNT(admitted_at) FROM tickets").fetchone()[0]

    def handle_action(self, db, code):
        decision = scan(db, code)
        return {**decision, "attendance": self.attendance(db)}

    def reply(self, status, body, media_type):
        self.send_response(status)
        self.send_header("Content-Type", media_type + "; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.send_header("Content-Security-Policy", "default-src 'self'; frame-ancestors 'none'; base-uri 'none'")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self):
        if self.headers.get("Host") not in self.hosts:
            return self.send_error(403)
        if self.path == "/attendance" and self.serves_attendance:
            try:
                with closing(open_tickets()) as db:
                    count = self.attendance(db)
            except (OSError, sqlite3.Error):
                return self.send_error(503)
            return self.reply(200, json.dumps({"attendance": count}).encode(), "application/json")
        if self.path not in self.files:
            return self.send_error(404)
        name, media_type = self.files[self.path]
        self.reply(200, Path(__file__).with_name(name).read_bytes(), media_type)

    def do_POST(self):
        if self.path not in self.actions:
            return self.send_error(404)
        host = self.headers.get("Host")
        if host not in self.hosts or self.headers.get("Origin") != f"http://{host}":
            return self.send_error(403)
        if self.headers.get_content_type() != "application/json":
            return self.send_error(415)
        try:
            length = int(self.headers["Content-Length"] or 0)
            if not 0 < length <= 1024:
                return self.send_error(400)
            data = json.loads(self.rfile.read(length))
            code = data.get("code") if isinstance(data, dict) else None
            if not isinstance(code, str) or not 0 < len(code.strip()) <= 128:
                return self.send_error(400)
        except (ValueError, UnicodeError):
            return self.send_error(400)
        try:
            with closing(open_tickets()) as db:
                result = self.handle_action(db, code.strip())
        except (OSError, URLError, RuntimeError, sqlite3.Error, KeyError, ValueError):
            return self.send_error(503)
        self.reply(200, json.dumps(result, ensure_ascii=False).encode(), "application/json")


if __name__ == "__main__":
    ThreadingHTTPServer(("127.0.0.1", PORT), Desk).serve_forever()
