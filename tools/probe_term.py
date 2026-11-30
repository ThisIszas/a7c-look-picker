"""Diagnose the service terminal: is anything coming back at all?"""
from __future__ import annotations

import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import a7c_lookctl as lc  # noqa: E402


def main() -> int:
    c = lc.Camera().open()
    try:
        print("terminal enabled, sending bare newline")
        c._camera.writeTerminal(b"\n")
        time.sleep(1.5)
        raw = bytearray()
        for _ in range(40):
            chunk = c._camera.readTerminal()
            if chunk:
                raw.extend(chunk)
            else:
                time.sleep(0.05)
        print("raw bytes back:", len(raw))
        print(repr(bytes(raw)[:400]))
        if raw:
            print("channel alive")
            return 0
        print("channel silent")
        return 1
    finally:
        c.close()


if __name__ == "__main__":
    raise SystemExit(main())
