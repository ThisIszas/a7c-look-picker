"""Full file-only install for ILCE-7C when the service terminal never answers.

The interactive shell channel (ProductInfo 0x00f1 terminal handshake) fails on
this body, so ``install.py`` (which calls ``cam.sh``) times out on its first
command. FileControl (pFunc 0xff01) is a separate channel that works: this
script does the whole install in ONE USB session with no terminal at all.

Order of work, every write backed up and read back before moving on:
  0. read /version.txt -> must be 39119_05.2021111501, else stop
  1. write the 8 runtime files under /setting/zvc (each: backup old -> write
     -> read back -> compare sha256)
  2. write the boot-hook chain in /etc:
       a6400-autoexec.so (must be the /etc variant, sha256 160971ca...)
       autoexec.sh
       ld.so.preload (existing lines preserved, target line merged in)
Cold boot then runs /etc/autoexec.sh -> /setting/zvc/zvc-boot.sh, which itself
executes a7c-look-guard.elf to inject the loader, so nothing here needs a shell.

Run:
    python tools/deploy_all_fileonly.py
"""
from __future__ import annotations

import hashlib
import sys
import time
from io import BytesIO
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

ROOT = Path(__file__).resolve().parent.parent
STAMP = time.strftime("%Y%m%d-%H%M%S")
LOG = ROOT / "logs" / "deploy_all_fileonly.log"
BACKUP = ROOT / "backups" / "deploy"
for d in (LOG.parent, BACKUP):
    d.mkdir(parents=True, exist_ok=True)
_fh = open(LOG, "w", encoding="utf-8")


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
from camera_bytes import normalize_for_camera  # noqa: E402

EXPECT_FW = "39119_05.2021111501"

# 8 runtime files: local path (relative to ROOT) -> camera path
FILES = [
    ("vendor/zvc_fl4.ko", "/setting/zvc/zvc_fl4.ko"),
    ("vendor/zvc_all_sel1.elf", "/setting/zvc/zvc_all_sel1.elf"),
    ("vendor/a7c-look-guard.elf", "/setting/zvc/a7c-look-guard.elf"),
    ("dist/a7c-look-ui2.so", "/setting/zvc/a7c-look-ui2.so"),
    ("dist/req-check.req", "/setting/zvc/a7c-look-check.req"),
    ("dist/req-install.req", "/setting/zvc/a7c-look-install.req"),
    ("dist/req-remove.req", "/setting/zvc/a7c-look-remove.req"),
    ("boot/zvc-boot-a7c-look.sh", "/setting/zvc/zvc-boot.sh"),
]

# Boot-hook chain
HOOK_LOCAL = ROOT / "boot" / "hook" / "a6400-autoexec.so"
HOOK_REMOTE = "/etc/a6400-autoexec.so"
ENTRY_LOCAL = ROOT / "boot" / "autoexec.sh"
ENTRY_REMOTE = "/etc/autoexec.sh"
PRELOAD_REMOTE = "/etc/ld.so.preload"
PRELOAD_LINE = "/etc/a6400-autoexec.so"
SHA_ETC = "160971cac5b4a12c6c2fae417bfa54a7e394cb87be4e40bf90221f6fcf4f2883"
SHA_TMP = "f2fd27f77916933778f0358233d69abac5bcae696a734b2b242e80c255c00fc7"


class StopDeploy(Exception):
    """Raised when a verification fails; aborts before any further writes."""


def sha(b: bytes) -> str:
    return hashlib.sha256(b).hexdigest()


def read(camera, path: str) -> bytes:
    buf = BytesIO()
    camera.readFile(path, buf)
    return buf.getvalue()


def try_read(camera, path: str):
    """Return bytes if the file exists, else None."""
    try:
        return read(camera, path)
    except Exception:  # noqa: BLE001  FileControl raises when the path is absent
        return None


def safe_name(path: str) -> str:
    return path.strip("/").replace("/", "_").replace("\\", "_")


def write_verified(camera, local: Path, remote: str, existed: bool) -> None:
    raw = local.read_bytes()
    new, normalized = normalize_for_camera(raw, remote)
    camera.writeFile(remote, new)
    back = try_read(camera, remote)
    if back is None:
        raise StopDeploy(f"{remote}: 写后读不回来，停止")
    if sha(back) != sha(new):
        raise StopDeploy(f"{remote}: 读回 sha256 不一致，停止（新 {sha(new)[:12]} 回 {sha(back)[:12]}）")
    note = "，已规范化为 LF" if normalized else ""
    log(f"  ✓ {remote}  {len(new)} B 读回一致（{'覆盖已存在文件，权限保留' if existed else '新建文件'}{note}）")


def complete(camera):
    # 0. firmware gate
    log("[0] 读 /version.txt 确认固件")
    fw = try_read(camera, "/version.txt")
    if fw is None:
        log("  ✗ 读不到 /version.txt，FileControl 通路异常，停止")
        return
    fwtext = fw.decode("utf-8", "replace").strip()
    log(f"  机身固件标识: {fwtext}")
    if fwtext != EXPECT_FW:
        log(f"  ✗ 不是 {EXPECT_FW}！地址是硬编码的，拒绝安装，停止。")
        return

    # 1. runtime files
    log(f"\n[1] 写入 {len(FILES)} 个运行文件到 /setting/zvc")
    new_files = []
    for src, remote in FILES:
        local = ROOT / src
        if not local.exists():
            raise StopDeploy(f"本地缺 {src}，停止")
        old = try_read(camera, remote)
        existed = old is not None
        if existed:
            bp = BACKUP / f"{safe_name(remote)}.before-{STAMP}"
            bp.write_bytes(old)
            log(f"  · 备份旧文件 {remote} ({len(old)} B) -> {bp.name}")
        else:
            new_files.append(remote)
            log(f"  · {remote} 不存在，将新建")
        write_verified(camera, local, remote, existed)

    # 2. boot-hook chain
    log("\n[2] 写 /etc 开机钩子链")
    hook_bytes = HOOK_LOCAL.read_bytes()
    hsha = sha(hook_bytes)
    if hsha == SHA_TMP:
        log("  ✗ 仓库钩子是写死 /tmp 的原版，先跑 python tools/patch_boot_hook.py，停止")
        return
    if hsha != SHA_ETC:
        log(f"  ✗ 钩子 sha256 {hsha[:16]} 不是预期 /etc 版，停止")
        return
    entry_bytes = ENTRY_LOCAL.read_bytes()

    # 2a. hook .so (backup -> write -> verify)
    old_hook = try_read(camera, HOOK_REMOTE)
    if old_hook is not None:
        (BACKUP / f"a6400-autoexec.so.before-{STAMP}").write_bytes(old_hook)
        log(f"  · 备份旧钩子 ({len(old_hook)} B, {sha(old_hook)[:12]}…)")
    write_verified(camera, HOOK_LOCAL, HOOK_REMOTE, old_hook is not None)

    # 2b. autoexec.sh entry
    old_entry = try_read(camera, ENTRY_REMOTE)
    if old_entry is not None:
        (BACKUP / f"autoexec.sh.before-{STAMP}").write_bytes(old_entry)
        log(f"  · 备份旧 autoexec.sh ({len(old_entry)} B)")
    write_verified(camera, ENTRY_LOCAL, ENTRY_REMOTE, old_entry is not None)

    # 2c. merge preload (preserve existing lines)
    old_preload = try_read(camera, PRELOAD_REMOTE)
    if old_preload is not None:
        (BACKUP / f"ld.so.preload.before-{STAMP}").write_bytes(old_preload)
        log(f"  · 备份旧 preload ({len(old_preload)} B)")
    text = old_preload.decode("utf-8", "replace") if old_preload is not None else ""
    lines = [ln.strip() for ln in text.splitlines() if ln.strip()]
    if PRELOAD_LINE not in lines:
        lines.append(PRELOAD_LINE)
    new_preload = ("\n".join(lines) + "\n").encode("utf-8")
    camera.writeFile(PRELOAD_REMOTE, new_preload)
    back = try_read(camera, PRELOAD_REMOTE)
    if back is None or PRELOAD_LINE.encode() not in back:
        raise StopDeploy(f"{PRELOAD_REMOTE}: 读回不含目标行，停止")
    log(f"  ✓ {PRELOAD_REMOTE} 读回一致，含 {PRELOAD_LINE}（共 {len(lines)} 行）")

    # summary
    log("\n" + "=" * 52)
    log("全部写入并读回校验通过。")
    if new_files:
        log("注意：以下文件是本次新建（非覆盖），可执行权限取决于固件默认：")
        for n in new_files:
            log("   - " + n)
        log("冷启动后若浮层不出现，回读 zvc-boot.log 确认有无 permission denied。")
    else:
        log("8 个运行文件均为覆盖已存在文件，原有可执行权限保留。")
    log("")
    log("接下来（冷启动，顺序不能反）：")
    log("  1) 拔掉 USB")
    log("  2) 拔电池 10 秒再装回，开机")
    log("  3) 什么都别碰，等 30 秒–1 分钟")
    log("  4) 半按快门 → 轻触屏幕一次 → 长按 MENU 2 秒")


try:
    log("opening service session (FileControl only, no terminal)")
    senserShellCommand(driverName="libusb", complete=complete)
except StopDeploy as exc:
    log("\n✗ 已停止：" + str(exc))
    log("  没有继续后续写入。可用 backups/deploy 里的备份评估后再处理。")
except Exception as exc:  # noqa: BLE001
    log("EXCEPTION:", type(exc).__name__, exc)
finally:
    log("done")
    _fh.close()
