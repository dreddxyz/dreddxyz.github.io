"""Verify the offline workshop and its reporting boundaries."""

import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

import doorlist
from rehearsal import p95_ms, rehearse


class WorkshopTest(unittest.TestCase):
    def test_nearest_rank_p95(self):
        self.assertEqual(p95_ms(range(20, 0, -1)), 19)
        self.assertEqual(p95_ms(range(1, 19)), 18)

    def test_rehearsal_keeps_workshop_and_codes_private(self):
        with TemporaryDirectory() as tmp:
            real_db = Path(tmp) / "existing.db"
            real_db.write_bytes(b"untouched")
            with patch.object(doorlist, "DB", real_db):
                result = rehearse()
                self.assertEqual(doorlist.DB, real_db)
                self.assertEqual(real_db.read_bytes(), b"untouched")
        self.assertEqual(result["guests"], 20)
        self.assertEqual(result["final_attendance"], 20)
        self.assertEqual(result["same_pass_race"], ["admitted", "already_entered"])
        self.assertEqual(result["unpaid"], "denied")
        self.assertEqual(result["before_commit"], "unconfirmed")
        self.assertEqual(result["lost_reply_status"], "recovered")
        self.assertEqual(result["lost_reply_retry"], "recovered")
        self.assertEqual(result["other_desk_status"], "already_entered")
        self.assertEqual(result["fresh_rescan"], "already_entered")
        self.assertEqual(result["regular_check_ins"], 18)
        self.assertGreater(result["regular_http_p95_ms"], 0)
        self.assertNotRegex(json.dumps(result), r"[a-f0-9]{32}")


if __name__ == "__main__":
    unittest.main()
