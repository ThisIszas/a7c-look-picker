"""Recover the service channel after a failed terminal handshake.

Findings so far: authentication succeeds (516-byte auth packets go through),
then the first 17-byte ProductInfo packet fails with libusb0's
ERROR_GEN_FAILURE, which poisons the channel for the rest of the session.

This run tries, in order, each cheap recovery, logging what worked:
  1. wait 2 s after open, then a clean retry of setTerminalEnable,
  2. clearHalt on the bulk OUT endpoint, then retry,
  3. a FileControl READ of /version.txt (24-byte packet) to test whether any
     small write on that endpoint can succeed,
  4. if the shell answers, deploy v1.1 in the same session.
"""
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

LOG = Path(__file__).resolve().parent.parent / "logs" / "fix.log"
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

ERRS = []


def setterminal(self, on):
    try:
        self._camera.setTerminalEnable(on)
        log("  setTerminalEnable(%s) ok" % on)
        return True
    except Exception as e:  # noqa: BLE001
        log("  setTerminalEnable(%s) FAILED: %s %r ctx=%r"
            % (on, type(e).__name__, e.args,
               getattr(e.__context__, "args", None)))
        return False


lc.Camera.setterminal = setterminal


def retry_enable(dev, cam, label):
    dev._failed = False
    log("stage:", label)
    t0 = time.monotonic()
    try:
        cam.setTerminalEnable(True)
        log("  ok in %.2fs" % (time.monotonic() - t0))
        return True
    except Exception as e:  # noqa: BLE001
        log("  fail: %s %.2fs ctx=%r" % (type(e).__name__, time.monotonic() - t0,
                                        getattr(e.__context__, "args", None)))
        return False


def clear_halt(dev, ep):
    try:
        dev.driver.backend.clearHalt(ep)
        log("  clearHalt(%d) done" % ep)
    except Exception as e:  # noqa: BLE001
        log("  clearHalt(%d) failed: %r" % (ep, e))


def main():
    log("stage: open")
    c = lc.Camera().open()
    cam, dev = c._camera, c._camera.dev
    log("open returned; epOut=%r epIn=%r" % (dev.driver.epOut, dev.driver.epIn))

    # 1) let the body settle, then a clean retry
    log("stage: settle 2.0 s")
    time.sleep(2.0)
    if retry_enable(dev, cam, "retry after settle"):
        pass
    else:
        # 2) clear the stall and try again
        clear_halt(dev, dev.driver.epOut[0])
        if not retry_enable(dev, cam, "retry after clearHalt"):
            # 3) does any small packet get through?
            dev._failed = False
            log("stage: FileControl READ /version.txt")
            t0 = time.monotonic()
            try:
                res, data = common.read_path(cam, "/version.txt")
                log("  -> %r %r %.2fs" % (res, data[:40], time.monotonic() - t0))
            except Exception as e:  # noqa: BLE001
                log("  FAILED %s %.2fs ctx=%r" % (type(e).__name__,
                                                  time.monotonic() - t0,
                                                  getattr(e.__context__, "args", None)))
            return

    time.sleep(1.0)
    dt.drain_dev(dev, 1.0)
    log("stage: shell")
    try:
        log("  uptime:", c.sh("cat /proc/uptime", timeout=45))
    except Exception as e:  # noqa: BLE001
        log("  shell failed:", e)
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
    log("frames:", dt.FRAMES[-8:])
    _fh.close()
