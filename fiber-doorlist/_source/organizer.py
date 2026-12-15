"""Loopback organizer. Use phones.py for an authenticated HTTPS desk."""
from contextlib import closing
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
import os
from pathlib import Path
import re
import sqlite3
from urllib.error import URLError

from doorlist import AttemptConflict, open_tickets, resolve, scan


PORT = int(os.environ.get("DOORLIST_DESK_PORT", "18240"))
HOSTS = {f"127.0.0.1:{PORT}", f"localhost:{PORT}"}
FILES = {"/": ("organizer.html", "text/html"),
         "/desk.css": ("desk.css", "text/css"), "/desk.js": ("desk.js", "text/javascript"),
         "/scanner.css": ("scanner.css", "text/css"), "/scanner.js": ("scanner.js", "text/javascript"),
         "/vendor/jsQR.js": ("vendor/jsQR.js", "text/javascript")}


class Desk(BaseHTTPRequestHandler):
    timeout = 20
    hosts = HOSTS
    files = FILES
    actions = {"/check-in", "/resolve"}
    serves_attendance = True
    scheme = "http"
    desk_id = "local"
    require_attempt = False
    invoice_lookup = None

    def authorized(self):
        # The default listener is loopback-only.
        return True

    @staticmethod
    def attendance(db):
        return db.execute("SELECT COUNT(admitted_at) FROM tickets").fetchone()[0]

    def handle_action(self, db, code, attempt_id=None):
        decision = scan(db, code, attempt_id, self.desk_id, lookup=self.invoice_lookup)
        return {**decision, "attendance": self.attendance(db)}

    def reply(self, status, body, media_type):
        self.send_response(status)
        self.send_header("Content-Type", media_type + "; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.send_header("Content-Security-Policy", "default-src 'self'; frame-ancestors 'none'; "
                         "base-uri 'none'; form-action 'none'; img-src 'self' blob: data:; media-src 'self' blob:")
        self.send_header("Referrer-Policy", "no-referrer")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.end_headers()
        self.wfile.write(body)

    def json_reply(self, result):
        self.reply(200, json.dumps(result, ensure_ascii=False).encode(), "application/json")

    def do_GET(self):
        if self.headers.get("Host") not in self.hosts:
            return self.send_error(403)
        if self.path == "/attendance" and self.serves_attendance:
            if not self.authorized():
                return self.send_error(401)
            try:
                with closing(open_tickets()) as db:
                    count = self.attendance(db)
            except (OSError, sqlite3.Error):
                return self.send_error(503)
            return self.json_reply({"attendance": count, "desk": self.desk_id})
        if self.path not in self.files:
            return self.send_error(404)
        name, media_type = self.files[self.path]
        self.reply(200, (Path(__file__).parent / name).read_bytes(), media_type)

    def do_POST(self):
        # Consume a bounded request before replying, including on rejected
        # requests. Closing with unread bytes can discard the HTTP error.
        try:
            length = int(self.headers["Content-Length"] or 0)
            if not 0 < length <= 1024:
                return self.send_error(400)
            body = self.rfile.read(length)
        except ValueError:
            return self.send_error(400)
        if self.path not in self.actions:
            return self.send_error(404)
        host = self.headers.get("Host")
        if host not in self.hosts or self.headers.get("Origin") != f"{self.scheme}://{host}":
            return self.send_error(403)
        if not self.authorized():
            return self.send_error(401)
        if self.headers.get_content_type() != "application/json":
            return self.send_error(415)
        try:
            data = json.loads(body)
            if not isinstance(data, dict):
                return self.send_error(400)
            attempt = data.get("attempt_id")
            if self.require_attempt or self.path == "/resolve" or "attempt_id" in data:
                if not isinstance(attempt, str) or not re.fullmatch("[0-9a-f]{32}", attempt):
                    return self.send_error(400)
            if self.path == "/resolve":
                digest = data.get("digest")
                if not isinstance(digest, str) or not re.fullmatch("[0-9a-f]{64}", digest):
                    return self.send_error(400)
            else:
                code = data.get("code")
                if not isinstance(code, str) or not 0 < len(code.strip()) <= 128:
                    return self.send_error(400)
        except (ValueError, UnicodeError):
            return self.send_error(400)
        try:
            with closing(open_tickets()) as db:
                if self.path == "/resolve":
                    result = {**resolve(db, digest, attempt, self.desk_id), "attendance": self.attendance(db)}
                elif self.path == "/check-in":
                    result = self.handle_action(db, code.strip(), attempt)
                else:
                    result = self.handle_action(db, code.strip())
        except AttemptConflict:
            return self.send_error(409)
        except (OSError, URLError, RuntimeError, sqlite3.Error, KeyError, ValueError):
            return self.send_error(503)
        self.json_reply(result)


if __name__ == "__main__":
    ThreadingHTTPServer(("127.0.0.1", PORT), Desk).serve_forever()
