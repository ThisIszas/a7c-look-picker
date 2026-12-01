"""Check whether this body actually has a boot hook that runs /setting/zvc/zvc-boot.sh.

Why this exists: a7c-look-picker does NOT install a boot hook. It replaces
`/setting/zvc/zvc-boot.sh` and relies on the hook that the A6400/film-runtime
stack (A6400 Extra-Menu: /etc/a6400-autoexec.so + one line in /etc/ld.so.preload)
has already put on the body. A camera that never ran that installer will NOT
autostart the picker after a reboot.

Reads only. FileControl (0xff01) — no service terminal needed.

    python tools/check_hook.py
"""
import sys
from io import BytesIO
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

OUT = Path(__file__).resolve().parent.parent / "logs" / "check_hook.log"
_fh = open(OUT, "w", encoding="utf-8")


def log(*parts):
    text = " ".join(str(p) for p in parts)
    print(text, flush=True)
    _fh.write(text + "\n")
    _fh.flush()


import deploy_tolerant as dt  # noqa: E402

dt.install_tolerant()

HOST = r"C:\Users\z\a7c-work\zv-e10-toolkit-main\linux\host"
if HOST not in sys.path:
    sys.path.insert(0, HOST)

from pmca.commands.usb import senserShellCommand  # noqa: E402

# Files that matter for autostart on this body
PROBE = [
    ("/version.txt", "body firmware tag"),
    ("/setting/zvc/zvc-boot.sh", "our boot script (picks 18 looks + swaps loader)"),
    ("/setting/zvc/zvc-boot.sh.bak", "backup of the pre-existing boot script"),
    ("/etc/ld.so.preload", "loader hook list (this is what makes it run at boot)"),
    ("/etc/a6400-autoexec.so", "A6400/film hook shared object"),
    ("/tmp/disable_hook", "kill switch (must NOT exist)"),
]


def read_bytes(camera, path):
    buf = BytesIO()
    camera.readFile(path, buf)
    return buf.getvalue()


def complete(camera):
    results = {}
    for path, what in PROBE:
        try:
            data = read_bytes(camera, path)
        except Exception as exc:  # noqa: BLE001
            log(f"?  {path:<34} 读不到（{type(exc).__name__}）")
            results[path] = None
            continue
        results[path] = data
        if path.endswith(".sh") or path == "/etc/ld.so.preload":
            text = data.decode("utf-8", "replace")
            log(f"✓  {path:<34} {len(data)} B")
            for line in text.splitlines()[:12]:
                log(f"      | {line}")
        elif path.endswith(".txt"):
            log(f"✓  {path:<34} {data.decode('utf-8', 'replace').strip()}")
        else:
            log(f"✓  {path:<34} {len(data)} B")

    log("")
    preload = results.get("/etc/ld.so.preload")
    hook = results.get("/etc/a6400-autoexec.so")
    boot = results.get("/setting/zvc/zvc-boot.sh")
    disabled = results.get("/tmp/disable_hook") is not None

    has_preload = bool(preload) and (
        b"autoexec" in preload or b"ld.so" in preload or len(preload.strip()) > 0
    )
    has_hook = hook is not None and len(hook) > 0

    log("结论：")
    log(f"  zvc-boot.sh        : {'有' if boot else '没有（尚未安装本插件）'}")
    log(f"  /etc/ld.so.preload : {'有，会预加载 autoexec' if has_preload else '没有 / 为空'}")
    log(f"  a6400 钩子 .so     : {'有' if has_hook else '没有'}")
    log(f"  /tmp/disable_hook  : {'存在 → 本次开机不会自启' if disabled else '不存在（正常）'}")
    log("")
    if boot and has_preload and has_hook and not disabled:
        log("  → 自带开机钩子齐全，冷启动会自启（记得等 30 s–1 min 再操作）")
    elif boot and not (has_preload and has_hook):
        log("  → 插件文件在，但**没有开机钩子**：重启后不会自启。")
        log("     先装 A6400/film runtime 那套的 hook（build_autoexec_hook.py + --install-hook），")
        log("     或每次开机手动执行一次 /setting/zvc/zvc-boot.sh。")
    else:
        log("  → 信息不足，按上面每行自行判断。")


try:
    senserShellCommand(driverName="libusb", complete=complete)
except Exception as exc:  # noqa: BLE001
    log("EXCEPTION:", type(exc).__name__, exc)
finally:
    _fh.close()
