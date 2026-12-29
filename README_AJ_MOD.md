# Ford Focus Mk3.5 — `F1FC-14C036-AJ` + `F1FC-14C381-AE` + `F1ET-14C090-BH`
## Mercedes-HOLD (manuális Auto-Hold) + PAM `0x3AB` előre/hátra ütközés-vészfék

Minden fájl 100%-osan statikusan verifikált:
- **ABS EXE (`F1FC-14C036-AJ`):** 3/3 MPC56xx MISR-32 (`0x000210F8`, `0x0003855C`, `0x001312D8`), Block 2 (`0xFFFFFF02`) LE `zlib.crc32`, blokk CRC-16, VBF `file_checksum`, Ghidra PowerPC VLE dekompilálás.
- **ABS SIGCFG (`F1FC-14C381-AE`):** `SEG3` MISR-32 (`0x0001BFFC`), blokk CRC-16, VBF `file_checksum`.
- **PAM EXE (`F1ET-14C090-BH`):** 341/341 bájt S12X disassembly, blokk CRC-16, VBF `file_checksum`.
- **Gyári ADAS érintetlen:** a CVM Active City Stop (`0x269`) és a CCM ACC/CMbB (`0x1A8`) **0 bájton** módosult.

---

## 1. Generált VBF fájlok

| Fájl | Modul | Funkció |
|---|---|---|
| `F1FC-14C036-AJ_MercedesHold.vbf` | ABS (`0x760`) | Csak **Mercedes-HOLD** (`@0x00020938`, 522 B) — önmagában is flashelhető `-AE` módosítás nélkül |
| `F1FC-14C036-AJ_MercedesHold_PAM3AB.vbf` | ABS (`0x760`) | **Mercedes-HOLD** (`@0x00020938`) + **PAM `0x3AB` vészfék** (`@0x00020B50`, 274 B, kemény `<= 10 km/h` kapu) |
| `F1FC-14C381-AE_PAM3AB.vbf` | ABS SIGCFG (`0x760`) | `MB[44]` (`@0x000166BC`): `0x683` → **`0x3AB`** (shadow RAM `0x4000BE99..0x4000BEA0`) |
| `F1ET-14C090-BH_PAM3AB_LOG.vbf` | PAM (`0x736`) | **TESZT / LOG mód (`B0 = 0x5A`)**: küldi a `0x3AB`-ot a buszra, de az ABS **nem fékez rá** |
| `F1ET-14C090-BH_PAM3AB_LIVE.vbf` | PAM (`0x736`) | **ÉLES mód (`B0 = 0xA5`)**: előre (`0x2A0`) és hátra (`0x229`) irány-szűrt vészfék `<= 30 cm`, `0,5..10 km/h` |

---

## 2. Ajánlott, lépcsőzetes bevezetés (nulla vakrepülés)

1. **1. lépés — Csak Mercedes-HOLD:**
   - Flash: `F1FC-14C036-AJ_MercedesHold.vbf` (gyári `-AE` marad).
   - Gyújtás ki/be → DTC olvasás (`0` ROM-CRC / belső hiba).
   - Próba üres, sík helyen: lágy megállás = gyári; állóhelyzetben határozott fék (`>= 30 bar`) = HOLD bekapcsol (üresben is tart, féklámpa világít); 1-esben elindulásra / kézifékre / ajtónyitásra / 90 s után / újabb `>= 30 bar` rányomásra old.
2. **2. lépés — PAM `0x3AB` LOG mód (száraz próba):**
   - Flash: `F1ET-14C090-BH_PAM3AB_LOG.vbf` (+ opcionálisan `F1FC-14C381-AE_PAM3AB.vbf` és `F1FC-14C036-AJ_MercedesHold_PAM3AB.vbf`).
   - Pár napi normál használat és parkolás közben HS-CAN logolás, majd kiértékelés:
     ```powershell
     python analyze_3ab_log.py --decode <uj_log_fajl.log>
     ```
3. **3. lépés — PAM `0x3AB` ÉLES mód:**
   - Ha a `LOG` módban 0 fals riasztás volt: `F1ET-14C090-BH_PAM3AB_LIVE.vbf` flashelése és első próba puha kartondoboz előtt, lassú gurulással (`< 5 km/h`).

---

## 3. Visszaállítás gyárira (bármikor 2 perc)
- ABS EXE: `C:\UCDS_V3\Downloads\F1FC-14C036-AJ.vbf`
- ABS SIGCFG: `C:\UCDS_V3\Downloads\F1FC-14C381-AE.vbf`
- PAM EXE: `D:\FF3.5 firmware mods\FF3.5\PAM\F1ET-14C090-BH.vbf`

---

## 4. Szkriptek (újragenerálás / hangolás)
- `python aj_vbf_tool.py --roundtrip` — gyári `-AJ`/`-AE` MISR-32 + VBF round-trip ellenőrzés
- `python build_mercedes_hold.py` — Mercedes-HOLD paraméterek (`TRIGGER_PRESSURE_CBAR`, `HOLD_TIMEOUT_TICKS`, `DRIVEOFF_TRQ_MARGIN`)
- `python build_aj_ae_full.py` — kombinált `-AJ` + `-AE` generálás
- `python build_pam_3ab.py` — PAM `LOG` + `LIVE` generálás (`TRIG_REAR_5BIT`, `TRIG_FRONT_ZONE`, `DECEL_RAW_REQ`)
- `python test_static_suite.py` — teljes integritás, bájt-diff audit és 8/8 biztonsági kapu szimuláció
- `python analyze_3ab_log.py --replay <log> / --decode <log>` — valós log visszajátszás és `0x3AB` dekódolás
