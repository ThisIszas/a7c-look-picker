"""Deploy the v1.1 strip-layout module to /setting/zvc in one USB session.

- backs the on-camera module up to a7c-look-ui2.so.v10 (once)
- uploads build/a7c-look-ui2.so
- verifies md5 on the body against the local file
Kept in one session because re-running the toolkit drops the body off the bus.
"""
from __future__ import annotations

import hashlib
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import a7c_lookctl as lc  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
LOCAL = ROOT / "build" / "a7c-look-ui2.so"
DEST = "/setting/zvc"
NAME = "a7c-look-ui2.so"


def md5(b: bytes) -> str:
    return hashlib.md5(b).hexdigest()


def main() -> int:
    import os
    import zve10_senser
    print("senser framing:", zve10_senser.choice())
    c = lc.Camera().open()
    try:
        # the body needs a moment after a service-mode switch before it answers
        for attempt in range(4):
            try:
                up = c.sh("cat /proc/uptime", timeout=60)
                print("uptime:", up)
                break
            except Exception as e:  # noqa: BLE001
                print("shell not ready (%s), retry %d" % (e, attempt + 1))
                time.sleep(3)
        else:
            print("FAIL: body never answered")
            return 2

        c.sh("test -f %s/%s.v10 || cp -f %s/%s %s/%s.v10" % (DEST, NAME, DEST, NAME, DEST, NAME))
        print(c.sh("ls -l %s/%s* " % (DEST, NAME)))

        data = LOCAL.read_bytes()
        c.put(LOCAL, "%s/%s" % (DEST, NAME))
        c.sh("sync")

        remote = c.sh("md5sum %s/%s" % (DEST, NAME)).split()
        print("local md5:", md5(data), " remote:", remote[0] if remote else "?")
        if not remote or remote[0] != md5(data):
            print("FAIL: md5 mismatch")
            return 3
        print(c.sh("ls -l %s/%s" % (DEST, NAME)))
        print("OK: deployed, power-cycle to load it")
        return 0
    finally:
        c.close()


if __name__ == "__main__":
    raise SystemExit(main())
