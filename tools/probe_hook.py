"""Read the boot hook files off the body (FileControl, read-only).

Goal: capture the exact hook the body currently boots with, so it can be vendored
and re-installed on clean bodies.

    python tools/probe_hook.py
"""
import hashlib
import sys
from io import BytesIO
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

ROOT = Path(__file__).resolve().parent.parent
LOGDIR = ROOT / "logs"
SAVEDIR = ROOT / "backups" / "hook"
LOGDIR.mkdir(exist_ok=True)
SAVEDIR.mkdir(parents=True, exist_ok=True)
OUT = LOGDIR / "hook_probe.log"
_fh = open(OUT, "w", encoding="utf-8")


def log(*parts):
    text = " ".join(str(p) for p in parts)
    print(text, flush=True)
    _fh.write(text + "\n")
    _fh.flush()


import deploy_tolerant as dt  # noqa: E402

dt.install_tolerant()

HOST = r"C:\Users\z\a7c-work\zv-e10-toolkit-main\linux\host"
if HOST not in sys.path:
    sys.path.insert(0, HOST)

from pmca.commands.usb import senserShellCommand  # noqa: E402

TEXT = ["/etc/ld.so.preload", "/etc/ld.so.conf"]
BINARY = [
    "/etc/a6400-autoexec.so",
    "/etc/autoexec.so",
    "/tmp/a6400-autoexec.so",
    "/usr/lib/libAK8975.so",
    "/setting/zvc/zvc-boot.sh",
]


def complete(camera):
    for path in TEXT:
        try:
            buf = BytesIO()
            camera.readFile(path, buf)
            data = buf.getvalue()
            log(f"=== {path}  ({len(data)} B) ===")
            log(data.decode("utf-8", "replace"))
        except Exception as exc:  # noqa: BLE001
            log(f"=== {path}  -> 读不到: {type(exc).__name__} {exc}")

    for path in BINARY:
        try:
            buf = BytesIO()
            camera.readFile(path, buf)
            data = buf.getvalue()
            sha = hashlib.sha256(data).hexdigest()
            log(f"=== {path}  ({len(data)} B, sha256 {sha}) ===")
            if path.endswith("-autoexec.so") or path.endswith("/autoexec.so"):
                out = SAVEDIR / Path(path).name.replace("/", "_")
                out.write_bytes(data)
                log(f"    saved -> {out}")
        except Exception as exc:  # noqa: BLE001
            log(f"=== {path}  -> 读不到: {type(exc).__name__} {exc}")


try:
    senserShellCommand(driverName="libusb", complete=complete)
except Exception as exc:  # noqa: BLE001
    log("EXCEPTION:", type(exc).__name__, exc)
finally:
    _fh.close()
