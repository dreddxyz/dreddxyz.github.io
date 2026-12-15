"""Verify unique admissions against SQLite with controlled Fiber invoice statuses."""

from concurrent.futures import ThreadPoolExecutor
from contextlib import closing
from pathlib import Path
from tempfile import TemporaryDirectory
from threading import Barrier
import unittest
from unittest.mock import patch

import doorlist
from organizer import Desk


class AttendanceTest(unittest.TestCase):
    def test_multiple_desks_share_one_count_across_reopens(self):
        with TemporaryDirectory() as tmp, patch.object(doorlist, "DB", Path(tmp) / "tickets.sqlite3"):
            with closing(doorlist.open_tickets()) as db, db:
                for code in ("first", "second"):
                    db.execute("INSERT INTO tickets (code_digest, payment_hash) VALUES (?, ?)",
                               (doorlist.pass_digest(code), code))

            def check(code):
                with closing(doorlist.open_tickets()) as db:
                    return Desk.handle_action(Desk.__new__(Desk), db, code)

            with patch.object(doorlist, "read_invoice", return_value={"status": "Open"}):
                self.assertEqual(check("first")["attendance"], 0)
                self.assertEqual(check("unknown")["attendance"], 0)
            both_read_unadmitted = Barrier(2)

            def paid_after_both_reads(payment_hash):
                if payment_hash == "first":
                    both_read_unadmitted.wait(timeout=5)
                return {"status": "Paid"}

            with patch.object(doorlist, "read_invoice", side_effect=paid_after_both_reads):
                with ThreadPoolExecutor(max_workers=2) as pool:
                    results = list(pool.map(check, ("first", "first")))
                self.assertCountEqual([row["decision"] for row in results], ["admitted", "already_entered"])
                self.assertEqual({row["attendance"] for row in results}, {1})
                self.assertEqual(len({row["admitted_at"] for row in results}), 1)
                self.assertEqual(check("second")["attendance"], 2)
            with closing(doorlist.open_tickets()) as db:
                self.assertEqual(Desk.attendance(db), 2)


if __name__ == "__main__":
    unittest.main()
