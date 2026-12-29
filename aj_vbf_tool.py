#!/usr/bin/env python3
"""
Ford Focus Mk3.5 ABS (F1FC-14C036-AJ + F1FC-14C381-AE)
VBF 2.3/2.4 + MPC56xx Flash-Bus MISR-32 Verifier & Patcher

Verified segments from AJ ROM-CRC table @ 0x0012505C:
  SEG0 (AJ): 0x00020000 .. 0x000210F8  (stored MISR @ 0x000210F8)
  SEG1 (AJ): 0x00021100 .. 0x0003855C  (stored MISR @ 0x0003855C)
  SEG2 (AJ): 0x00038560 .. 0x001312D8  (stored MISR @ 0x001312D8)
  SEG3 (AE): 0x00014000 .. 0x0001BFFC  (stored MISR @ 0x0001BFFC)
"""

from __future__ import annotations
import argparse
import re
import struct
import sys
import zlib
from dataclasses import dataclass
from pathlib import Path
from typing import List, Tuple

DEFAULT_AJ_VBF = Path(r"C:\UCDS_V3\Downloads\F1FC-14C036-AJ.vbf")
DEFAULT_AE_VBF = Path(r"C:\UCDS_V3\Downloads\F1FC-14C381-AE.vbf")

MISR_POLY = 0x00400007

# (name, start_addr, end_addr_exclusive_and_crc_addr)
AJ_SEGMENTS = [
    ("SEG0", 0x00020000, 0x000210F8),
    ("SEG1", 0x00021100, 0x0003855C),
    ("SEG2", 0x00038560, 0x001312D8),
]
AE_SEGMENTS = [
    ("SEG3", 0x00014000, 0x0001BFFC),
]


def misr32(buf: bytes) -> int:
    """MPC56xx flash-bus snoop MISR-32 (0xFFFD0400), poly=0x00400007, init=0."""
    if len(buf) % 4 != 0:
        raise ValueError(f"MISR-32 buffer length must be multiple of 4, got {len(buf)}")
    m = 0
    for (w,) in struct.iter_unpack(">I", buf):
        fb = (m >> 31) & 1
        m = ((m << 1) & 0xFFFFFFFF) ^ (MISR_POLY if fb else 0) ^ w
    return m


def crc16_ccitt_false(data: bytes) -> int:
    """Standard VBF block CRC-16/CCITT-FALSE (poly=0x1021, init=0xFFFF)."""
    crc = 0xFFFF
    for b in data:
        crc ^= b << 8
        for _ in range(8):
            if crc & 0x8000:
                crc = ((crc << 1) ^ 0x1021) & 0xFFFF
            else:
                crc = (crc << 1) & 0xFFFF
    return crc


@dataclass
class VbfBlock:
    addr: int
    data: bytearray
    crc16: int


class VbfFile:
    def __init__(self, header_bytes: bytes, blocks: List[VbfBlock]):
        self.header_bytes = header_bytes
        self.blocks = blocks

    @classmethod
    def load(cls, path: Path) -> "VbfFile":
        raw = path.read_bytes()
        depth = 0
        in_hdr = False
        end_idx = -1
        for i, b in enumerate(raw):
            if b == ord("{"):
                depth += 1
                in_hdr = True
            elif b == ord("}"):
                depth -= 1
                if in_hdr and depth == 0:
                    end_idx = i + 1
                    break
        if end_idx < 0:
            raise ValueError(f"Could not find VBF header end in {path}")
        hdr = raw[:end_idx]
        pos = end_idx
        blocks: List[VbfBlock] = []
        while pos < len(raw):
            if pos + 8 > len(raw):
                raise ValueError(f"Truncated block header at 0x{pos:X}")
            addr, length = struct.unpack(">II", raw[pos : pos + 8])
            data = bytearray(raw[pos + 8 : pos + 8 + length])
            if len(data) != length:
                raise ValueError(f"Truncated block data at 0x{pos:X}")
            (crc16,) = struct.unpack(">H", raw[pos + 8 + length : pos + 10 + length])
            blocks.append(VbfBlock(addr=addr, data=data, crc16=crc16))
            pos += 10 + length
        return cls(hdr, blocks)

    def get_header_file_checksum(self) -> int:
        hdr_text = self.header_bytes.decode("latin1")
        m = re.search(r"file_checksum\s*=\s*0x([0-9A-Fa-f]+)\s*;", hdr_text)
        if not m:
            raise ValueError("file_checksum not found in VBF header")
        return int(m.group(1), 16)

    def calc_file_checksum(self) -> int:
        """VBF file_checksum = CRC32 over the entire binary body (all block headers, payloads, and CRC16s)."""
        crc = 0
        for blk in self.blocks:
            crc = zlib.crc32(struct.pack(">II", blk.addr, len(blk.data)), crc)
            crc = zlib.crc32(blk.data, crc)
            crc = zlib.crc32(struct.pack(">H", blk.crc16), crc)
        return crc & 0xFFFFFFFF

    def get_block(self, addr: int) -> VbfBlock:
        for blk in self.blocks:
            if blk.addr == addr:
                return blk
        raise KeyError(f"Block 0x{addr:08X} not found")

    def recalc_checksums(self, is_aj: bool = False, is_ae: bool = False) -> None:
        if is_aj:
            app_blk = self.get_block(0x00020000)
            # Update SEG0, SEG1, SEG2 MISR-32
            for name, start, end in AJ_SEGMENTS:
                off0 = start - 0x00020000
                off1 = end - 0x00020000
                m = misr32(bytes(app_blk.data[off0:off1]))
                app_blk.data[off1 : off1 + 4] = struct.pack(">I", m)
            # Update Block 2 (0xFFFFFF02) = LE zlib.crc32(Block 1)
            blk2 = self.get_block(0xFFFFFF02)
            c32 = zlib.crc32(app_blk.data) & 0xFFFFFFFF
            blk2.data[:] = struct.pack("<I", c32)

        if is_ae:
            sig_blk = self.get_block(0x00014000)
            for name, start, end in AE_SEGMENTS:
                off0 = start - 0x00014000
                off1 = end - 0x00014000
                m = misr32(bytes(sig_blk.data[off0:off1]))
                sig_blk.data[off1 : off1 + 4] = struct.pack(">I", m)

        # Recalculate per-block CRC16
        for blk in self.blocks:
            blk.crc16 = crc16_ccitt_false(blk.data)

        # Recalculate header file_checksum
        new_fc = self.calc_file_checksum()
        hdr_text = self.header_bytes.decode("latin1")
        new_hdr_text, n = re.subn(
            r"(file_checksum\s*=\s*)0x[0-9A-Fa-f]+(\s*;)",
            rf"\g<1>0x{new_fc:08X}\g<2>",
            hdr_text,
            count=1,
        )
        if n != 1:
            raise RuntimeError("Failed to update file_checksum in header")
        self.header_bytes = new_hdr_text.encode("latin1")

    def to_bytes(self) -> bytes:
        out = bytearray(self.header_bytes)
        for blk in self.blocks:
            out += struct.pack(">II", blk.addr, len(blk.data))
            out += blk.data
            out += struct.pack(">H", blk.crc16)
        return bytes(out)

    def save(self, path: Path) -> None:
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(self.to_bytes())

    def verify(self, is_aj: bool = False, is_ae: bool = False) -> bool:
        ok = True
        hdr_fc = self.get_header_file_checksum()
        calc_fc = self.calc_file_checksum()
        fc_ok = hdr_fc == calc_fc
        ok &= fc_ok
        print(f"  VBF file_checksum : stored=0x{hdr_fc:08X} calc=0x{calc_fc:08X} -> {'OK' if fc_ok else 'FAIL'}")

        for i, blk in enumerate(self.blocks):
            c16 = crc16_ccitt_false(blk.data)
            b_ok = c16 == blk.crc16
            ok &= b_ok
            print(
                f"  Block {i} @0x{blk.addr:08X} ({len(blk.data):7d} B): "
                f"crc16 stored=0x{blk.crc16:04X} calc=0x{c16:04X} -> {'OK' if b_ok else 'FAIL'}"
            )

        if is_aj:
            app_blk = self.get_block(0x00020000)
            for name, start, end in AJ_SEGMENTS:
                off0 = start - 0x00020000
                off1 = end - 0x00020000
                (stored,) = struct.unpack(">I", app_blk.data[off1 : off1 + 4])
                calc = misr32(bytes(app_blk.data[off0:off1]))
                s_ok = stored == calc
                ok &= s_ok
                print(
                    f"  {name} 0x{start:08X}..0x{end:08X}: "
                    f"MISR stored=0x{stored:08X} calc=0x{calc:08X} -> {'OK' if s_ok else 'FAIL'}"
                )
            blk2 = self.get_block(0xFFFFFF02)
            (stored_b2,) = struct.unpack("<I", blk2.data)
            calc_b2 = zlib.crc32(app_blk.data) & 0xFFFFFFFF
            b2_ok = stored_b2 == calc_b2
            ok &= b2_ok
            print(
                f"  Block 2 (0xFFFFFF02): stored_LE=0x{stored_b2:08X} "
                f"zlib.crc32(blk1)=0x{calc_b2:08X} -> {'OK' if b2_ok else 'FAIL'}"
            )

        if is_ae:
            sig_blk = self.get_block(0x00014000)
            for name, start, end in AE_SEGMENTS:
                off0 = start - 0x00014000
                off1 = end - 0x00014000
                (stored,) = struct.unpack(">I", sig_blk.data[off1 : off1 + 4])
                calc = misr32(bytes(sig_blk.data[off0:off1]))
                s_ok = stored == calc
                ok &= s_ok
                print(
                    f"  {name} 0x{start:08X}..0x{end:08X}: "
                    f"MISR stored=0x{stored:08X} calc=0x{calc:08X} -> {'OK' if s_ok else 'FAIL'}"
                )

        return ok


def patch_block(blk: VbfBlock, addr: int, payload: bytes, expected_old: bytes | None = None) -> None:
    off = addr - blk.addr
    if off < 0 or off + len(payload) > len(blk.data):
        raise ValueError(f"Patch 0x{addr:08X} ({len(payload)} B) out of block 0x{blk.addr:08X}")
    old = bytes(blk.data[off : off + len(payload)])
    if expected_old is not None and old != expected_old:
        raise ValueError(
            f"Patch mismatch at 0x{addr:08X}: expected {expected_old.hex()}, found {old.hex()}"
        )
    blk.data[off : off + len(payload)] = payload


def main() -> int:
    ap = argparse.ArgumentParser(description="AJ/AE VBF + MISR-32 verifier & round-trip checker")
    ap.add_argument("--aj", type=Path, default=DEFAULT_AJ_VBF)
    ap.add_argument("--ae", type=Path, default=DEFAULT_AE_VBF)
    ap.add_argument("--roundtrip", action="store_true", help="Test byte-exact round-trip rebuild")
    args = ap.parse_args()

    all_ok = True
    if args.aj.exists():
        print(f"[AJ] {args.aj}")
        aj = VbfFile.load(args.aj)
        all_ok &= aj.verify(is_aj=True)
        if args.roundtrip:
            aj.recalc_checksums(is_aj=True)
            rt_ok = aj.to_bytes() == args.aj.read_bytes()
            all_ok &= rt_ok
            print(f"  Round-trip byte-exact: {'OK' if rt_ok else 'FAIL'}")

    if args.ae.exists():
        print(f"[AE] {args.ae}")
        ae = VbfFile.load(args.ae)
        all_ok &= ae.verify(is_ae=True)
        if args.roundtrip:
            ae.recalc_checksums(is_ae=True)
            rt_ok = ae.to_bytes() == args.ae.read_bytes()
            all_ok &= rt_ok
            print(f"  Round-trip byte-exact: {'OK' if rt_ok else 'FAIL'}")

    return 0 if all_ok else 1


if __name__ == "__main__":
    sys.exit(main())
