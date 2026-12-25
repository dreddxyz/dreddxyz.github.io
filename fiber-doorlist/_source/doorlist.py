"""Issue and check in one-test-CKB workshop tickets using the local Fiber merchant."""

import argparse
import hashlib
import json
import os
import secrets
import sqlite3
import sys
from datetime import datetime, timezone
from pathlib import Path
from urllib.error import URLError
from urllib.request import Request, urlopen


PUDGE = "0x10639e0895502b5688a6be8cf69460d76541bfa4821629d86d62ba0aae3f9606"
MERCHANT = int(os.environ.get("DOORLIST_MERCHANT_RPC_PORT", "18237"))
PAYER = int(os.environ.get("DOORLIST_PAYER_RPC_PORT", "18227"))
PRICE = 100_000_000  # One native test CKB in shannons.
DB = Path(os.environ.get("DOORLIST_DB", Path.home() / ".local/share/fiber-doorlist/tickets.sqlite3")).expanduser()


def rpc(port, method, params=None):
    payload = {"jsonrpc": "2.0", "id": 1, "method": method,
               "params": [] if params is None else [params]}
    request = Request(f"http://127.0.0.1:{port}", data=json.dumps(payload).encode(),
                      headers={"Content-Type": "application/json"})
    with urlopen(request, timeout=15) as response:
        data = json.load(response)
    if data.get("error"):
        raise RuntimeError(f"{method}: {data['error']['message']}")
    return data["result"]


def pass_digest(code):
    return hashlib.sha256(code.encode()).hexdigest()


def issue(db, code=None):
    if rpc(MERCHANT, "node_info")["chain_hash"] != PUDGE:
        raise RuntimeError("Expected a Pudge testnet merchant")
    result = rpc(MERCHANT, "new_invoice", {
        "amount": hex(PRICE), "currency": "Fibt", "description": "Fiber Doorlist workshop pass",
        "expiry": hex(3600), "payment_preimage": "0x" + secrets.token_hex(32),
    })
    invoice = result["invoice"]
    if invoice["currency"] != "Fibt" or int(invoice["amount"], 16) != PRICE:
        raise RuntimeError("Unexpected invoice terms")
    payment_hash = invoice["data"]["payment_hash"]
    if code is None:
        code = secrets.token_urlsafe(24)
    with db:
        db.execute("INSERT INTO tickets (code_digest, payment_hash) VALUES (?, ?)",
                   (pass_digest(code), payment_hash))
    return {"pass_code": code, "payment_hash": payment_hash, "invoice": result["invoice_address"]}


def read_invoice(payment_hash):
    result = rpc(MERCHANT, "get_invoice", {"payment_hash": payment_hash})
    invoice = result["invoice"]
    if (invoice["data"]["payment_hash"] != payment_hash or
            invoice["currency"] != "Fibt" or int(invoice["amount"], 16) != PRICE):
        raise RuntimeError("Invoice does not match this ticket")
    return result


class AttemptConflict(Exception):
    """An admission attempt cannot be reused for another ticket."""


def resolve(db, digest, attempt_id, desk="local"):
    """Read only. A retry or a status poll must never create a second green light."""
    row = db.execute(
        "SELECT t.admitted_at, r.attempt_id, r.desk FROM tickets t "
        "LEFT JOIN receipts r USING(code_digest) WHERE t.code_digest = ?", (digest,)
    ).fetchone()
    if not row or not row[0]:
        return {"decision": "unconfirmed", "message": "Entry not yet confirmed"}
    admitted_at, winner, source = row
    details = {"admitted_at": admitted_at, "desk": source}
    if attempt_id and winner == attempt_id and source == desk:
        return {**details, "decision": "recovered", "message": "Check-in recovered"}
    return {**details, "decision": "already_entered", "message": "Already checked in"}


def scan(db, code, attempt_id=None, desk="local", *, lookup=None):
    digest = pass_digest(code)
    row = db.execute("SELECT payment_hash, admitted_at FROM tickets WHERE code_digest = ?",
                     (digest,)).fetchone()
    if row is None:
        return {"decision": "unknown", "message": "Pass not found"}
    payment_hash, admitted_at = row
    if admitted_at:
        return resolve(db, digest, attempt_id, desk)
    # Another scan can commit while this desk waits for the merchant.
    # A slow or failed lookup must not override that admission.
    try:
        result = (lookup or read_invoice)(payment_hash)
    except OSError:
        receipt = resolve(db, digest, attempt_id, desk)
        if receipt["decision"] == "unconfirmed":
            raise
        return receipt
    if result["status"] != "Paid":
        receipt = resolve(db, digest, attempt_id, desk)
        if receipt["decision"] != "unconfirmed":
            return receipt
        return {"decision": "denied", "message": "Payment not confirmed",
                "invoice_status": result["status"]}
    # Keep the network call outside the write transaction. Commit the winner
    # and its receipt together, even if the HTTP response never reaches the desk.
    with db:
        db.execute("BEGIN IMMEDIATE")
        timestamp = datetime.now(timezone.utc).isoformat()
        changed = db.execute("UPDATE tickets SET admitted_at = ? "
                             "WHERE payment_hash = ? AND admitted_at IS NULL",
                             (timestamp, payment_hash)).rowcount
        if not changed:
            return resolve(db, digest, attempt_id, desk)
        try:
            db.execute("INSERT INTO receipts (code_digest, attempt_id, desk) VALUES (?, ?, ?)",
                       (digest, attempt_id, desk))
        except sqlite3.IntegrityError as exc:
            raise AttemptConflict() from exc
    return {"decision": "admitted", "message": "Entry granted", "invoice_status": "Paid",
            "admitted_at": timestamp, "desk": desk}


def open_tickets():
    DB.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
    db = sqlite3.connect(DB)
    db.execute("CREATE TABLE IF NOT EXISTS tickets (code_digest TEXT PRIMARY KEY, "
               "payment_hash TEXT NOT NULL UNIQUE, admitted_at TEXT)")
    db.execute("CREATE TABLE IF NOT EXISTS receipts (code_digest TEXT PRIMARY KEY, "
               "attempt_id TEXT UNIQUE, desk TEXT NOT NULL)")
    return db


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=["issue", "scan"], help="scan reads the pass code from stdin")
    args = parser.parse_args()
    db = open_tickets()
    try:
        result = issue(db) if args.action == "issue" else scan(db, input().strip())
        print(json.dumps(result, ensure_ascii=False))
    finally:
        db.close()


if __name__ == "__main__":
    try:
        main()
    except (URLError, TimeoutError, RuntimeError, sqlite3.Error) as exc:
        sys.exit(f"Doorlist unavailable: {exc}")
