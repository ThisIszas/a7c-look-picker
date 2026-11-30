"""Find out why the first terminal-enable exchange dies.

The previous run showed zero frames on every attempt because Camera.open()
already poisoned the channel and every later retry short-circuited on the
_failed flag. This run records the real exception, resets the flag before each
retry, traces raw USB I/O, and separately proves the senser transport with a
FileControl READ of /version.txt (a path that does not need the terminal).
"""
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

import deploy_tolerant as dt  # noqa: E402

dt.install_tolerant()

from pmca.usb.sony import SonyUsbDevice  # noqa: E402

TRACE = []
_orig_init = SonyUsbDevice.__init__


def _init(self, *a, **k):
    _orig_init(self, *a, **k)
    drv = self.driver
    oread, owrite = drv.read, drv.write

    def read(*aa, **kk):
        try:
            r = oread(*aa, **kk)
        except Exception as e:  # noqa: BLE001
            TRACE.append(("R!", kk.get("ep", aa), repr(e)))
            raise
        TRACE.append(("R", kk.get("ep", aa), len(bytes(r)), bytes(r)[:24]))
        return r

    def write(data, *aa, **kk):
        d = bytes(data[: len(data)]) if isinstance(data, (bytes, bytearray)) else bytes(data)
        try:
            out = owrite(data, *aa, **kk)
        except Exception as e:  # noqa: BLE001
            TRACE.append(("W!", kk.get("ep", aa), len(d), repr(e)))
            raise
        TRACE.append(("W", kk.get("ep", aa), len(d), d[:24]))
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


lc.Camera.setterminal = setterminal


def dump(tag):
    print("\n---- %s (%d io) ----" % (tag, len(TRACE)))
    for row in TRACE:
        print("  ", *row)
    TRACE.clear()


def main():
    c = lc.Camera().open()
    cam, dev = c._camera, c._camera.dev
    print("errcalls:", ERRS)
    dump("open()")
    print("failed flag:", getattr(dev, "_failed", "n/a"), " seq:", getattr(dev, "_sequence", "n/a"))

    # 1) transport liveness without the terminal: pure FileControl READ
    dev._failed = False
    try:
        res, data = common.read_path(cam, "/version.txt")
        print("FileControl /version.txt ->", res, repr(data[:48]))
    except Exception as e:  # noqa: BLE001
        print("FileControl /version.txt FAILED:", type(e).__name__, e)
    dump("filecontrol")

    # 2) terminal enable with a clean flag each time
    for attempt in range(1, 4):
        dev._failed = False
        try:
            cam.setTerminalEnable(True)
            print("enable attempt %d: ok" % attempt)
            break
        except Exception as e:  # noqa: BLE001
            print("enable attempt %d: %s: %s" % (attempt, type(e).__name__, e))
        dump("enable %d" % attempt)
        dt.drain_dev(dev, 1.0)
        time.sleep(0.5)
    else:
        print("terminal still closed -- stopping here")
        return

    # 3) shell + deploy in the same session
    time.sleep(1.0)
    dt.drain_dev(dev, 1.0)
    try:
        print("uptime:", c.sh("cat /proc/uptime", timeout=45))
    except Exception as e:  # noqa: BLE001
        print("shell failed:", e)
        dump("shell")
        return

    data = dt.LOCAL.read_bytes()
    print("local:", dt.NAME, len(data), dt.md5(data))
    c.sh("test -f %s/%s.v10 || cp -f %s/%s %s/%s.v10"
         % (dt.DEST, dt.NAME, dt.DEST, dt.NAME, dt.DEST, dt.NAME))
    print(c.sh("ls -l %s/%s*" % (dt.DEST, dt.NAME)))
    c.put(dt.LOCAL, "%s/%s" % (dt.DEST, dt.NAME))
    c.sh("sync")
    remote = c.sh("md5sum %s/%s" % (dt.DEST, dt.NAME)).split()
    print("remote md5:", remote[0] if remote else "?")
    print("MATCH" if remote and remote[0] == dt.md5(data) else "MISMATCH")
    print(c.sh("ls -l %s/%s" % (dt.DEST, dt.NAME)))


try:
    main()
finally:
    dump("final")
    print("frames:", dt.FRAMES[-10:] if hasattr(dt, "FRAMES") else "n/a")
