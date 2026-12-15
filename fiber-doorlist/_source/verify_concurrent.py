"""Pay one Pudge invoice through guest checkout and race two organizer HTTP clients."""

import argparse
from concurrent.futures import ThreadPoolExecutor
from contextlib import closing
from datetime import datetime, timezone
from http.client import HTTPConnection
import json
import secrets
from threading import Barrier
import time

import doorlist
import guest
import organizer


def require(condition, message):
    if not condition:
        raise RuntimeError(message)


def preflight():
    payer, merchant = [doorlist.rpc(port, "node_info")
                       for port in (doorlist.PAYER, doorlist.MERCHANT)]
    require(payer["chain_hash"] == merchant["chain_hash"] == doorlist.PUDGE,
            "Both RPC endpoints must be on Pudge.")
    require(payer["pubkey"] != merchant["pubkey"], "Choose two distinct nodes.")
    channels = doorlist.rpc(doorlist.PAYER, "list_channels", {})["channels"]
    require(any(c["pubkey"] == merchant["pubkey"] and not c.get("funding_udt_type_script")
                and c["state"]["state_name"] == "ChannelReady"
                and int(c["local_balance"], 16) >= doorlist.PRICE for c in channels),
            "Need a ready native CKB channel to the merchant with at least 1 test CKB outbound.")
    return {"network": "Pudge", "chain_hash": doorlist.PUDGE, "channel": "ChannelReady",
            "payer_version": payer["version"], "merchant_version": merchant["version"]}


def request(port, path, code=None, gate=None):
    with closing(HTTPConnection("127.0.0.1", port, timeout=30)) as conn:
        data = json.dumps({"code": code}) if code is not None else None
        headers = {"Content-Type": "application/json", "Origin": f"http://127.0.0.1:{port}"}
        conn.connect()
        if gate is not None:
            gate.wait(timeout=10)
        start = time.monotonic_ns()
        conn.request("POST" if data else "GET", path, data, headers)
        response = conn.getresponse()
        require(response.status == 200, f"{path} returned HTTP {response.status}")
        result = json.load(response)
        return result, start, time.monotonic_ns()


def verify():
    evidence = preflight()
    def count():
        return request(organizer.PORT, "/attendance")[0]["attendance"]

    require(count() == 0, "Start with a fresh workshop database.")
    token = secrets.token_hex(32)
    code = guest.reservation_pass(token)
    reserved = request(guest.PORT, "/reserve", token)[0]
    require(reserved["status"] == "Open" and "code" not in reserved, "Expected an unpaid reservation.")
    with closing(doorlist.open_tickets()) as db:
        row = db.execute("SELECT payment_hash FROM tickets WHERE code_digest = ?",
                         (doorlist.pass_digest(code),)).fetchone()
    require(row is not None, "Verifier and services must share the same workshop database.")
    lookup = {"payment_hash": row[0]}
    require(doorlist.read_invoice(row[0])["invoice_address"] == reserved["invoice"],
            "The reservation and merchant invoice differ.")
    unpaid = request(organizer.PORT, "/check-in", code)[0]
    require((unpaid["decision"], unpaid["invoice_status"], unpaid["attendance"]) == ("denied", "Open", 0),
            "Unpaid ticket or organizer count was incorrect.")
    require(request(guest.PORT, "/pay", token)[0]["status"] == "Sending", "Payment did not start.")
    deadline = time.monotonic() + 105
    while time.monotonic() < deadline:
        status = request(guest.PORT, "/status", token)[0]
        payment = doorlist.rpc(doorlist.PAYER, "get_payment", lookup)
        if payment["status"] == "Failed":
            raise RuntimeError("Payer reported failure.")
        if status["status"] == "Paid" and payment["status"] == "Success":
            break
        time.sleep(1)
    else:
        raise RuntimeError("Timed out waiting for settlement.")
    require(status["code"] == code and payment["payment_hash"] == row[0], "Paid ticket mismatch.")
    gate = Barrier(2)
    with ThreadPoolExecutor(max_workers=2) as pool:
        scans = [pool.submit(request, organizer.PORT, "/check-in", status["code"], gate)
                 for _ in range(2)]
        results = [job.result() for job in scans]
    overlap = min(end for _, _, end in results) - max(start for _, start, _ in results)
    require(overlap > 0, "HTTP requests did not overlap.")
    decisions = [result for result, _, _ in results]
    require(sorted(r["decision"] for r in decisions) == ["admitted", "already_entered"],
            "Expected one admission and one duplicate.")
    require(all(r["attendance"] == 1 for r in decisions) and
            len({r["admitted_at"] for r in decisions}) == 1, "Conflicting admission records.")
    final = count()
    require(final == 1 and request(guest.PORT, "/status", token)[0]["status"] == "Used",
            "Organizer and guest disagree about the final admission.")
    return {**evidence, **lookup, "amount_test_ckb": 1, "fee_shannons": payment["fee"],
            "before_payment": unpaid, "merchant_status": status["status"], "payer_status": payment["status"],
            "volunteers": decisions, "overlap_ms": round(overlap / 1e6, 3), "final_attendance": final,
            "verified_utc": datetime.now(timezone.utc).isoformat()}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--preflight", action="store_true", help="check the nodes without paying")
    args = parser.parse_args()
    print(json.dumps(preflight() if args.preflight else verify(), indent=2, ensure_ascii=False))
