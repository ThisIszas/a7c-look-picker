"""What does the USB layer actually say?

setTerminalEnable dies with an empty GenericUsbException, which PMCA raises by
swallowing the underlying pyusb error. This run:
  * logs every driver read/write with its endpoint, length, duration and the
    real exception (type, args and any __cause__/__context__),
  * prints the driver class and the device's interface/endpoint layout,
  * replaces common.drain with a plain sleep so the log is not buried under
    ~100k empty reads.
Read-only apart from the handshake PMCA itself performs.
"""
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

LOG = Path(__file__).resolve().parent.parent / "logs" / "usb.log"
LOG.parent.mkdir(parents=True, exist_ok=True)
_fh = open(LOG, "w", encoding="utf-8")


def log(*parts):
    text = " ".join(str(p) for p in parts)
    print(text, flush=True)
    _fh.write(text + "\n")
    _fh.flush()


import deploy_tolerant as dt  # noqa: E402

dt.install_tolerant()

from pmca.usb.sony import SonyUsbDevice  # noqa: E402
import zve10_common as common  # noqa: E402

common.drain = lambda dev, seconds: time.sleep(seconds) or b""

COUNT = [0]
_orig_init = SonyUsbDevice.__init__


def _init(self, *a, **k):
    _orig_init(self, *a, **k)
    drv = self.driver
    log("device created; driver =", type(drv).__module__ + "." + type(drv).__name__)
    try:
        drv.backend.dev.default_timeout = 3000
    except Exception as e:  # noqa: BLE001
        log("  timeout clamp failed:", repr(e))
    oread, owrite = drv.read, drv.write

    def read(*aa, **kk):
        t0 = time.monotonic()
        try:
            r = oread(*aa, **kk)
        except Exception as e:  # noqa: BLE001
            COUNT[0] += 1
            if COUNT[0] < 400:
                log("  R! ep=%s len=%s %.2fs %s args=%r cause=%r ctx=%r"
                    % (kk.get("ep", aa[1] if len(aa) > 1 else "?"),
                       aa[0] if aa else "?", time.monotonic() - t0,
                       type(e).__name__, e.args, e.__cause__, e.__context__))
            raise
        COUNT[0] += 1
        if COUNT[0] < 400 or len(r):
            log("  R  ep=%s n=%d %.2fs" % (kk.get("ep", aa[1] if len(aa) > 1 else "?"),
                                          len(r), time.monotonic() - t0))
        return r

    def write(data, *aa, **kk):
        t0 = time.monotonic()
        try:
            out = owrite(data, *aa, **kk)
        except Exception as e:  # noqa: BLE001
            COUNT[0] += 1
            log("  W! ep=%s n=%d %.2fs %s args=%r cause=%r ctx=%r"
                % (kk.get("ep", aa[0] if aa else "?"), len(data), time.monotonic() - t0,
                   type(e).__name__, e.args, e.__cause__, e.__context__))
            raise
        COUNT[0] += 1
        log("  W  ep=%s n=%d %.2fs head=%s"
            % (kk.get("ep", aa[0] if aa else "?"), len(data), time.monotonic() - t0,
               bytes(data[:16]).hex(" ")))
        return out

    drv.read = read
    drv.write = write


SonyUsbDevice.__init__ = _init

import a7c_lookctl as lc  # noqa: E402


def setterminal(self, on):
    try:
        self._camera.setTerminalEnable(on)
        log("setTerminalEnable(%s) ok" % on)
    except Exception as e:  # noqa: BLE001
        log("setTerminalEnable(%s) FAILED: %s args=%r" % (on, type(e).__name__, e.args))


lc.Camera.setterminal = setterminal


def describe(dev):
    drv = dev.driver
    log("\ndriver:", type(drv).__name__)
    log("  attrs:", sorted(k for k in vars(drv) if not k.startswith("__")))
    for key in ("ep", "epRead", "epWrite", "epIn", "epOut", "_ep"):
        if hasattr(drv, key):
            log("  %s = %r" % (key, getattr(drv, key)))
    devobj = getattr(drv, "dev", None)
    if devobj is not None:
        log("  dev type:", type(devobj).__name__)
        try:
            log("  vid:pid = %04x:%04x" % (devobj.idVendor, devobj.idProduct))
            for cfg in devobj:
                log("  config %d:" % cfg.bConfigurationValue)
                for intf in cfg:
                    log("    interface %d alt %d class %#x subclass %#x protocol %#x"
                        % (intf.bInterfaceNumber, intf.bAlternateSetting,
                           intf.bInterfaceClass, intf.bInterfaceSubClass, intf.bInterfaceProtocol))
                    for ep in intf:
                        log("      ep %#04x dir=%s type=%d maxpkt=%d"
                            % (ep.bEndpointAddress,
                               "in" if ep.bEndpointAddress & 0x80 else "out",
                               ep.bmAttributes & 3, ep.wMaxPacketSize))
        except Exception as e:  # noqa: BLE001
            log("  descriptor dump failed:", repr(e))


def main():
    log("stage: open")
    c = lc.Camera().open()
    log("open returned")
    describe(c._camera.dev)
    dev = c._camera.dev
    log("failed flag:", getattr(dev, "_failed", "n/a"), "seq:", getattr(dev, "_sequence", "n/a"))


try:
    main()
except SystemExit as exc:
    log("STOPPED:", exc)
except Exception as exc:  # noqa: BLE001
    log("EXCEPTION:", type(exc).__name__, exc)
finally:
    log("total io:", COUNT[0])
    _fh.close()
