#!/usr/bin/env python3
"""
Ford Kuga Mk2.5 ABS (TI TMS570 ARM Cortex-R Big-Endian Thumb-2)
VBF 2.3/2.4 + TMS570 SECDED Flash ECC + DATA_TRACE MCRC-64 + MISR-32 Verifier & Patcher

Targets:
  - GV61-14C036-FA (EXE @ 0x00020000, ECC @ 0xF0404000, Block 4 @ 0xFFFFFF02)
      SEG0: 0x00020000 .. 0x000202E8  (MCRC-64 @ 0x000202E8)
      SEG1: 0x00020300 .. 0x0002F4C8  (MCRC-64 @ 0x0002F4C8)
      SEG2: 0x0002F4D0 .. 0x0015D1EC  (MCRC-64 @ 0x0015D1EC)
  - GV61-14C381-CE (SIGCFG @ 0x00010000, ECC @ 0xF0402000)
      SIG : 0x00010000 .. 0x00013FFC  (MISR-32 @ 0x00013FFC)
"""

from __future__ import annotations
import struct
import sys
import zlib
from pathlib import Path
from typing import List, Tuple

sys.path.insert(0, r"D:\FF3.5 firmware mods\FF3.5\ABS\AJ_mod")
from aj_vbf_tool import VbfBlock, VbfFile, crc16_ccitt_false, misr32

DEFAULT_KUGA_FA_MOD = Path(r"D:\FF3.5 firmware mods\FF3.5\ABS\kuga 2\GV61-14C036-FA-gate04-acclow0-accssm.vbf")
DEFAULT_KUGA_CE     = Path(r"D:\FF3.5 firmware mods\FF3.5\ABS\kuga 2\GV61-14C381-CE.vbf")

# Verified TI TMS570 64-bit data-only SECDED ECC masks (xor 0xFC)
TMS570_ECC_MASKS = (
    0x4B2E4B2EB4D1B4D1,
    0x1557155715571557,
    0xA699A699A699A699,
    0x38E338E338E338E3,
    0xC0FCC0FCC0FCC0FC,
    0xFF00FF00FF00FF00,
    0xFF0000FFFF0000FF,
    0xFF0000FF00FFFF00,
)

# Precomputed byte table for TMS570 MCRC-64 (poly = 0x1B)
_MCRC64_TBL: List[int] = []
for _b in range(256):
    _c = _b << 56
    for _ in range(8):
        _c = (((_c << 1) ^ 0x1B) if (_c >> 63) else (_c << 1)) & 0xFFFFFFFFFFFFFFFF
    _MCRC64_TBL.append(_c)

KUGA_FA_SEGMENTS: List[Tuple[str, int, int]] = [
    ("SEG0", 0x00020000, 0x000202E8),
    ("SEG1", 0x00020300, 0x0002F4C8),
    ("SEG2", 0x0002F4D0, 0x0015D1EC),
]


def tms570_ecc_byte(data64: int) -> int:
    out = 0xFC
    for eb, mask in enumerate(TMS570_ECC_MASKS):
        if (data64 & mask).bit_count() & 1:
            out ^= 1 << eb
    return out


def tms570_data_trace_mcrc64(buf: bytes, start_addr: int) -> int:
    """Exact TMS570 DATA_TRACE MCRC-64 (CRC_CTRL2=0x10): addr%8==0 -> 00000000+w, addr%8==4 -> w+00000000."""
    assert len(buf) % 4 == 0
    tbl = _MCRC64_TBL
    c = 0
    for off in range(0, len(buf), 4):
        if ((start_addr + off) & 7) == 0:
            c = ((c << 8) & 0xFFFFFFFFFFFFFFFF) ^ tbl[c >> 56]
            c = ((c << 8) & 0xFFFFFFFFFFFFFFFF) ^ tbl[c >> 56]
            c = ((c << 8) & 0xFFFFFFFFFFFFFFFF) ^ tbl[c >> 56]
            c = ((c << 8) & 0xFFFFFFFFFFFFFFFF) ^ tbl[c >> 56]
            c = ((c << 8) & 0xFFFFFFFFFFFFFFFF) ^ tbl[(c >> 56) ^ buf[off]]
            c = ((c << 8) & 0xFFFFFFFFFFFFFFFF) ^ tbl[(c >> 56) ^ buf[off + 1]]
            c = ((c << 8) & 0xFFFFFFFFFFFFFFFF) ^ tbl[(c >> 56) ^ buf[off + 2]]
            c = ((c << 8) & 0xFFFFFFFFFFFFFFFF) ^ tbl[(c >> 56) ^ buf[off + 3]]
        else:
            c = ((c << 8) & 0xFFFFFFFFFFFFFFFF) ^ tbl[(c >> 56) ^ buf[off]]
            c = ((c << 8) & 0xFFFFFFFFFFFFFFFF) ^ tbl[(c >> 56) ^ buf[off + 1]]
            c = ((c << 8) & 0xFFFFFFFFFFFFFFFF) ^ tbl[(c >> 56) ^ buf[off + 2]]
            c = ((c << 8) & 0xFFFFFFFFFFFFFFFF) ^ tbl[(c >> 56) ^ buf[off + 3]]
            c = ((c << 8) & 0xFFFFFFFFFFFFFFFF) ^ tbl[c >> 56]
            c = ((c << 8) & 0xFFFFFFFFFFFFFFFF) ^ tbl[c >> 56]
            c = ((c << 8) & 0xFFFFFFFFFFFFFFFF) ^ tbl[c >> 56]
            c = ((c << 8) & 0xFFFFFFFFFFFFFFFF) ^ tbl[c >> 56]
    return c


def update_ecc_for_range(data_blk: VbfBlock, ecc_blk: VbfBlock, addr: int, length: int) -> None:
    """Recompute TMS570 SECDED ECC bytes only for 8-byte aligned qwords touched by [addr, addr+length)."""
    q_start = (addr - data_blk.addr) // 8
    q_end = (addr - data_blk.addr + length - 1) // 8
    for qi in range(q_start, q_end + 1):
        (d64,) = struct.unpack(">Q", data_blk.data[qi * 8 : (qi + 1) * 8])
        ecc_blk.data[qi] = tms570_ecc_byte(d64)


def recalc_kuga_fa(vbf: VbfFile, touched_ranges: List[Tuple[int, int]]) -> None:
    app_blk = vbf.blocks[1]   # 0x00020000
    ecc_blk = vbf.blocks[3]   # 0xF0404000
    b4_blk  = vbf.blocks[4]   # 0xFFFFFF02

    # 1. Recompute SEG0/SEG1/SEG2 MCRC-64
    for _, start, end in KUGA_FA_SEGMENTS:
        off0 = start - app_blk.addr
        off1 = end - app_blk.addr
        m64 = tms570_data_trace_mcrc64(bytes(app_blk.data[off0:off1]), start)
        app_blk.data[off1 : off1 + 8] = struct.pack(">Q", m64)
        touched_ranges.append((end, 8))

    # 2. Update TMS570 ECC only for touched qwords (preserves the 2 intentional factory ECC-test qwords!)
    for addr, length in touched_ranges:
        update_ecc_for_range(app_blk, ecc_blk, addr, length)

    # 3. Update Block 4 (0xFFFFFF02) = LE zlib.crc32(Block 1 + Block 3)
    c = zlib.crc32(app_blk.data)
    c = zlib.crc32(ecc_blk.data, c) & 0xFFFFFFFF
    b4_blk.data[:] = struct.pack("<I", c)

    # 4. Per-block CRC-16 and header file_checksum
    vbf.recalc_checksums(is_aj=False, is_ae=False)


def recalc_kuga_ce(vbf: VbfFile, touched_ranges: List[Tuple[int, int]]) -> None:
    sig_blk = vbf.blocks[0]   # 0x00010000
    ecc_blk = vbf.blocks[1]   # 0xF0402000

    # 1. Recompute MISR-32 @ 0x00013FFC
    m32 = misr32(bytes(sig_blk.data[0:0x3FFC]))
    sig_blk.data[0x3FFC:0x4000] = struct.pack(">I", m32)
    touched_ranges.append((0x00013FFC, 4))

    # 2. Update TMS570 ECC
    for addr, length in touched_ranges:
        update_ecc_for_range(sig_blk, ecc_blk, addr, length)

    # 3. Per-block CRC-16 and header file_checksum
    vbf.recalc_checksums(is_aj=False, is_ae=False)


def verify_kuga_fa(vbf: VbfFile) -> bool:
    ok = vbf.verify(is_aj=False, is_ae=False)
    app_blk, ecc_blk, b4_blk = vbf.blocks[1], vbf.blocks[3], vbf.blocks[4]
    for name, start, end in KUGA_FA_SEGMENTS:
        off0 = start - app_blk.addr
        off1 = end - app_blk.addr
        (stored,) = struct.unpack(">Q", app_blk.data[off1 : off1 + 8])
        calc = tms570_data_trace_mcrc64(bytes(app_blk.data[off0:off1]), start)
        s_ok = stored == calc
        ok &= s_ok
        print(f"  {name} 0x{start:08X}..0x{end:08X}: MCRC64 stored=0x{stored:016X} calc=0x{calc:016X} -> {'OK' if s_ok else 'FAIL'}")

    (stored_b4,) = struct.unpack("<I", b4_blk.data)
    calc_b4 = zlib.crc32(ecc_blk.data, zlib.crc32(app_blk.data)) & 0xFFFFFFFF
    b4_ok = stored_b4 == calc_b4
    ok &= b4_ok
    print(f"  Block 4 (0xFFFFFF02): stored_LE=0x{stored_b4:08X} calc=0x{calc_b4:08X} -> {'OK' if b4_ok else 'FAIL'}")

    # Check ECC (exact match except the 2 intentional factory ECC-test words)
    ecc_bad = sum(
        1 for i in range(len(ecc_blk.data))
        if tms570_ecc_byte(struct.unpack(">Q", app_blk.data[i * 8 : (i + 1) * 8])[0]) != ecc_blk.data[i]
    )
    ecc_ok = ecc_bad <= 2
    ok &= ecc_ok
    print(f"  TMS570 ECC (0xF0404000): {len(ecc_blk.data)-ecc_bad}/{len(ecc_blk.data)} match (factory test words={ecc_bad}) -> {'OK' if ecc_ok else 'FAIL'}")
    return ok


def verify_kuga_ce(vbf: VbfFile) -> bool:
    ok = vbf.verify(is_aj=False, is_ae=False)
    sig_blk, ecc_blk = vbf.blocks[0], vbf.blocks[1]
    (stored,) = struct.unpack(">I", sig_blk.data[0x3FFC:0x4000])
    calc = misr32(bytes(sig_blk.data[0:0x3FFC]))
    s_ok = stored == calc
    ok &= s_ok
    print(f"  SIGCFG MISR-32 @0x13FFC: stored=0x{stored:08X} calc=0x{calc:08X} -> {'OK' if s_ok else 'FAIL'}")
    ecc_bad = sum(
        1 for i in range(len(ecc_blk.data))
        if tms570_ecc_byte(struct.unpack(">Q", sig_blk.data[i * 8 : (i + 1) * 8])[0]) != ecc_blk.data[i]
    )
    ecc_ok = ecc_bad == 0
    ok &= ecc_ok
    print(f"  TMS570 ECC (0xF0402000): {len(ecc_blk.data)-ecc_bad}/{len(ecc_blk.data)} match -> {'OK' if ecc_ok else 'FAIL'}")
    return ok


if __name__ == "__main__":
    print("[Verify Kuga FA (friend's gate04-acclow0-accssm)]")
    fa = VbfFile.load(DEFAULT_KUGA_FA_MOD)
    ok = verify_kuga_fa(fa)
    recalc_kuga_fa(fa, [])
    rt_fa = fa.to_bytes() == DEFAULT_KUGA_FA_MOD.read_bytes()
    print(f"  Round-trip byte-exact: {'OK' if rt_fa else 'FAIL'}")
    ok &= rt_fa

    print("\n[Verify Kuga CE SIGCFG]")
    ce = VbfFile.load(DEFAULT_KUGA_CE)
    ok &= verify_kuga_ce(ce)
    recalc_kuga_ce(ce, [])
    rt_ce = ce.to_bytes() == DEFAULT_KUGA_CE.read_bytes()
    print(f"  Round-trip byte-exact: {'OK' if rt_ce else 'FAIL'}")
    ok &= rt_ce

    sys.exit(0 if ok else 1)
