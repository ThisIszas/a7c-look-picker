"""One-session terminal matrix probe: read-only, newline, framed command."""
from __future__ import annotations

import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import a7c_lookctl as lc  # noqa: E402
import zve10_common as common  # noqa: E402


def drain(cam, seconds: float) -> bytes:
    end = time.monotonic() + seconds
    raw = bytearray()
    while time.monotonic() < end:
        chunk = cam.readTerminal()
        if chunk:
            raw.extend(chunk)
        else:
            time.sleep(0.05)
    return bytes(raw)


def main() -> int:
    c = lc.Camera().open()
    try:
        cam = c._camera
        print("camera obj:", type(cam).__name__)
        print("has setTerminalEnable:", hasattr(cam, "setTerminalEnable"))
        for name in ("setTerminalEnable", "readTerminal", "writeTerminal", "dev", "devId"):
            print("  ", name, hasattr(cam, name))

        print("\n[A] read-only 3s:", repr(drain(cam, 3.0)[:200]))

        cam.setTerminalEnable(True)
        time.sleep(1.0)
        print("[B] enable(True) done, read 2s:", repr(drain(cam, 2.0)[:200]))

        cam.writeTerminal(b"\n")
        time.sleep(0.5)
        print("[C] after newline:", repr(drain(cam, 2.0)[:200]))

        cam.writeTerminal(b"echo ZVPROBE_OK\n")
        time.sleep(0.5)
        print("[D] after echo:", repr(drain(cam, 3.0)[:200]))

        token = "probe_%d" % time.monotonic_ns()
        cam.writeTerminal(common.frame("echo ZVPROBE_FRAME_OK", token).encode("ascii"))
        time.sleep(0.5)
        print("[E] framed:", repr(drain(cam, 5.0)[:300]))
        return 0
    finally:
        try:
            c.setterminal(False)
        except Exception:
            pass
        c.close()


if __name__ == "__main__":
    raise SystemExit(main())
