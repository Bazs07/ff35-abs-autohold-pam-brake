#!/usr/bin/env python3
"""
Build Ford Kuga Mk2.5 ABS PAM 0x3AB Emergency Brake Firmware Pair (ONLY PAM auto-brake, NO Mercedes-HOLD):
  1. GV61-14C381-CE_PAM3AB.vbf:
       - Reassigns unused RX MB[44] @ 0x00011C98 from 0x683 (0x9A0C0000) -> 0x3AB (0x8EAC0000)
         (Volcano shadow RAM @ 0x0800BD9A..0x0800BDA1 from CE descriptor 0x126B0; factory CVM 0x269 & CCM 0x1A8 untouched!)
       - Recalculates MISR-32 @ 0x00013FFC + TMS570 ECC @ 0xF0402000 + VBF CRCs.
  2. GV61-14C036-FA-gate04-acclow0-accssm-PAM3AB.vbf:
       - Built directly on top of friend's GV61-14C036-FA-gate04-acclow0-accssm.vbf (all existing mods preserved!)
       - Hook @ 0x00159F24: `bl 0x10e042` (f7 b4 f8 8d) -> `bl 0x100e5c`
       - Code cave @ 0x00100E5C (inside verified 288 B 0-ref dead function 0x100E5C..0x100F7C;
         0 BL, 0 B.W, 0 Bcc.W, 0 32-bit ptrs, 0 MOVW/MOVT, 0 local branches):
           1. Calls original `bl 0x10e042` (factory CMbB/ACS 0x1A output untouched).
           2. Reads 0x3AB frame from Volcano shadow RAM 0x0800BD9A..0x0800BDA1 (CE descriptor 0x126B0).
           3. Validates B0 == 0xA5 (LIVE; ignores 0x5A LOG), 8-bit complement checksum == 0xFF,
              4-bit rolling alive counter (state @ 0x0800BF16..0x0800BF17, 10-tick timeout),
              BrakeReqActive (B1 & 1), hard speed gate |*(s16*)0x08007642| <= 1000 (10.0 km/h),
              handbrake released ((*(u8*)0x0800BD96 & 0x40) == 0, 0x0C8 byte 3 bit 6),
              decel_raw in 20..160 (clipped to 160).
           4. Computes target_press_0p01bar = decel_raw * 50 (6000 = 60.0 bar at raw=120 -> ~5.3-6.6 m/s^2,
              max 8000 = 80.0 bar at raw=160), converts to brake torque via native `bl 0x127644`
              (real vehicle gain K=5434..6870 @ 0x08007338), and calls native CMbB/ACS arbitration:
                - 0x14B0A2(0x1A, 2, target_press, 0xFFFFFFFF)
                - 0x15B3F2(0, 0x1A, 0x0F)
                - 0x15B3F2(1, 0x1A, 0x0F)
       - Recalculates SEG2 TMS570 DATA_TRACE MCRC-64 @ 0x0015D1EC, TMS570 ECC @ 0xF0404000,
         Block 4 (0xFFFFFF02) LE CRC32, block CRC-16s, and VBF file_checksum.
"""

from __future__ import annotations
import struct
import sys
from pathlib import Path
from typing import Dict, List, Tuple

from capstone import Cs, CS_ARCH_ARM, CS_MODE_THUMB, CS_MODE_BIG_ENDIAN

sys.path.insert(0, r"D:\FF3.5 firmware mods\FF3.5\ABS\AJ_mod")
from aj_vbf_tool import VbfFile, patch_block
from kuga_vbf_tool import (
    DEFAULT_KUGA_CE,
    DEFAULT_KUGA_FA_MOD,
    recalc_kuga_ce,
    recalc_kuga_fa,
    verify_kuga_ce,
    verify_kuga_fa,
)

OUT_DIR     = Path(r"D:\FF3.5 firmware mods\FF3.5\ABS\kuga 2\PAM3AB_mod")
OUT_CE_VBF  = OUT_DIR / "GV61-14C381-CE_PAM3AB.vbf"
OUT_FA_VBF  = OUT_DIR / "GV61-14C036-FA-gate04-acclow0-accssm-PAM3AB.vbf"
OUT_CAVE    = OUT_DIR / "kuga_pam3ab_cave.bin"

CE_MB44_ADDR = 0x00011C98
CE_MB44_OLD  = struct.pack(">I", 0x80000000 | (0x683 << 18))  # 0x9A0C0000
CE_MB44_NEW  = struct.pack(">I", 0x80000000 | (0x3AB << 18))  # 0x8EAC0000

FA_HOOK_SITE = 0x00159F24
FA_HOOK_OLD  = bytes.fromhex("f7b4f88d")  # bl 0x10e042
FA_CAVE_ADDR = 0x00100E5C
FA_CAVE_MAX  = 288                        # 0x100E5C..0x100F7C (0-ref dead function: 0 BL/B.W/Bcc.W/ptr/MOVW+MOVT/br)

FN_ORIG_ACS  = 0x0010E042
FN_DECEL2BAR = 0x00127644
FN_ARB_PRESS = 0x0014B0A2
FN_AXLE_MODE = 0x0015B3F2


# ---------------------------------------------------------------------------
# Minimal ARM Thumb-2 Big-Endian Assembler (verified via Capstone BE Thumb-2)
# ---------------------------------------------------------------------------
def _t16(h: int) -> bytes:
    return struct.pack(">H", h & 0xFFFF)

def _t32(h1: int, h2: int) -> bytes:
    return struct.pack(">HH", h1 & 0xFFFF, h2 & 0xFFFF)

def _movw(rd: int, imm16: int) -> bytes:
    imm4 = (imm16 >> 12) & 0xF
    i    = (imm16 >> 11) & 1
    imm3 = (imm16 >> 8) & 7
    imm8 = imm16 & 0xFF
    h1 = 0xF240 | (i << 10) | imm4
    h2 = (imm3 << 12) | ((rd & 0xF) << 8) | imm8
    return _t32(h1, h2)

def _movt(rd: int, imm16: int) -> bytes:
    imm4 = (imm16 >> 12) & 0xF
    i    = (imm16 >> 11) & 1
    imm3 = (imm16 >> 8) & 7
    imm8 = imm16 & 0xFF
    h1 = 0xF2C0 | (i << 10) | imm4
    h2 = (imm3 << 12) | ((rd & 0xF) << 8) | imm8
    return _t32(h1, h2)

def _bl(pc: int, target: int) -> bytes:
    delta = target - (pc + 4)
    if delta % 2 != 0 or not (-0x1000000 <= delta <= 0xFFFFFE):
        raise ValueError(f"BL out of range: 0x{pc:X} -> 0x{target:X}")
    S  = (delta >> 24) & 1
    I1 = (delta >> 23) & 1
    I2 = (delta >> 22) & 1
    J1 = 1 ^ (I1 ^ S)
    J2 = 1 ^ (I2 ^ S)
    imm10 = (delta >> 12) & 0x3FF
    imm11 = (delta >> 1) & 0x7FF
    h1 = 0xF000 | (S << 10) | imm10
    h2 = 0xD000 | (J1 << 13) | (J2 << 11) | imm11
    return _t32(h1, h2)

def _b_cond16(pc: int, target: int, cond: int) -> bytes:
    delta = target - (pc + 4)
    if delta % 2 != 0 or not (-256 <= delta <= 254):
        raise ValueError(f"Bcc16 out of range: 0x{pc:X} -> 0x{target:X} (delta={delta})")
    return _t16(0xD000 | ((cond & 0xF) << 8) | ((delta >> 1) & 0xFF))

def _b16(pc: int, target: int) -> bytes:
    delta = target - (pc + 4)
    if delta % 2 != 0 or not (-2048 <= delta <= 2046):
        raise ValueError(f"B16 out of range: 0x{pc:X} -> 0x{target:X}")
    return _t16(0xE000 | ((delta >> 1) & 0x7FF))


class Thumb2Asm:
    def __init__(self, base_addr: int):
        self.base = base_addr
        self.items: List[Tuple[str, object]] = []
        self.labels: Dict[str, int] = {}

    def label(self, name: str) -> None:
        self.items.append(("label", name))

    def raw(self, b: bytes) -> None:
        self.items.append(("raw", b))

    def bl(self, target: int) -> None:
        self.items.append(("bl", target))

    def b(self, lbl: str) -> None:
        self.items.append(("b", lbl))

    def bcc(self, cond: int, lbl: str) -> None:
        self.items.append(("bcc", (cond, lbl)))

    # Condition codes: EQ=0, NE=1, CS/HS=2, CC/LO=3, MI=4, PL=5, GE=10, LT=11, GT=12, LE=13
    def beq(self, l: str): self.bcc(0, l)
    def bne(self, l: str): self.bcc(1, l)
    def bge(self, l: str): self.bcc(10, l)
    def blt(self, l: str): self.bcc(11, l)
    def bgt(self, l: str): self.bcc(12, l)
    def ble(self, l: str): self.bcc(13, l)

    def mov32(self, rd: int, val: int) -> None:
        self.raw(_movw(rd, val & 0xFFFF))
        self.raw(_movt(rd, (val >> 16) & 0xFFFF))

    def assemble(self) -> bytes:
        pc = self.base
        self.labels.clear()
        for kind, val in self.items:
            if kind == "label":
                self.labels[val] = pc
            elif kind == "raw":
                pc += len(val)
            elif kind == "bl":
                pc += 4
            elif kind in ("b", "bcc"):
                pc += 2

        out = bytearray()
        pc = self.base
        for kind, val in self.items:
            if kind == "label":
                continue
            elif kind == "raw":
                out += val
                pc += len(val)
            elif kind == "bl":
                out += _bl(pc, val)
                pc += 4
            elif kind == "b":
                out += _b16(pc, self.labels[val])
                pc += 2
            elif kind == "bcc":
                cond, lbl = val
                out += _b_cond16(pc, self.labels[lbl], cond)
                pc += 2
        return bytes(out)


def build_kuga_pam3ab_cave() -> bytes:
    """
    Kuga Mk2.5 PAM 0x3AB emergency brake hook @ 0x00100E5C (ARM Thumb-2 BE).
    Registers used: r4..r7 saved on stack.
      r4 = 0x0800BD9A (Volcano MB[44] 0x3AB shadow RAM base from CE descriptor 0x126B0)
      r5 = B1 (flags + alive)
      r6 = B2 (decel_raw)
      r7 = 0x0800BF16 (scratch SRAM strictly outside Volcano 0x0800BC40..0x0800BF14 & below FA 0x0800BF34)
    """
    a = Thumb2Asm(FA_CAVE_ADDR)

    # push {r4, r5, r6, r7, lr}  -> 0xB5F0
    a.raw(_t16(0xB5F0))

    # 1. Call original CMbB/ACS 0x1A handler untouched!
    a.bl(FN_ORIG_ACS)

    # 2. Load shadow RAM base r4 = 0x0800BD9A (CE MB[44] descriptor 0x126B0)
    a.mov32(4, 0x0800BD9A)

    # B0 = [r4, #0]; cmp r0, #0xA5; bne exit
    a.raw(_t16(0x7820))  # ldrb r0, [r4, #0]
    a.raw(_t16(0x28A5))  # cmp r0, #0xA5
    a.bne("exit")

    # 3. Checksum: sum(B0..B7) & 0xFF == 0xFF
    a.raw(_t16(0x7865))  # ldrb r5, [r4, #1] (B1)
    a.raw(_t16(0x78A6))  # ldrb r6, [r4, #2] (B2)
    a.raw(_t16(0x1940))  # adds r0, r0, r5
    a.raw(_t16(0x1980))  # adds r0, r0, r6
    a.raw(_t16(0x78E1))  # ldrb r1, [r4, #3] (B3)
    a.raw(_t16(0x1840))  # adds r0, r0, r1
    a.raw(_t16(0x7921))  # ldrb r1, [r4, #4] (B4)
    a.raw(_t16(0x1840))  # adds r0, r0, r1
    a.raw(_t16(0x7961))  # ldrb r1, [r4, #5] (B5)
    a.raw(_t16(0x1840))  # adds r0, r0, r1
    a.raw(_t16(0x79A1))  # ldrb r1, [r4, #6] (B6)
    a.raw(_t16(0x1840))  # adds r0, r0, r1
    a.raw(_t16(0x79E1))  # ldrb r1, [r4, #7] (B7)
    a.raw(_t16(0x1840))  # adds r0, r0, r1
    a.raw(_t16(0xB2C0))  # uxtb r0, r0
    a.raw(_t16(0x28FF))  # cmp r0, #0xFF
    a.bne("exit")

    # 4. Alive counter check @ 0x0800BF16 (r7): [0]=last_alive, [1]=stale_ticks
    a.mov32(7, 0x0800BF16)
    a.raw(_t16(0x0928))  # lsrs r0, r5, #4   (r0 = alive 0..15)
    a.raw(_t16(0x7839))  # ldrb r1, [r7, #0] (last_alive)
    a.raw(_t16(0x787A))  # ldrb r2, [r7, #1] (stale_ticks)
    a.raw(_t16(0x4288))  # cmp r0, r1
    a.beq("same_alive")
    a.raw(_t16(0x7038))  # strb r0, [r7, #0]
    a.raw(_t16(0x2200))  # movs r2, #0
    a.b("save_stale")

    a.label("same_alive")
    a.raw(_t16(0x2A14))  # cmp r2, #20
    a.bge("save_stale")
    a.raw(_t16(0x3201))  # adds r2, #1

    a.label("save_stale")
    a.raw(_t16(0x707A))  # strb r2, [r7, #1]
    a.raw(_t16(0x2A0A))  # cmp r2, #10 (200 ms timeout)
    a.bge("exit")

    # 5. BrakeReqActive bit: (B1 & 1) != 0
    a.raw(_t16(0x2001))  # movs r0, #1
    a.raw(_t16(0x4228))  # tst r0, r5
    a.beq("exit")

    # 6. HARD SPEED CAP: |*(s16*)0x08007642| <= 1000 (10.0 km/h forward & reverse!)
    a.mov32(0, 0x08007642)
    a.raw(_t32(0xF9B0, 0x0000))  # ldrsh.w r0, [r0, #0]
    a.raw(_t16(0x2800))          # cmp r0, #0
    a.bge("spd_pos")
    a.raw(_t16(0x4240))          # rsbs r0, r0, #0 (neg)
    a.label("spd_pos")
    a.raw(_movw(1, 1000))        # movw r1, #1000
    a.raw(_t16(0x4288))          # cmp r0, r1
    a.bgt("exit")

    # 7. Handbrake NOT pulled: (*(u8*)0x0800BD96 & 0x40) == 0 (0x0C8 byte 3 bit 6 = [r4, #-4]!)
    # Check offset: 0x0800BD96 - 0x0800BD9A = -4 -> ldrb.w r0, [r4, #-4] (F814 0C04)
    a.raw(_t32(0xF814, 0x0C04))  # ldrb.w r0, [r4, #-4]
    a.raw(_t16(0x2140))          # movs r1, #0x40
    a.raw(_t16(0x4208))          # tst r0, r1
    a.bne("exit")

    # 8. DecelRaw bounds: 20 <= r6 <= 160 (clipped to 160)
    a.raw(_t16(0x2E14))          # cmp r6, #20
    a.blt("exit")
    a.raw(_t16(0x2EA0))          # cmp r6, #160
    a.ble("decel_ok")
    a.raw(_t16(0x26A0))          # movs r6, #160
    a.label("decel_ok")

    # Convert target pressure in 0.01 bar (r0 = r6 * 50) -> brake torque via native 0x127644!
    # raw=120 -> 6000 (60.0 bar -> ~5.3-6.6 m/s^2 with real K=5434..6870); max raw=160 -> 8000 (80.0 bar)
    a.raw(_t16(0x2032))          # movs r0, #50
    a.raw(_t16(0x4370))          # muls r0, r6, r0
    a.bl(FN_DECEL2BAR)           # r0 = calibrated positive brake torque for 0x14B0A2
    a.raw(_t16(0x2800))          # cmp r0, #0
    a.ble("exit")
    a.raw(_t16(0x4602))          # mov r2, r0

    # 9. Call native CMbB/ACS 0x1A pressure arbitration + axle valve modes!
    a.raw(_t32(0xF04F, 0x33FF))  # mov.w r3, #0xFFFFFFFF
    a.raw(_t16(0x2102))          # movs r1, #2
    a.raw(_t16(0x201A))          # movs r0, #0x1A
    a.bl(FN_ARB_PRESS)

    a.raw(_t16(0x220F))          # movs r2, #0x0F
    a.raw(_t16(0x211A))          # movs r1, #0x1A
    a.raw(_t16(0x2000))          # movs r0, #0 (front axle)
    a.bl(FN_AXLE_MODE)

    a.raw(_t16(0x220F))          # movs r2, #0x0F
    a.raw(_t16(0x211A))          # movs r1, #0x1A
    a.raw(_t16(0x2001))          # movs r0, #1 (rear axle)
    a.bl(FN_AXLE_MODE)

    a.label("exit")
    # pop {r4, r5, r6, r7, pc} -> 0xBDF0
    a.raw(_t16(0xBDF0))

    return a.assemble()


def verify_disasm(code: bytes) -> None:
    md = Cs(CS_ARCH_ARM, CS_MODE_THUMB | CS_MODE_BIG_ENDIAN)
    decoded = 0
    print(f"=== Kuga ARM Thumb-2 BE Disassembly @ 0x{FA_CAVE_ADDR:06X} ({len(code)} B / {FA_CAVE_MAX} B limit) ===")
    for ins in md.disasm(code, FA_CAVE_ADDR):
        print(f"  0x{ins.address:06X}: {ins.bytes.hex():10s} {ins.mnemonic} {ins.op_str}")
        decoded += len(ins.bytes)
    if decoded != len(code):
        raise RuntimeError(f"Thumb-2 disassembly incomplete: {decoded}/{len(code)} B")
    print(f"Disassembly check: 100% ({decoded}/{len(code)} bytes decoded cleanly)")


def main() -> int:
    OUT_DIR.mkdir(parents=True, exist_ok=True)

    # 1. Build Kuga CE SIGCFG (MB[44] 0x683 -> 0x3AB)
    print("=== 1. Building GV61-14C381-CE_PAM3AB.vbf ===")
    ce = VbfFile.load(DEFAULT_KUGA_CE)
    patch_block(ce.blocks[0], CE_MB44_ADDR, CE_MB44_NEW, expected_old=CE_MB44_OLD)
    recalc_kuga_ce(ce, [(CE_MB44_ADDR, 4)])
    ce.save(OUT_CE_VBF)
    ok_ce = verify_kuga_ce(VbfFile.load(OUT_CE_VBF))

    # 2. Build Kuga FA EXE on top of friend's gate04-acclow0-accssm
    print("\n=== 2. Building GV61-14C036-FA-gate04-acclow0-accssm-PAM3AB.vbf ===")
    cave = build_kuga_pam3ab_cave()
    if len(cave) > FA_CAVE_MAX:
        raise RuntimeError(f"Cave overflow: {len(cave)} > {FA_CAVE_MAX}")
    OUT_CAVE.write_bytes(cave)
    verify_disasm(cave)

    hook_new = _bl(FA_HOOK_SITE, FA_CAVE_ADDR)
    print(f"\nHook @ 0x{FA_HOOK_SITE:06X}: {FA_HOOK_OLD.hex()} -> {hook_new.hex()} (bl 0x{FA_CAVE_ADDR:06X})")

    fa = VbfFile.load(DEFAULT_KUGA_FA_MOD)
    patch_block(fa.blocks[1], FA_CAVE_ADDR, cave)
    patch_block(fa.blocks[1], FA_HOOK_SITE, hook_new, expected_old=FA_HOOK_OLD)
    recalc_kuga_fa(fa, [(FA_CAVE_ADDR, len(cave)), (FA_HOOK_SITE, 4)])
    fa.save(OUT_FA_VBF)
    ok_fa = verify_kuga_fa(VbfFile.load(OUT_FA_VBF))

    print(f"\nOverall Kuga ABS (CE + FA) verification: {'PASS' if (ok_ce and ok_fa) else 'FAIL'}")
    return 0 if (ok_ce and ok_fa) else 1


if __name__ == "__main__":
    sys.exit(main())
