============================================================
// Function FUN_000f4fa0 @ 0x000F4FA0

bool FUN_000f4fa0(undefined1 param_1,undefined2 param_2)

{
  uint uVar1;
  
  uVar1 = (uint)uRam40005f7e;
  if (uVar1 < 3) {
    *(undefined1 *)(uVar1 * 4 + 0x40004550) = param_1;
    *(undefined2 *)(uVar1 * 4 + 0x40004552) = param_2;
    uRam40005f7e = uRam40005f7e + 1;
  }
  return uVar1 < 3;
}


============================================================
// Scanning 0x000F4000..0x000FE000 for calls to 0x000F4FA0
  CALL @ 0x000FB066 -> 0x000F4FA0
  CALL @ 0x000FB074 -> 0x000F4FA0
============================================================
// Scanning 0x000F0000..0x00100000 for calls to 0x000FA962 (HSA main)
