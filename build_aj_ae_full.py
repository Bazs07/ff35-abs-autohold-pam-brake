#!/usr/bin/env python3
"""
Build combined Ford Focus Mk3.5 ABS firmware pair:
  1. F1FC-14C381-AE_PAM3AB.vbf:
       - Reassigns unused RX MB[44] @ 0x000166BC from 0x683 -> 0x3AB (DLC=8, shadow RAM 0x4000BE99..0x4000BEA0)
       - Recalculates SEG3 MISR-32 @ 0x0001BFFC + VBF CRC16/CRC32
  2. F1FC-14C036-AJ_MercedesHold_PAM3AB.vbf:
       - Hook 1 @ 0x000FA96C -> 0x00020938: Mercedes-HOLD (manual Auto-Hold, 90s, >= 30 bar)
       - Hook 2 @ 0x000F1384 -> 0x00020B50: PAM 0x3AB emergency brake client (hard <= 10 km/h speed gate,
         alive counter + checksum, calls native ADAS arbitration FUN_000f4fa0(3, decel) then FUN_000f5098())
       - Factory CVM (0x269) and CCM (0x1A8) remain 100% untouched!
       - Recalculates SEG0/SEG1/SEG2 MISR-32, Block 2 (0xFFFFFF02), CRC16s, and VBF file_checksum.

0x3AB Frame Protocol (DLC=8, big-endian):
  B0: Mode magic   — 0xA5 = LIVE brake enabled; 0x5A = LOG/DRY-RUN only (ABS ignores)
  B1: Flags/Alive  — bit0 = BrakeReqActive, bit1 = DirReverse, bits7:4 = AliveCounter (0..15)
  B2: DecelRaw     — 0.05 m/s^2 per LSB (20..160 -> -1.00 .. -8.00 m/s^2; decel_0p01 = -(B2 * 5))
  B3: MinRear_cm   — diagnostic/logging
  B4: MinFront_cm  — diagnostic/logging
  B5: Speed_0p1kmh — diagnostic/logging
  B6: ZoneMask     — diagnostic/logging
  B7: Checksum     — (~(B0+B1+B2+B3+B4+B5+B6)) & 0xFF  (so (sum(B0..B7) & 0xFF) == 0xFF)
"""

from __future__ import annotations
import struct
import sys
from pathlib import Path

from aj_vbf_tool import DEFAULT_AE_VBF, DEFAULT_AJ_VBF, VbfFile, patch_block
from build_mercedes_hold import (
    CAVE_ADDR as MH_CAVE_ADDR,
    HOOK_OLD_BYTES as MH_HOOK_OLD,
    HOOK_SITE as MH_HOOK_SITE,
    VleAsm,
    _cmpw,
    _e_addi,
    _e_and2i_dot,
    _e_bl,
    _e_cmp16i,
    _e_lbz,
    _e_lha,
    _e_li,
    _e_lis,
    _e_lmw,
    _e_lwz,
    _e_rlwinm,
    _e_stb,
    _e_stmw,
    _e_stw,
    _e_stwu,
    _extsh,
    _neg,
    _se_blr,
    _se_mflr,
    _se_mr,
    _se_mtlr,
    _u32,
    build_mercedes_hold_cave,
)

# PAM 0x3AB ABS addresses
AE_MB44_ADDR      = 0x000166BC
AE_MB44_OLD       = struct.pack(">I", 0x683 << 18)  # 0x1A0C0000
AE_MB44_NEW       = struct.pack(">I", 0x3AB << 18)  # 0x0EAC0000

PAM_HOOK_SITE     = 0x000F1384
PAM_HOOK_OLD      = bytes.fromhex("78003D15")       # e_bl 0x000F5098
PAM_CAVE_ADDR     = 0x00020B50                      # right after MH cave (0x20938..0x20B41)
FN_ADAS_ENQUEUE   = 0x000F4FA0
FN_ADAS_CONSUMER  = 0x000F5098

# Hard safety limits inside ABS
PAM_MAGIC_LIVE    = 0xA5
PAM_MAX_SPEED     = 1000   # 10.0 km/h hard cap (|sRam40005f54| <= 1000)
PAM_MIN_DECEL_RAW = 20     # 1.00 m/s^2 minimum
PAM_MAX_DECEL_RAW = 160    # 8.00 m/s^2 maximum clip
PAM_STALE_LIMIT   = 10     # ~200 ms timeout @ 20 ms cycle

OUT_AE_VBF  = Path(r"D:\FF3.5 firmware mods\FF3.5\ABS\AJ_mod\F1FC-14C381-AE_PAM3AB.vbf")
OUT_AJ_VBF  = Path(r"D:\FF3.5 firmware mods\FF3.5\ABS\AJ_mod\F1FC-14C036-AJ_MercedesHold_PAM3AB.vbf")
OUT_PAM_BIN = Path(r"D:\FF3.5 firmware mods\FF3.5\ABS\AJ_mod\pam_3ab_cave.bin")


def _add(rD: int, rA: int, rB: int) -> bytes:
    # Standard Book-E add rD, rA, rB: op=31, rD, rA, rB, OE=0, xo=266, Rc=0
    w = (31 << 26) | ((rD & 0x1F) << 21) | ((rA & 0x1F) << 16) | ((rB & 0x1F) << 11) | (266 << 1)
    return _u32(w)


def _mulli(rD: int, rA: int, simm16: int) -> bytes:
    # Wait: op=7 is e_add16i in VLE! Standard Book-E mulli (op=7) is NOT valid in VLE!
    # Instead, multiplying by 5 is simply: rD = (rA << 2) + rA using e_rlwinm + add!
    raise NotImplementedError("Use shift-and-add for *5 in VLE")


def build_pam_3ab_cave() -> bytes:
    """
    PAM 0x3AB emergency brake hook @ 0x00020B50 (called from 0x000F1384 instead of e_bl 0x000F5098).
    Reads Volcano MB[44] shadow RAM @ 0x4000BE99..0x4000BEA0 (via r23 = 0x40010000, d16 = -0x4167..-0x4160).
    Uses state RAM @ 0x4000BFF8..0x4000BFF9:
      0x4000BFF8 (-0x4008(r23)): last_alive  (u8)
      0x4000BFF9 (-0x4007(r23)): stale_ticks (u8)
    """
    a = VleAsm(PAM_CAVE_ADDR)

    # Prologue: save LR and r23..r31 (frame = 0x40)
    a.emit(_e_stwu(1, -0x40, 1))
    a.emit(_se_mflr(0))
    a.emit(_e_stw(0, 0x44, 1))
    a.emit(_e_stmw(23, 0x0C, 1))

    a.emit(_e_lis(31, 0x4000))  # SRAM 0x40000000..0x40007FFF
    a.emit(_e_lis(23, 0x4001))  # SRAM 0x40008000..0x4000FFFF

    # 1. Load B0 (mode magic) @ 0x4000BE99 = -0x4167(r23)
    a.emit(_e_lbz(24, -0x4167, 23))  # r24 = B0
    a.emit(_e_cmp16i(24, PAM_MAGIC_LIVE))
    a.bne("run_consumer")

    # 2. Load B1..B7 and verify 8-bit sum(B0..B7) & 0xFF == 0xFF
    a.emit(_e_lbz(25, -0x4166, 23))  # r25 = B1 (flags + alive)
    a.emit(_e_lbz(26, -0x4165, 23))  # r26 = B2 (decel_raw)
    a.emit(_add(3, 24, 25))
    a.emit(_add(3, 3, 26))
    a.emit(_e_lbz(4, -0x4164, 23))   # B3
    a.emit(_add(3, 3, 4))
    a.emit(_e_lbz(4, -0x4163, 23))   # B4
    a.emit(_add(3, 3, 4))
    a.emit(_e_lbz(4, -0x4162, 23))   # B5
    a.emit(_add(3, 3, 4))
    a.emit(_e_lbz(4, -0x4161, 23))   # B6
    a.emit(_add(3, 3, 4))
    a.emit(_e_lbz(4, -0x4160, 23))   # B7 (checksum)
    a.emit(_add(3, 3, 4))
    a.emit(_e_and2i_dot(3, 0x00FF))
    a.emit(_e_cmp16i(3, 0x00FF))
    a.bne("run_consumer")

    # 3. Alive counter check: alive = (B1 >> 4) & 0xF
    a.emit(_e_rlwinm(27, 25, 28, 28, 31))  # r27 = (B1 >> 4) & 0xF
    a.emit(_e_lbz(28, -0x4008, 23))        # r28 = last_alive @ 0x4000BFF8
    a.emit(_e_lbz(29, -0x4007, 23))        # r29 = stale_ticks @ 0x4000BFF9
    a.emit(_cmpw(27, 28))
    a.beq("same_alive")
    # Alive counter changed -> fresh frame!
    a.emit(_e_stb(27, -0x4008, 23))
    a.emit(_e_li(29, 0))
    a.b("save_stale")

    a.label("same_alive")
    a.emit(_e_cmp16i(29, 20))
    a.bge("save_stale")
    a.emit(_e_addi(29, 29, 1))

    a.label("save_stale")
    a.emit(_e_stb(29, -0x4007, 23))
    a.emit(_e_cmp16i(29, PAM_STALE_LIMIT))
    a.bge("run_consumer")

    # 4. Check BrakeReqActive bit (B1 & 0x01)
    a.emit(_se_mr(3, 25))
    a.emit(_e_and2i_dot(3, 0x0001))
    a.beq("run_consumer")

    # 5. HARD SAFETY GATE: |sRam40005f54| <= 1000 (10.0 km/h max, forward & reverse)
    a.emit(_e_lha(3, 0x5F54, 31))
    a.emit(_e_cmp16i(3, 0))
    a.bge("spd_pos")
    a.emit(_neg(3, 3))
    a.label("spd_pos")
    a.emit(_e_cmp16i(3, PAM_MAX_SPEED))
    a.bgt("run_consumer")

    # 6. Handbrake NOT pulled: (bRam400019db >> 5) != 1
    a.emit(_e_lbz(3, 0x19DB, 31))
    a.emit(_e_rlwinm(3, 3, 27, 29, 31))
    a.emit(_e_cmp16i(3, 1))
    a.beq("run_consumer")

    # 7. Decel bounds check & clip (20..160 -> -1.00 .. -8.00 m/s^2)
    a.emit(_e_cmp16i(26, PAM_MIN_DECEL_RAW))
    a.blt("run_consumer")
    a.emit(_e_cmp16i(26, PAM_MAX_DECEL_RAW))
    a.ble("decel_ok")
    a.emit(_e_li(26, PAM_MAX_DECEL_RAW))
    a.label("decel_ok")

    # Compute decel_0p01 = -(raw * 5) using shift-and-add: r4 = -((r26 << 2) + r26)
    a.emit(_e_rlwinm(4, 26, 2, 0, 29))
    a.emit(_add(4, 4, 26))
    a.emit(_neg(4, 4))
    a.emit(_extsh(4, 4))

    # 8. Enqueue into native ADAS arbitration queue: FUN_000f4fa0(client=3, decel_0p01)
    a.emit(_e_li(3, 3))
    a.bl(FN_ADAS_ENQUEUE)

    # 9. Always call original FUN_000f5098() consumer
    a.label("run_consumer")
    a.bl(FN_ADAS_CONSUMER)

    # Epilogue
    a.emit(_e_lwz(0, 0x44, 1))
    a.emit(_e_lmw(23, 0x0C, 1))
    a.emit(_se_mtlr(0))
    a.emit(_e_addi(1, 1, 0x40))
    a.emit(_se_blr())

    return a.assemble()


def main() -> int:
    # 1. Build AE SIGCFG (MB[44] 0x683 -> 0x3AB)
    print("=== Building F1FC-14C381-AE_PAM3AB.vbf ===")
    ae = VbfFile.load(DEFAULT_AE_VBF)
    sig_blk = ae.get_block(0x00014000)
    patch_block(sig_blk, AE_MB44_ADDR, AE_MB44_NEW, expected_old=AE_MB44_OLD)
    ae.recalc_checksums(is_ae=True)
    ae.save(OUT_AE_VBF)
    ae_ok = VbfFile.load(OUT_AE_VBF).verify(is_ae=True)

    # 2. Build combined AJ EXE (Mercedes-HOLD + PAM 0x3AB)
    print("\n=== Building F1FC-14C036-AJ_MercedesHold_PAM3AB.vbf ===")
    mh_cave = build_mercedes_hold_cave()
    pam_cave = build_pam_3ab_cave()
    OUT_PAM_BIN.write_bytes(pam_cave)
    print(f"  Mercedes-HOLD cave @ 0x{MH_CAVE_ADDR:08X}: {len(mh_cave)} B (ends 0x{MH_CAVE_ADDR+len(mh_cave):08X})")
    print(f"  PAM 0x3AB cave     @ 0x{PAM_CAVE_ADDR:08X}: {len(pam_cave)} B (ends 0x{PAM_CAVE_ADDR+len(pam_cave):08X})")
    if MH_CAVE_ADDR + len(mh_cave) > PAM_CAVE_ADDR:
        raise RuntimeError("Cave overlap!")
    if PAM_CAVE_ADDR + len(pam_cave) > 0x00021030:
        raise RuntimeError("SEG0 cave overflow!")

    mh_hook = _e_bl(MH_HOOK_SITE, MH_CAVE_ADDR)
    pam_hook = _e_bl(PAM_HOOK_SITE, PAM_CAVE_ADDR)
    print(f"  Hook 1 @ 0x{MH_HOOK_SITE:08X}: {MH_HOOK_OLD.hex()} -> {mh_hook.hex()}")
    print(f"  Hook 2 @ 0x{PAM_HOOK_SITE:08X}: {PAM_HOOK_OLD.hex()} -> {pam_hook.hex()}")

    aj = VbfFile.load(DEFAULT_AJ_VBF)
    app_blk = aj.get_block(0x00020000)
    patch_block(app_blk, MH_CAVE_ADDR, mh_cave, expected_old=b"\xFF" * len(mh_cave))
    patch_block(app_blk, PAM_CAVE_ADDR, pam_cave, expected_old=b"\xFF" * len(pam_cave))
    patch_block(app_blk, MH_HOOK_SITE, mh_hook, expected_old=MH_HOOK_OLD)
    patch_block(app_blk, PAM_HOOK_SITE, pam_hook, expected_old=PAM_HOOK_OLD)

    aj.recalc_checksums(is_aj=True)
    aj.save(OUT_AJ_VBF)
    aj_ok = VbfFile.load(OUT_AJ_VBF).verify(is_aj=True)

    print(f"\nOverall AE+AJ verification: {'PASS' if (ae_ok and aj_ok) else 'FAIL'}")
    return 0 if (ae_ok and aj_ok) else 1


if __name__ == "__main__":
    sys.exit(main())
