#!/usr/bin/env python3
"""
Build PAM (F1ET-14C090-BH, S12XE) 0x3AB Directional Auto-Brake for AUTOMATIC TRANSMISSION (Kuga Mk2.5 AT).

Generates:
  1. F1ET-14C090-BH_KugaAT_PAM3AB_LOG.vbf  (B0 = 0x5A: dry-run logging only, ABS ignores)
  2. F1ET-14C090-BH_KugaAT_PAM3AB_LIVE.vbf (B0 = 0xA5: live brake requests accepted by ABS <= 10 km/h)

Automatic Transmission Gear Selector Logic (0x0D0 verified in PAM FW @ 0x7A95BA..0x7A9620):
  - Validity bit: ($32BE & 0x10) != 0 (0x0D0 GearPositionValid; if 0 -> NEVER brake!)
  - Gear nibble ($32C0 >> 4):
    - 0 (P = Park)       -> NEVER brake
    - 1 (R = Reverse)    -> Check rear 4 sensors (0x229 $331F..$3322, max >= 31 -> <= 30 cm)
    - 2 (N = Neutral)    -> NEVER brake
    - 3..11 (D / S / M)  -> Check 4 real front sensor nibbles (0x2A0 $331C..$331E, min == 1 -> <= 30 cm)
    - >= 12 (Invalid)    -> NEVER brake
"""

from __future__ import annotations
import struct
import sys
from pathlib import Path

from capstone import Cs, CS_ARCH_M680X, CS_MODE_M680X_CPU12

sys.path.insert(0, r"D:\FF3.5 firmware mods\FF3.5\ABS\AJ_mod")
from aj_vbf_tool import VbfFile, patch_block
from build_pam_3ab import (
    CAVE_GLOBAL,
    CAVE_LOGICAL,
    DECEL_RAW_REQ,
    DEFAULT_PAM_VBF,
    HOOK_ADDR,
    HOOK_NEW,
    HOOK_OLD,
    MAX_SPEED_0P01,
    MIN_SPEED_0P01,
    S12XAsm,
    TRIG_FRONT_ZONE,
    TRIG_REAR_5BIT,
    TX16_ID_ADDR,
    TX16_ID_NEW,
    TX16_ID_OLD,
)

OUT_DIR      = Path(r"D:\FF3.5 firmware mods\FF3.5\ABS\kuga 2\PAM3AB_mod")
OUT_PAM_LOG  = OUT_DIR / "F1ET-14C090-BH_KugaAT_PAM3AB_LOG.vbf"
OUT_PAM_LIVE = OUT_DIR / "F1ET-14C090-BH_KugaAT_PAM3AB_LIVE.vbf"


def build_kuga_at_pam_cave(mode_magic: int) -> bytes:
    """
    Automatic-transmission directional PAM 0x3AB TX hook @ $6A99 (PPAGE $FD).
    Uses 0x0D0 b2 high nibble ($32C0 >> 4) for PRNDL gear position (valid when $32BE bit4 == 1).
    """
    a = S12XAsm(CAVE_LOGICAL)

    a.stab_ext(0x32F9)
    a.call_far(0x76F3, 0xFD)
    a.pshb()

    a.ldab_ext(0x32F9)
    a.cmpb_imm(20)
    a.lbne("done")

    # 1. Rear max 5-bit from 0x229 ($331F..$3322) -> $32F8
    a.ldab_ext(0x3322)
    a.andb_imm(0x1F)
    a.stab_ext(0x32F8)

    a.ldab_ext(0x3321)
    a.andb_imm(0x03)
    a.lslb(); a.lslb(); a.lslb()
    a.stab_ext(0x32FA)
    a.ldab_ext(0x3322)
    a.lsrb(); a.lsrb(); a.lsrb(); a.lsrb(); a.lsrb()
    a.orab_ext(0x32FA)
    a.cmpb_ext(0x32F8)
    a.bls("skip_s1")
    a.stab_ext(0x32F8)
    a.label("skip_s1")

    a.ldab_ext(0x3321)
    a.lsrb(); a.lsrb()
    a.andb_imm(0x1F)
    a.cmpb_ext(0x32F8)
    a.bls("skip_s2")
    a.stab_ext(0x32F8)
    a.label("skip_s2")

    a.ldab_ext(0x3320)
    a.andb_imm(0x0F)
    a.lslb()
    a.stab_ext(0x32FA)
    a.ldab_ext(0x3321)
    a.lsrb(); a.lsrb(); a.lsrb(); a.lsrb(); a.lsrb(); a.lsrb(); a.lsrb()
    a.orab_ext(0x32FA)
    a.cmpb_ext(0x32F8)
    a.bls("skip_s3")
    a.stab_ext(0x32F8)
    a.label("skip_s3")

    # 2. Front min non-zero nibble across the 4 real front sensors in 0x2A0 ($331C..$331E) -> $32FB
    a.ldab_imm(0x0F)
    a.stab_ext(0x32FB)

    a.ldab_ext(0x331C)
    a.andb_imm(0x0F)
    a.beq("skip_f0")
    a.cmpb_ext(0x32FB)
    a.bhs("skip_f0")
    a.stab_ext(0x32FB)
    a.label("skip_f0")

    a.ldab_ext(0x331D)
    a.lsrb(); a.lsrb(); a.lsrb(); a.lsrb()
    a.beq("skip_f1")
    a.cmpb_ext(0x32FB)
    a.bhs("skip_f1")
    a.stab_ext(0x32FB)
    a.label("skip_f1")

    a.ldab_ext(0x331E)
    a.lsrb(); a.lsrb(); a.lsrb(); a.lsrb()
    a.beq("skip_f2")
    a.cmpb_ext(0x32FB)
    a.bhs("skip_f2")
    a.stab_ext(0x32FB)
    a.label("skip_f2")

    a.ldab_ext(0x331E)
    a.andb_imm(0x0F)
    a.beq("skip_f3")
    a.cmpb_ext(0x32FB)
    a.bhs("skip_f3")
    a.stab_ext(0x32FB)
    a.label("skip_f3")

    # 3. Automatic gear selector from 0x0D0 b2 high nibble ($32C0 >> 4) -> $32FC
    #    (0=P, 1=R, 2=N, 3..6=D/S/M, >=7=Invalid)
    a.ldab_ext(0x32C0)
    a.lsrb(); a.lsrb(); a.lsrb(); a.lsrb()
    a.stab_ext(0x32FC)

    # 4. Increment 4-bit alive counter @ $32F7
    a.ldab_ext(0x32F7)
    a.addb_imm(1)
    a.andb_imm(0x0F)
    a.stab_ext(0x32F7)

    # Default: no brake request
    a.clr_ext(0x3301)
    a.ldab_ext(0x32F7)
    a.lslb(); a.lslb(); a.lslb(); a.lslb()
    a.stab_ext(0x3300)

    # 5. Speed gate: 0.50 .. 10.00 km/h ($3383..$3384)
    a.ldd_ext(0x3383)
    a.cpd_imm(MIN_SPEED_0P01)
    a.blo("pack_frame")
    a.cpd_imm(MAX_SPEED_0P01)
    a.bhi("pack_frame")

    # 6. AT gear validity ($32BE bit 4 == 1) & directional branch ($32FC)
    a.ldab_ext(0x32BE)
    a.andb_imm(0x10)
    a.beq("pack_frame")       # 0x0D0 GearPositionValid == 0 -> never brake

    a.ldab_ext(0x32FC)
    a.cmpb_imm(1)
    a.beq("check_rear")       # R (Reverse)
    a.cmpb_imm(3)
    a.blo("pack_frame")       # P (0) or N (2) -> never brake
    a.cmpb_imm(11)
    a.bhi("pack_frame")       # invalid (>=12) -> never brake

    # --- DRIVE (D/S/M): check front_min_zone ($32FB) == 1 (<= 30 cm) ---
    a.ldab_ext(0x32FB)
    a.cmpb_imm(TRIG_FRONT_ZONE)
    a.bne("pack_frame")
    a.ldab_ext(0x3300)
    a.orab_imm(0x01)          # BrakeReqActive=1, DirReverse=0
    a.stab_ext(0x3300)
    a.ldab_imm(DECEL_RAW_REQ)
    a.stab_ext(0x3301)
    a.bra("pack_frame")

    # --- REVERSE (R): reject PDC-off ($331F == 0x60), then check rear_max_5bit ($32F8) >= 31 (<= 30 cm) ---
    a.label("check_rear")
    a.ldab_ext(0x331F)
    a.cmpb_imm(0x60)
    a.beq("pack_frame")
    a.ldab_ext(0x32F8)
    a.cmpb_imm(TRIG_REAR_5BIT)
    a.blo("pack_frame")
    a.ldab_ext(0x3300)
    a.orab_imm(0x03)          # BrakeReqActive=1, DirReverse=1
    a.stab_ext(0x3300)
    a.ldab_imm(DECEL_RAW_REQ)
    a.stab_ext(0x3301)

    # 7. Pack frame & complement checksum into $32FF..$3306
    a.label("pack_frame")
    a.ldab_imm(mode_magic)
    a.stab_ext(0x32FF)
    a.ldab_ext(0x32F8)
    a.stab_ext(0x3302)
    a.ldab_ext(0x32FB)
    a.stab_ext(0x3303)
    a.ldab_ext(0x3383)
    a.stab_ext(0x3304)
    a.ldab_ext(0x3384)
    a.stab_ext(0x3305)

    a.ldab_ext(0x32FF)
    a.addb_ext(0x3300)
    a.addb_ext(0x3301)
    a.addb_ext(0x3302)
    a.addb_ext(0x3303)
    a.addb_ext(0x3304)
    a.addb_ext(0x3305)
    a.comb()
    a.stab_ext(0x3306)

    a.ldd_imm(16)
    a.call_far(0x76F3, 0xFD)

    a.label("done")
    a.pulb()
    a.rtc()
    return a.assemble()


def build_variant(mode_magic: int, out_path: Path) -> bool:
    cave = build_kuga_at_pam_cave(mode_magic)
    md = Cs(CS_ARCH_M680X, CS_MODE_M680X_CPU12)
    decoded = sum(len(ins.bytes) for ins in md.disasm(cave, CAVE_LOGICAL))
    assert decoded == len(cave), f"S12X disasm incomplete: {decoded}/{len(cave)}"
    vbf = VbfFile.load(DEFAULT_PAM_VBF)
    b0 = vbf.get_block(0x00780000)
    patch_block(b0, TX16_ID_ADDR, TX16_ID_NEW, expected_old=TX16_ID_OLD)
    patch_block(b0, HOOK_ADDR, HOOK_NEW, expected_old=HOOK_OLD)
    patch_block(b0, CAVE_GLOBAL, cave, expected_old=b"\x3F" * len(cave))
    vbf.recalc_checksums(is_aj=False, is_ae=False)
    vbf.save(out_path)
    print(f"[Verify {out_path.name} (AT, mode=0x{mode_magic:02X}, cave={len(cave)} B, disasm=100%)]")
    return VbfFile.load(out_path).verify(is_aj=False, is_ae=False)


def main() -> int:
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    ok = build_variant(0x5A, OUT_PAM_LOG) & build_variant(0xA5, OUT_PAM_LIVE)
    print(f"\nOverall Kuga AT PAM verification: {'PASS' if ok else 'FAIL'}")
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
