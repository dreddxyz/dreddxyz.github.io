"""Exercise the ticket CLI with a fresh invoice and one test CKB on Pudge."""

import json
import subprocess
import sys
import time
from datetime import datetime, timezone
from pathlib import Path

from doorlist import MERCHANT, PAYER, PUDGE, rpc


def ticket(action, code=None):
    cli = Path(__file__).with_name("doorlist.py")
    output = subprocess.check_output([sys.executable, cli, action], text=True,
                                     input=code + "\n" if code else None)
    return json.loads(output)


def main():
    for port in [PAYER, MERCHANT]:
        if rpc(port, "node_info")["chain_hash"] != PUDGE:
            raise RuntimeError("Both nodes must be on Pudge")

    booking = ticket("issue")
    code = booking["pass_code"]
    lookup = {"payment_hash": booking["payment_hash"]}
    before = ticket("scan", code)
    if (before["decision"], before.get("invoice_status")) != ("denied", "Open"):
        raise RuntimeError(f"Unexpected unpaid scan: {before}")

    send = rpc(PAYER, "send_payment", {"invoice": booking["invoice"], "timeout": hex(90),
                                      "max_fee_amount": "0x0"})
    if send["payment_hash"] != booking["payment_hash"]:
        raise RuntimeError("Payer returned a different payment hash")
    end = time.monotonic() + 100
    while time.monotonic() < end:
        payment = rpc(PAYER, "get_payment", lookup)
        merchant = rpc(MERCHANT, "get_invoice", lookup)
        if payment["status"] == "Success" and merchant["status"] == "Paid":
            break
        if payment["status"] == "Failed":
            raise RuntimeError("Test payment failed")
        time.sleep(1)
    else:
        raise RuntimeError("Settlement timed out")

    first = ticket("scan", code)
    second = ticket("scan", code)
    if first["decision"] != "admitted" or first.get("invoice_status") != "Paid":
        raise RuntimeError(f"Unexpected paid scan: {first}")
    if (second["decision"] != "already_entered" or second["message"] != "Already checked in"
            or second["admitted_at"] != first["admitted_at"]):
        raise RuntimeError(f"Unexpected repeat scan: {second}")
    evidence = {"network": "CKB public testnet (Pudge)", "chain_hash": PUDGE, **lookup,
                "amount_test_ckb": 1, "sender_status": payment["status"],
                "fee_shannons": payment["fee"], "before_payment": before,
                "first_paid_scan": first, "repeat_scan": second,
                "verified_utc": datetime.now(timezone.utc).isoformat()}
    print(json.dumps(evidence, indent=2, ensure_ascii=False))


if __name__ == "__main__":
    main()
