"""Run two authenticated organizer desks and a loopback-only pairing page."""
import argparse
from contextlib import ExitStack, closing
from http.server import ThreadingHTTPServer
import ipaddress
from pathlib import Path
import re
import secrets
import ssl
import tempfile
from threading import Thread

import doorlist
from organizer import Desk


class SecureServer(ThreadingHTTPServer):
    # Perform the TLS handshake in the worker, not in the accept loop.
    def finish_request(self, request, address):
        request.settimeout(20)
        with self.context.wrap_socket(request, server_side=True) as conn:
            super().finish_request(conn, address)


class Volunteer(Desk):
    require_attempt = True

    def authorized(self):
        value = self.headers.get("Authorization", "")
        for name, token in self.server.keys.items():
            if secrets.compare_digest(value.encode(), ("Bearer " + token).encode()):
                self.desk_id = name
                return True
        return False

    def json_reply(self, result):
        super().json_reply({**result, "practice": self.server.practice})


class Pair(Desk):
    serves_attendance = False
    actions = set()
    files = {"/": ("pair.html", "text/html"), "/pair.js": ("pair.js", "text/javascript"),
             "/desk.css": ("desk.css", "text/css"), "/vendor/qrcode.js": ("vendor/qrcode.js", "text/javascript")}

    def do_GET(self):
        if self.path != "/links":
            return super().do_GET()
        if self.headers.get("Host") not in self.hosts or self.headers.get("X-Pair") != "local":
            return self.send_error(403)
        self.json_reply(self.server.links)


def practice_invoice(payment):
    return {"status": "Paid" if payment.startswith("practice-") else "Open"}


def serve(bind, port, host, context, pair_port, passes):
    scheme = "https" if context else "http"
    if not context and bind != "127.0.0.1":
        raise ValueError("A trusted HTTPS certificate is required for phones")
    authority = host if port == 443 and context else f"{host}:{port}"
    handler = type("PhoneDesk", (Volunteer,), {"hosts": {authority}, "scheme": scheme})
    if passes:
        handler.invoice_lookup = staticmethod(practice_invoice)
    pairing = type("LocalPair", (Pair,), {"hosts": {f"127.0.0.1:{pair_port}"}})
    with ExitStack() as stack:
        server = stack.enter_context((SecureServer if context else ThreadingHTTPServer)((bind, port), handler))
        server.context = context
        server.practice = bool(passes)
        server.keys = {name: secrets.token_urlsafe(32) for name in ("A", "B")}
        pair = stack.enter_context(ThreadingHTTPServer(("127.0.0.1", pair_port), pairing))
        pair.links = {"desks": {k: f"{scheme}://{authority}/#{v}" for k, v in server.keys.items()},
                      "passes": passes}
        print(f"Open http://127.0.0.1:{pair_port}/ on this computer to pair the desks. "
              "Stop with Ctrl+C to revoke both links.", flush=True)
        Thread(target=server.serve_forever, daemon=True).start()
        try:
            pair.serve_forever()
        finally:
            server.shutdown()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--practice", action="store_true", help="20 temporary passes, no network payments")
    parser.add_argument("--bind", default="127.0.0.1", help="Specific private IPv4 address for phone access")
    parser.add_argument("--host", help="Matching DNS name on the TLS certificate, defaults to bind address")
    parser.add_argument("--port", type=int, default=18443)
    parser.add_argument("--pair-port", type=int, default=18242)
    parser.add_argument("--cert")
    parser.add_argument("--key")
    args = parser.parse_args()
    address = ipaddress.IPv4Address(args.bind)
    if not any(address in ipaddress.ip_network(cidr) for cidr in
               ("10.0.0.0/8", "192.168.0.0/16", "172.16.0.0/12", "127.0.0.1/32")):
        parser.error("Use a single private LAN address or loopback")
    if args.host and not re.fullmatch(r"[a-z0-9.-]{1,253}", args.host):
        parser.error("Specify a lowercase hostname without scheme, path or port")
    if not all(1 <= port <= 65535 for port in (args.port, args.pair_port)):
        parser.error("Invalid port")
    context = None
    if args.cert or args.key or args.bind != "127.0.0.1" or args.host:
        if not (args.cert and args.key):
            parser.error("Supply --cert and --key for trusted HTTPS")
        context = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
        context.load_cert_chain(args.cert, args.key)
    with ExitStack() as stack:
        passes = []
        if args.practice:
            # This process owns a disposable database. Never switch invoice
            # verification on a live Pudge workshop, even on a second launch.
            directory = stack.enter_context(tempfile.TemporaryDirectory())
            doorlist.DB = Path(directory) / "practice.sqlite3"
            passes = [secrets.token_hex(16) for _ in range(20)]
            with closing(doorlist.open_tickets()) as db, db:
                db.executemany("INSERT INTO tickets (code_digest, payment_hash) VALUES (?, ?)",
                               [(doorlist.pass_digest(code), f"practice-{i}") for i, code in enumerate(passes)])
        serve(args.bind, args.port, args.host or args.bind, context, args.pair_port, passes)


if __name__ == "__main__":
    try:
        main()
    except KeyboardInterrupt:
        pass
