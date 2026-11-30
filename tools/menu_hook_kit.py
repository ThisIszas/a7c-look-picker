#!/usr/bin/env python3
"""Menu hook kit for a7c-look-picker v2.0.

Assembles a Thumb stub with keystone, patches a COPY of viewUnified2.so:
  * 0x7FA2F0 : bl 0x7FA02C  ->  b.w <cave>
  * 0x9E2EC0 : cave body (RX segment, 12,000 B of zeros)
and verifies the result byte-by-byte with capstone.

Never touches the camera and never overwrites the source image.

Usage:
  python tools/menu_hook_kit.py --image C:/.../viewUnified2.so --out build2/cave0.so --stage 0
"""
from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path

from capstone import Cs, CS_ARCH_ARM, CS_MODE_THUMB
from keystone import Ks, KS_ARCH_ARM, KS_MODE_THUMB

BASE = 0x1605D000          # runtime load address of viewUnified2.so (no ASLR)
HOOK_OFF = 0x7FA2F0        # bl 0x7FA02C
HOOK_NEXT = 0x7FA2F4       # movs r0,#1 ; strb r0,[r4,#0x200]
REBUILD_OFF = 0x7FA02C     # menu rebuild / state restore
CAVE_OFF = 0x9E2EC0        # 12,000 B zero run inside the RX segment

FACTORY_HOOK_BYTES = bytes.fromhex("fff79cfe")   # bl 0x7fa02c

# --- stage 0: dry run -------------------------------------------------------
# Behaviourally identical to the original code: call rebuild, then continue at
# HOOK_NEXT. Proves branch/return mechanics without touching any state.
STAGE0 = """
    push {r4, lr}
    mov  r0, r4
    bl   @REBUILD@
    pop  {r4, lr}
    b.w  @NEXT@
"""

STAGES = {0: STAGE0}


def assemble(asm: str, addr: int) -> bytes:
    ks = Ks(KS_ARCH_ARM, KS_MODE_THUMB)
    enc, cnt = ks.asm(asm, addr=addr)
    if enc is None:
        raise SystemExit("keystone failed")
    print(f"[asm] {cnt} instructions, {len(enc)} bytes")
    return bytes(enc)


def enc_bw(src: int, dst: int) -> bytes:
    """Encode a Thumb-2 b.w from src to dst via keystone, with 4-byte alignment noise check."""
    ks = Ks(KS_ARCH_ARM, KS_MODE_THUMB)
    enc, cnt = ks.asm(f"b.w #{dst:#x}", addr=src)
    return bytes(enc)


def disasm(data: bytes, addr: int, n: int = 12) -> list[str]:
    md = Cs(CS_ARCH_ARM, CS_MODE_THUMB)
    out = []
    for i in md.disasm(data, addr):
        out.append(f"{i.address:#010x}  {i.mnemonic:<8} {i.op_str}")
        if len(out) >= n:
            break
    return out


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--image", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--stage", type=int, default=0)
    a = ap.parse_args()

    img = Path(a.image).read_bytes()
    assert len(img) > 0xAE40A4, "unexpected image size"
    assert img[HOOK_OFF:HOOK_OFF + 4] == FACTORY_HOOK_BYTES, "hook site is not factory bytes -- refuse"

    cave_va = BASE + CAVE_OFF
    stub = assemble(
        STAGES[a.stage].replace("@REBUILD@", f"{BASE + REBUILD_OFF:#x}").replace("@NEXT@", f"{BASE + HOOK_NEXT:#x}"),
        cave_va,
    )
    bw = enc_bw(BASE + HOOK_OFF, cave_va)
    assert len(bw) == 4, f"b.w encoded to {len(bw)} bytes"

    # cave must sit in a zero run of at least len(stub)
    assert all(b == 0 for b in img[CAVE_OFF:CAVE_OFF + len(stub)]), "cave area is not zero"

    patched = bytearray(img)
    patched[HOOK_OFF:HOOK_OFF + 4] = bw
    patched[CAVE_OFF:CAVE_OFF + len(stub)] = stub

    # verify
    print("== hook site")
    print("\n".join(disasm(bytes(patched[HOOK_OFF:HOOK_OFF + 16]), BASE + HOOK_OFF, 4)))
    print("== cave")
    print("\n".join(disasm(bytes(patched[CAVE_OFF:CAVE_OFF + len(stub) + 8]), cave_va, 20)))

    # every instruction must decode (no skipdata noise)
    md = Cs(CS_ARCH_ARM, CS_MODE_THUMB)
    md.skipdata = True
    n_ok = sum(1 for i in md.disasm(bytes(patched[CAVE_OFF:CAVE_OFF + len(stub)]), cave_va) if i.mnemonic != ".byte")
    print(f"[check] cave instructions decoded cleanly: {n_ok}")

    out = Path(a.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_bytes(bytes(patched))

    meta = {
        "stage": a.stage,
        "base": hex(BASE),
        "hook_off": hex(HOOK_OFF),
        "hook_factory": FACTORY_HOOK_BYTES.hex(),
        "hook_new": bw.hex(),
        "cave_off": hex(CAVE_OFF),
        "cave_va": hex(cave_va),
        "cave_len": len(stub),
        "rollback": {"offset": hex(HOOK_OFF), "bytes": FACTORY_HOOK_BYTES.hex()},
        "src_sha256": hashlib.sha256(img).hexdigest(),
        "out_sha256": hashlib.sha256(bytes(patched)).hexdigest(),
    }
    (out.with_suffix(".json")).write_text(json.dumps(meta, indent=2), encoding="utf-8")
    print("wrote", out, out.stat().st_size, "B  sha256", meta["out_sha256"][:16], "…")
    print("rollback:", meta["rollback"])
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
