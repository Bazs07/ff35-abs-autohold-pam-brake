# Ford Focus Mk3.5 — `F1FC-14C036-AJ` + `F1FC-14C381-AE` + `F1ET-14C090-BH`
## Mercedes-HOLD (Manual Transmission Auto-Hold) + PAM `0x3AB` Directional Auto-Brake

All firmware images, assembly caves, and checksums are 100% statically verified:
- **ABS EXE (`F1FC-14C036-AJ`, MPC56xx PowerPC VLE):** 3/3 hardware flash-bus MISR-32 segments (`0x000210F8`, `0x0003855C`, `0x001312D8`), VBF Block 2 (`0xFFFFFF02`) LE `zlib.crc32`, per-block CRC-16, VBF `file_checksum`, Ghidra PowerPC VLE decompilation, and binary-level machine-code emulation.
- **ABS SIGCFG (`F1FC-14C381-AE`):** `SEG3` MISR-32 (`0x0001BFFC`), block CRC-16, and VBF `file_checksum`.
- **PAM EXE (`F1ET-14C090-BH`, Freescale HCS12X):** 341/341 bytes clean S12X disassembly, block CRC-16, VBF `file_checksum`, end-to-end binary emulation, and replay validation against 28 real vehicle HS-CAN logs (305,672 `0x170` cycles).
- **Factory ADAS untouched:** CVM Active City Stop (`0x269`) and CCM ACC/CMbB (`0x1A8`) have **0 modified bytes**.

---

## 1. Generated VBF Images

| File | Module | Description |
|---|---|---|
| `F1FC-14C036-AJ_MercedesHold.vbf` | ABS (`0x760`) | **Mercedes-HOLD only** (`@0x00020938`, 522 B) — standalone flash, works with stock `-AE` SIGCFG |
| `F1FC-14C036-AJ_MercedesHold_PAM3AB.vbf` | ABS (`0x760`) | **Mercedes-HOLD** (`@0x00020938`) + **PAM `0x3AB` emergency brake client** (`@0x00020B50`, 274 B, hard `<= 10 km/h` speed cap) |
| `F1FC-14C381-AE_PAM3AB.vbf` | ABS SIGCFG (`0x760`) | Reassigns unused RX `MB[44]` (`@0x000166BC`): `0x683` → **`0x3AB`** (Volcano shadow RAM `0x4000BE99..0x4000BEA0`) |
| `F1ET-14C090-BH_PAM3AB_LOG.vbf` | PAM (`0x736`) | **DRY-RUN / LOG mode (`B0 = 0x5A`)**: transmits `0x3AB` on HS-CAN for logging; ABS ignores braking requests |
| `F1ET-14C090-BH_PAM3AB_LIVE.vbf` | PAM (`0x736`) | **LIVE mode (`B0 = 0xA5`)**: directional front (`0x2A0`) & rear (`0x229`) emergency braking (`<= 30 cm`, `0.5..10 km/h`, `-6.0 m/s²`) |

---

## 2. Features & Safety Architecture

### A. Mercedes-HOLD (Manual Auto-Hold)
- **Zero interference with normal driving/parking:** executes stock `FUN_000f9b78()` untouched first. Soft stops behave 100% stock.
- **Activation:** at standstill (`sRam40005f54 < 100`), a firm brake press (`>= 30.0 bar`, `FUN_00088f94(uRam40001c20) >= 3000`) latches HOLD if engine is running, ABS/HSA is fault-free, handbrake is released, and driver door is closed.
- **Hold state:** holds on flat ground and in Neutral (`cRam400026eb == 2`) using native SSM hydraulic clamping (`FUN_000f5b14`), keeping brake lights (`0x2D0 StopLampBrkRq`) ON and reporting native `HillStartAssist = Active`.
- **Safe release:**
  - **Smooth launch (comfort release):** in gear (`cRam400026eb != 2`) once drive torque exceeds slope torque + margin (`|iRam400026c0| >= |iRam400026c4| + 600`).
  - **Manual toggle-off:** releasing the brake and pressing firmly (`>= 30.0 bar`) again disables HOLD with re-latch suppression until pedal release.
  - **Thermal safety timeout:** automatic comfort release after **90 seconds** (`4500` ticks @ 20 ms) to prevent solenoid coil overheating.
  - **Immediate fast release:** handbrake pulled (`0x0C8`), driver door opened (`0x360`), or any HSA/ABS fault / engine stop.

### B. PAM `0x3AB` → ABS Directional Emergency Braking
- **Directional filtering (PAM S12X):** reads `ReverseGear` (`0x080 b0`: `(b0 >> 5) & 3`) and vehicle speed (`0x1E0 b4..b5`, `0.01 km/h`):
  - **Reverse (`ReverseGear == 1`):** monitors the 4 rear 5-bit sensors (`0x229`, active when `max >= 31`, i.e., `<= 30 cm`).
  - **Forward (`ReverseGear == 0`):** monitors the 4 real front sensor nibbles (`0x2A0` `b5 lo`, `b6 hi`, `b7 hi`, `b7 lo`, active when `min == 1`, i.e., `<= 30 cm`).
  - Cross-direction obstacles never trigger braking.
- **Hard ABS safety gates (`@0x00020B50`):**
  - Mode magic must be `0xA5` (`0x5A` LOG frames are ignored).
  - 1-byte complement checksum (`sum(B0..B7) & 0xFF == 0xFF`).
  - 4-bit rolling alive counter with **200 ms** (`10` cycles) stale-frame timeout.
  - Hard absolute speed cap **`|speed| <= 10.0 km/h`** (forward & reverse; physically incapable of braking above 10 km/h).
  - Handbrake released check and deceleration clip to `-8.0 m/s²`.
  - Injects into native ADAS deceleration arbitration (`FUN_000f4fa0(3, decel)` → `FUN_000f5098()`).

---

## 3. Recommended Staged Rollout

1. **Stage 1 — Mercedes-HOLD only:**
   - Flash `F1FC-14C036-AJ_MercedesHold.vbf` (keep stock `-AE`).
   - Cycle ignition and verify 0 ROM-CRC / internal DTCs.
   - Test on flat open ground (soft stop = stock; firm `>= 30 bar` press = HOLD; release on launch, handbrake, door open, second firm press, or 90 s timeout).
2. **Stage 2 — PAM `0x3AB` in LOG mode (dry-run):**
   - Flash `F1ET-14C090-BH_PAM3AB_LOG.vbf` (and optionally `F1FC-14C381-AE_PAM3AB.vbf` + `F1FC-14C036-AJ_MercedesHold_PAM3AB.vbf`).
   - Record HS-CAN during normal driving/parking and inspect triggers:
     ```powershell
     python analyze_3ab_log.py --decode <your_log.log>
     ```
3. **Stage 3 — PAM `0x3AB` LIVE mode:**
   - Once satisfied with 0 false triggers in LOG mode, flash `F1ET-14C090-BH_PAM3AB_LIVE.vbf` and validate with a soft cardboard box at low speed (`< 5 km/h`).

---

## 4. Scripts & Test Suite

- `python aj_vbf_tool.py --roundtrip` — Verifies VBF CRC-16, `file_checksum`, Block 2 CRC-32, and 4/4 MPC56xx MISR-32 segments (byte-exact round-trip check).
- `python build_mercedes_hold.py` — Builds standalone `F1FC-14C036-AJ_MercedesHold.vbf` (tunable thresholds at top of file).
- `python build_aj_ae_full.py` — Builds combined `F1FC-14C036-AJ_MercedesHold_PAM3AB.vbf` + `F1FC-14C381-AE_PAM3AB.vbf`.
- `python build_pam_3ab.py` — Builds `F1ET-14C090-BH_PAM3AB_LOG.vbf` and `F1ET-14C090-BH_PAM3AB_LIVE.vbf`.
- `python test_static_suite.py` — Runs full checksum verification, strict byte-diff audit against stock VBFs, and 8 protocol edge-case tests.
- `python test_machine_code_emu.py` — Executes the **actual patched PPC VLE & HCS12X machine code bytes** directly from the VBFs (18/18 binary emulation tests, including full 4,500-tick 90 s timeout and end-to-end PAM → `0x3AB` → ABS loop).
- `python analyze_3ab_log.py --replay <log> / --decode <log>` — Replays PAM v2 logic on historical HS-CAN logs or decodes recorded `0x3AB` frames.

See [BLUEPRINT.md](BLUEPRINT.md) for the complete memory map, MISR-32 formula, and register-level technical specification.

---

## 5. Kuga Mk2.5 (Automatic Transmission) — PAM `0x3AB` Auto-Brake Only (`kuga_mk25/`)

A dedicated port for **Ford Kuga Mk2.5** (`GV61-14C036-FA` TI TMS570 ARM Thumb-2 BE ABS + `GV61-14C381-CE` SIGCFG + `F1ET-14C090-BH` PAM + untouched stock `GJ5T-14C647-SB.VBF` Kuga ST-Line calibration, **no Mercedes-HOLD**, preserving existing `gate04-acclow0-accssm` Stop&Go mods) is included in [`kuga_mk25/`](kuga_mk25/):
- `kuga_mk25/GV61-14C381-CE_PAM3AB.vbf` — `MB[44]` (`@0x00011C98`): `0x683` → `0x3AB` (Volcano shadow RAM `0x0800BD9A..0x0800BDA1` per descriptor `0x126B0`), CVM `0x269` & CCM `0x1A8` untouched, MISR-32 `@0x13FFC` + 2048/2048 TMS570 SECDED Flash ECC verified.
- `kuga_mk25/GV61-14C036-FA-gate04-acclow0-accssm-PAM3AB.vbf` — Hook `@0x00159F24` → `0x00100E5C` (190 B ARM Thumb-2 BE cave inside verified 288 B 0-ref dead function `0x100E5C..0x100F7C`: 0 `BL`/`B.W`/`Bcc.W`, 0 32-bit pointers, 0 `MOVW`/`MOVT`, 0 local branches), reads `0x3AB` @ `0x0800BD9A`, checks `0x0C8` handbrake/EPB @ `0x0800BD96 & 0x40`, scratch SRAM @ `0x0800BF16..17`, hard `|speed| <= 10.0 km/h` cap (`0x08007642`), converts `raw * 50` (`0.01 bar` → `60.0 bar` at `raw=120`, max `80.0 bar`) via native `0x127644` into `0x14B0A2(0x1A, 2, torque, -1)` + `0x15B3F2(0/1, 0x1A, 0x0F)`, 3/3 TMS570 DATA_TRACE MCRC-64 + TMS570 ECC + Block 4 CRC-32 verified.
- `kuga_mk25/F1ET-14C090-BH_KugaAT_PAM3AB_LOG.vbf` & `_LIVE.vbf` — Automatic transmission PRNDL (`0x0D0` `$32BE & 0x10` validity check + `$32C0 >> 4`: `P/N/Invalid` inhibited, `R` = rear sensors with `$331F != 0x60` PDC-off guard, `D/S/M` `3..11` = front 4 real nibbles).
- `kuga_mk25/test_kuga_emu.py` — Full strict byte-diff audit + ARM Thumb-2 BE & HCS12X end-to-end closed-loop binary emulation suite (14/14 tests PASS; independently cross-audited with Unicorn Cortex-R5).

> **Disclaimer:** Brake-system firmware modification is safety-critical. Provided for research and bench/closed-course validation only; always keep stock VBF backups ready for immediate recovery.
