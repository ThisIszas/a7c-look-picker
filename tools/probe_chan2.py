"""Channel probe with hard USB timeouts and a live log file.

The last run hung with no output because the driver's default transfer timeout
is effectively infinite once the service session is up. This run clamps every
transfer to a few seconds so a stalled endpoint raises instead of hanging, and
writes each stage to logs/chan.log immediately so progress is visible while it
runs.
"""
import os
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

LOG_PATH = Path(__file__).resolve().parent.parent / "logs" / "chan.log"
LOG_PATH.parent.mkdir(parents=True, exist_ok=True)
_fh = open(LOG_PATH, "w", encoding="utf-8")


def log(*parts):
    text = " ".join(str(p) for p in parts)
    print(text, flush=True)
    _fh.write(text + "\n")
    _fh.flush()


TRACE = []

import deploy_tolerant as dt  # noqa: E402

dt.install_tolerant()

from pmca.usb.sony import SonyUsbDevice  # noqa: E402

_orig_init = SonyUsbDevice.__init__


def _init(self, *a, **k):
    _orig_init(self, *a, **k)
    drv = self.driver
    try:
        drv.backend.dev.default_timeout = 3000
        log("driver default_timeout ->", drv.backend.dev.default_timeout)
    except Exception as e:  # noqa: BLE001
        log("timeout clamp failed:", repr(e))
    oread, owrite = drv.read, drv.write

    def read(*aa, **kk):
        t0 = time.monotonic()
        try:
            r = oread(*aa, **kk)
        except Exception as e:  # noqa: BLE001
            TRACE.append("R! ep=%s %.1fs %r" % (kk.get("ep", aa), time.monotonic() - t0, e))
            raise
        TRACE.append("R  ep=%s n=%d %.2fs" % (kk.get("ep", aa), len(r), time.monotonic() - t0))
        return r

    def write(data, *aa, **kk):
        t0 = time.monotonic()
        try:
            out = owrite(data, *aa, **kk)
        except Exception as e:  # noqa: BLE001
            TRACE.append("W! ep=%s n=%d %.1fs %r" % (kk.get("ep", aa), len(data), time.monotonic() - t0, e))
            raise
        TRACE.append("W  ep=%s n=%d %.2fs" % (kk.get("ep", aa), len(data), time.monotonic() - t0))
        return out

    drv.read = read
    drv.write = write


SonyUsbDevice.__init__ = _init

import a7c_lookctl as lc  # noqa: E402
import zve10_common as common  # noqa: E402

ERRS = []


def setterminal(self, on):
    try:
        self._camera.setTerminalEnable(on)
    except Exception as e:  # noqa: BLE001
        ERRS.append("setTerminalEnable(%s): %r" % (on, e))
        log("setTerminalEnable(%s) FAILED: %r" % (on, e))


lc.Camera.setterminal = setterminal


def dump(tag):
    log("---- %s (%d io) ----" % (tag, len(TRACE)))
    for row in TRACE[-40:]:
        log("   ", row)
    TRACE.clear()


def main():
    log("stage: open")
    c = lc.Camera().open()
    log("open returned; swallowed errs:", ERRS)
    dump("open()")
    cam, dev = c._camera, c._camera.dev
    log("failed:", getattr(dev, "_failed", "n/a"), "seq:", getattr(dev, "_sequence", "n/a"))

    log("stage: FileControl read /version.txt")
    dev._failed = False
    t0 = time.monotonic()
    try:
        res, data = common.read_path(cam, "/version.txt")
        log("  ->", res, repr(data[:48]), "%.2fs" % (time.monotonic() - t0))
    except Exception as e:  # noqa: BLE001
        log("  FAILED:", type(e).__name__, e, "%.2fs" % (time.monotonic() - t0))
    dump("filecontrol")

    for attempt in range(1, 4):
        log("stage: enable attempt %d" % attempt)
        dev._failed = False
        t0 = time.monotonic()
        try:
            cam.setTerminalEnable(True)
            log("  ok in %.2fs" % (time.monotonic() - t0))
            break
        except Exception as e:  # noqa: BLE001
            log("  %s: %s (%.1fs)" % (type(e).__name__, e, time.monotonic() - t0))
        dump("enable %d" % attempt)
        dt.drain_dev(dev, 1.0)
        time.sleep(0.5)
    else:
        log("RESULT: terminal closed, no shell possible")
        return

    time.sleep(1.0)
    dt.drain_dev(dev, 1.0)
    log("stage: shell echo")
    try:
        log("  uptime:", c.sh("cat /proc/uptime", timeout=45))
    except Exception as e:  # noqa: BLE001
        log("  shell failed:", e)
        dump("shell")
        return

    log("stage: deploy")
    data = dt.LOCAL.read_bytes()
    log("  local", dt.NAME, len(data), dt.md5(data))
    c.sh("test -f %s/%s.v10 || cp -f %s/%s %s/%s.v10"
         % (dt.DEST, dt.NAME, dt.DEST, dt.NAME, dt.DEST, dt.NAME))
    log("  " + c.sh("ls -l %s/%s*" % (dt.DEST, dt.NAME)))
    c.put(dt.LOCAL, "%s/%s" % (dt.DEST, dt.NAME))
    c.sh("sync")
    remote = c.sh("md5sum %s/%s" % (dt.DEST, dt.NAME)).split()
    log("  remote", remote[0] if remote else "?")
    log("  " + ("MATCH" if remote and remote[0] == dt.md5(data) else "MISMATCH"))
    log("  " + c.sh("ls -l %s/%s" % (dt.DEST, dt.NAME)))


try:
    main()
except SystemExit as exc:
    log("STOPPED:", exc)
except Exception as exc:  # noqa: BLE001
    log("EXCEPTION:", type(exc).__name__, exc)
finally:
    dump("final")
    log("received senser frames:", dt.FRAMES[-10:])
    _fh.close()
