#!/usr/bin/env python3
"""
Binary-Level Machine-Code Emulator & End-to-End Test Suite
Executes the ACTUAL patched bytes extracted directly from:
  - F1FC-14C036-AJ_MercedesHold_PAM3AB.vbf (PowerPC VLE @ 0x00020938 & 0x00020B50)
  - F1ET-14C090-BH_PAM3AB_LOG.vbf          (HCS12X @ 0x007F6A99)
  - F1ET-14C090-BH_PAM3AB_LIVE.vbf         (HCS12X @ 0x007F6A99)

Proves:
  1. Stack pointer & callee-saved register preservation (r1, r23..r31, LR; S12X SP & B return value).
  2. Exact runtime behavior of Mercedes-HOLD across all 10 scenarios (including 4500-tick 90s timeout).
  3. Exact runtime behavior of PAM 0x3AB ABS handler across all 8 safety-gate scenarios.
  4. Exact runtime behavior of PAM S12X TX handler (front, rear, cross-direction rejection, checksum).
  5. End-to-end binary loop: PAM S12X VBF bytes -> 8-byte 0x3AB frame -> ABS PPC VLE VBF bytes -> FUN_000f4fa0(3, -600).
"""

from __future__ import annotations
import struct
import sys
from pathlib import Path
from typing import Callable, Dict, List, Tuple

from aj_vbf_tool import VbfFile

MOD_DIR = Path(r"D:\FF3.5 firmware mods\FF3.5\ABS\AJ_mod")
AJ_VBF  = MOD_DIR / "F1FC-14C036-AJ_MercedesHold_PAM3AB.vbf"
PAM_LOG = MOD_DIR / "F1ET-14C090-BH_PAM3AB_LOG.vbf"
PAM_LIV = MOD_DIR / "F1ET-14C090-BH_PAM3AB_LIVE.vbf"


def s16(v: int) -> int:
    v &= 0xFFFF
    return v - 0x10000 if (v & 0x8000) else v

def s32(v: int) -> int:
    v &= 0xFFFFFFFF
    return v - 0x100000000 if (v & 0x80000000) else v

def s8(v: int) -> int:
    v &= 0xFF
    return v - 0x100 if (v & 0x80) else v


# ===========================================================================
# 1. Exact PowerPC VLE Instruction Emulator (for our AJ cave ISA subset)
# ===========================================================================
class PpcVleEmu:
    def __init__(self, rom_base: int, rom_bytes: bytes):
        self.rom_base = rom_base
        self.rom = rom_bytes
        self.sram = bytearray(0x10000)  # 0x40000000 .. 0x4000FFFF
        self.r = [0] * 32
        self.lr = 0
        self.cr0 = 0  # bits: LT=8, GT=4, EQ=2, SO=1
        self.stubs: Dict[int, Callable[[PpcVleEmu], None]] = {}

    def set_cr0_signed(self, val: int) -> None:
        sv = s32(val)
        self.cr0 = 8 if sv < 0 else (4 if sv > 0 else 2)

    def read_rom(self, addr: int, n: int) -> bytes:
        off = addr - self.rom_base
        assert 0 <= off and off + n <= len(self.rom), f"ROM OOB 0x{addr:08X}"
        return self.rom[off : off + n]

    def read_mem(self, addr: int, n: int) -> bytes:
        addr &= 0xFFFFFFFF
        assert 0x40000000 <= addr and addr + n <= 0x40010000, f"SRAM OOB read 0x{addr:08X}"
        off = addr - 0x40000000
        return bytes(self.sram[off : off + n])

    def write_mem(self, addr: int, data: bytes) -> None:
        addr &= 0xFFFFFFFF
        assert 0x40000000 <= addr and addr + len(data) <= 0x40010000, f"SRAM OOB write 0x{addr:08X}"
        off = addr - 0x40000000
        self.sram[off : off + len(data)] = data

    def call(self, entry: int, max_steps: int = 2000) -> None:
        ret_sentinel = 0xDEADBEEF
        init_sp = 0x4000BF00
        self.r[1] = init_sp
        self.lr = ret_sentinel
        saved_nv = [0x11110000 + i for i in range(23, 32)]
        for idx, val in enumerate(saved_nv, start=23):
            self.r[idx] = val

        pc = entry
        for _ in range(max_steps):
            if pc == ret_sentinel:
                assert self.r[1] == init_sp, f"SP corrupted: 0x{self.r[1]:08X} != 0x{init_sp:08X}"
                for idx, val in enumerate(saved_nv, start=23):
                    assert self.r[idx] == val, f"Callee-saved r{idx} corrupted!"
                return

            if pc in self.stubs:
                self.stubs[pc](self)
                pc = self.lr
                continue

            h0, = struct.unpack(">H", self.read_rom(pc, 2))
            # 16-bit VLE instructions used
            if h0 == 0x0004:  # se_blr
                pc = self.lr
                continue
            if (h0 & 0xFFF8) == 0x0080:  # se_mflr rD
                self.r[h0 & 7] = self.lr
                pc += 2
                continue
            if (h0 & 0xFFF8) == 0x0090:  # se_mtlr rS
                self.lr = self.r[h0 & 7]
                pc += 2
                continue

            # 32-bit VLE / Book-E instructions
            w, = struct.unpack(">I", self.read_rom(pc, 4))
            op = (w >> 26) & 0x3F

            if op == 6:
                rS = (w >> 21) & 0x1F
                rA = (w >> 16) & 0x1F
                sub = (w >> 8) & 0xFF
                d8 = s8(w & 0xFF)
                if sub == 0x06:  # e_stwu
                    ea = (self.r[rA] + d8) & 0xFFFFFFFF
                    self.write_mem(ea, struct.pack(">I", self.r[rS] & 0xFFFFFFFF))
                    self.r[rA] = ea
                elif sub == 0x09:  # e_stmw
                    ea = (self.r[rA] + d8) & 0xFFFFFFFF
                    for reg in range(rS, 32):
                        self.write_mem(ea, struct.pack(">I", self.r[reg] & 0xFFFFFFFF))
                        ea += 4
                elif sub == 0x08:  # e_lmw
                    ea = (self.r[rA] + d8) & 0xFFFFFFFF
                    for reg in range(rS, 32):
                        (self.r[reg],) = struct.unpack(">I", self.read_mem(ea, 4))
                        ea += 4
                else:
                    raise NotImplementedError(f"op=6 sub=0x{sub:02X} @ 0x{pc:08X}")
                pc += 4
            elif op == 7:  # e_add16i
                rD = (w >> 21) & 0x1F
                rA = (w >> 16) & 0x1F
                self.r[rD] = (self.r[rA] + s16(w & 0xFFFF)) & 0xFFFFFFFF
                pc += 4
            elif op == 12:  # e_lbz
                rD, rA = (w >> 21) & 0x1F, (w >> 16) & 0x1F
                ea = (self.r[rA] + s16(w & 0xFFFF)) & 0xFFFFFFFF
                self.r[rD] = self.read_mem(ea, 1)[0]
                pc += 4
            elif op == 13:  # e_stb
                rS, rA = (w >> 21) & 0x1F, (w >> 16) & 0x1F
                ea = (self.r[rA] + s16(w & 0xFFFF)) & 0xFFFFFFFF
                self.write_mem(ea, bytes([self.r[rS] & 0xFF]))
                pc += 4
            elif op == 14:  # e_lha
                rD, rA = (w >> 21) & 0x1F, (w >> 16) & 0x1F
                ea = (self.r[rA] + s16(w & 0xFFFF)) & 0xFFFFFFFF
                (val,) = struct.unpack(">h", self.read_mem(ea, 2))
                self.r[rD] = val & 0xFFFFFFFF
                pc += 4
            elif op == 20:  # e_lwz
                rD, rA = (w >> 21) & 0x1F, (w >> 16) & 0x1F
                ea = (self.r[rA] + s16(w & 0xFFFF)) & 0xFFFFFFFF
                (self.r[rD],) = struct.unpack(">I", self.read_mem(ea, 4))
                pc += 4
            elif op == 21:  # e_stw
                rS, rA = (w >> 21) & 0x1F, (w >> 16) & 0x1F
                ea = (self.r[rA] + s16(w & 0xFFFF)) & 0xFFFFFFFF
                self.write_mem(ea, struct.pack(">I", self.r[rS] & 0xFFFFFFFF))
                pc += 4
            elif op == 22:  # e_lhz
                rD, rA = (w >> 21) & 0x1F, (w >> 16) & 0x1F
                ea = (self.r[rA] + s16(w & 0xFFFF)) & 0xFFFFFFFF
                (self.r[rD],) = struct.unpack(">H", self.read_mem(ea, 2))
                pc += 4
            elif op == 23:  # e_sth
                rS, rA = (w >> 21) & 0x1F, (w >> 16) & 0x1F
                ea = (self.r[rA] + s16(w & 0xFFFF)) & 0xFFFFFFFF
                self.write_mem(ea, struct.pack(">H", self.r[rS] & 0xFFFF))
                pc += 4
            elif op == 28:
                sub5 = (w >> 11) & 0x1F
                if (w & 0x00008000) == 0:  # e_li
                    rD = (w >> 21) & 0x1F
                    u = (((w >> 11) & 0xF) << 16) | (((w >> 16) & 0x1F) << 11) | (w & 0x7FF)
                    if u & 0x80000:
                        u -= 0x100000
                    self.r[rD] = u & 0xFFFFFFFF
                elif sub5 == 28:  # e_lis
                    rD = (w >> 21) & 0x1F
                    imm = (((w >> 16) & 0x1F) << 11) | (w & 0x7FF)
                    self.r[rD] = (imm << 16) & 0xFFFFFFFF
                elif sub5 == 19:  # e_cmp16i
                    rA = (w >> 16) & 0x1F
                    imm = s16((((w >> 21) & 0x1F) << 11) | (w & 0x7FF))
                    a_s = s32(self.r[rA])
                    self.cr0 = 8 if a_s < imm else (4 if a_s > imm else 2)
                elif sub5 == 25:  # e_and2i.
                    rD = (w >> 21) & 0x1F
                    imm = (((w >> 16) & 0x1F) << 11) | (w & 0x7FF)
                    self.r[rD] = (self.r[rD] & imm) & 0xFFFFFFFF
                    self.set_cr0_signed(self.r[rD])
                elif sub5 == 24:  # e_or2i
                    rD = (w >> 21) & 0x1F
                    imm = (((w >> 16) & 0x1F) << 11) | (w & 0x7FF)
                    self.r[rD] = (self.r[rD] | imm) & 0xFFFFFFFF
                else:
                    raise NotImplementedError(f"op=28 sub5={sub5} @ 0x{pc:08X}")
                pc += 4
            elif op == 29:  # e_rlwinm (bit31=1)
                rS = (w >> 21) & 0x1F
                rA = (w >> 16) & 0x1F
                sh = (w >> 11) & 0x1F
                mb = (w >> 6) & 0x1F
                me = (w >> 1) & 0x1F
                v = self.r[rS] & 0xFFFFFFFF
                rot = ((v << sh) | (v >> ((32 - sh) & 31))) & 0xFFFFFFFF
                mask = 0
                i = mb
                while True:
                    mask |= 1 << (31 - i)
                    if i == me:
                        break
                    i = (i + 1) & 31
                self.r[rA] = rot & mask
                pc += 4
            elif op == 30:
                if (w & 0x02000000) == 0:  # e_b / e_bl
                    bd = w & 0x01FFFFFE
                    if bd & 0x01000000:
                        bd -= 0x02000000
                    if w & 1:
                        self.lr = pc + 4
                    pc = (pc + bd) & 0xFFFFFFFF
                else:  # e_bc
                    bo = (w >> 20) & 3
                    bi = (w >> 16) & 0xF
                    bd = s16(w & 0xFFFE)
                    bit = (self.cr0 >> (3 - bi)) & 1
                    take = (bit == 1) if (bo == 1) else (bit == 0)
                    pc = (pc + bd) & 0xFFFFFFFF if take else pc + 4
            elif op == 31:
                xo = (w >> 1) & 0x3FF
                rD = (w >> 21) & 0x1F
                rA = (w >> 16) & 0x1F
                rB = (w >> 11) & 0x1F
                if xo == 0:  # cmpw
                    a_s, b_s = s32(self.r[rA]), s32(self.r[rB])
                    self.cr0 = 8 if a_s < b_s else (4 if a_s > b_s else 2)
                elif xo == 104:  # neg
                    self.r[rD] = (-s32(self.r[rA])) & 0xFFFFFFFF
                elif xo == 266:  # add
                    self.r[rD] = (self.r[rA] + self.r[rB]) & 0xFFFFFFFF
                elif xo == 444:  # or (mr)
                    self.r[rA] = (self.r[rD] | self.r[rB]) & 0xFFFFFFFF
                elif xo == 922:  # extsh
                    self.r[rA] = s16(self.r[rD] & 0xFFFF) & 0xFFFFFFFF
                else:
                    raise NotImplementedError(f"op=31 xo={xo} @ 0x{pc:08X}")
                pc += 4
            else:
                raise NotImplementedError(f"op={op} w=0x{w:08X} @ 0x{pc:08X}")
        raise RuntimeError("PPC VLE emulator step limit exceeded")


# ===========================================================================
# 2. Exact HCS12X Instruction Emulator (for our PAM cave ISA subset)
# ===========================================================================
class S12XEmu:
    def __init__(self, rom_base: int, rom_bytes: bytes):
        self.rom_base = rom_base
        self.rom = rom_bytes
        self.ram = bytearray(0x4000)
        self.a = 0
        self.b = 0
        self.sp = 0x3F00
        self.ccr_z = 0
        self.ccr_c = 0
        self.tx_calls: List[Tuple[int, bytes]] = []

    def _set_nz8(self, v: int) -> None:
        self.ccr_z = 1 if (v & 0xFF) == 0 else 0

    def _cmp8(self, lhs: int, rhs: int) -> None:
        res = (lhs & 0xFF) - (rhs & 0xFF)
        self.ccr_z = 1 if (res & 0xFF) == 0 else 0
        self.ccr_c = 1 if res < 0 else 0

    def _cmp16(self, lhs: int, rhs: int) -> None:
        res = (lhs & 0xFFFF) - (rhs & 0xFFFF)
        self.ccr_z = 1 if (res & 0xFFFF) == 0 else 0
        self.ccr_c = 1 if res < 0 else 0

    def call_cave(self, tx_handle: int, fake_ret_b: int = 0x77) -> int:
        init_sp = self.sp
        self.a = (tx_handle >> 8) & 0xFF
        self.b = tx_handle & 0xFF
        self.tx_calls.clear()
        pc = 0x6A99
        base_g = 0x7F0000  # PPAGE 0xFD fixed window 0x4000..0x7FFF maps to 0x7F4000..0x7F7FFF

        for _ in range(1000):
            off = (base_g + pc) - self.rom_base
            op = self.rom[off]
            if op == 0x0A:  # RTC
                assert self.sp == init_sp, f"S12X SP leak: 0x{self.sp:04X} != 0x{init_sp:04X}"
                return self.b
            elif op == 0x37:  # PSHB
                self.sp -= 1
                self.ram[self.sp] = self.b
                pc += 1
            elif op == 0x33:  # PULB
                self.b = self.ram[self.sp]
                self.sp += 1
                pc += 1
            elif op == 0x51:  # COMB
                self.b = (~self.b) & 0xFF
                self._set_nz8(self.b); self.ccr_c = 1
                pc += 1
            elif op == 0x54:  # LSRB
                self.ccr_c = self.b & 1
                self.b = (self.b >> 1) & 0xFF
                self._set_nz8(self.b)
                pc += 1
            elif op == 0x58:  # LSLB
                self.ccr_c = (self.b >> 7) & 1
                self.b = (self.b << 1) & 0xFF
                self._set_nz8(self.b)
                pc += 1
            elif op == 0xC6:  # LDAB #imm
                self.b = self.rom[off + 1]; self._set_nz8(self.b); pc += 2
            elif op == 0xCC:  # LDD #imm16
                self.a, self.b = self.rom[off + 1], self.rom[off + 2]; pc += 3
            elif op == 0x8C:  # CPD #imm16
                imm, = struct.unpack(">H", self.rom[off + 1 : off + 3])
                self._cmp16((self.a << 8) | self.b, imm); pc += 3
            elif op == 0xC1:  # CMPB #imm
                self._cmp8(self.b, self.rom[off + 1]); pc += 2
            elif op == 0xC4:  # ANDB #imm
                self.b &= self.rom[off + 1]; self._set_nz8(self.b); pc += 2
            elif op == 0xCA:  # ORAB #imm
                self.b |= self.rom[off + 1]; self._set_nz8(self.b); pc += 2
            elif op == 0xCB:  # ADDB #imm
                self.b = (self.b + self.rom[off + 1]) & 0xFF; self._set_nz8(self.b); pc += 2
            elif op == 0xF6:  # LDAB ext
                addr, = struct.unpack(">H", self.rom[off + 1 : off + 3])
                self.b = self.ram[addr]; self._set_nz8(self.b); pc += 3
            elif op == 0xFC:  # LDD ext
                addr, = struct.unpack(">H", self.rom[off + 1 : off + 3])
                self.a, self.b = self.ram[addr], self.ram[addr + 1]; pc += 3
            elif op == 0x7B:  # STAB ext
                addr, = struct.unpack(">H", self.rom[off + 1 : off + 3])
                self.ram[addr] = self.b; self._set_nz8(self.b); pc += 3
            elif op == 0x79:  # CLR ext
                addr, = struct.unpack(">H", self.rom[off + 1 : off + 3])
                self.ram[addr] = 0; self.ccr_z = 1; self.ccr_c = 0; pc += 3
            elif op == 0xF1:  # CMPB ext
                addr, = struct.unpack(">H", self.rom[off + 1 : off + 3])
                self._cmp8(self.b, self.ram[addr]); pc += 3
            elif op == 0xFB:  # ADDB ext
                addr, = struct.unpack(">H", self.rom[off + 1 : off + 3])
                self.b = (self.b + self.ram[addr]) & 0xFF; self._set_nz8(self.b); pc += 3
            elif op == 0xFA:  # ORAB ext
                addr, = struct.unpack(">H", self.rom[off + 1 : off + 3])
                self.b |= self.ram[addr]; self._set_nz8(self.b); pc += 3
            elif op == 0x4A:  # CALL addr16, page
                target, page = struct.unpack(">HB", self.rom[off + 1 : off + 4])
                assert target == 0x76F3 and page == 0xFD, f"Unexpected CALL ${target:04X},${page:02X}"
                handle = (self.a << 8) | self.b
                payload = bytes(self.ram[0x32FF:0x3307]) if handle == 16 else b""
                self.tx_calls.append((handle, payload))
                self.b = fake_ret_b if handle != 16 else 0
                pc += 4
            elif op in (0x20, 0x22, 0x23, 0x24, 0x25, 0x26, 0x27):
                rel = s8(self.rom[off + 1])
                take = {
                    0x20: True,
                    0x22: (self.ccr_c == 0 and self.ccr_z == 0),  # BHI
                    0x23: (self.ccr_c == 1 or self.ccr_z == 1),   # BLS
                    0x24: (self.ccr_c == 0),                      # BHS
                    0x25: (self.ccr_c == 1),                      # BLO
                    0x26: (self.ccr_z == 0),                      # BNE
                    0x27: (self.ccr_z == 1),                      # BEQ
                }[op]
                pc = (pc + 2 + rel) if take else (pc + 2)
            elif op == 0x18 and self.rom[off + 1] == 0x26:  # LBNE
                rel, = struct.unpack(">h", self.rom[off + 2 : off + 4])
                pc = (pc + 4 + rel) if (self.ccr_z == 0) else (pc + 4)
            else:
                raise NotImplementedError(f"S12X op 0x{op:02X} @ ${pc:04X}")
        raise RuntimeError("S12X step limit exceeded")


# ===========================================================================
# 3. Concrete Binary Tests
# ===========================================================================
def run_abs_mercedes_hold_tests(aj_rom: bytes) -> None:
    print("=== Test A: Actual PPC VLE Binary Execution — Mercedes-HOLD (@0x00020938) ===")
    emu = PpcVleEmu(0x00020000, aj_rom)
    stock_hsa_bits = 0x01  # enabled=1, inhibit=0
    press_val = 0

    def stub_hsa_eval(e: PpcVleEmu):
        e.write_mem(0x40002796, bytes([stock_hsa_bits]))

    def stub_press_conv(e: PpcVleEmu):
        e.r[3] = press_val & 0xFFFF  # deliberately zero-extended u16 to test extsh!

    emu.stubs[0x000F9B78] = stub_hsa_eval
    emu.stubs[0x00088F94] = stub_press_conv

    def step(pedal: bool, press_cbar: int, speed: int = 0, gear: int = 2,
             drv_trq: int = 0, slp_trq: int = 0, handbrake: bool = False, door_open: bool = False):
        nonlocal press_val
        press_val = press_cbar
        emu.write_mem(0x40002AA5, bytes([0x40 if pedal else 0x00]))
        emu.write_mem(0x40002AA7, bytes([0x20 if pedal else 0x00]))
        emu.write_mem(0x40005F54, struct.pack(">h", speed))
        emu.write_mem(0x400026EB, bytes([gear]))
        emu.write_mem(0x400026C0, struct.pack(">i", drv_trq))
        emu.write_mem(0x400026C4, struct.pack(">i", slp_trq))
        emu.write_mem(0x400019DB, bytes([0x20 if handbrake else 0x00]))
        emu.write_mem(0x40006014, bytes([0x01]))
        emu.write_mem(0x400019F0, bytes([0x00 if door_open else 0x20]))
        emu.call(0x00020938)
        return (
            emu.read_mem(0x4000BFF4, 1)[0],                  # mh_state
            emu.read_mem(0x4000BFF5, 1)[0],                  # mh_flags
            struct.unpack(">H", emu.read_mem(0x4000BFF6, 2))[0],  # mh_timer
            emu.read_mem(0x40002796, 1)[0],                  # bRam40002796
        )

    # 1. Soft stop (15 bar) -> stays OFF
    st, fl, tm, b = step(pedal=True, press_cbar=1500, speed=0)
    assert st == 0 and b == 0x01

    # 2. Negative pressure (-5 = 0xFFFB) -> extsh works, stays OFF!
    st, fl, tm, b = step(pedal=True, press_cbar=-5, speed=0)
    assert st == 0

    # 3. Moving hard brake (35 bar @ 5 km/h) -> stays OFF!
    st, fl, tm, b = step(pedal=True, press_cbar=3500, speed=500)
    assert st == 0

    # 4. Standstill firm press (30.0 bar) -> ENGAGES HOLD (90s = 4500->4499)!
    st, fl, tm, b = step(pedal=True, press_cbar=3000, speed=0, gear=2)
    assert st == 1 and tm == 4499 and (b & 0x04) == 0x04 and (b & 0x98) == 0

    # 5. Release pedal in Neutral -> STAYS IN HOLD, pedal_was_released flag set!
    st, fl, tm, b = step(pedal=False, press_cbar=0, speed=0, gear=2)
    assert st == 1 and (fl & 1) == 1 and tm == 4498 and (b & 0x04) == 0x04

    # 6. Drive-off in 1st gear (torque 700 >= slope 0 + 600) -> COMFORT RELEASE (0x08)!
    st, fl, tm, b = step(pedal=False, press_cbar=0, speed=0, gear=3, drv_trq=700, slp_trq=0)
    assert st == 0 and tm == 0 and (b & 0x08) == 0x08 and (b & 0x04) == 0

    # 7. Re-engage, release pedal, then press >= 30 bar again -> MANUAL TOGGLE OFF + suppress!
    st, fl, tm, b = step(pedal=True, press_cbar=3200, speed=0)
    assert st == 1
    st, fl, tm, b = step(pedal=False, press_cbar=0, speed=0)
    assert st == 1 and (fl & 1) == 1
    st, fl, tm, b = step(pedal=True, press_cbar=3200, speed=0)
    assert st == 0 and (fl & 2) == 2 and (b & 0x08) == 0x08
    # Holding pedal down must NOT re-latch until released!
    st, fl, tm, b = step(pedal=True, press_cbar=3200, speed=0)
    assert st == 0
    st, fl, tm, b = step(pedal=False, press_cbar=0, speed=0)
    assert st == 0 and (fl & 2) == 0

    # 8. Handbrake pulled -> FAST RELEASE (0x10)!
    assert step(pedal=True, press_cbar=3000, speed=0)[0] == 1
    st, fl, tm, b = step(pedal=False, press_cbar=0, speed=0, handbrake=True)
    assert st == 0 and (b & 0x10) == 0x10

    # 9. Driver door opened -> FAST RELEASE (0x10)!
    assert step(pedal=True, press_cbar=3000, speed=0)[0] == 1
    st, fl, tm, b = step(pedal=False, press_cbar=0, speed=0, door_open=True)
    assert st == 0 and (b & 0x10) == 0x10

    # 10. Full 90-second (4500-tick) timeout -> releases cleanly on tick 4500!
    st, fl, tm, b = step(pedal=True, press_cbar=3000, speed=0)
    assert st == 1 and tm == 4499
    for _ in range(4498):
        st, fl, tm, b = step(pedal=False, press_cbar=0, speed=0)
        assert st == 1
    assert tm == 1
    st, fl, tm, b = step(pedal=False, press_cbar=0, speed=0)
    assert st == 0 and tm == 0 and (b & 0x08) == 0x08

    print("  10/10 Mercedes-HOLD PPC VLE binary tests: PASS!")


def run_end_to_end_pam_abs_tests(aj_rom: bytes, pam_log_rom: bytes, pam_live_rom: bytes) -> None:
    print("=== Test B: End-to-End Binary Execution (PAM S12X VBF -> 0x3AB -> ABS PPC VLE VBF) ===")
    abs_emu = PpcVleEmu(0x00020000, aj_rom)
    adas_reqs: List[Tuple[int, int]] = []
    consumer_calls = 0

    def stub_enqueue(e: PpcVleEmu):
        adas_reqs.append((e.r[3], s16(e.r[4])))

    def stub_consumer(e: PpcVleEmu):
        nonlocal consumer_calls
        consumer_calls += 1

    abs_emu.stubs[0x000F4FA0] = stub_enqueue
    abs_emu.stubs[0x000F5098] = stub_consumer

    def run_e2e(pam_emu: S12XEmu, rev_gear: int, speed_0p01: int, rear_229: bytes, front_2a0: bytes,
                abs_speed: int | None = None, handbrake: bool = False):
        adas_reqs.clear()
        pam_emu.ram[0x3343] = (rev_gear & 3) << 5
        pam_emu.ram[0x3383:0x3385] = struct.pack(">H", speed_0p01)
        pam_emu.ram[0x331F:0x3323] = rear_229
        pam_emu.ram[0x3317:0x331F] = front_2a0

        # Non-0x170 handle (19 = 0x229) must NOT emit 0x3AB and must preserve B
        ret = pam_emu.call_cave(19, fake_ret_b=0x42)
        assert ret == 0x42 and len(pam_emu.tx_calls) == 1 and pam_emu.tx_calls[0][0] == 19

        # 0x170 handle (20) emits 0x3AB on handle 16
        ret = pam_emu.call_cave(20, fake_ret_b=0x55)
        assert ret == 0x55 and len(pam_emu.tx_calls) == 2 and pam_emu.tx_calls[1][0] == 16
        frame_3ab = pam_emu.tx_calls[1][1]
        assert len(frame_3ab) == 8 and (sum(frame_3ab) & 0xFF) == 0xFF

        # Feed exact 8-byte CAN frame into ABS Volcano shadow RAM @ 0x4000BE99..0x4000BEA0
        abs_emu.write_mem(0x4000BE99, frame_3ab)
        spd_for_abs = speed_0p01 if abs_speed is None else abs_speed
        abs_emu.write_mem(0x40005F54, struct.pack(">h", spd_for_abs))
        abs_emu.write_mem(0x400019DB, bytes([0x20 if handbrake else 0x00]))
        prev_c = consumer_calls
        abs_emu.call(0x00020B50)
        assert consumer_calls == prev_c + 1  # original FUN_000f5098 ALWAYS called!
        return frame_3ab, list(adas_reqs)

    pam_log = S12XEmu(0x00780000, pam_log_rom)
    pam_liv = S12XEmu(0x00780000, pam_live_rom)

    rear_close = bytes([0x65, 0x00, 0x00, 0x1F])          # PDC active + RL_out = 31 (<=30cm)
    rear_clear = bytes([0x65, 0x00, 0x00, 0x00])
    front_close = bytes([0, 0, 0, 0, 0x30, 0x0F, 0xF0, 0x1F])  # FL_corner = 1 (<=30cm)
    front_clear = bytes([0, 0, 0, 0, 0x30, 0x0F, 0xF0, 0xFF])

    # 1. LOG mode (0x5A): PAM sets req=1 & decel=120 for logging, but ABS MUST IGNORE!
    f, reqs = run_e2e(pam_log, rev_gear=1, speed_0p01=300, rear_229=rear_close, front_2a0=front_clear)
    assert f[0] == 0x5A and (f[1] & 3) == 3 and f[2] == 120 and reqs == []

    # 2. LIVE mode (0xA5), Reversing @ 3 km/h (-300 in ABS) with rear <=30cm -> ABS brakes -6.00 m/s^2!
    f, reqs = run_e2e(pam_liv, rev_gear=1, speed_0p01=300, rear_229=rear_close, front_2a0=front_clear, abs_speed=-300)
    assert f[0] == 0xA5 and (f[1] & 3) == 3 and f[2] == 120 and reqs == [(3, -600)]

    # 3. LIVE mode, Forward @ 4 km/h with front FL_corner <=30cm -> ABS brakes -6.00 m/s^2!
    f, reqs = run_e2e(pam_liv, rev_gear=0, speed_0p01=400, rear_229=rear_clear, front_2a0=front_close, abs_speed=400)
    assert f[0] == 0xA5 and (f[1] & 3) == 1 and f[2] == 120 and reqs == [(3, -600)]

    # 4. Cross-direction rejection: Forward with rear obstacle -> NO BRAKE!
    f, reqs = run_e2e(pam_liv, rev_gear=0, speed_0p01=400, rear_229=rear_close, front_2a0=front_clear)
    assert (f[1] & 1) == 0 and f[2] == 0 and reqs == []

    # 5. Cross-direction rejection: Reversing with front obstacle -> NO BRAKE!
    f, reqs = run_e2e(pam_liv, rev_gear=1, speed_0p01=400, rear_229=rear_clear, front_2a0=front_close)
    assert (f[1] & 1) == 0 and f[2] == 0 and reqs == []

    # 6. Speed > 10 km/h (10.01 km/h = 1001) -> BOTH PAM and ABS block!
    f, reqs = run_e2e(pam_liv, rev_gear=0, speed_0p01=1001, rear_229=rear_clear, front_2a0=front_close, abs_speed=1001)
    assert (f[1] & 1) == 0 and reqs == []

    # 7. Even if PAM were spoofed at 3 km/h while ABS sees 15 km/h -> ABS HARD CAP BLOCKS!
    f, reqs = run_e2e(pam_liv, rev_gear=0, speed_0p01=300, rear_229=rear_clear, front_2a0=front_close, abs_speed=1500)
    assert (f[1] & 1) == 1 and reqs == []

    # 8. Handbrake pulled -> ABS BLOCKS!
    f, reqs = run_e2e(pam_liv, rev_gear=1, speed_0p01=300, rear_229=rear_close, front_2a0=front_clear, handbrake=True)
    assert reqs == []

    print("  8/8 End-to-End PAM(S12X) -> 0x3AB -> ABS(PPC VLE) binary tests: PASS!")


def main() -> int:
    aj_rom = bytes(VbfFile.load(AJ_VBF).get_block(0x00020000).data)
    pam_log_rom = bytes(VbfFile.load(PAM_LOG).get_block(0x00780000).data)
    pam_live_rom = bytes(VbfFile.load(PAM_LIV).get_block(0x00780000).data)

    run_abs_mercedes_hold_tests(aj_rom)
    run_end_to_end_pam_abs_tests(aj_rom, pam_log_rom, pam_live_rom)
    print("\nALL BINARY-LEVEL EMULATION TESTS PASSED 100%!")
    return 0


if __name__ == "__main__":
    sys.exit(main())
