#!/usr/bin/env python3
"""
Build PAM (F1ET-14C090-BH, Freescale S12XE / HCS12X) 0x3AB Auto-Brake TX patch (v2: Front + Rear directional!).

Generates TWO verified VBF files:
  1. F1ET-14C090-BH_PAM3AB_LOG.vbf  (B0 = 0x5A: dry-run/logging only, ABS ignores)
  2. F1ET-14C090-BH_PAM3AB_LIVE.vbf (B0 = 0xA5: live brake requests accepted by ABS <= 10 km/h)

Directional Obstacle Logic (zero cross-direction false braking!):
  - Reads ReverseGear from 0x080 b0 ($3343): (b0 >> 5) & 0x03 (1 = Reverse, 0 = Forward/Not-R).
  - Reads VehicleSpeed from 0x1E0 b4..b5 ($3383..$3384, 0.01 km/h big-endian).
  - Requires 50 <= speed <= 1000 (0.50 .. 10.00 km/h).
  - If ReverseGear == 1 (REVERSING):
      * Checks rear 4 sensors from 0x229 ($331F..$3322): PDC active ($331F & 1) && rear_max_5bit >= 31 (<= 30 cm).
      * Requests BrakeReqActive=1, DirReverse=1, DecelRaw=120 (-6.0 m/s^2).
  - If ReverseGear == 0 (FORWARD):
      * Checks front sensors from 0x2A0 b4 ($331B & 0x0F = PdcFrontMinZone):
        PdcFrontMinZone == 1 (<= 30 cm obstacle in front!).
      * Requests BrakeReqActive=1, DirReverse=0, DecelRaw=120 (-6.0 m/s^2).
  - If ReverseGear >= 2 (Invalid/Fault): never requests braking.

0x3AB Frame Layout (TX[16] buf $32FF..$3306, DLC=8):
  B0 ($32FF): Mode magic (0x5A = LOG, 0xA5 = LIVE)
  B1 ($3300): bits7:4 = AliveCounter (0..15), bit1 = DirReverse, bit0 = BrakeReqActive
  B2 ($3301): DecelRaw (0.05 m/s^2/LSB; 120 = -6.00 m/s^2 when active, 0 otherwise)
  B3 ($3302): rear_max_5bit (0..31; 31 = <=30cm)
  B4 ($3303): PdcFrontMinZone (0..15; 1 = <=30cm, 0 = none)
  B5 ($3304): Speed high byte ($3383)
  B6 ($3305): Speed low byte ($3384)
  B7 ($3306): Checksum = ~(B0+B1+B2+B3+B4+B5+B6) & 0xFF
"""

from __future__ import annotations
import struct
import sys
from pathlib import Path
from typing import Dict, List, Tuple

from capstone import Cs, CS_ARCH_M680X, CS_MODE_M680X_CPU12

from aj_vbf_tool import VbfFile, patch_block

DEFAULT_PAM_VBF = Path(r"D:\FF3.5 firmware mods\FF3.5\PAM\F1ET-14C090-BH.vbf")
OUT_PAM_LOG     = Path(r"D:\FF3.5 firmware mods\FF3.5\ABS\AJ_mod\F1ET-14C090-BH_PAM3AB_LOG.vbf")
OUT_PAM_LIVE    = Path(r"D:\FF3.5 firmware mods\FF3.5\ABS\AJ_mod\F1ET-14C090-BH_PAM3AB_LIVE.vbf")

TX16_ID_ADDR    = 0x007F6467
TX16_ID_OLD     = struct.pack(">H", 0x6D0 << 5)  # 0xDA00
TX16_ID_NEW     = struct.pack(">H", 0x3AB << 5)  # 0x7560

HOOK_ADDR       = 0x007D9771
HOOK_OLD        = bytes.fromhex("4A76F3FD")      # CALL $76F3, $FD
HOOK_NEW        = bytes.fromhex("4A6A99FD")      # CALL $6A99, $FD

CAVE_GLOBAL     = 0x007F6A99
CAVE_LOGICAL    = 0x6A99                         # PPAGE 0xFD fixed window

# Tunable thresholds
TRIG_REAR_5BIT  = 31    # 31 = <= 30 cm
TRIG_FRONT_ZONE = 1     # 1  = <= 30 cm (0x2A0 PdcFrontMinZone)
MIN_SPEED_0P01  = 50    # 0.50 km/h
MAX_SPEED_0P01  = 1000  # 10.00 km/h
DECEL_RAW_REQ   = 120   # 120 * 0.05 = 6.00 m/s^2


class S12XAsm:
    """Minimal HCS12X assembler with short/long branch relocation & Capstone verification."""
    def __init__(self, base_logical: int):
        self.base = base_logical
        self.items: List[Tuple[str, object]] = []
        self.labels: Dict[str, int] = {}

    def label(self, name: str) -> None:
        self.items.append(("label", name))

    def raw(self, b: bytes) -> None:
        self.items.append(("raw", b))

    def br8(self, opcode: int, target_label: str) -> None:
        self.items.append(("br8", (opcode, target_label)))

    def br16(self, opcode: int, target_label: str) -> None:
        self.items.append(("br16", (opcode, target_label)))

    def pshb(self):              self.raw(b"\x37")
    def pulb(self):              self.raw(b"\x33")
    def rtc(self):               self.raw(b"\x0A")
    def comb(self):              self.raw(b"\x51")
    def lsrb(self):              self.raw(b"\x54")
    def lslb(self):              self.raw(b"\x58")
    def ldab_imm(self, v: int):  self.raw(bytes([0xC6, v & 0xFF]))
    def ldd_imm(self, v: int):   self.raw(struct.pack(">BH", 0xCC, v & 0xFFFF))
    def cpd_imm(self, v: int):   self.raw(struct.pack(">BH", 0x8C, v & 0xFFFF))
    def cmpb_imm(self, v: int):  self.raw(bytes([0xC1, v & 0xFF]))
    def andb_imm(self, v: int):  self.raw(bytes([0xC4, v & 0xFF]))
    def orab_imm(self, v: int):  self.raw(bytes([0xCA, v & 0xFF]))
    def addb_imm(self, v: int):  self.raw(bytes([0xCB, v & 0xFF]))
    def ldab_ext(self, a: int):  self.raw(struct.pack(">BH", 0xF6, a & 0xFFFF))
    def ldd_ext(self, a: int):   self.raw(struct.pack(">BH", 0xFC, a & 0xFFFF))
    def stab_ext(self, a: int):  self.raw(struct.pack(">BH", 0x7B, a & 0xFFFF))
    def clr_ext(self, a: int):   self.raw(struct.pack(">BH", 0x79, a & 0xFFFF))
    def cmpb_ext(self, a: int):  self.raw(struct.pack(">BH", 0xF1, a & 0xFFFF))
    def addb_ext(self, a: int):  self.raw(struct.pack(">BH", 0xFB, a & 0xFFFF))
    def orab_ext(self, a: int):  self.raw(struct.pack(">BH", 0xFA, a & 0xFFFF))
    def call_far(self, addr16: int, page: int):
        self.raw(struct.pack(">BHB", 0x4A, addr16 & 0xFFFF, page & 0xFF))

    def bra(self, lbl: str):  self.br8(0x20, lbl)
    def beq(self, lbl: str):  self.br8(0x27, lbl)
    def bne(self, lbl: str):  self.br8(0x26, lbl)
    def lbne(self, lbl: str): self.br16(0x26, lbl)
    def blo(self, lbl: str):  self.br8(0x25, lbl)
    def bhs(self, lbl: str):  self.br8(0x24, lbl)
    def bhi(self, lbl: str):  self.br8(0x22, lbl)
    def bls(self, lbl: str):  self.br8(0x23, lbl)

    def assemble(self) -> bytes:
        pc = self.base
        self.labels.clear()
        for kind, val in self.items:
            if kind == "label":
                self.labels[val] = pc
            elif kind == "raw":
                pc += len(val)
            elif kind == "br8":
                pc += 2
            elif kind == "br16":
                pc += 4

        out = bytearray()
        pc = self.base
        for kind, val in self.items:
            if kind == "label":
                continue
            elif kind == "raw":
                out += val
                pc += len(val)
            elif kind == "br8":
                op, lbl = val
                rel = self.labels[lbl] - (pc + 2)
                if not (-128 <= rel <= 127):
                    raise ValueError(f"Short branch out of range to {lbl}: {rel}")
                out += bytes([op, rel & 0xFF])
                pc += 2
            elif kind == "br16":
                op, lbl = val
                rel = self.labels[lbl] - (pc + 4)
                out += struct.pack(">BBh", 0x18, op, rel)
                pc += 4
        return bytes(out)


def build_pam_3ab_cave(mode_magic: int) -> bytes:
    """
    PAM 0x3AB TX hook @ $6A99 (PPAGE $FD), v2 (directional Front + Rear).
    Scratch RAM in unused 0x6D1 buffer ($32F7..$32FE):
      $32F7: alive_counter (0..15)
      $32F8: rear_max_5bit (0..31)
      $32F9: saved txHandle low byte
      $32FA: temp shift scratch
      $32FB: front_min_zone (0..15)
      $32FC: reverse_gear (0..3)
    TX[16] (0x3AB) buffer: $32FF..$3306
    """
    a = S12XAsm(CAVE_LOGICAL)

    # 1. Save txHandle low byte, call original CanTransmit(D), save return value B
    a.stab_ext(0x32F9)
    a.call_far(0x76F3, 0xFD)
    a.pshb()

    # Only run on TX[20] (0x170, ~20 ms periodic)
    a.ldab_ext(0x32F9)
    a.cmpb_imm(20)
    a.lbne("done")

    # 2. Extract rear_max_5bit from 0x229 ($331F..$3322) -> $32F8
    a.ldab_ext(0x3322)
    a.andb_imm(0x1F)
    a.stab_ext(0x32F8)          # RL_out

    a.ldab_ext(0x3321)
    a.andb_imm(0x03)
    a.lslb(); a.lslb(); a.lslb()
    a.stab_ext(0x32FA)
    a.ldab_ext(0x3322)
    a.lsrb(); a.lsrb(); a.lsrb(); a.lsrb(); a.lsrb()
    a.orab_ext(0x32FA)          # RL_in
    a.cmpb_ext(0x32F8)
    a.bls("skip_s1")
    a.stab_ext(0x32F8)
    a.label("skip_s1")

    a.ldab_ext(0x3321)
    a.lsrb(); a.lsrb()
    a.andb_imm(0x1F)            # RR_in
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
    a.orab_ext(0x32FA)          # RR_out
    a.cmpb_ext(0x32F8)
    a.bls("skip_s3")
    a.stab_ext(0x32F8)
    a.label("skip_s3")

    # 3. Compute front_min_zone across the 4 real front sensor nibbles in 0x2A0:
    #    FR_corner = $331C & 0x0F, FR_inner = $331D >> 4, FL_corner = $331E >> 4, FL_inner = $331E & 0x0F
    #    (0 = PDC off, 15 = no object, 1 = <=30cm, 2 = 31..45cm, ...)
    #    Store min non-zero value in $32FB (0x0F if none / PDC off).
    a.ldab_imm(0x0F)
    a.stab_ext(0x32FB)

    # FR_corner ($331C & 0x0F)
    a.ldab_ext(0x331C)
    a.andb_imm(0x0F)
    a.beq("skip_f0")
    a.cmpb_ext(0x32FB)
    a.bhs("skip_f0")
    a.stab_ext(0x32FB)
    a.label("skip_f0")

    # FR_inner ($331D >> 4)
    a.ldab_ext(0x331D)
    a.lsrb(); a.lsrb(); a.lsrb(); a.lsrb()
    a.beq("skip_f1")
    a.cmpb_ext(0x32FB)
    a.bhs("skip_f1")
    a.stab_ext(0x32FB)
    a.label("skip_f1")

    # FL_corner ($331E >> 4)
    a.ldab_ext(0x331E)
    a.lsrb(); a.lsrb(); a.lsrb(); a.lsrb()
    a.beq("skip_f2")
    a.cmpb_ext(0x32FB)
    a.bhs("skip_f2")
    a.stab_ext(0x32FB)
    a.label("skip_f2")

    # FL_inner ($331E & 0x0F)
    a.ldab_ext(0x331E)
    a.andb_imm(0x0F)
    a.beq("skip_f3")
    a.cmpb_ext(0x32FB)
    a.bhs("skip_f3")
    a.stab_ext(0x32FB)
    a.label("skip_f3")

    # 4. Extract ReverseGear from 0x080 b0 ($3343): (b0 >> 5) & 0x03 -> $32FC
    a.ldab_ext(0x3343)
    a.lsrb(); a.lsrb(); a.lsrb(); a.lsrb(); a.lsrb()
    a.andb_imm(0x03)
    a.stab_ext(0x32FC)

    # 5. Increment 4-bit alive counter @ $32F7
    a.ldab_ext(0x32F7)
    a.addb_imm(1)
    a.andb_imm(0x0F)
    a.stab_ext(0x32F7)

    # Default: no brake request
    a.clr_ext(0x3301)           # B2 = 0
    a.ldab_ext(0x32F7)
    a.lslb(); a.lslb(); a.lslb(); a.lslb()
    a.stab_ext(0x3300)          # B1 = alive << 4

    # 6. Speed gate: MIN_SPEED_0P01 <= speed ($3383..$3384) <= MAX_SPEED_0P01
    a.ldd_ext(0x3383)
    a.cpd_imm(MIN_SPEED_0P01)
    a.blo("pack_frame")
    a.cpd_imm(MAX_SPEED_0P01)
    a.bhi("pack_frame")

    # 7. Directional branch on ReverseGear ($32FC)
    a.ldab_ext(0x32FC)
    a.cmpb_imm(1)
    a.beq("check_rear")
    a.cmpb_imm(0)
    a.bne("pack_frame")         # invalid (2 or 3) -> never brake

    # --- FORWARD: check front_min_zone ($32FB) == 1 (<= 30 cm) ---
    a.ldab_ext(0x32FB)
    a.cmpb_imm(TRIG_FRONT_ZONE)
    a.bne("pack_frame")
    a.ldab_ext(0x3300)
    a.orab_imm(0x01)            # bit0=BrakeReqActive, bit1=0 (Forward)
    a.stab_ext(0x3300)
    a.ldab_imm(DECEL_RAW_REQ)
    a.stab_ext(0x3301)
    a.bra("pack_frame")

    # --- REVERSE: check PDC active ($331F & 1) && rear_max_5bit ($32F8) >= 31 (<= 30 cm) ---
    a.label("check_rear")
    a.ldab_ext(0x331F)
    a.andb_imm(0x01)
    a.beq("pack_frame")
    a.ldab_ext(0x32F8)
    a.cmpb_imm(TRIG_REAR_5BIT)
    a.blo("pack_frame")
    a.ldab_ext(0x3300)
    a.orab_imm(0x03)            # bit0=BrakeReqActive, bit1=1 (Reverse)
    a.stab_ext(0x3300)
    a.ldab_imm(DECEL_RAW_REQ)
    a.stab_ext(0x3301)

    # 8. Pack diagnostic bytes & complement checksum into $32FF..$3306
    a.label("pack_frame")
    a.ldab_imm(mode_magic)      # B0 = 0x5A (LOG) or 0xA5 (LIVE)
    a.stab_ext(0x32FF)
    a.ldab_ext(0x32F8)          # B3 = rear_max_5bit
    a.stab_ext(0x3302)
    a.ldab_ext(0x32FB)          # B4 = front_min_zone
    a.stab_ext(0x3303)
    a.ldab_ext(0x3383)          # B5 = speed hi
    a.stab_ext(0x3304)
    a.ldab_ext(0x3384)          # B6 = speed lo
    a.stab_ext(0x3305)

    # B7 = ~(B0+B1+B2+B3+B4+B5+B6) & 0xFF
    a.ldab_ext(0x32FF)
    a.addb_ext(0x3300)
    a.addb_ext(0x3301)
    a.addb_ext(0x3302)
    a.addb_ext(0x3303)
    a.addb_ext(0x3304)
    a.addb_ext(0x3305)
    a.comb()
    a.stab_ext(0x3306)

    # 9. Transmit TX[16] (0x3AB)
    a.ldd_imm(16)
    a.call_far(0x76F3, 0xFD)

    a.label("done")
    a.pulb()
    a.rtc()

    return a.assemble()


def verify_disasm(code: bytes) -> None:
    md = Cs(CS_ARCH_M680X, CS_MODE_M680X_CPU12)
    decoded = 0
    for ins in md.disasm(code, CAVE_LOGICAL):
        decoded += len(ins.bytes)
    if decoded != len(code):
        raise RuntimeError(f"Disassembly incomplete: {decoded}/{len(code)} bytes decoded!")
    print(f"  S12X Disassembly check: 100% ({decoded}/{len(code)} bytes decoded cleanly)")


def build_variant(mode_magic: int, out_path: Path) -> bool:
    cave = build_pam_3ab_cave(mode_magic)
    verify_disasm(cave)
    vbf = VbfFile.load(DEFAULT_PAM_VBF)
    b0 = vbf.get_block(0x00780000)
    patch_block(b0, TX16_ID_ADDR, TX16_ID_NEW, expected_old=TX16_ID_OLD)
    patch_block(b0, HOOK_ADDR, HOOK_NEW, expected_old=HOOK_OLD)
    patch_block(b0, CAVE_GLOBAL, cave, expected_old=b"\x3F" * len(cave))
    vbf.recalc_checksums(is_aj=False, is_ae=False)
    vbf.save(out_path)
    print(f"[Verify {out_path.name} (mode=0x{mode_magic:02X}, cave={len(cave)} B)]")
    return VbfFile.load(out_path).verify(is_aj=False, is_ae=False)


def main() -> int:
    ok = True
    ok &= build_variant(0x5A, OUT_PAM_LOG)
    ok &= build_variant(0xA5, OUT_PAM_LIVE)
    print(f"\nOverall PAM v2 (Front+Rear) verification: {'PASS' if ok else 'FAIL'}")
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
