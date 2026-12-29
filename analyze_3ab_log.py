#!/usr/bin/env python3
"""
PAM 0x3AB CAN Log Replay & Live-Log Decoder (Ford Focus Mk3.5 HS-CAN 6/14:).

Modes:
  --replay <logfile> : Simulates PAM 0x3AB v2 (Front + Rear directional) directly on
                       historical HS-CAN logs (uses 0x080, 0x1E0, 0x229, 0x2A0, 0x170).
  --decode <logfile> : Decodes real 0x3AB frames recorded with PAM3AB_LOG.vbf / PAM3AB_LIVE.vbf,
                       verifying checksum, alive continuity, and brake trigger events.
"""

from __future__ import annotations
import argparse
import sys
from pathlib import Path


def parse_hs_frames(path: Path):
    """Yield (ts_ms, can_id, data_bytes) for HS-CAN (6/14:) lines."""
    with path.open("r", encoding="latin1", errors="ignore") as f:
        for line in f:
            if not line.startswith("6/14:"):
                continue
            parts = line.split("\t")
            if len(parts) < 3:
                continue
            try:
                cid = int(parts[1].strip(), 16)
                data = bytes(int(x, 16) for x in parts[2].strip().split())
                ts_ms = float(parts[-2].strip()) if len(parts) >= 5 else 0.0
            except ValueError:
                continue
            yield ts_ms, cid, data


def replay_log(path: Path, trig_rear: int = 31, trig_front: int = 1, min_spd: int = 50, max_spd: int = 1000) -> None:
    buf_080 = bytearray(8)
    buf_1e0 = bytearray(8)
    buf_229 = bytearray(8)
    buf_2a0 = bytearray(8)

    cycles = 0
    triggers = []
    in_event = False
    ev_start = 0.0
    ev_dir = ""
    ev_max_spd = 0
    ev_cnt = 0

    for ts_ms, cid, data in parse_hs_frames(path):
        n = min(len(data), 8)
        if cid == 0x080:
            buf_080[:n] = data[:n]
        elif cid == 0x1E0:
            buf_1e0[:n] = data[:n]
        elif cid == 0x229:
            buf_229[:n] = data[:n]
        elif cid == 0x2A0:
            buf_2a0[:n] = data[:n]
        elif cid == 0x170:
            cycles += 1
            # Exact PAM v2 algorithm
            s0 = buf_229[3] & 0x1F
            s1 = ((buf_229[2] & 0x03) << 3) | (buf_229[3] >> 5)
            s2 = (buf_229[2] >> 2) & 0x1F
            s3 = ((buf_229[1] & 0x0F) << 1) | (buf_229[2] >> 7)
            rear_max = max(s0, s1, s2, s3)

            front_nibs = [buf_2a0[5] & 0x0F, buf_2a0[6] >> 4, buf_2a0[7] >> 4, buf_2a0[7] & 0x0F]
            nz = [v for v in front_nibs if v != 0]
            front_min = min(nz) if nz else 0x0F
            rev_gear = (buf_080[0] >> 5) & 0x03
            spd = (buf_1e0[4] << 8) | buf_1e0[5]  # 0.01 km/h
            pdc_act = (buf_229[0] & 0x01) != 0

            req = False
            direction = ""
            if min_spd <= spd <= max_spd:
                if rev_gear == 1 and pdc_act and rear_max >= trig_rear:
                    req = True
                    direction = "REVERSE"
                elif rev_gear == 0 and front_min == trig_front:
                    req = True
                    direction = "FORWARD"

            if req:
                if not in_event:
                    in_event = True
                    ev_start = ts_ms
                    ev_dir = direction
                    ev_max_spd = spd
                    ev_cnt = 1
                else:
                    ev_cnt += 1
                    if spd > ev_max_spd:
                        ev_max_spd = spd
            else:
                if in_event:
                    triggers.append((ev_start / 1000.0, ts_ms / 1000.0, ev_dir, ev_max_spd / 100.0, ev_cnt, rear_max, front_min))
                    in_event = False

    if in_event:
        triggers.append((ev_start / 1000.0, ts_ms / 1000.0, ev_dir, ev_max_spd / 100.0, ev_cnt, rear_max, front_min))

    print(f"\n[REPLAY] {path.name} ({cycles} x 0x170 cycles)")
    if not triggers:
        print("  -> 0 brake triggers (0 false positives!)")
    else:
        print(f"  -> {len(triggers)} brake trigger event(s):")
        for t0, t1, d, v, cnt, r5, fz in triggers:
            print(f"     t={t0:7.2f}..{t1:7.2f} s | dir={d:7s} | peak_spd={v:4.2f} km/h | frames={cnt:3d} | rear5={r5:2d} frontZ={fz}")


def decode_log(path: Path) -> None:
    total = 0
    bad_crc = 0
    drops = 0
    last_alive = None
    active_cnt = 0
    for ts_ms, cid, data in parse_hs_frames(path):
        if cid != 0x3AB or len(data) < 8:
            continue
        total += 1
        if (sum(data[:8]) & 0xFF) != 0xFF:
            bad_crc += 1
            continue
        b0, b1, b2, b3, b4, b5, b6, _ = data[:8]
        alive = (b1 >> 4) & 0x0F
        if last_alive is not None and ((last_alive + 1) & 0x0F) != alive:
            drops += 1
        last_alive = alive
        req = b1 & 1
        rev = (b1 >> 1) & 1
        spd = ((b5 << 8) | b6) / 100.0
        if req:
            active_cnt += 1
            if active_cnt <= 20:
                mode = "LIVE" if b0 == 0xA5 else ("LOG" if b0 == 0x5A else f"0x{b0:02X}")
                print(
                    f"  t={ts_ms/1000.0:7.2f}s [{mode}] {'REV' if rev else 'FWD'} "
                    f"decel=-{b2*0.05:.2f}m/s2 spd={spd:.2f}km/h rear5={b3} frontZ={b4} alive={alive}"
                )
    print(f"\n[DECODE] {path.name}: total_3AB={total}, bad_crc={bad_crc}, alive_gaps={drops}, active_reqs={active_cnt}")


def main() -> int:
    ap = argparse.ArgumentParser(description="PAM 0x3AB CAN log replay & decoder")
    ap.add_argument("--replay", nargs="+", type=Path, help="Replay PAM v2 logic on historical HS-CAN log(s)")
    ap.add_argument("--decode", nargs="+", type=Path, help="Decode real 0x3AB frames from log(s)")
    args = ap.parse_args()
    if args.replay:
        for p in args.replay:
            replay_log(p)
    if args.decode:
        for p in args.decode:
            decode_log(p)
    return 0


if __name__ == "__main__":
    sys.exit(main())
