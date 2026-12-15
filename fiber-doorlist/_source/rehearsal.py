"""Rehearse a 20-seat workshop over loopback HTTP with simulated invoices."""

from concurrent.futures import ThreadPoolExecutor
from contextlib import closing, contextmanager
from http.client import HTTPConnection, RemoteDisconnected
from http.server import ThreadingHTTPServer
import json
import math
from pathlib import Path
import secrets
from tempfile import TemporaryDirectory
from threading import Barrier, Thread
import time
from unittest.mock import patch

import doorlist
from organizer import Desk


def require(ok, message):
    if not ok:
        raise RuntimeError(message)


def p95_ms(samples):
    """Nearest-rank p95 for a non-empty sequence of millisecond samples."""
    return round(sorted(samples)[math.ceil(len(samples) * 0.95) - 1], 3)


@contextmanager
def workshop():
    # Even an accidental new RPC call must fail locally.
    with TemporaryDirectory() as tmp, patch.object(doorlist, "DB", Path(tmp) / "workshop.db"), \
            patch.object(doorlist, "rpc", side_effect=AssertionError("No RPC in rehearsal")):
        passes = [secrets.token_hex(16) for _ in range(20)]
        hashes = [secrets.token_hex(32) for _ in passes]
        with closing(doorlist.open_tickets()) as db, db:
            db.executemany("INSERT INTO tickets (code_digest, payment_hash) VALUES (?, ?)",
                           [(doorlist.pass_digest(code), h) for code, h in zip(passes, hashes)])

        # Both desk handlers reach the invoice lookup before either can write.
        gate = Barrier(2, timeout=5)

        def invoice(payment_hash):
            if payment_hash == hashes[0]:
                gate.wait()
            return {"status": "Open" if payment_hash == hashes[-1] and unpaid else "Paid"}

        class LocalDesk(Desk):
            lost = None
            require_attempt = True

            def authorized(self):
                # Only this disposable test handler accepts simulated identities.
                self.desk_id = self.headers.get("X-Rehearsal-Desk")
                return self.desk_id in ("A", "B")

            def log_message(self, *args):
                pass

            def reply(self, status, body, media_type):
                if self.headers.get("X-Rehearsal-Drop") == "once":
                    # The normal handler has committed and closed its DB connection.
                    LocalDesk.lost = json.loads(body)
                    self.close_connection = True
                    return
                super().reply(status, body, media_type)

        with patch.object(doorlist, "read_invoice", invoice), \
                ThreadingHTTPServer(("127.0.0.1", 0), LocalDesk) as server:
            port = server.server_port
            LocalDesk.hosts = {f"127.0.0.1:{port}"}
            thread = Thread(target=server.serve_forever, kwargs={"poll_interval": .025})
            unpaid = True
            thread.start()
            try:
                require(request(port)["attendance"] == 0, "Expected an empty desk")
                check = request(port, passes[-1])
                require(check["decision"] == "denied" and check["attendance"] == 0,
                        "Unpaid pass changed attendance")
                unpaid = False
                yield port, passes, LocalDesk
            finally:
                server.shutdown()
                thread.join()


def request(port, code=None, attempt=None, *, phone="A", drop=False, resolve=False):
    with closing(HTTPConnection("127.0.0.1", port, timeout=10)) as client:
        headers = {"X-Rehearsal-Desk": phone}
        if code is None:
            client.request("GET", "/attendance", headers=headers)
        else:
            headers.update({"Content-Type": "application/json", "Origin": f"http://127.0.0.1:{port}"})
            if drop:
                headers["X-Rehearsal-Drop"] = "once"
            data = {"digest": doorlist.pass_digest(code)} if resolve else {"code": code}
            data["attempt_id"] = attempt or secrets.token_hex(16)
            client.request("POST", "/resolve" if resolve else "/check-in", json.dumps(data), headers)
        response = client.getresponse()
        require(response.status == 200, f"Desk returned HTTP {response.status}")
        return json.load(response)


def timed_scan(port, code, phone):
    start = time.perf_counter_ns()
    result = request(port, code, phone=phone)
    require(result["desk"] == phone, "Incorrect volunteer recorded")
    return result, (time.perf_counter_ns() - start) / 1e6


def rehearse():
    with workshop() as (port, passes, desk), ThreadPoolExecutor(max_workers=2) as phones:
        race = list(phones.map(lambda phone: request(port, passes[0], phone=phone), ("A", "B")))
        require(sorted(r["decision"] for r in race) == ["admitted", "already_entered"] and
                race[0]["admitted_at"] == race[1]["admitted_at"] and
                race[0]["desk"] == race[1]["desk"] and
                all(r["attendance"] == 1 for r in race), "Inconsistent simultaneous scans")

        attempt = secrets.token_hex(16)
        pending = request(port, passes[1], attempt, resolve=True)
        require(pending["decision"] == "unconfirmed" and pending["attendance"] == 1,
                "Status lookup admitted a guest")
        try:
            request(port, passes[1], attempt, drop=True)
        except RemoteDisconnected:
            pass
        else:
            raise RuntimeError("Desk should have dropped the response")
        require(desk.lost and desk.lost["decision"] == "admitted", "Drop came before admission")
        status = request(port, passes[1], attempt, resolve=True)
        recovery = request(port, passes[1], attempt)
        other = request(port, passes[1], attempt, phone="B", resolve=True)
        repeat = request(port, passes[1], phone="B")
        require(status["decision"] == recovery["decision"] == "recovered"
                and other["decision"] == repeat["decision"] == "already_entered"
                and all(r["attendance"] == 2 and r["desk"] == "A"
                        and r["admitted_at"] == desk.lost["admitted_at"]
                        for r in (status, recovery, other, repeat)),
                "Recovery or fresh scan changed a prior entry")

        samples = []
        for i in range(2, len(passes), 2):
            pair = [phones.submit(timed_scan, port, code, phone)
                    for code, phone in zip(passes[i:i+2], ("A", "B"))]
            for job in pair:
                result, ms = job.result()
                require(result["decision"] == "admitted", "A distinct paid guest could not enter")
                samples.append(ms)
            require(request(port)["attendance"] == i + 2, "Incorrect shared count after a pair")

        final = request(port)["attendance"]
        require(final == request(port, phone="B")["attendance"] == len(passes),
                "Final attendance mismatch")
        return {"mode": "loopback HTTP / simulated invoices", "http_clients": 2,
                "guests": len(passes), "unpaid": "denied", "same_pass_race": sorted(
                    r["decision"] for r in race),
                "before_commit": pending["decision"], "lost_reply_status": status["decision"],
                "lost_reply_retry": recovery["decision"], "other_desk_status": other["decision"],
                "fresh_rescan": repeat["decision"],
                "regular_check_ins": len(samples), "regular_http_p95_ms": p95_ms(samples),
                "final_attendance": final}


if __name__ == "__main__":
    print(json.dumps(rehearse(), indent=2))
