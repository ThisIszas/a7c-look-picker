"""Byte-level trace of the service-mode terminal handshake.

Wraps every USB read/write the camera driver performs, then opens the body and
reports what the ProductInfo (terminal change) exchange actually returns.
Diagnostic only: sends nothing but what the stock open path already sends.
"""
import os
import sys
import time

HOST = r"C:\Users\z\a7c-work\zv-e10-toolkit-main\linux\host"
VENDOR = r"C:\Users\z\a7c-work\zv-e10-toolkit-main\linux\vendor\Sony-PMCA-RE"
os.environ.setdefault("A7C_TOOLKIT_HOST", HOST)
for p in (HOST, VENDOR):
    if p not in sys.path:
        sys.path.insert(0, p)

TRACE = []

from pmca.usb.sony import SonyUsbDevice  # noqa: E402

_orig_init = SonyUsbDevice.__init__


def _init(self, *a, **k):
    _orig_init(self, *a, **k)
    drv = self.driver
    oread, owrite = drv.read, drv.write

    def read(*aa, **kk):
        r = oread(*aa, **kk)
        b = bytes(r) if isinstance(r, (bytes, bytearray)) else r
        TRACE.append(("R", kk.get("ep", aa), len(b) if isinstance(b, bytes) else b,
                      b[:32] if isinstance(b, bytes) else b""))
        return r

    def write(data, *aa, **kk):
        d = bytes(data)
        TRACE.append(("W", kk.get("ep", aa), len(d), d[:32]))
        return owrite(data, *aa, **kk)

    drv.read = read
    drv.write = write


SonyUsbDevice.__init__ = _init

import zve10_senser  # noqa: E402
print("framing:", zve10_senser.choice())
zve10_senser.install()

import a7c_lookctl as lc  # noqa: E402


def dump(tag):
    print("\n---- trace %s (%d ops) ----" % (tag, len(TRACE)))
    for kind, ep, n, head in TRACE:
        print("%s ep=%-6s n=%-6s %r" % (kind, ep, n, head))
    TRACE.clear()


def main():
    c = lc.Camera().open()
    dump("open()")
    print("dev:", type(c._camera.dev).__name__, " camera:", type(c._camera).__name__)
    try:
        print("getId:", c._camera.dev.driver.getId())
    except Exception as e:  # noqa: BLE001
        print("getId err:", e)
    print("TERM_CHANGE const:", getattr(c._camera, "SONY_PRODUCT_INFO_TERM_CHANGE", "n/a"))
    try:
        c._camera.setTerminalEnable(True)
        print("explicit enable ok")
    except Exception as e:  # noqa: BLE001
        print("explicit enable failed:", type(e).__name__, e)
    dump("enable")
    time.sleep(1.0)
    try:
        while True:
            d = c._camera.dev.readTerminal()
            if not d:
                break
            print("unsolicited:", repr(d[:80]))
    except Exception as e:  # noqa: BLE001
        print("drain err:", e)
    dump("drain")
    try:
        c._camera.dev.writeTerminal(b"echo hi\n")
        print("write ok")
    except Exception as e:  # noqa: BLE001
        print("write err:", e)
    time.sleep(1.2)
    try:
        while True:
            d = c._camera.dev.readTerminal()
            if not d:
                break
            print("echo back:", repr(d[:80]))
    except Exception as e:  # noqa: BLE001
        print("read err:", e)
    dump("echo")


try:
    main()
finally:
    dump("final")
