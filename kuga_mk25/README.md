# Ford Kuga Mk2.5 (Automatic Transmission, EPB, CVM) — PAM `0x3AB` Directional Auto-Brake
## Complete Technical Specification, Binary Map & AI Audit Guide

This document contains every verified address, checksum algorithm, machine-code detail, dual-AI audit finding, and reproduction command for the **Ford Kuga Mk2.5 PAM `0x3AB` directional emergency auto-brake** modification. It is written so any engineer or AI auditor can independently verify every byte from scratch.

---

## 1. Vehicle Scope & File Inventory

- **Target vehicle:** Ford Kuga Mk2.5, **Automatic Transmission**, **EPB** (Electronic Parking Brake), **CVM (`0x269` Active City Stop)** present.
- **Mod scope:** **ONLY PAM `0x3AB` directional emergency auto-brake** (NO Mercedes-HOLD). All existing friend ABS mods (**`gate04`**, **`acclow0`**, **`accssm`** Stop&Go) are **100% preserved byte-for-byte**.
- **Factory ADAS untouched:** CVM (`0x269`, `MB[34]`) and CCM (`0x1A8`, `MB[31]`) have **0 modified bytes**.

| File | Module / MCU | Purpose |
|---|---|---|
| `GV61-14C381-CE_PAM3AB.vbf` | ABS SIGCFG (`0x760`, TMS570) | Reassigns unused RX `MB[44]` (`0x683` → **`0x3AB`**) |
| `GV61-14C036-FA-gate04-acclow0-accssm-PAM3AB.vbf` | ABS EXE (`0x760`, TMS570 ARM Thumb-2 BE) | Preserves `gate04/acclow0/accssm` + adds `0x3AB` brake client `@0x00100E5C` |
| `F1ET-14C090-BH_KugaAT_PAM3AB_LOG.vbf` | PAM EXE (`0x736`, HCS12X) | **Stage 1 DRY-RUN (`B0 = 0x5A`)**: transmits `0x3AB` on HS-CAN for logging; ABS ignores braking |
| `F1ET-14C090-BH_KugaAT_PAM3AB_LIVE.vbf` | PAM EXE (`0x736`, HCS12X) | **Stage 2 LIVE (`B0 = 0xA5`)**: directional front/rear emergency braking (`<= 30 cm`, `0.5..10 km/h`) |
| `GJ5T-14C647-SB.VBF` | PAM Calibration (`0x736`, DATA) | **Untouched stock Kuga ST-Line calibration** (`SHA-256: d78e4131b12ddef1...`) |

---

## 2. Integrity, Checksum & ECC Architecture (100% Verified)

### A. ABS EXE (`GV61-14C036-FA`, TI TMS570 Cortex-R4F Big-Endian)
1. **TMS570 `DATA_TRACE` MCRC-64 (`CRC_CTRL2 = 0x10`, `poly = 0x1B`, `A_0lo_4hi`):**
   - For each 32-bit word `w` at address `addr`: if `addr % 8 == 0`, feed `0x00000000 || w`; if `addr % 8 == 4`, feed `w || 0x00000000`.
   - `SEG0`: `0x00020000..0x000202E8` (stored `@0x000202E8`, 8 B)
   - `SEG1`: `0x00020300..0x0002F4C8` (stored `@0x0002F4C8`, 8 B)
   - `SEG2`: `0x0002F4D0..0x0015D1EC` (stored `@0x0015D1EC`, 8 B — recalculated for our patch)
2. **TMS570 64-bit Data-Only SECDED Flash ECC (`Block 3 @ 0xF0404000`, 162,376 B):**
   - Standard TMS570 SECDED matrix (`xor 0xFC`) per 64-bit aligned flash word.
   - `162,374 / 162,376` exact match; the 2 intentional factory ECC-test words at `0x000202F0` and `0x000202F8` are preserved untouched.
3. **VBF Block 4 (`0xFFFFFF02`, 4 B):** Little-endian `zlib.crc32(Block 1 + Block 3)`.
4. **Per-block CRC-16 (CCITT) & VBF `file_checksum` (`zlib.crc32` over full binary body).**

### B. ABS SIGCFG (`GV61-14C381-CE`)
1. **Hardware MISR-32 (`poly = 0x00400007`, `init = 0`):** `0x00010000..0x00013FFC`, stored `@0x00013FFC`.
2. **TMS570 Flash ECC (`Block 1 @ 0xF0402000`, 2,048 B):** `2,048 / 2,048` exact match.
3. **Per-block CRC-16 & VBF `file_checksum`.**

### C. PAM EXE (`F1ET-14C090-BH`, Freescale HCS12X)
- No RSA signature (Block 1 `@0x007FBC00` is `VPEB` + `1020` bytes of `0xFF`).
- Per-block CRC-16 & VBF `file_checksum` verified.

---

## 3. Exact Binary Patch Map

### A. ABS SIGCFG (`GV61-14C381-CE_PAM3AB.vbf`)
- **Only 6 bytes changed in Block 0:**
  - `0x00011C98..0x00011C9B`: `MB[44]` ID changed from `0x683` (`0x9A0C0000`) → **`0x3AB`** (`0x8EAC0000`).
  - `0x00013FFC..0x00013FFF`: updated MISR-32 (`0x54E335E8`).
- **Volcano descriptor `@0x000126B0`:** maps `MB[44]` (`0x3AB`, DLC=8, standard 11-bit ID) directly into shadow RAM **`0x0800BD9A..0x0800BDA1`**.
- `MB[34]` (`0x269` CVM) and `MB[31]` (`0x1A8` CCM) are 100% untouched.

### B. ABS EXE (`GV61-14C036-FA-gate04-acclow0-accssm-PAM3AB.vbf`)
- **Hook `@0x00159F24`:** `bl 0x10e042` (`f7b4f88d`) → **`bl 0x100e5c`** (`f7a6ff9a`) inside void scheduler `0x159F00..0x159F34`.
- **Code cave `@0x00100E5C..0x00100F19` (190 B / 288 B limit):** placed inside verified 0-reference dead function `0x00100E5C..0x00100F7C` (0 `BL`, 0 `B.W`, 0 `Bcc.W`, 0 16-bit branches, 0 32-bit pointers, 0 `MOVW`/`MOVT`, 0 `ADR` across the entire 1.3 MB image).
- **Friend's existing mods preserved 100%:** `0x000B6558..0x000B668B` (`accssm` cave) and `0x0015C8C6` (`bl 0xb6558`) have 0 changed bytes.
- **ABS Cave Logic (`0x00100E5C`):**
  1. Saves `{r4, r5, r6, r7, lr}` and calls original `bl 0x10e042` (factory CMbB/ACS `0x1A` handler untouched).
  2. Reads `0x3AB` frame from Volcano shadow RAM **`0x0800BD9A..0x0800BDA1`**.
  3. Requires `B0 == 0xA5` (LIVE; `0x5A` LOG frames are ignored).
  4. Validates 8-bit complement checksum: `sum(B0..B7) & 0xFF == 0xFF`.
  5. Validates 4-bit rolling alive counter (`B1 >> 4`) using scratch SRAM **`0x0800BF16..0x0800BF17`** (strictly above Volcano end `0x0800BF14` and below FA BSS `0x0800BF34`): blocks braking if frozen for `>= 10` ticks.
  6. Requires `BrakeReqActive` (`(B1 & 1) != 0`).
  7. **Hard speed cap:** `|*(s16*)0x08007642| <= 1000` (`10.00 km/h`, handles both positive forward and negative reverse signed `s16`, including `-32768`).
  8. **Handbrake / EPB interlock:** reads `0x0C8` byte 3 bit 6 via `ldrb.w r0, [r4, #-4]` (`0x0800BD96 & 0x40`); blocks braking if set (`1 = Engaged`).
  9. **Decel bounds & native torque conversion:** requires `20 <= B2 <= 160` (clipped to `160`), computes `r0 = B2 * 50` (`0.01 bar`: `raw=120 -> 6000 = 60.0 bar`, max `8000 = 80.0 bar`), calls native **`bl 0x127644`** (converts `0.01 bar` → brake torque using vehicle gain `K = 5434..6870 @ 0x08007338`, producing `~5.3–6.6 m/s²` across all 5 Kuga variants), guards `r0 > 0`, and calls:
     - `0x14B0A2(0x1A, 2, r0, 0xFFFFFFFF)` (native CMbB/ACS `0x1A` arbitration; automatically cleared every cycle by `0x14B00A` — no hydraulic latch!)
     - `0x15B3F2(0, 0x1A, 0x0F)` (front axle valve mode)
     - `0x15B3F2(1, 0x1A, 0x0F)` (rear axle valve mode)
  10. Restores `{r4, r5, r6, r7, pc}`.

### C. PAM EXE (`F1ET-14C090-BH_KugaAT_PAM3AB_{LOG,LIVE}.vbf`, HCS12X)
- **`TX[16]` (`@0x7F6507`):** reassigned from debug ID `0x6D0` (`0xDA00`) → **`0x3AB`** (`0x7560`, TX buffer `$32FF..$3306`).
- **Hook (`@0x7F66BA`):** intercepts `TX[20]` (`0x170`) transmission call → `CALL $6A99, $FD`.
- **Code cave (`@0x7F6A99`, logical `$6A99`, 349 B inside 1,930 B of `0x3F` padding):**
  - Preserves return value `B` and `SP`; calls original `0x170` TX first.
  - Extracts rear max 5-bit sensor value from `0x229` (`$331F..$3322`), front min non-zero nibble across the 4 real front sensors from `0x2A0` (`$331C..$331E`), and speed from `0x1E0` (`$3383..$3384`, `0.01 km/h`, active window `0.50..10.00 km/h`).
  - **AT PRNDL directional gate (`0x0D0`, verified in PAM FW `@0x7A95BA..0x7A9620`):**
    - Validity bit: requires `($32BE & 0x10) != 0` (`GearPositionValid`).
    - Gear nibble (`$32C0 >> 4`):
      - `0` (P), `2` (N), `>= 12` (Invalid): **NEVER brake**.
      - `1` (R): rejects PDC-off (`$331F == 0x60`), triggers if `rear_max_5bit >= 31` (`<= 30 cm`).
      - `3..11` (D / S / M): triggers if `front_min_zone == 1` (`<= 30 cm`).

---

## 4. `0x3AB` CAN Frame Format (DLC = 8)

| Byte | Field | Description |
|---|---|---|
| `B0` | `ModeMagic` | `0x5A` = **LOG** (ABS ignores), `0xA5` = **LIVE** (ABS accepts) |
| `B1` | `Flags + Alive` | Bits `7..4`: 4-bit rolling alive counter (`0..15`); Bit `1`: `DirReverse`; Bit `0`: `BrakeReqActive` |
| `B2` | `ReqLevel` | `0` when inactive, `120` when active (`120 * 50 = 6000 = 60.0 bar`, max clip `160 -> 80.0 bar`) |
| `B3` | `RearMax5bit` | Max of the 4 rear 5-bit sensors from `0x229` (`31` = `<= 30 cm`) |
| `B4` | `FrontMinZone` | Min non-zero nibble of the 4 real front sensors from `0x2A0` (`1` = `<= 30 cm`, `0x0F` = clear) |
| `B5..B6` | `Speed_0p01` | Big-endian `u16` vehicle speed (`0.01 km/h/LSB`) from `0x1E0` |
| `B7` | `Checksum` | `(~(B0 + B1 + B2 + B3 + B4 + B5 + B6)) & 0xFF` (so `sum(B0..B7) & 0xFF == 0xFF`) |

---

## 5. Dual-AI Audit History (Already Found & Fixed)

Two independent audits (Gemini + Claude Opus 5.6 using Unicorn Cortex-R5 on the real VBF bytes) caught and resolved the following issues prior to this release:
1. **`0x000C50FA` live callback** (`0x0C50E6: movw/movt 0x0C50FB`) → restored stock.
2. **`0x0010E0B2` live CMbB/ACS supervisor** (`0x15CD1A: b.w 0x10E0B2`) → restored stock (150/150 Unicorn RAM vectors identical to stock/base); relocated to verified 0-ref `0x00100E5C`.
3. **`MB[44]` shadow RAM** was `0x0800BD9A` (CE descriptor `0x126B0`), not `0x0800BDC1` (`MB[45]` `0x6B1`) → fixed to `0x0800BD9A`.
4. **Handbrake bit** was `0x0800BD96 & 0x40` (`0x0C8` b3 bit 6), not `0x0800BDCE` (`0x280`) → fixed to `0x0800BD96 & 0x40`.
5. **`0x127644` unit** is `0.01 bar` (`K = 5434..6870`), not `cm/s²` → fixed `movs r0, #5` → `movs r0, #50` (`raw=120 -> 60.0 bar`, `~5.3–6.6 m/s²`).
6. **Scratch SRAM** moved from `0x0800BF10..11` (inside Volcano tail `0x0800BC40..0x0800BF14`) → `0x0800BF16..17`.
7. **PAM Reverse PDC gate** changed from `$331F & 1` (missed active states `2/A/C`) → `$331F != 0x60` (blocks PDC-off stale fade-out while allowing all active states).

---

## 6. Mandatory On-Car Verification Checklist (Start with `LOG` Mode!)

1. **Flash Stage 1:** `GV61-14C381-CE_PAM3AB.vbf` + `GV61-14C036-FA-gate04-acclow0-accssm-PAM3AB.vbf` + **`F1ET-14C090-BH_KugaAT_PAM3AB_LOG.vbf`** (keep stock `GJ5T-14C647-SB.VBF`).
2. **Verify 0 DTCs** on ABS (`0x760`) and PAM (`0x736`) after ignition cycle.
3. **Record HS-CAN during normal parking & EPB toggle** and verify before flashing `LIVE`:
   - `0x3AB` frames appear on HS-CAN with `B0 = 0x5A` (confirms Kuga PAM transmits `0x170` and our hook fires).
   - `0x0C8` byte 3 bit 6 (`0x40`) toggles cleanly `0` (released) / `1` (engaged) with the Kuga's **EPB** (if EPB leaves it stuck at `1`, `0x3AB` braking would be blocked).
   - `0x0D0` gear nibble (`b2 >> 4`) and validity bit (`b0 & 0x10`) match `P=0, R=1, N=2, D/S/M=3..11`.
   - No false `BrakeReqActive=1` flags in `0x3AB` during normal maneuvers.
4. **Stage 2 (`LIVE` mode):** Only after `LOG` verification is clean, flash `F1ET-14C090-BH_KugaAT_PAM3AB_LIVE.vbf` and test with a soft cardboard box at `< 5 km/h`.
   - **Note on Automatic Transmission creep:** PAM drops the brake request below `0.50 km/h`, so after stopping an AT vehicle in D/R can creep forward again if the driver does not press the brake pedal.

---

## 7. How to Reproduce & Run the Test Suite

```powershell
# 1. Verify all checksums, strict byte diffs, Thumb-2 BE & S12X end-to-end emulation:
python test_kuga_emu.py

# 2. Rebuild from source VBFs (if base VBFs are placed in parent folder):
python build_kuga_pam3ab.py
python build_kuga_at_pam_3ab.py
```

### Suggested Prompt for Independent AI Re-Audit
> "Please perform a zero-trust, read-only binary audit of the Ford Kuga Mk2.5 PAM `0x3AB` auto-brake VBFs in this folder (`GV61-14C381-CE_PAM3AB.vbf`, `GV61-14C036-FA-gate04-acclow0-accssm-PAM3AB.vbf`, `F1ET-14C090-BH_KugaAT_PAM3AB_LOG.vbf`, `F1ET-14C090-BH_KugaAT_PAM3AB_LIVE.vbf`, `GJ5T-14C647-SB.VBF`). Read `KUGA_MK25_TECHNICAL_GUIDE.md` for context, then independently verify from the raw binaries: (1) all VBF CRC-16, file_checksum, Block 4 CRC-32, TMS570 MCRC-64, MISR-32, and TMS570 Flash ECC; (2) that `0x00100E5C..0x00100F7C` has zero references (including `BL`, `B.W`, `Bcc.W`, `MOVW/MOVT`, pointers); (3) Unicorn Cortex-R5 emulation of `0x00100E5C` through real `0x127644` and `0x14B0A2`/`0x15B3F2` with `0x0800BD9A` shadow RAM, `0x0800BD96 & 0x40` handbrake, and `0x0800BF16..17` scratch SRAM; (4) HCS12X emulation of the AT PAM cave (`$6A99`) and `$32F7..$3306` RAM safety."
