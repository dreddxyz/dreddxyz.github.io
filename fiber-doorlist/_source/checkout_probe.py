"""Offline feasibility check for one paid workshop pass. Uses synthetic invoices."""

import sqlite3
import unittest


class CheckoutProbe(unittest.TestCase):
    def setUp(self):
        self.db = sqlite3.connect(":memory:")
        self.addCleanup(self.db.close)
        self.db.execute(
            "CREATE TABLE bookings (invoice_hash TEXT PRIMARY KEY, "
            "pass_ready INTEGER NOT NULL DEFAULT 0, admitted INTEGER NOT NULL DEFAULT 0)"
        )
        self.invoice_hash = "0x" + "37" * 32
        self.db.execute("INSERT INTO bookings (invoice_hash) VALUES (?)", (self.invoice_hash,))

    def record_invoice_lookup(self, result):
        # In a live integration this result must come from the merchant's own Fiber node.
        if result["status"] == "Paid":
            self.db.execute(
                "UPDATE bookings SET pass_ready = 1 WHERE invoice_hash = ?",
                (result["invoice"]["data"]["payment_hash"],),
            )

    def scan_booked_pass(self):
        updated = self.db.execute(
            "UPDATE bookings SET admitted = 1 "
            "WHERE invoice_hash = ? AND pass_ready = 1 AND admitted = 0",
            (self.invoice_hash,),
        )
        return updated.rowcount == 1

    def observe(self, status, invoice_hash=None):
        self.record_invoice_lookup(
            {"invoice": {"data": {"payment_hash": invoice_hash or self.invoice_hash}},
             "status": status}
        )

    def test_only_settled_invoice_unlocks_admission(self):
        for status in ("Open", "Cancelled", "Expired", "Received"):
            with self.subTest(status=status):
                self.observe(status)
                self.assertFalse(self.scan_booked_pass())
        self.observe("Paid")
        self.assertTrue(self.scan_booked_pass())

    def test_repeat_payment_observation_does_not_reset_admission(self):
        self.observe("Paid")
        self.assertTrue(self.scan_booked_pass())
        self.observe("Paid")
        self.assertFalse(self.scan_booked_pass())

    def test_payment_for_another_invoice_does_not_unlock_this_booking(self):
        self.observe("Paid", "0x" + "12" * 32)
        self.assertFalse(self.scan_booked_pass())


if __name__ == "__main__":
    unittest.main(verbosity=2)
