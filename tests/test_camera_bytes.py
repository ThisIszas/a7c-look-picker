"""Unit tests for tools/camera_bytes.normalize_for_camera."""
from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "tools"))

from camera_bytes import is_shell_script, normalize_for_camera  # noqa: E402


def check(name, got, want):
    assert got == want, f"{name}: got {got!r}, want {want!r}"
    print("PASS", name)


def main() -> int:
    # 1. CRLF shell script -> LF
    out, changed = normalize_for_camera(b"#!/bin/sh\r\necho hi\r\n", "/etc/autoexec.sh")
    check("crlf .sh -> lf", out, b"#!/bin/sh\necho hi\n")
    check("crlf .sh changed flag", changed, True)

    # 2. already-LF shell script -> untouched
    lf = b"#!/bin/sh\necho hi\n"
    out, changed = normalize_for_camera(lf, "/setting/zvc/zvc-boot.sh")
    check("lf .sh unchanged", out, lf)
    check("lf .sh changed flag", changed, False)

    # 3. bare CR (old Mac) -> LF
    out, changed = normalize_for_camera(b"#!/bin/sh\recho\r", "/x/z.sh")
    check("bare cr .sh -> lf", out, b"#!/bin/sh\necho\n")
    check("bare cr changed flag", changed, True)

    # 4. binary .so that happens to contain CR bytes -> byte-for-byte untouched
    binary = b"\x7fELF\r\n\x00\x00some\rpayload"
    out, changed = normalize_for_camera(binary, "/setting/zvc/a7c-look-ui2.so")
    check("binary .so untouched", out, binary)
    check("binary .so changed flag", changed, False)

    # 5. .elf / .ko / .req with CR -> untouched
    for ext in (".elf", ".ko", ".req"):
        blob = b"abc\r\n"
        out, changed = normalize_for_camera(blob, "/x/file" + ext)
        check(f"binary {ext} untouched", out, blob)

    # 6. no extension but shebang -> treated as script and normalized
    out, changed = normalize_for_camera(b"#!/bin/sh\r\necho\r\n", "/etc/runme")
    check("shebang no-ext -> lf", out, b"#!/bin/sh\necho\n")
    check("shebang no-ext changed", changed, True)

    # 7. empty file -> untouched
    out, changed = normalize_for_camera(b"", "/x/z.sh")
    check("empty unchanged", out, b"")
    check("empty changed flag", changed, False)

    # 8. is_shell_script classification
    check("is_script .sh", is_shell_script("/a/b.sh", b""), True)
    check("is_script shebang", is_shell_script("/a/run", b"#!/bin/sh\n"), True)
    check("is_script .so", is_shell_script("/a/b.so", b"#!"), False)
    check("is_script plain", is_shell_script("/a/conf", b"hello"), False)

    print("\nall tests passed")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
