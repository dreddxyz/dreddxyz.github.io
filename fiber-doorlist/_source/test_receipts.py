"""Regression cases for atomic admission receipts and legacy databases."""
from contextlib import closing
from pathlib import Path
import sqlite3
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

import doorlist


class ReceiptTests(unittest.TestCase):
    def setUp(self):
        tmp = TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        path = Path(tmp.name) / "old.db"
        with closing(sqlite3.connect(path)) as db, db:
            db.execute("CREATE TABLE tickets(code_digest TEXT PRIMARY KEY, payment_hash TEXT UNIQUE, admitted_at TEXT)")
            for code in ("old", "first", "second"):
                db.execute("INSERT INTO tickets VALUES(?, ?, ?)", (doorlist.pass_digest(code), code,
                           "2026-12-01T10:01:00Z" if code == "old" else None))
        db_patch = patch.object(doorlist, "DB", path)
        db_patch.start()
        self.addCleanup(db_patch.stop)
        self.db = doorlist.open_tickets()
        self.addCleanup(self.db.close)
        self.attempt = "1" * 32

    def test_existing_admission_survives_upgrade(self):
        with patch.object(doorlist, "read_invoice", side_effect=AssertionError):
            result = doorlist.scan(self.db, "old", self.attempt)
            self.assertEqual(result["admitted_at"], "2026-12-01T10:01:00Z")
            self.assertEqual(result["decision"], "already_entered")

    def test_conflict_rolls_back_second_admission(self):
        with patch.object(doorlist, "read_invoice", return_value={"status": "Paid"}):
            doorlist.scan(self.db, "first", self.attempt, "A")
            with self.assertRaises(doorlist.AttemptConflict):
                doorlist.scan(self.db, "second", self.attempt, "A")
            self.assertEqual(self.db.execute("SELECT admitted_at FROM tickets WHERE payment_hash='second'").fetchone(), (None,))
            self.assertEqual(doorlist.scan(self.db, "second", "2" * 32, "B")["decision"], "admitted")

    def admit_at_a(self):
        # Commit on another connection while the first lookup is in flight.
        with closing(doorlist.open_tickets()) as other:
            winner = doorlist.scan(other, "first", self.attempt, "A", lookup=lambda _: {"status": "Paid"})
        self.assertEqual(winner["decision"], "admitted")
        self.entry_time = winner["admitted_at"]

    def test_stale_open_cannot_override_entry_at_another_desk(self):
        def delayed_lookup(_):
            self.admit_at_a()
            return {"status": "Open"}

        result = doorlist.scan(self.db, "first", "2" * 32, "B", lookup=delayed_lookup)
        self.assertEqual(result["decision"], "already_entered")
        self.assertEqual(result["desk"], "A")
        self.assertEqual(result["admitted_at"], self.entry_time)
        self.assertEqual(self.db.execute("SELECT COUNT(*) FROM receipts").fetchone()[0], 1)

    def test_timeout_recovers_a_concurrent_retry_of_the_same_attempt(self):
        def delayed_lookup(_):
            self.admit_at_a()
            raise TimeoutError("Lost invoice response")

        result = doorlist.scan(self.db, "first", self.attempt, "A", lookup=delayed_lookup)
        self.assertEqual(result["decision"], "recovered")
        self.assertEqual(result["admitted_at"], self.entry_time)

    def test_timeout_without_admission_still_fails(self):
        with patch.object(doorlist, "read_invoice", side_effect=TimeoutError):
            with self.assertRaises(TimeoutError):
                doorlist.scan(self.db, "first", self.attempt, "A")
        status = doorlist.resolve(self.db, doorlist.pass_digest("first"), self.attempt, "A")
        self.assertEqual(status["decision"], "unconfirmed")

    def test_only_the_original_check_can_recover_without_rpc(self):
        with patch.object(doorlist, "read_invoice", return_value={"status": "Paid"}):
            result = doorlist.scan(self.db, "first", self.attempt, "A")
        with closing(doorlist.open_tickets()) as reopened, patch.object(doorlist, "read_invoice", side_effect=AssertionError):
            for desk, attempt, expected in (("A", self.attempt, "recovered"),
                                             ("B", self.attempt, "already_entered"),
                                             ("A", "2" * 32, "already_entered")):
                check = doorlist.scan(reopened, "first", attempt, desk)
                self.assertEqual(check["decision"], expected)
                self.assertEqual(check["admitted_at"], result["admitted_at"])
                self.assertEqual(check["desk"], "A")
