"""Read a few files off the body over FileControl, no terminal needed.

Purpose: find out which module will actually be loaded after a cold boot.
  * /setting/zvc/a7c-look-ui2.so   -- the persisted copy (should be the new one)
  * /tmp_bt/a7c-look-ui2.so        -- the copy the loader dlopens
  * the boot logs and the boot script itself, to see the copy step
"""
import hashlib
import sys
from io import BytesIO
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

LOG = Path(__file__).resolve().parent.parent / "logs" / "inspect.log"
_fh = open(LOG, "w", encoding="utf-8")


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

TEXT = (
    "/setting/zvc/zvc-boot.sh",
    "/setting/zvc/zvc-boot.log",
    "/setting/zvc/a7c-look-boot.log",
    "/proc/uptime",
)


def md5(b: bytes) -> str:
    return hashlib.md5(b).hexdigest()


def show_text(camera, path):
    try:
        buf = BytesIO()
        camera.readFile(path, buf)
        text = buf.getvalue().decode("utf-8", "replace")
        tail = text[-900:] if len(text) > 900 else text
        log("\n=== %s (%d bytes) ===\n%s" % (path, len(text), tail))
    except Exception as e:  # noqa: BLE001
        log("\n=== %s -> %s: %s" % (path, type(e).__name__, e))


def show_bin(camera, path):
    try:
        buf = BytesIO()
        camera.readFile(path, buf)
        b = buf.getvalue()
        log("%s : %d bytes md5=%s" % (path, len(b), md5(b)))
    except Exception as e:  # noqa: BLE001
        log("%s -> %s: %s" % (path, type(e).__name__, e))


def complete(camera):
    show_bin(camera, "/setting/zvc/a7c-look-ui2.so")
    show_bin(camera, "/tmp_bt/a7c-look-ui2.so")
    for p in TEXT:
        show_text(camera, p)


try:
    senserShellCommand(driverName="libusb", complete=complete)
except Exception as exc:  # noqa: BLE001
    log("EXCEPTION:", type(exc).__name__, exc)
finally:
    _fh.close()
