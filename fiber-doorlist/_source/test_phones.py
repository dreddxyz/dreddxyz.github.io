"""Exercise the desk boundaries without needing a wallet or public listener."""
from contextlib import closing
from http.client import HTTPConnection
from http.server import ThreadingHTTPServer
import json
from pathlib import Path
import tempfile
from threading import Thread
import unittest
from unittest.mock import patch

import doorlist
from phones import Volunteer, practice_invoice, serve


class PhoneAccess(unittest.TestCase):
    def setUp(self):
        class TestDesk(Volunteer):
            invoice_lookup = staticmethod(practice_invoice)

            def log_message(self, *args):
                pass

        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        db = patch.object(doorlist, "DB", Path(tmp.name) / "practice.db")
        db.start()
        self.addCleanup(db.stop)
        with closing(doorlist.open_tickets()) as conn, conn:
            conn.execute("INSERT INTO tickets (code_digest, payment_hash) VALUES(?, ?)",
                         (doorlist.pass_digest("guest"), "practice-1"))
        server = ThreadingHTTPServer(("127.0.0.1", 0), TestDesk)
        self.port = server.server_port
        self.host = f"127.0.0.1:{self.port}"
        TestDesk.hosts = {self.host}
        server.keys = {"A": "key-a", "B": "key-b"}
        server.practice = True
        thread = Thread(target=server.serve_forever, kwargs={"poll_interval": .025})
        thread.start()
        self.addCleanup(server.server_close)
        self.addCleanup(thread.join)
        self.addCleanup(server.shutdown)

    def call(self, endpoint, data=None, key="key-a", origin=None):
        with closing(HTTPConnection("127.0.0.1", self.port, timeout=5)) as client:
            headers = {"Content-Type": "application/json", "Origin": origin or "http://" + self.host}
            if key:
                headers["Authorization"] = "Bearer " + key
            client.request("GET" if data is None else "POST", endpoint, None if data is None else json.dumps(data), headers)
            reply = client.getresponse()
            body = reply.read()
            return reply.status, json.loads(body) if reply.status == 200 else None

    def test_require_auth_and_restrict_origins_and_routes(self):
        scan = {"attempt_id": "a" * 32, "code": "guest"}
        for path, data in [("/attendance", None), ("/check-in", scan), ("/resolve", {})]:
            for key in ("wrong", None):
                self.assertEqual(self.call(path, data, key)[0], 401)
        self.assertEqual(self.call("/check-in", scan, origin="https://example.org")[0], 403)
        self.assertEqual(self.call("/links")[0], 404)
        for path in ("/pay", "/reserve", "/status"):
            self.assertEqual(self.call(path, scan)[0], 404)
        self.assertEqual(self.call("/attendance")[1]["attendance"], 0)

    def test_validate_attempt_before_writing(self):
        for value in (None, {}, "", "a" * 31, "x" * 32):
            self.assertEqual(self.call("/check-in", {"attempt_id": value, "code": "guest"})[0], 400)
        self.assertEqual(self.call("/check-in", {"code": "guest"})[0], 400)
        self.assertEqual(self.call("/resolve", {"digest": "guest", "attempt_id": "a" * 32})[0], 400)
        self.assertEqual(self.call("/attendance")[1]["attendance"], 0)

    def test_desk_identity_comes_from_pairing(self):
        data = {"attempt_id": "2" * 32, "code": "guest", "desk": "B"}
        result = self.call("/check-in", data)[1]
        self.assertTrue(result["practice"])
        self.assertEqual((result["desk"], result["decision"]), ("A", "admitted"))
        self.assertEqual(self.call("/check-in", data, "key-b")[1]["decision"], "already_entered")
        self.assertEqual(self.call("/check-in", data)[1]["decision"], "recovered")
        self.assertEqual(self.call("/attendance", key="key-b")[1]["attendance"], 1)

    def test_no_plaintext_lan(self):
        with self.assertRaises(ValueError):
            serve("192.168.1.5", 18443, "192.168.1.5", None, 18242, [])
