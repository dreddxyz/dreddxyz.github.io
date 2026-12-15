"""Guest checkout served on a separate loopback origin from the organizer desk."""

import hashlib
import os
from http.server import ThreadingHTTPServer
import re
from threading import Lock

from doorlist import MERCHANT, PAYER, PUDGE, issue, pass_digest, read_invoice, rpc
from organizer import Desk


PORT = int(os.environ.get("DOORLIST_GUEST_PORT", "18241"))
checkout_lock = Lock()


def reservation_pass(token):
    # A stable, opaque pass lets the same browser recover a reservation after a lost response.
    return hashlib.sha256(("guest-pass:" + token).encode()).hexdigest()[:32]


class Guest(Desk):
    serves_attendance = False
    hosts = {f"localhost:{PORT}", f"127.0.0.1:{PORT}"}
    files = {"/": ("guest.html", "text/html"), "/desk.css": ("desk.css", "text/css"),
             "/guest.css": ("guest.css", "text/css"), "/guest.js": ("guest.js", "text/javascript"),
             "/vendor/qrcode.js": ("vendor/qrcode.js", "text/javascript")}
    actions = {"/reserve", "/status", "/pay"}

    def handle_action(self, db, token):
        if not re.fullmatch(r"[0-9a-f]{64}", token):
            return {"status": "Unknown"}
        code = reservation_pass(token)
        digest = pass_digest(code)
        if self.path == "/reserve":
            db.execute("BEGIN IMMEDIATE")
            if not db.execute("SELECT 1 FROM tickets WHERE code_digest = ?", (digest,)).fetchone():
                issue(db, code)
            db.commit()
        row = db.execute("SELECT payment_hash, admitted_at FROM tickets WHERE code_digest = ?",
                         (digest,)).fetchone()
        if not row:
            return {"status": "Unknown"}
        payment_hash, admitted = row
        if admitted:
            return {"status": "Used", "admitted_at": admitted}
        if self.path == "/pay":
            with checkout_lock:
                invoice = read_invoice(payment_hash)
                if invoice["status"] == "Open":
                    if any(rpc(port, "node_info")["chain_hash"] != PUDGE for port in (MERCHANT, PAYER)):
                        raise RuntimeError("Expected Pudge nodes")
                    payment = rpc(PAYER, "send_payment", {"invoice": invoice["invoice_address"],
                                  "timeout": "0x5a", "max_fee_amount": "0x0"})
                    if payment["payment_hash"] != payment_hash or payment["status"] == "Failed":
                        raise RuntimeError("Demo payment failed")
                    return {"status": "Sending"}
        invoice = read_invoice(payment_hash)
        result = {"status": invoice["status"]}
        if result["status"] == "Paid":
            result["code"] = code
        elif result["status"] == "Open":
            result["invoice"] = invoice["invoice_address"]
        return result


if __name__ == "__main__":
    ThreadingHTTPServer(("127.0.0.1", PORT), Guest).serve_forever()
