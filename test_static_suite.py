#!/usr/bin/env python3
"""
Static Verification & Edge-Case Test Suite for:
  - F1FC-14C036-AJ_MercedesHold.vbf
  - F1FC-14C036-AJ_MercedesHold_PAM3AB.vbf
  - F1FC-14C381-AE_PAM3AB.vbf
  - F1ET-14C090-BH_PAM3AB_LOG.vbf
  - F1ET-14C090-BH_PAM3AB_LIVE.vbf

Checks:
  1. Full VBF CRC16, file_checksum, Block 2 CRC32, and 4/4 MPC56xx MISR-32 integrity.
  2. Strict byte-diff audit against stock VBFs (verifies zero unintended mutations).
  3. Protocol & safety-gate simulation for Mercedes-HOLD and PAM 0x3AB (Front + Rear).
"""

from __future__ import annotations
import struct
import sys
from pathlib import Path
from typing import List, Tuple

from aj_vbf_tool import DEFAULT_AE_VBF, DEFAULT_AJ_VBF, VbfFile
from build_pam_3ab import DEFAULT_PAM_VBF

MOD_DIR = Path(r"D:\FF3.5 firmware mods\FF3.5\ABS\AJ_mod")


def diff_ranges(old: bytes, new: bytes, base_addr: int) -> List[Tuple[int, int]]:
    """Return list of contiguous modified [start_addr, end_addr_exclusive) ranges."""
    assert len(old) == len(new)
    ranges = []
    in_diff = False
    start = 0
    for i in range(len(old)):
        if old[i] != new[i]:
            if not in_diff:
                start = i
                in_diff = True
        else:
            if in_diff:
                ranges.append((base_addr + start, base_addr + i))
                in_diff = False
    if in_diff:
        ranges.append((base_addr + start, base_addr + len(old)))
    return ranges


def audit_diff(name: str, stock_path: Path, mod_path: Path, blk_addr: int, allowed: List[Tuple[int, int]]) -> None:
    s_blk = VbfFile.load(stock_path).get_block(blk_addr)
    m_blk = VbfFile.load(mod_path).get_block(blk_addr)
    changed = diff_ranges(bytes(s_blk.data), bytes(m_blk.data), blk_addr)
    print(f"  [DIFF] {name}: {len(changed)} modified region(s):")
    for a, b in changed:
        ok = any(lo <= a and b <= hi for lo, hi in allowed)
        print(f"    0x{a:08X}..0x{b:08X} ({b-a} B) -> {'ALLOWED' if ok else 'UNEXPECTED!'}")
        assert ok, f"Unexpected modification in {name}: 0x{a:08X}..0x{b:08X}"


def make_3ab_frame(magic: int, alive: int, rev: int, req: int, decel_raw: int, rear5: int, front_z: int, spd: int) -> bytes:
    b0 = magic & 0xFF
    b1 = ((alive & 0x0F) << 4) | ((rev & 1) << 1) | (req & 1)
    b2 = decel_raw & 0xFF
    b3 = rear5 & 0xFF
    b4 = front_z & 0xFF
    b5 = (spd >> 8) & 0xFF
    b6 = spd & 0xFF
    b7 = (~(b0 + b1 + b2 + b3 + b4 + b5 + b6)) & 0xFF
    return bytes([b0, b1, b2, b3, b4, b5, b6, b7])


def sim_abs_3ab(frame: bytes, state: dict, abs_speed: int, handbrake: bool) -> int | None:
    """Exact behavioral model of pam_3ab_brake_hook @ 0x00020B50 (verified against Ghidra C)."""
    b0, b1, b2 = frame[0], frame[1], frame[2]
    if b0 != 0xA5:
        return None
    if (sum(frame) & 0xFF) != 0xFF:
        return None
    alive = (b1 >> 4) & 0x0F
    if alive != state["last_alive"]:
        state["last_alive"] = alive
        state["stale"] = 0
    else:
        if state["stale"] < 20:
            state["stale"] += 1
    if state["stale"] >= 10:
        return None
    if (b1 & 1) == 0:
        return None
    if abs(abs_speed) > 1000:
        return None
    if handbrake:
        return None
    if b2 < 20:
        return None
    raw = min(b2, 160)
    return -(raw * 5)


def test_protocol_cases() -> None:
    print("\n=== 3. Protocol & Safety-Gate Simulation ===")
    st = {"last_alive": 0, "stale": 0}

    # Case 1: LOG mode (0x5A) must NEVER brake
    f_log = make_3ab_frame(0x5A, alive=1, rev=1, req=1, decel_raw=120, rear5=31, front_z=0, spd=300)
    assert sim_abs_3ab(f_log, st, abs_speed=300, handbrake=False) is None

    # Case 2: LIVE mode (0xA5), valid checksum, fresh alive, 3.0 km/h -> -600 (-6.00 m/s^2)
    f_live = make_3ab_frame(0xA5, alive=2, rev=1, req=1, decel_raw=120, rear5=31, front_z=0, spd=300)
    assert sim_abs_3ab(f_live, st, abs_speed=300, handbrake=False) == -600

    # Case 3: Reverse negative speed (-5.0 km/h = -500) -> still works!
    f_rev = make_3ab_frame(0xA5, alive=3, rev=1, req=1, decel_raw=120, rear5=31, front_z=0, spd=500)
    assert sim_abs_3ab(f_rev, st, abs_speed=-500, handbrake=False) == -600

    # Case 4: Hard speed cap > 10.0 km/h (1001 = 10.01 km/h) -> BLOCKED!
    f_fast = make_3ab_frame(0xA5, alive=4, rev=0, req=1, decel_raw=120, rear5=0, front_z=1, spd=1001)
    assert sim_abs_3ab(f_fast, st, abs_speed=1001, handbrake=False) is None
    assert sim_abs_3ab(f_fast, st, abs_speed=-1001, handbrake=False) is None

    # Case 5: Corrupted checksum -> BLOCKED!
    f_bad = bytearray(f_live)
    f_bad[7] ^= 0x01
    assert sim_abs_3ab(bytes(f_bad), st, abs_speed=300, handbrake=False) is None

    # Case 6: Frozen alive counter for 10 cycles (200 ms) -> BLOCKED!
    f_frozen = make_3ab_frame(0xA5, alive=5, rev=1, req=1, decel_raw=120, rear5=31, front_z=0, spd=300)
    assert sim_abs_3ab(f_frozen, st, abs_speed=300, handbrake=False) == -600
    for _ in range(9):
        assert sim_abs_3ab(f_frozen, st, abs_speed=300, handbrake=False) == -600
    assert sim_abs_3ab(f_frozen, st, abs_speed=300, handbrake=False) is None  # 10th stale tick -> timeout!

    # Case 7: Handbrake pulled -> BLOCKED!
    f_hb = make_3ab_frame(0xA5, alive=6, rev=1, req=1, decel_raw=120, rear5=31, front_z=0, spd=300)
    assert sim_abs_3ab(f_hb, st, abs_speed=300, handbrake=True) is None

    # Case 8: Decel clip at 160 -> -800 (-8.00 m/s^2 max)
    f_clip = make_3ab_frame(0xA5, alive=7, rev=1, req=1, decel_raw=250, rear5=31, front_z=0, spd=300)
    assert sim_abs_3ab(f_clip, st, abs_speed=300, handbrake=False) == -800

    print("  All 8 safety-gate & protocol edge cases: PASS")


def main() -> int:
    print("=== 1. Full Integrity Check (All 5 Generated VBFs) ===")
    checks = [
        (MOD_DIR / "F1FC-14C036-AJ_MercedesHold.vbf", True, False),
        (MOD_DIR / "F1FC-14C036-AJ_MercedesHold_PAM3AB.vbf", True, False),
        (MOD_DIR / "F1FC-14C381-AE_PAM3AB.vbf", False, True),
        (MOD_DIR / "F1ET-14C090-BH_PAM3AB_LOG.vbf", False, False),
        (MOD_DIR / "F1ET-14C090-BH_PAM3AB_LIVE.vbf", False, False),
    ]
    for path, is_aj, is_ae in checks:
        print(f"\n[{path.name}]")
        assert VbfFile.load(path).verify(is_aj=is_aj, is_ae=is_ae), f"Verify failed: {path}"

    print("\n=== 2. Strict Byte-Diff Audit Against Stock VBFs ===")
    audit_diff(
        "AJ_MercedesHold",
        DEFAULT_AJ_VBF,
        MOD_DIR / "F1FC-14C036-AJ_MercedesHold.vbf",
        0x00020000,
        [(0x00020938, 0x00021030), (0x000210F8, 0x000210FC), (0x000FA96C, 0x000FA970), (0x001312D8, 0x001312DC)],
    )
    audit_diff(
        "AJ_MercedesHold_PAM3AB",
        DEFAULT_AJ_VBF,
        MOD_DIR / "F1FC-14C036-AJ_MercedesHold_PAM3AB.vbf",
        0x00020000,
        [
            (0x00020938, 0x00021030),
            (0x000210F8, 0x000210FC),
            (0x000F1384, 0x000F1388),
            (0x000FA96C, 0x000FA970),
            (0x001312D8, 0x001312DC),
        ],
    )
    audit_diff(
        "AE_PAM3AB",
        DEFAULT_AE_VBF,
        MOD_DIR / "F1FC-14C381-AE_PAM3AB.vbf",
        0x00014000,
        [(0x000166BC, 0x000166C0), (0x0001BFFC, 0x0001C000)],
    )
    for nm in ["F1ET-14C090-BH_PAM3AB_LOG.vbf", "F1ET-14C090-BH_PAM3AB_LIVE.vbf"]:
        audit_diff(
            nm,
            DEFAULT_PAM_VBF,
            MOD_DIR / nm,
            0x00780000,
            [(0x007D9771, 0x007D9775), (0x007F6467, 0x007F6469), (0x007F6A99, 0x007F7223)],
        )

    test_protocol_cases()
    print("\nALL STATIC VERIFICATIONS PASSED 100%!")
    return 0


if __name__ == "__main__":
    sys.exit(main())
