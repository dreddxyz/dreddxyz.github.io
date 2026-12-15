"""Build the judges' ZIP from the reviewed allowlist, without workshop data."""
from pathlib import Path
from zipfile import ZIP_DEFLATED, ZipFile, ZipInfo

FILES = """
.env.example README.md PILOT.md checkout_probe.py desk.css desk.js doorlist.py
guest.css guest.html guest.js guest.py organizer.html organizer.py pair.html pair.js
phones.py rehearsal.py scanner.css scanner.js smoke.cjs test_attendance.py
test_phones.py test_qr.cjs test_receipts.py test_rehearsal.py verify_concurrent.py
verify_testnet.py vendor/SOURCES.md vendor/jsQR.js vendor/jsQR.LICENSE
vendor/qrcode.js vendor/qrcode.LICENSE build_archive.py
""".split()


def build():
    root = Path(__file__).resolve().parent
    output = root.parent / "fiber-doorlist-judges-source.zip"
    payload = {name: (root / name).read_bytes().replace(b"\r\n", b"\n") for name in sorted(FILES)}
    with ZipFile(output, "w") as archive:
        for name, body in payload.items():
            entry = ZipInfo(name)
            entry.create_system = 3
            entry.external_attr = 0o100644 << 16
            archive.writestr(entry, body, compress_type=ZIP_DEFLATED)
    with ZipFile(output) as archive:
        assert archive.testzip() is None and sorted(archive.namelist()) == sorted(FILES)
    print(f"Packaged {len(FILES)} files.")


if __name__ == "__main__":
    build()
