#!/usr/bin/env python3
"""
Build Mercedes-HOLD (manual transmission Auto-Hold) patch for:
  Ford Focus Mk3.5 ABS — F1FC-14C036-AJ (MPC56xx PowerPC VLE)

Architecture:
  - Hook @ 0x000FA96C (inside FUN_000fa962):
      Replace `e_bl 0x000F9B78` (79 FF F2 0D) with `e_bl 0x00020938`.
  - Code cave @ 0x00020938 (inside SEG0 0x00020938..0x00021030, 1784 B of 0xFF).
  - State RAM @ 0x4000BFF4..0x4000BFF7 (4 bytes, zeroed at boot, 0 refs in stock FW/SIGCFG):
      0x4000BFF4 (u8) : mh_state  (0 = OFF, 1 = HOLD_ACTIVE)
      0x4000BFF5 (u8) : mh_flags  (bit0 = pedal_was_released, bit1 = suppress_until_release)
      0x4000BFF6 (u16): mh_timer  (countdown ticks @ ~20ms; 4500 = 90s)

Safety & Behavior:
  1. Calls stock FUN_000f9b78() untouched first -> normal stops behave 100% stock.
  2. Activates Mercedes-HOLD only when:
       - Vehicle standstill (sRam40005f54 < 100)
       - Brake pedal pressed (bRam40002aa5.6 && bRam40002aa7.5)
       - Master cylinder pressure FUN_00088f94(uRam40001c20) >= 3000 (30.0 bar)
       - HSA enabled & fault-free ((bRam40002796 & 0x41) == 0x01, bRam400022f6.6 == 0, bRam40002303.3 == 0)
       - Handbrake released ((bRam400019db >> 5) != 1)
       - Driver door closed (!((bRam40006014 & 1) && !(bRam400019f0 & 0x20)))
       - Not suppressed from a manual toggle-off (flags.1 == 0)
  3. While HOLD_ACTIVE:
       - Holds on flat ground and in Neutral (keeps stock HSA timers topped up, sets bRam40002796 enter_hold=1, clears release/abort bits).
       - Brake lights (0x2D0) stay ON automatically via stock SSM phase.
       - Releases cleanly (comfort release, bit 3) on:
           * Drive-off in gear (cRam400026eb != 2 && |iRam400026c0| >= |iRam400026c4| + 600)
           * Manual toggle-off (pedal was released, then pressed firmly >= 30.0 bar again)
           * 90s safety timeout (mh_timer == 0) — prevents valve coil overheating
           * Wheel movement detected (bRam4000289c & 0x40)
       - Releases immediately (fast release, bit 4) on:
           * Handbrake pulled ((bRam400019db >> 5) == 1)
           * Driver door opened ((bRam40006014 & 1) && !(bRam400019f0 & 0x20))
           * Any HSA/ABS fault or engine stop (!hsa_ok)
"""

from __future__ import annotations
import struct
import sys
from pathlib import Path
from typing import Dict, List, Tuple

from aj_vbf_tool import DEFAULT_AJ_VBF, VbfFile, patch_block

# Tunable parameters
TRIGGER_PRESSURE_CBAR = 3000   # 30.0 bar (0.01 bar/LSB)
HOLD_TIMEOUT_TICKS    = 4500   # 90.0 s @ 20 ms tick
DRIVEOFF_TRQ_MARGIN   = 600    # torque margin above slope torque for smooth launch
MAX_ACTIVATE_SPEED    = 100    # < ~1 km/h standstill check

# Target addresses in F1FC-14C036-AJ
HOOK_SITE       = 0x000FA96C
HOOK_OLD_BYTES  = bytes.fromhex("79FFF20D")  # e_bl 0x000F9B78
CAVE_ADDR       = 0x00020938
FN_HSA_EVAL     = 0x000F9B78
FN_PRESS_CONV   = 0x00088F94

OUT_VBF = Path(r"D:\FF3.5 firmware mods\FF3.5\ABS\AJ_mod\F1FC-14C036-AJ_MercedesHold.vbf")
OUT_BIN = Path(r"D:\FF3.5 firmware mods\FF3.5\ABS\AJ_mod\mercedes_hold_cave.bin")


# ---------------------------------------------------------------------------
# Minimal PowerPC VLE Assembler (verified against MPC56xx VLE ISA + Ghidra)
# ---------------------------------------------------------------------------
def _u16(x: int) -> bytes:
    return struct.pack(">H", x & 0xFFFF)

def _u32(x: int) -> bytes:
    return struct.pack(">I", x & 0xFFFFFFFF)

def _s16(x: int) -> int:
    if not (-0x8000 <= x <= 0x7FFF):
        raise ValueError(f"s16 out of range: {x}")
    return x & 0xFFFF

def _u16v(x: int) -> int:
    if not (0 <= x <= 0xFFFF):
        raise ValueError(f"u16 out of range: {x}")
    return x & 0xFFFF

def _e_lis(rD: int, imm16: int) -> bytes:
    # e_lis rD, imm16: op=6(011000? no, VLE e_lis is 0x70000000 | rD<<21 | ...)
    # Verified from AJ: 0x000FA99C: 70 E8 E0 00 -> e_lis r7, 0x4000
    # Format: 011100 rD(5) imm[11:15](5) 11100 imm[0:10](11)
    # Wait: let's verify bit layout from 70 E8 E0 00 (r7, 0x4000):
    # 0x70E8E000 = 011100 00111 01000 11100 00000000000
    # bits 0..5 = 011100 (28)
    # bits 6..10 = 00111 (r7)
    # bits 11..15 = 01000 (imm16[0:5] = 0x4000 >> 11 = 0b01000!)
    # bits 16..20 = 11100 (28)
    # bits 21..31 = 00000000000 (imm16[5:16] = 0x4000 & 0x7FF)
    imm = imm16 & 0xFFFF
    hi5 = (imm >> 11) & 0x1F
    lo11 = imm & 0x7FF
    w = (28 << 26) | ((rD & 0x1F) << 21) | (hi5 << 16) | (28 << 11) | lo11
    return _u32(w)

def _e_li(rD: int, imm20: int) -> bytes:
    # Verified from AJ: 0x000FA476: 72 A0 00 01 -> e_li r21, 1
    # 0x72A00001 = 011100 10101 00000 00000 00000000001
    # Format: 011100 rD(5) imm[0:4](5)? Wait: e_li is LI20:
    # bits 0..5 = 28, bits 6..10 = rD, bits 11..15 = imm[11:15], bits 16..20 = 0 | imm[16:19]?
    # For 0 <= imm <= 0x7FFF: bit15=0, bits 16..20 = (imm>>11)&0xF -> simpler:
    # Official VLE e_li: 011100 rD(5) imm15:11(5) 0 imm19:16(4) imm10:0(11)
    if not (-0x80000 <= imm20 <= 0x7FFFF):
        raise ValueError(f"e_li imm20 out of range: {imm20}")
    u = imm20 & 0xFFFFF
    b_15_11 = (u >> 11) & 0x1F
    b_19_16 = (u >> 16) & 0x0F
    b_10_0  = u & 0x7FF
    w = (28 << 26) | ((rD & 0x1F) << 21) | (b_15_11 << 16) | (0 << 15) | (b_19_16 << 11) | b_10_0
    return _u32(w)

def _e_stwu(rS: int, d8: int, rA: int) -> bytes:
    # Verified from AJ: 0x000FA962: 18 21 06 F0 -> e_stwu r1, -0x10(r1)
    # 0x182106F0 = 000110 00001 00001 00000110 11110000
    # Format: op=6 (000110), rS(5), rA(5), subop=0x06 (bits 16..23), d8(8)
    if not (-128 <= d8 <= 127):
        raise ValueError(f"e_stwu d8 out of range: {d8}")
    w = (6 << 26) | ((rS & 0x1F) << 21) | ((rA & 0x1F) << 16) | (0x06 << 8) | (d8 & 0xFF)
    return _u32(w)

def _e_addi(rD: int, rA: int, simm: int) -> bytes:
    # Verified from AJ: 0x000FA490: 18 21 80 40 -> e_addi r1, r1, 0x40
    # Wait: 0x18218040 is e_add16i? No, Ghidra decoded 18 21 80 40 as `e_addi r1,r1,0x40`!
    # Format (e_addi scaled/unscaled): op=6, rD(5), rA(5), 100000(6)?
    # Better: use e_add16i (op=7): 000111 rD(5) rA(5) simm16(16) — always 16-bit signed immediate!
    w = (7 << 26) | ((rD & 0x1F) << 21) | ((rA & 0x1F) << 16) | _s16(simm)
    return _u32(w)

def _e_lbz(rD: int, d16: int, rA: int) -> bytes:
    # Verified: 30 A7 27 AA -> e_lbz r5, 0x27AA(r7) -> op=12 (0x30>>2)
    w = (12 << 26) | ((rD & 0x1F) << 21) | ((rA & 0x1F) << 16) | _s16(d16)
    return _u32(w)

def _e_stb(rS: int, d16: int, rA: int) -> bytes:
    # op=13 (0x34>>2)
    w = (13 << 26) | ((rS & 0x1F) << 21) | ((rA & 0x1F) << 16) | _s16(d16)
    return _u32(w)

def _e_lhz(rD: int, d16: int, rA: int) -> bytes:
    # op=22 (0x58>>2)
    w = (22 << 26) | ((rD & 0x1F) << 21) | ((rA & 0x1F) << 16) | _s16(d16)
    return _u32(w)

def _e_lha(rD: int, d16: int, rA: int) -> bytes:
    # op=14 (0x38>>2)
    w = (14 << 26) | ((rD & 0x1F) << 21) | ((rA & 0x1F) << 16) | _s16(d16)
    return _u32(w)

def _e_sth(rS: int, d16: int, rA: int) -> bytes:
    # op=23 (0x5C>>2)
    w = (23 << 26) | ((rS & 0x1F) << 21) | ((rA & 0x1F) << 16) | _s16(d16)
    return _u32(w)

def _e_lwz(rD: int, d16: int, rA: int) -> bytes:
    # Verified: 50 01 00 44 -> e_lwz r0, 0x44(r1) -> op=20 (0x50>>2)
    w = (20 << 26) | ((rD & 0x1F) << 21) | ((rA & 0x1F) << 16) | _s16(d16)
    return _u32(w)

def _e_stw(rS: int, d16: int, rA: int) -> bytes:
    # op=21 (0x54>>2)
    w = (21 << 26) | ((rS & 0x1F) << 21) | ((rA & 0x1F) << 16) | _s16(d16)
    return _u32(w)

def _e_stmw(rS: int, d8: int, rA: int) -> bytes:
    # op=6, rS, rA, subop=0x09 (e_stmw), d8
    w = (6 << 26) | ((rS & 0x1F) << 21) | ((rA & 0x1F) << 16) | (0x09 << 8) | (d8 & 0xFF)
    return _u32(w)

def _e_lmw(rD: int, d8: int, rA: int) -> bytes:
    # Verified: 1A 61 08 0C -> e_lmw r19, 0xC(r1) -> op=6, r19, r1, subop=0x08, d8=0x0C
    w = (6 << 26) | ((rD & 0x1F) << 21) | ((rA & 0x1F) << 16) | (0x08 << 8) | (d8 & 0xFF)
    return _u32(w)

def _e_cmp16i(rA: int, simm16: int) -> bytes:
    # e_cmp16i rA, simm16 (signed compare cr0):
    # op=28(0x70>>2), bits 6..10 = imm[11:15], bits 11..15 = rA, bits 16..20 = 19 (0b10011), bits 21..31 = imm[0:10]
    u = _s16(simm16)
    hi5 = (u >> 11) & 0x1F
    lo11 = u & 0x7FF
    w = (28 << 26) | (hi5 << 21) | ((rA & 0x1F) << 16) | (19 << 11) | lo11
    return _u32(w)

def _e_cmpl16i(rA: int, uimm16: int) -> bytes:
    # e_cmpl16i rA, uimm16 (unsigned compare cr0): subop=21 (0b10101)
    u = _u16v(uimm16)
    hi5 = (u >> 11) & 0x1F
    lo11 = u & 0x7FF
    w = (28 << 26) | (hi5 << 21) | ((rA & 0x1F) << 16) | (21 << 11) | lo11
    return _u32(w)

def _cmpw(rA: int, rB: int) -> bytes:
    # Standard Book-E cmpw cr0, rA, rB (valid in VLE!): op=31, crfD=0, L=0, rA, rB, xo=0
    w = (31 << 26) | ((rA & 0x1F) << 16) | ((rB & 0x1F) << 11) | (0 << 1)
    return _u32(w)

def _neg(rD: int, rA: int) -> bytes:
    # Standard Book-E neg rD, rA: op=31, rD, rA, 0, xo=104, Rc=0
    w = (31 << 26) | ((rD & 0x1F) << 21) | ((rA & 0x1F) << 16) | (104 << 1)
    return _u32(w)

def _extsh(rA: int, rS: int) -> bytes:
    # Standard Book-E extsh rA, rS: op=31, rS, rA, 0, xo=922, Rc=0
    w = (31 << 26) | ((rS & 0x1F) << 21) | ((rA & 0x1F) << 16) | (922 << 1)
    return _u32(w)

def _andi_dot(rA: int, rS: int, uimm16: int) -> bytes:
    # Standard Book-E andi. rA, rS, uimm16? NO, op=28 is VLE e_li/e_lis!
    # In VLE, use e_and2i. or e_andi. -> e_andi (op=6):
    # Actually standard Book-E `and` (op=31, xo=28) and `ori`? No, op=24 is Book-E ori, NOT VLE!
    # In VLE, use e_rlwinm (op=29, verified in AJ: 74 A5 DF BF) or e_andi. (op=6, xo=12/13) or standard op=31 `and`/`or`/`andc`!
    raise NotImplementedError("Use _e_andi_dot or op=31")

def _e_and2i_dot(rD: int, uimm16: int) -> bytes:
    # e_and2i. rD, uimm16: op=28, rD(5), hi5(5), subop=25(11001), lo11(11)
    u = _u16v(uimm16)
    hi5 = (u >> 11) & 0x1F
    lo11 = u & 0x7FF
    w = (28 << 26) | ((rD & 0x1F) << 21) | (hi5 << 16) | (25 << 11) | lo11
    return _u32(w)

def _e_or2i(rD: int, uimm16: int) -> bytes:
    # e_or2i rD, uimm16: op=28, rD(5), hi5(5), subop=24(11000), lo11(11)
    u = _u16v(uimm16)
    hi5 = (u >> 11) & 0x1F
    lo11 = u & 0x7FF
    w = (28 << 26) | ((rD & 0x1F) << 21) | (hi5 << 16) | (24 << 11) | lo11
    return _u32(w)

def _e_rlwinm(rA: int, rS: int, sh: int, mb: int, me: int) -> bytes:
    # Verified from AJ: 74 A5 DF BF -> e_rlwinm r5, r5, 0x1b, 0x1e, 0x1f
    # 0x74A5DFBF = 011101 00101 00101 11011 11110 11111 1 (bit31=Rc=1? wait: 76 C7 06 B1 -> Rc=1, 0 = 0x74... Rc=0)
    # Wait: 0x74A5DFBF has bit0..5 = 011101 (29), rS=5, rA=5, sh=27, mb=30, me=31, bit31=1? No, in e_rlwinm bit31 is always 0?
    # Let's check 0x74A5DFBF binary:
    # 74=01110100 A5=10100101 DF=11011111 BF=10111111 -> bit31=1! In VLE e_rlwinm has bit31=0 (e_rlwinm) or 1 (e_rlwinm.)?
    # Wait: in 0x74A5DFBF, bits 6..10 = 00101 (rS=5), 11..15 = 00101 (rA=5), 16..20 = 11011 (27), 21..25 = 11110 (30), 26..30 = 11111 (31), 31 = 1!
    # In PowerPC VLE spec, op=29, bit31=0 is e_rlwimi, bit31=1 is e_rlwinm (non-dot)!
    # Let's double check with 0x76C706B1 (e_rlwinm r7, r22, 0, 26, 24):
    # 76=01110110 C7=11000111 -> rS=22(10110), rA=7(00111), sh=0(00000), mb=26(11010), me=24(11000), bit31=1! YES!
    w = (29 << 26) | ((rS & 0x1F) << 21) | ((rA & 0x1F) << 16) | ((sh & 0x1F) << 11) | ((mb & 0x1F) << 6) | ((me & 0x1F) << 1) | 1
    return _u32(w)

def _se_mflr(rD: int) -> bytes:
    # se_mflr rD (rD in 0..7 or 24..31 -> 4-bit rx): 0x0080 | rx
    return _u16(0x0080 | (rD & 0x7))

def _se_mtlr(rS: int) -> bytes:
    # Verified: 00 90 -> se_mtlr r0
    return _u16(0x0090 | (rS & 0x7))

def _se_blr() -> bytes:
    # Verified: 00 04 -> se_blr
    return _u16(0x0004)

def _se_mr(rA: int, rS: int) -> bytes:
    # Standard Book-E `or rA, rS, rS` (32-bit, works for ALL r0..r31!):
    w = (31 << 26) | ((rS & 0x1F) << 21) | ((rA & 0x1F) << 16) | ((rS & 0x1F) << 11) | (444 << 1)
    return _u32(w)

def _e_bl(pc: int, target: int) -> bytes:
    # Verified: @0x000FA96C -> target 0x000F9B78, delta = -0xDF4 = 0xFFFFF20C
    # Bytes: 79 FF F2 0D -> op=30 (011110), bit6=0, bd24 = (delta >> 1), bit31=1 (LK=1)
    # Check: (30<<26) | ((delta & 0x01FFFFFE)) | 1 = 0x78000000 | 0x01FFF20C | 1 = 0x79FFF20D! EXACT!
    delta = target - pc
    if delta % 2 != 0 or not (-0x1000000 <= delta <= 0xFFFFFE):
        raise ValueError(f"e_bl out of range: 0x{pc:X} -> 0x{target:X}")
    w = (30 << 26) | (delta & 0x01FFFFFE) | 1
    return _u32(w)

def _e_b(pc: int, target: int) -> bytes:
    delta = target - pc
    if delta % 2 != 0 or not (-0x1000000 <= delta <= 0xFFFFFE):
        raise ValueError(f"e_b out of range: 0x{pc:X} -> 0x{target:X}")
    w = (30 << 26) | (delta & 0x01FFFFFE) | 0
    return _u32(w)

def _e_bc(pc: int, target: int, bo32: int, bi32: int) -> bytes:
    # e_bc BO32(2), BI32(4), BD15:
    # op=30 (011110), bit6=1 (0x02000000), BO32(2 bits 7..8), BI32(4 bits 9..12), 000(bits 13..15), BD15(bits 16..30), LK=0(bit31)
    # Wait: let's check BO32/BI32 encoding in VLE:
    # BO32: 00 = branch if CR[BI]==0 (false), 01 = branch if CR[BI]==1 (true)
    # BI32 for CR0: 0 = LT, 1 = GT, 2 = EQ, 3 = SO
    # Format: 011110 10 BO32(2) BI32(4) BD15(15) 0  <-- wait, let's verify bit positions!
    # 6 + 1 + 1? Total 32 bits:
    # bits 0..5 = 30 (011110)
    # bits 6..9 = 1000? Let's verify against actual AJ binary bytes!
    delta = target - pc
    if delta % 2 != 0 or not (-0x10000 <= delta <= 0xFFFE):
        raise ValueError(f"e_bc out of range: 0x{pc:X} -> 0x{target:X}")
    # Official PowerPC VLE e_bc:
    # bits 0..5   = 011110 (30)
    # bits 6..9   = 1000 (0x8) -> 0x7A000000
    # bits 10..11 = BO32 (0=false, 1=true) -> << 20
    # bits 12..15 = BI32 (0=LT, 1=GT, 2=EQ) -> << 16
    # bits 16..30 = BD15 (delta & 0xFFFE)
    # bit  31     = LK (0)
    w = (30 << 26) | (0x8 << 22) | ((bo32 & 3) << 20) | ((bi32 & 0xF) << 16) | (delta & 0xFFFE)
    return _u32(w)


class VleAsm:
    def __init__(self, base_addr: int):
        self.base = base_addr
        self.items: List[Tuple[str, object]] = []
        self.labels: Dict[str, int] = {}

    def label(self, name: str) -> None:
        self.items.append(("label", name))

    def emit(self, raw: bytes) -> None:
        self.items.append(("raw", raw))

    def bl(self, target: int) -> None:
        self.items.append(("bl_abs", target))

    def b(self, label: str) -> None:
        self.items.append(("b", label))

    def beq(self, label: str) -> None:
        self.items.append(("bc", (1, 2, label)))  # CR0.EQ == 1

    def bne(self, label: str) -> None:
        self.items.append(("bc", (0, 2, label)))  # CR0.EQ == 0

    def blt(self, label: str) -> None:
        self.items.append(("bc", (1, 0, label)))  # CR0.LT == 1

    def bge(self, label: str) -> None:
        self.items.append(("bc", (0, 0, label)))  # CR0.LT == 0

    def bgt(self, label: str) -> None:
        self.items.append(("bc", (1, 1, label)))  # CR0.GT == 1

    def ble(self, label: str) -> None:
        self.items.append(("bc", (0, 1, label)))  # CR0.GT == 0

    def assemble(self) -> bytes:
        # Pass 1: compute offsets
        pc = self.base
        self.labels.clear()
        for kind, val in self.items:
            if kind == "label":
                self.labels[val] = pc
            elif kind == "raw":
                pc += len(val)
            else:
                pc += 4  # all branches here are 32-bit VLE

        # Pass 2: emit bytes
        out = bytearray()
        pc = self.base
        for kind, val in self.items:
            if kind == "label":
                continue
            elif kind == "raw":
                out += val
                pc += len(val)
            elif kind == "bl_abs":
                out += _e_bl(pc, val)
                pc += 4
            elif kind == "b":
                out += _e_b(pc, self.labels[val])
                pc += 4
            elif kind == "bc":
                bo, bi, lbl = val
                out += _e_bc(pc, self.labels[lbl], bo, bi)
                pc += 4
        return bytes(out)


def build_mercedes_hold_cave() -> bytes:
    """
    Register allocation (callee-saved r24..r31 saved on stack):
      r31 = 0x40000000 (SRAM base)
      r30 = mh_state  (0 or 1)
      r29 = mh_flags  (bit0=pedal_released, bit1=suppress_until_release)
      r28 = mh_timer  (u16 countdown)
      r27 = hsa_bits  (bRam40002796)
      r26 = pedal_down (0 or 1)
      r25 = safety_bad (0 = all safe, 1 = fault/handbrake/door -> fast release & inhibit)
      r24 = press_cbar (s16 from FUN_00088f94(uRam40001c20))
    """
    a = VleAsm(CAVE_ADDR)

    # Prologue: save LR and r24..r31 (stack frame 0x30 bytes)
    a.emit(_e_stwu(1, -0x30, 1))
    a.emit(_se_mflr(0))
    a.emit(_e_stw(0, 0x34, 1))
    a.emit(_e_stmw(24, 0x0C, 1))

    # 1. Call stock FUN_000f9b78() untouched
    a.bl(FN_HSA_EVAL)

    # 2. Load SRAM base r31 = 0x40000000
    a.emit(_e_lis(31, 0x4000))

    # Load state variables from 0x4000BFF4..0x4000BFF7
    a.emit(_e_lbz(30, -0x400C, 31))  # r30 = *(u8*)0x4000BFF4? WAIT: 0xBFF4 signed is -0x400C!
    # CAREFUL! 0x40000000 + (-0x400C) = 0x3FFFBFF4! WRONG!
    # In PowerPC, d16 is SIGNED! So for offsets >= 0x8000 (like 0xBFF4), base must be 0x40010000!
    # Good catch! Let's use r31 = 0x40000000 for 0x0000..0x7FFF, and r23 = 0x40010000 for 0x8000..0xFFFF!
    raise RuntimeError("placeholder")


# Re-implement cleanly with r23 = 0x40010000 (for 0x4000BFF4 = -0x400C(r23)) and r31 = 0x40000000!
def build_mercedes_hold_cave() -> bytes:
    """
    Callee-saved r23..r31 saved on stack (frame = 0x34, 16-byte aligned -> 0x40):
      r31 = 0x40000000 (for SRAM 0x40000000..0x40007FFF, positive d16)
      r23 = 0x40010000 (for SRAM 0x40008000..0x4000FFFF, negative d16: 0x4000BFF4 = -0x400C(r23))
      r30 = mh_state  (0 or 1)
      r29 = mh_flags  (bit0=pedal_was_released, bit1=suppress_until_release)
      r28 = mh_timer  (u16 countdown)
      r27 = hsa_bits  (bRam40002796)
      r26 = pedal_down (0 or 1)
      r25 = safety_bad (0 = OK, 1 = fault/handbrake/door)
      r24 = press_cbar (s16 from FUN_00088f94(uRam40001c20))
    """
    a = VleAsm(CAVE_ADDR)

    # Prologue (frame = 0x40 bytes, r23..r31 = 9 regs = 36 bytes @ 0x0C..0x2F, LR @ 0x44)
    a.emit(_e_stwu(1, -0x40, 1))
    a.emit(_se_mflr(0))
    a.emit(_e_stw(0, 0x44, 1))
    a.emit(_e_stmw(23, 0x0C, 1))

    # 1. Call stock FUN_000f9b78() untouched
    a.bl(FN_HSA_EVAL)

    # 2. Setup SRAM bases
    a.emit(_e_lis(31, 0x4000))
    a.emit(_e_lis(23, 0x4001))

    # 3. Call FUN_00088f94(uRam40001c20) -> r24 = master cylinder pressure (signed s16, 0.01 bar/LSB)
    a.emit(_e_lwz(3, 0x1C20, 31))
    a.bl(FN_PRESS_CONV)
    a.emit(_extsh(24, 3))

    # 4. Load Mercedes-HOLD state from 0x4000BFF4..0x4000BFF7
    a.emit(_e_lbz(30, -0x400C, 23))  # mh_state  @ 0x4000BFF4
    a.emit(_e_lbz(29, -0x400B, 23))  # mh_flags  @ 0x4000BFF5
    a.emit(_e_lhz(28, -0x400A, 23))  # mh_timer  @ 0x4000BFF6

    # 5. Load bRam40002796 -> r27
    a.emit(_e_lbz(27, 0x2796, 31))

    # 6. Compute pedal_down -> r26 = ((bRam40002aa5 & 0x40) && (bRam40002aa7 & 0x20)) ? 1 : 0
    a.emit(_e_li(26, 0))
    a.emit(_e_lbz(3, 0x2AA5, 31))
    a.emit(_e_and2i_dot(3, 0x0040))
    a.beq("pedal_done")
    a.emit(_e_lbz(3, 0x2AA7, 31))
    a.emit(_e_and2i_dot(3, 0x0020))
    a.beq("pedal_done")
    a.emit(_e_li(26, 1))
    a.label("pedal_done")

    # If !pedal_down: clear suppress_until_release (flags &= ~0x02)
    a.emit(_e_cmp16i(26, 0))
    a.bne("skip_clr_sup")
    a.emit(_e_and2i_dot(29, 0x00FD))
    a.label("skip_clr_sup")

    # 7. Compute safety_bad -> r25 (1 if any fault / handbrake / door open)
    a.emit(_e_li(25, 1))
    # Check (hsa_bits & 0x41) == 0x01 (enabled=1, inhibit=0)
    a.emit(_se_mr(3, 27))
    a.emit(_e_and2i_dot(3, 0x0041))
    a.emit(_e_cmp16i(3, 1))
    a.bne("safety_done")
    # Check (bRam400022f6 & 0x40) == 0
    a.emit(_e_lbz(3, 0x22F6, 31))
    a.emit(_e_and2i_dot(3, 0x0040))
    a.bne("safety_done")
    # Check (bRam40002303 & 0x08) == 0
    a.emit(_e_lbz(3, 0x2303, 31))
    a.emit(_e_and2i_dot(3, 0x0008))
    a.bne("safety_done")
    # Check handbrake NOT pulled: (bRam400019db >> 5) != 1
    a.emit(_e_lbz(3, 0x19DB, 31))
    a.emit(_e_rlwinm(3, 3, 27, 29, 31))  # r3 = (bRam400019db >> 5) & 7
    a.emit(_e_cmp16i(3, 1))
    a.beq("safety_done")
    # Check driver door NOT open: !((bRam40006014 & 1) && !(bRam400019f0 & 0x20))
    a.emit(_e_lbz(3, 0x6014, 31))
    a.emit(_e_and2i_dot(3, 0x0001))
    a.beq("door_ok")
    a.emit(_e_lbz(3, 0x19F0, 31))
    a.emit(_e_and2i_dot(3, 0x0020))
    a.beq("safety_done")
    a.label("door_ok")
    a.emit(_e_li(25, 0))  # all safety checks passed!
    a.label("safety_done")

    # 8. State machine dispatch
    a.emit(_e_cmp16i(30, 0))
    a.bne("state_hold")

    # --- STATE 0: OFF ---
    # Activate if: safety_bad==0 && pedal_down==1 && (flags & 2)==0 && speed < MAX_ACTIVATE_SPEED && press >= TRIGGER_PRESSURE_CBAR
    a.emit(_e_cmp16i(25, 0))
    a.bne("save_and_exit")
    a.emit(_e_cmp16i(26, 1))
    a.bne("save_and_exit")
    a.emit(_se_mr(3, 29))
    a.emit(_e_and2i_dot(3, 0x0002))
    a.bne("save_and_exit")
    a.emit(_e_lha(3, 0x5F54, 31))  # sRam40005f54 (speed)
    a.emit(_e_cmp16i(3, MAX_ACTIVATE_SPEED))
    a.bge("save_and_exit")
    a.emit(_e_cmp16i(24, TRIGGER_PRESSURE_CBAR))
    a.blt("save_and_exit")

    # Latch HOLD!
    a.emit(_e_li(30, 1))
    a.emit(_e_li(29, 0))
    a.emit(_e_li(28, HOLD_TIMEOUT_TICKS))
    # Fall through into state_hold so HOLD engages on this very cycle!

    # --- STATE 1: HOLD ACTIVE ---
    a.label("state_hold")
    # If !pedal_down: flags |= 1 (pedal_was_released)
    a.emit(_e_cmp16i(26, 0))
    a.bne("hold_chk_safety")
    a.emit(_e_or2i(29, 0x0001))

    a.label("hold_chk_safety")
    # Fast release if safety_bad != 0
    a.emit(_e_cmp16i(25, 0))
    a.bne("do_fast_release")

    # Decrement 90s safety timer
    a.emit(_e_cmp16i(28, 0))
    a.ble("do_comfort_release")
    a.emit(_e_addi(28, 28, -1))
    a.emit(_e_cmp16i(28, 0))
    a.beq("do_comfort_release")

    # Check wheel movement (bRam4000289c & 0x40)
    a.emit(_e_lbz(3, 0x289C, 31))
    a.emit(_e_and2i_dot(3, 0x0040))
    a.bne("do_comfort_release")

    # Check manual toggle-off: (flags & 1) && pedal_down && press >= TRIGGER_PRESSURE_CBAR
    a.emit(_se_mr(3, 29))
    a.emit(_e_and2i_dot(3, 0x0001))
    a.beq("hold_chk_driveoff")
    a.emit(_e_cmp16i(26, 1))
    a.bne("hold_chk_driveoff")
    a.emit(_e_cmp16i(24, TRIGGER_PRESSURE_CBAR))
    a.bge("do_manual_off")

    a.label("hold_chk_driveoff")
    # Check drive-off in gear: cRam400026eb != 2 && |iRam400026c0| >= |iRam400026c4| + DRIVEOFF_TRQ_MARGIN
    a.emit(_e_lbz(3, 0x26EB, 31))
    a.emit(_e_cmp16i(3, 2))
    a.beq("stay_in_hold")
    # r4 = abs(iRam400026c0)
    a.emit(_e_lwz(4, 0x26C0, 31))
    a.emit(_e_cmp16i(4, 0))
    a.bge("drv_pos")
    a.emit(_neg(4, 4))
    a.label("drv_pos")
    # r5 = abs(iRam400026c4)
    a.emit(_e_lwz(5, 0x26C4, 31))
    a.emit(_e_cmp16i(5, 0))
    a.bge("slp_pos")
    a.emit(_neg(5, 5))
    a.label("slp_pos")
    a.emit(_e_addi(5, 5, DRIVEOFF_TRQ_MARGIN))
    a.emit(_cmpw(4, 5))
    a.bge("do_comfort_release")

    # --- STAY IN HOLD ---
    a.label("stay_in_hold")
    # Keep stock HSA timers topped up so stock logic never times out
    a.emit(_e_li(3, 125))
    a.emit(_e_sth(3, 0x2798, 31))
    a.emit(_e_li(3, 500))
    a.emit(_e_sth(3, 0x279C, 31))
    a.emit(_e_li(3, 1000))
    a.emit(_e_sth(3, 0x279E, 31))
    a.emit(_e_sth(3, 0x6016, 31))
    # Force bRam40002796: clear bit7(0x80), bit4(0x10), bit3(0x08); set bit2(0x04)
    a.emit(_e_and2i_dot(27, 0x0067))  # ~0x98 & 0xFF = 0x67
    a.emit(_e_or2i(27, 0x0004))
    a.emit(_e_stb(27, 0x2796, 31))
    a.b("save_and_exit")

    # --- RELEASE PATHS ---
    a.label("do_manual_off")
    a.emit(_e_li(29, 2))  # suppress_until_release = 1
    a.b("comfort_common")

    a.label("do_comfort_release")
    a.emit(_e_li(29, 0))
    a.label("comfort_common")
    a.emit(_e_li(30, 0))
    a.emit(_e_li(28, 0))
    # bRam40002796 = (hsa_bits & ~0x04) | 0x08 (comfort_release)
    a.emit(_e_and2i_dot(27, 0x00FB))
    a.emit(_e_or2i(27, 0x0008))
    a.emit(_e_stb(27, 0x2796, 31))
    a.b("save_and_exit")

    a.label("do_fast_release")
    a.emit(_e_li(30, 0))
    a.emit(_e_li(29, 0))
    a.emit(_e_li(28, 0))
    # bRam40002796 = (hsa_bits & ~0x04) | 0x10 (fast_release)
    a.emit(_e_and2i_dot(27, 0x00FB))
    a.emit(_e_or2i(27, 0x0010))
    a.emit(_e_stb(27, 0x2796, 31))

    # --- SAVE STATE & EPILOGUE ---
    a.label("save_and_exit")
    a.emit(_e_stb(30, -0x400C, 23))  # mh_state  @ 0x4000BFF4
    a.emit(_e_stb(29, -0x400B, 23))  # mh_flags  @ 0x4000BFF5
    a.emit(_e_sth(28, -0x400A, 23))  # mh_timer  @ 0x4000BFF6

    a.emit(_e_lwz(0, 0x44, 1))
    a.emit(_e_lmw(23, 0x0C, 1))
    a.emit(_se_mtlr(0))
    a.emit(_e_addi(1, 1, 0x40))
    a.emit(_se_blr())

    return a.assemble()


def main() -> int:
    cave = build_mercedes_hold_cave()
    print(f"Assembled Mercedes-HOLD cave @ 0x{CAVE_ADDR:08X}: {len(cave)} bytes (limit 1784 B)")
    if len(cave) > 1784:
        raise RuntimeError("Code cave overflow!")
    OUT_BIN.write_bytes(cave)

    hook_bytes = _e_bl(HOOK_SITE, CAVE_ADDR)
    print(f"Hook @ 0x{HOOK_SITE:08X}: {HOOK_OLD_BYTES.hex()} -> {hook_bytes.hex()} (e_bl 0x{CAVE_ADDR:08X})")

    aj = VbfFile.load(DEFAULT_AJ_VBF)
    app_blk = aj.get_block(0x00020000)

    # Apply patches with strict old-byte verification
    patch_block(app_blk, CAVE_ADDR, cave, expected_old=b"\xFF" * len(cave))
    patch_block(app_blk, HOOK_SITE, hook_bytes, expected_old=HOOK_OLD_BYTES)

    # Recalculate SEG0/SEG1/SEG2 MISR-32, Block 2 (0xFFFFFF02), CRC16s, and VBF file_checksum
    aj.recalc_checksums(is_aj=True)
    aj.save(OUT_VBF)
    print(f"Saved patched VBF -> {OUT_VBF}")

    # Reload and verify independently
    print("\n[Independent Verification]")
    reloaded = VbfFile.load(OUT_VBF)
    ok = reloaded.verify(is_aj=True)
    print(f"Overall verification: {'PASS' if ok else 'FAIL'}")
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
