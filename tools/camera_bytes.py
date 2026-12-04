"""Target-friendly byte preparation for files written to the camera.

The body runs busybox ``ash`` on a Linux rootfs, so shell scripts must use LF
line endings. A script checked out or edited on Windows can carry CRLF, which
makes ash abort with errors such as ``syntax error: bad fd number`` and stops
the whole boot chain.

``normalize_for_camera`` rewrites CRLF/CR to LF **only** for shell scripts
(identified by the remote ``.sh`` suffix or a ``#!`` shebang). Every binary
(.so / .elf / .ko / .req) is returned byte-for-byte unchanged, so it is safe to
call this before every ``writeFile``.
"""
from __future__ import annotations

_SCRIPT_SUFFIXES = (".sh",)
_BINARY_SUFFIXES = (".so", ".elf", ".ko", ".req")


def is_shell_script(remote: str, data: bytes) -> bool:
    """True when the target is a shell script.

    Known binary extensions win outright; ``.sh`` is always a script; for
    anything else (e.g. an extensionless entry) a ``#!`` shebang is the
    fallback. This keeps a binary that merely starts with ``#!`` untouched.
    """
    name = remote.lower().split("?", 1)[0]
    if name.endswith(_BINARY_SUFFIXES):
        return False
    if name.endswith(_SCRIPT_SUFFIXES):
        return True
    return data[:2] == b"#!"


def normalize_for_camera(data: bytes, remote: str) -> tuple[bytes, bool]:
    """Return ``(bytes_to_write, changed)``.

    For shell scripts, CRLF and any bare CR are rewritten to LF. Other files
    (and scripts that already use LF) are returned untouched.
    """
    if not data or b"\r" not in data:
        return data, False
    if not is_shell_script(remote, data):
        return data, False
    normalized = data.replace(b"\r\n", b"\n").replace(b"\r", b"\n")
    return normalized, normalized != data
