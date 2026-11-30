"""Single-shot recovery attempt with a hard watchdog.

Order: open -> clearHalt on the bulk OUT pipe -> clean retry of the terminal
enable -> (if the shell answers) deploy v1.1.

Every step runs in a watchdog: libusb0 can block past its own timeout when the
pipe is dead, which is what made the last run look like a hang. If a step does
not return in time the script prints where it was stuck and exits, instead of
sitting there until the camera drops.
"""
import os
import sys
import threading
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

LOG = Path(__file__).resolve().parent.parent / "logs" / "fix2.log"
LOG.parent.mkdir(parents=True, exist_ok=True)
_fh = open(LOG, "w", encoding="utf-8")


def log(*parts):
    text = " ".join(str(p) for p in parts)
    print(text, flush=True)
    _fh.write(text + "\n")
    _fh.flush()


import deploy_tolerant as dt  # noqa: E402

dt.install_tolerant()
import zve10_common as common  # noqa: E402

common.drain = lambda dev, seconds: (time.sleep(seconds), b"")[1]
import a7c_lookctl as lc  # noqa: E402

STAGE = ["start"]


def watchdog(limit=30.0):
    def run():
        time.sleep(limit)
        log("WATCHDOG: stuck at stage %r for %.0fs -- exiting" % (STAGE[0], limit))
        _fh.close()
        os._exit(3)

    t = threading.Thread(target=run, daemon=True)
    t.start()
    return t


def guarded(label, fn, limit=30.0):
    STAGE[0] = label
    log("stage:", label)
    watchdog(limit)
    t0 = time.monotonic()
    try:
        r = fn()
        log("  returned in %.2fs" % (time.monotonic() - t0))
        return r
    except Exception as e:  # noqa: BLE001
        log("  failed in %.2fs: %s %r ctx=%r" % (time.monotonic() - t0, type(e).__name__,
                                                 e.args, getattr(e.__context__, "args", None)))
        return None


def main():
    C = {}

    def do_open():
        C["c"] = lc.Camera().open()
        return C["c"]

    def do_clear():
        dev = C["c"]._camera.dev
        dev.driver.backend.clearHalt(dev.driver.epOut[0])
        return dev.driver.epOut[0]

    def do_enable():
        dev = C["c"]._camera.dev
        dev._failed = False
        C["c"]._camera.setTerminalEnable(True)
        return True

    def do_shell():
        return C["c"].sh("cat /proc/uptime", timeout=45)

    guarded("open", do_open, 45)
    if "c" not in C:
        log("RESULT: cannot open the body")
        return
    dev = C["c"]._camera.dev
    log("  epOut=%r epIn=%r" % (dev.driver.epOut, dev.driver.epIn))

    guarded("clearHalt", do_clear, 15)
    time.sleep(1.0)

    if guarded("enable", do_enable, 25) is None:
        log("RESULT: enable still refused -- libusb0 pipe died again")
        return

    time.sleep(1.0)
    dt.drain_dev(dev, 1.0)
    if guarded("shell", do_shell, 40) is None:
        log("RESULT: enable accepted but the shell stayed silent")
        return

    def do_deploy():
        data = dt.LOCAL.read_bytes()
        log("  local", dt.NAME, len(data), dt.md5(data))
        C["c"].sh("test -f %s/%s.v10 || cp -f %s/%s %s/%s.v10"
                  % (dt.DEST, dt.NAME, dt.DEST, dt.NAME, dt.DEST, dt.NAME))
        log("  " + C["c"].sh("ls -l %s/%s*" % (dt.DEST, dt.NAME)))
        C["c"].put(dt.LOCAL, "%s/%s" % (dt.DEST, dt.NAME))
        C["c"].sh("sync")
        remote = C["c"].sh("md5sum %s/%s" % (dt.DEST, dt.NAME)).split()
        log("  remote", remote[0] if remote else "?")
        log("  " + ("MATCH" if remote and remote[0] == dt.md5(data) else "MISMATCH"))
        log("  " + C["c"].sh("ls -l %s/%s" % (dt.DEST, dt.NAME)))

    guarded("deploy", do_deploy, 120)
    log("RESULT: done")


try:
    main()
except SystemExit as exc:
    log("STOPPED:", exc)
except Exception as exc:  # noqa: BLE001
    log("EXCEPTION:", type(exc).__name__, exc)
finally:
    _fh.close()
