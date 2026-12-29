# Ford Focus Mk3.5 (saját autó) — `F1FC-14C036-AJ` + `F1FC-14C381-AE`
# Mercedes-HOLD (manuális Auto-Hold) + PAM `0x3AB` ütközés-vészfék műszaki terv

**Célhardver (saját autó, `poll_021226_utf8.txt`):**
- **ABS (`0x760`):** `F1FC-14C036-AJ` (EXE `@0x00020000`, 1 119 008 B) + `F1FC-14C381-AE` (SIGCFG `@0x00014000`, 32 768 B) · HW `F1FC-14F067-AA` / `F1FC-2C405-AF` · MPC56xx PowerPC VLE.
- **PAM (`0x736`):** `F1ET-14C090-BH` (EXE `@0x00780000`, S12XE) + `GJ5T-14C647-SB` (Cal `@0x007FB400`, 1 740 B).
- **CVM (`0x269`):** Gyárilag jelen van az autón → **`0x269` érintetlen marad!**

---

## 1. ROM-integritás — 100% VISSZAFEJTETVE ÉS 4/4 IGAZOLVA

Az `F1FC-14C036-AJ` **nem** a `0xFFFC8000` CRC_0-t használja (mint az `-AM`), hanem a **`0xFFFD0400` flash-busz snoop MISR-32** hardvert (`FUN_0006c97a` + `FUN_0006bbc0` + `FUN_0006bc80`).

### Igazolt Python MISR-32 képlet (`poly = 0x00400007`, `init = 0x00000000`)
```python
def misr32(buf: bytes) -> int:
    m = 0
    for (w,) in struct.iter_unpack('>I', buf):
        fb = (m >> 31) & 1
        m = ((m << 1) & 0xFFFFFFFF) ^ (0x00400007 if fb else 0) ^ w
    return m
```

### Ellenőrzött szegmensek (`0x0012505C` tábla + `-AE` SIGCFG)
| Szegmens | Tartomány | Tárolt MISR-32 | Számított MISR-32 | Státusz |
|---|---|---|---|---|
| **SEG0** (vektor/init + code cave) | `0x00020000–0x000210F8` | `0x386E2EBD` | `0x386E2EBD` | **EXACT MATCH** |
| **SEG1** (kalibráció) | `0x00021100–0x0003855C` | `0xE0BB53C5` | `0xE0BB53C5` | **EXACT MATCH** |
| **SEG2** (alkalmazáskód) | `0x00038560–0x001312D8` | `0x947B62E5` | `0x947B62E5` | **EXACT MATCH** |
| **SEG3** (`F1FC-14C381-AE` SIGCFG) | `0x00014000–0x0001BFFC` | `0x8836FB64` | `0x8836FB64` | **EXACT MATCH** |

### VBF keret ellenőrzőösszegek
- **`AJ` Block 2 (`0xFFFFFF02` = `0xB0359D25`):** `struct.pack('<I', zlib.crc32(block1_data) & 0xFFFFFFFF)` (**EXACT MATCH**).
- **VBF blokk CRC-16/CCITT** és **VBF fejléc `file_checksum` (CRC-32):** szabványos VBF 2.4.
- **Kriptográfiai aláírás:** **NINCS** (sem `-AJ`, sem `-AE`, sem PAM `F1ET-14C090-BH`).

---

## 2. Szabad code cave helyek
- **ABS (`F1FC-14C036-AJ`):** **`0x00020938–0x00021030`** (`1 784` bájt összefüggő `0xFF`, `SEG0`-n belül, `SEG0` MISR-32-vel védve).
- **PAM (`F1ET-14C090-BH`):** **`0x007F6A99–0x007F7223`** (`PPAGE 0xFD`, `1 930` bájt `0x3F`, fix `0x4000–0x7FFF` ablakban lapozás nélkül hívható).

---

## 3. Mercedes-HOLD (manuális Auto-Hold) specifikáció (`F1FC-14C036-AJ`)

### Igazolt függvények és RAM/Flash címek az `-AJ`-ben
| Szerep | `-AJ` cím | Megjegyzés |
|---|---|---|
| **SSM / Valve Clamping API** | `FUN_000f5b14` | `client=1..10`, `cmd=2` hold / `cmd=4` release (`0x12FC08` prioritástábla, `0x40002750` állapot) |
| **HSA időzítők** | `FUN_000f96b4` | Fő időzítő `sRam40002798` (`0x376CC` = 125), 2./3. (`0x376D4/376D6`), abszolút korlát `sRam40006016` (`1000` = 20 s) |
| **Főfékhenger nyomás (Mercedes-HOLD trigger)** | `uRam40001c20` → `func_0x00088f94()` | Nyomás konverzió az SSM skálára (`sRam40002694` = aktuális tartónyomás) |
| **Fékpedál lenyomva** | `bRam40002aa5.6 && bRam40002aa7.5` | Aktív fékpedál bemenet |
| **Kézifék (`0x0C8`)** | `bRam400019db >> 5 == 1` | Azonnali kioldás kézifék behúzáskor |
| **Vezetőajtó (`0x360`)** | `bRam400019ee >> 3 & 1` | Kalibrációs kapcsoló: `0x000376C4` |
| **HSA dőlésküszöbök** | `0x00038222 / 0x0003824A` | Gyárilag `30 / -30` (±3%) |

### Működési logika (biztonságos, EPB nélküli manuális autóra)
1. **Aktiválás (Mercedes-HOLD):**
   - Feltétel: jármű állóhelyzetben + fékpedál nyomva + **főfékhenger-nyomás (`func_0x00088f94(uRam40001c20)`) > küszöb** (pl. ~25–30 bar — normál lágy megálláskor/parkoláskor/tolatáskor **nem** kapcsol be, csak ha álló helyzetben határozottabban rányomsz a fékre!) + vezetőajtó csukva + kézifék kiengedve + motor jár.
   - Ekkor beáll egy 1 bites `HOLD_LATCH` és elindul egy **60–90 mp-es** visszaszámláló (`3000–4500` tick @ 20 ms).
2. **Tartás:**
   - `FUN_000f5b14(client=1, cmd=2, ...)` (vagy kiterjesztett HSA `client=3`) bezárja a szelepeket; **sík úton és üresben (Neutral) is tart**, miközben a féklámpa (`0x2D0`) világít.
3. **Automatikus kioldás (`cmd=4`):**
   - **Elindulás:** fokozatban kuplung felengedés + gáz / hajtó nyomaték épülésekor sima, rántásmentes kioldás (gyári HSA nyomaték-kioldás).
   - **Kézifék behúzás (`0x0C8`)** → azonnali kioldás.
   - **Vezetőajtó nyitás (`0x360`)** vagy **időkorlát (60–90 s) lejárta** → kioldás.
   - **Második határozott fékpedál-rányomás** (opcionális) → manuális kikapcsolás.

---

## 4. PAM → ABS `0x3AB` ütközés-vészfék specifikáció (`F1ET-14C090-BH` + `F1FC-14C381-AE` + `F1FC-14C036-AJ`)

| Réteg | Konkrét módosítás |
|---|---|
| **PAM (`F1ET-14C090-BH`)** | `TX[16]` (`0x7F6447 + 32`, jelenleg `0x6D0`) átírása **`0x3AB`**-ra (`0x7560`, puffer `0x32FF`). Code cave `@0x7F6A99` (`PPAGE 0xFD`): távolság + sebesség alapján 8 bájtos `0x3AB` fékkérés + számláló + 1 bájtos checksum. |
| **ABS SIGCFG (`F1FC-14C381-AE`)** | **`MB[44]` `@0x000166BC`** (`0x683` RX → **`0x3AB`** `0x0EAC0000`). Volcano frame-leíró `@0x00017494` automatikusan a **`0x4000BE99–0x4000BEA0`** shadow RAM-ba másolja (státusz flag: `0x4000BC72`). `SEG3` MISR-32 `@0x0001BFFC` újraszámolva! |
| **ABS EXE (`F1FC-14C036-AJ`)** | Code cave `@0x00020938`: beolvassa `0x4000BE99`, ellenőrzi a checksum-ot és élő számlálót, **kemény `< 10 km/h` abszolút sebességkapu** (előre és tolatva is működik, 10 km/h felett fizikailag tiltva!), majd beadja a lassuláskérést a központi ADAS arbitrációba. Gyári **CVM (`0x269`)** és **CCM (`0x1A8`)** érintetlen! |

---

## 5. Ajánlott tesztelési és bevezetési sorrend
1. **1. fázis (nulla kockázatú CRC-próba):** készítünk egy Python patcher + verifikáló szkriptet (`AJ` + `AE` 4/4 MISR-32 + `0xFFFFFF02` + VBF CRC16/CRC32), amivel 100%-osan ellenőrizhető minden generált VBF.
2. **2. fázis (Mercedes-HOLD csak ABS-ben):** először a Mercedes-HOLD-ot írjuk meg és teszteljük az `-AJ`-ben (tiszta, önálló, csak az ABS-t érinti, azonnal próbálható üres parkolóban).
3. **3. fázis (PAM `0x3AB` → ABS vészfék):** először a PAM `0x3AB` keretét csak **megfigyelő (log) módban** (ABS-ben még nem aktív fék) teszteljük pár napig, hogy 0 fals riasztás legyen padkára/fűre, és csak utána kapcsoljuk élesre az ABS oldali `0x3AB` fékvégrehajtást!
