"""Terminal probe v3: use dev for read/write, camera for enable."""
from __future__ import annotations

import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import a7c_lookctl as lc  # noqa: E402
import zve10_common as common  # noqa: E402


def main() -> int:
    c = lc.Camera().open()
    dev = c.dev
    try:
        print("dev methods:", [n for n in dir(dev) if "erm" in n.lower()])
        print("camera methods:", [n for n in dir(c._camera) if "erm" in n.lower()])

        def drain(seconds):
            end, raw = time.monotonic() + seconds, bytearray()
            while time.monotonic() < end:
                try:
                    chunk = dev.readTerminal()
                except Exception as e:  # noqa: BLE001
                    return b"<err:%s>" % str(e).encode()
                if chunk:
                    raw.extend(chunk)
                else:
                    time.sleep(0.05)
            return bytes(raw)

        print("\n[0] drain before enable:", repr(drain(1.0)[:160]))
        try:
            c._camera.setTerminalEnable(True)
            print("[1] enable ok")
        except Exception as e:  # noqa: BLE001
            print("[1] enable FAILED:", e)
        time.sleep(0.8)
        print("[1b] drain after enable:", repr(drain(1.5)[:160]))

        for tag, payload in (("[2] newline", b"\n"),
                             ("[3] echo", b"echo ZVTT_ECHO_OK\n")):
            try:
                dev.writeTerminal(payload)
            except Exception as e:  # noqa: BLE001
                print(tag, "write failed:", e)
                continue
            time.sleep(0.4)
            print(tag, "->", repr(drain(2.0)[:200]))

        token = "tt_%d" % time.monotonic_ns()
        try:
            print("[4] framed:", common.command(dev, "op_a", "echo ZVTT_FRAME_OK", 20)["output"])
        except Exception as e:  # noqa: BLE001
            print("[4] framed failed:", e)
            print("    tail:", repr(drain(2.0)[:300]))
        return 0
    finally:
        try:
            c._camera.setTerminalEnable(False)
        except Exception:
            pass
        c.close()


if __name__ == "__main__":
    raise SystemExit(main())
