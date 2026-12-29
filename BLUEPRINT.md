# Technical Blueprint — Ford Focus Mk3.5 (`F1FC-14C036-AJ` + `F1FC-14C381-AE` + `F1ET-14C090-BH`)
## Mercedes-HOLD (Manual Auto-Hold) + PAM `0x3AB` Directional Auto-Brake

**Target Hardware:**
- **ABS (`0x760`):** `F1FC-14C036-AJ` (EXE `@0x00020000`, 1,119,008 B) + `F1FC-14C381-AE` (SIGCFG `@0x00014000`, 32,768 B) · HW `F1FC-14F067-AA` / `F1FC-2C405-AF` · Continental MK100 (MPC56xx PowerPC VLE).
- **PAM (`0x736`):** `F1ET-14C090-BH` (EXE `@0x00780000`, 498,688 B, Freescale S12XE / HCS12X) + `GJ5T-14C647-SB` (Cal `@0x007FB400`, 1,740 B).
- **CVM (`0x269`):** Factory Active City Stop LIDAR present → **`0x269` remains 100% untouched.**

---

## 1. ROM Integrity & Checksums (4/4 Exact Match)

Unlike `F1FC-14C036-AM` (which uses `0xFFFC8000` CRC_0), `F1FC-14C036-AJ` uses the **`0xFFFD0400` flash-bus snoop MISR-32** hardware (`FUN_0006c97a` + `FUN_0006bbc0` + `FUN_0006bc80`).

### Verified MISR-32 Formula (`poly = 0x00400007`, `init = 0x00000000`)
```python
def misr32(buf: bytes) -> int:
    m = 0
    for (w,) in struct.iter_unpack('>I', buf):
        fb = (m >> 31) & 1
        m = ((m << 1) & 0xFFFFFFFF) ^ (0x00400007 if fb else 0) ^ w
    return m
```

### Verified Segments (Table @ `0x0012505C` + `-AE` SIGCFG)
| Segment | Address Range | Stored MISR-32 | Calculated MISR-32 | Status |
|---|---|---|---|---|
| **SEG0** (init + code cave) | `0x00020000–0x000210F8` | `0x386E2EBD` | `0x386E2EBD` | **EXACT MATCH** |
| **SEG1** (calibration) | `0x00021100–0x0003855C` | `0xE0BB53C5` | `0xE0BB53C5` | **EXACT MATCH** |
| **SEG2** (application code) | `0x00038560–0x001312D8` | `0x947B62E5` | `0x947B62E5` | **EXACT MATCH** |
| **SEG3** (`F1FC-14C381-AE` SIGCFG) | `0x00014000–0x0001BFFC` | `0x8836FB64` | `0x8836FB64` | **EXACT MATCH** |

### VBF Framing Checksums
- **`AJ` Block 2 (`0xFFFFFF02` = `0xB0359D25`):** `struct.pack('<I', zlib.crc32(block1_data) & 0xFFFFFFFF)` (**EXACT MATCH**).
- **Per-block CRC-16/CCITT-FALSE** (`poly=0x1021, init=0xFFFF`) and **VBF header `file_checksum`** (`zlib.crc32` over entire binary body): standard VBF 2.3/2.4 (**EXACT MATCH**).
- **Cryptographic signature:** **None** on `-AJ`, `-AE`, or `F1ET-14C090-BH`.

---

## 2. Code Caves & Scratch SRAM

- **ABS (`F1FC-14C036-AJ`):** `0x00020938–0x00021030` (1,784 bytes contiguous `0xFF` inside `SEG0`).
  - `0x00020938–0x00020B41` (522 B): `mercedes_hold_hook`
  - `0x00020B50–0x00020C61` (274 B): `pam_3ab_brake_hook`
- **ABS Scratch SRAM** (after Volcano end `0x4000BFE5`, zero refs in stock FW/SIGCFG, zeroed at boot):
  - `0x4000BFF4` (u8): `mh_state` (`0` = OFF, `1` = HOLD_ACTIVE)
  - `0x4000BFF5` (u8): `mh_flags` (bit0 = `pedal_was_released`, bit1 = `suppress_until_release`)
  - `0x4000BFF6` (u16): `mh_timer` (countdown ticks @ 20 ms; `4500` = 90 s)
  - `0x4000BFF8` (u8): `pam_last_alive` (`0..15`)
  - `0x4000BFF9` (u8): `pam_stale_ticks` (`>= 10` = 200 ms timeout)
- **PAM (`F1ET-14C090-BH`):** `0x007F6A99–0x007F7223` (`PPAGE 0xFD`, fixed window `$6A99`, 1,930 B of `0x3F`).
  - `0x007F6A99–0x007F6BED` (341 B): directional `0x3AB` TX packer.
  - Scratch RAM: `$32F7..$32FC` (inside unused `0x6D1` debug TX buffer).

---

## 3. Verified `F1FC-14C036-AJ` Function & Variable Map

| Role | `-AJ` Address | Notes |
|---|---|---|
| **HSA Main Cycle** | `FUN_000fa962` | Calls `FUN_000f96b4`, `FUN_000f9b78` (hooked @ `0x000FA96C`), tail-calls `FUN_000fa498` |
| **HSA State Flags** | `bRam40002796` | bit0=enabled, bit2=enter_hold, bit3=comfort_release, bit4=fast_release, bit6=inhibit, bit7=abort |
| **SSM Valve Clamping API** | `FUN_000f5b14` | `client=1..10`, `cmd=2` hold / `cmd=4` release (`0x12FC08` priority table) |
| **Master Cylinder Pressure** | `uRam40001c20` → `FUN_00088f94()` | Signed `s16`, `0.01 bar/LSB` (`3000` = 30.0 bar) |
| **Vehicle Speed** | `sRam40005f54` | Signed `s16`, `0.01 km/h/LSB` (`1000` = 10.0 km/h) |
| **Brake Pedal Pressed** | `bRam40002aa5.6 && bRam40002aa7.5` | Active driver brake switch |
| **Handbrake (`0x0C8`)** | `bRam400019db >> 5 == 1` | Immediate fast release |
| **Driver Door (`0x360`)** | `(bRam40006014 & 1) && !(bRam400019f0 & 0x20)` | Factory HSA door-open monitor |
| **Gear & Drive/Slope Torque** | `cRam400026eb` (`2`=Neutral), `iRam400026c0`, `iRam400026c4` | Smooth launch release in gear |
| **ADAS Decel Queue Enqueue** | `FUN_000f4fa0(client, decel_0p01)` | 3-entry queue @ `0x40004550` (`client=3` = ACS/emergency priority) |
| **ADAS Arbitration Consumer** | `FUN_000f5098` | Called from `FUN_000f1316` @ `0x000F1384` (hooked → `0x00020B50`) |

---

## 4. `0x3AB` CAN Protocol (DLC = 8, Big-Endian)

| Byte | Field | Description |
|---|---|---|
| **B0** | `ModeMagic` | `0x5A` = LOG / dry-run only (ABS ignores) · `0xA5` = LIVE (ABS executes) |
| **B1** | `Flags / Alive` | `bits 7:4` = 4-bit rolling counter (`0..15`), `bit 1` = `DirReverse`, `bit 0` = `BrakeReqActive` |
| **B2** | `DecelRaw` | `0.05 m/s²/LSB` (`20..160` → `-1.00 .. -8.00 m/s²`; PAM requests `120` = `-6.00 m/s²`) |
| **B3** | `RearMax5Bit` | Max of 4 rear 5-bit distances from `0x229` (`31` = `<= 30 cm`, `0` = none) |
| **B4** | `FrontMinZone` | Min non-zero of 4 front sensor nibbles from `0x2A0` (`1` = `<= 30 cm`, `15` = none) |
| **B5–B6** | `Speed_0p01` | Vehicle speed from `0x1E0 b4..b5` (`0.01 km/h`) |
| **B7** | `Checksum` | `(~(B0 + B1 + B2 + B3 + B4 + B5 + B6)) & 0xFF` (ABS checks `(sum(B0..B7) & 0xFF) == 0xFF`) |
