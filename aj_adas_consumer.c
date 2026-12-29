============================================================
// Function FUN_000f5000 @ 0x000F5000

void FUN_000f5000(void)

{
  bRam4000454e = bRam4000454e & 0x1f;
  bRam40002651 = bRam40002651 & 7;
  uRam40002652 = 0;
  uRam40002654 = 0;
  uRam40002656 = 0;
  uRam40005f7e = 0;
  func_0x000f4fd4();
  uRam40002658 = 200;
  uRam4000265a = 0xff38;
  uRam4000265c = 0x32;
  uRam4000265e = 0xffce;
  uRam40002660 = 200;
  uRam40002662 = 0xffec;
  return;
}


============================================================
// Function FUN_000f4f4a @ 0x000F4F4A

undefined2 FUN_000f4f4a(void)

{
  undefined2 uVar1;
  
  uVar1 = FUN_000890ec(uRam400026e0);
  return uVar1;
}


============================================================
// Scanning callers of 0x000F5000
  CALL @ 0x000FD2FC -> 0x000F5000
============================================================
// Function FUN_000fd240 @ 0x000FD240

void FUN_000fd240(void)

{
  char cVar2;
  uint uVar1;
  byte bVar3;
  
  if ((bRam40001707 >> 6 & 1) == 0) {
    if (cRam40002691 != '\0') {
      cRam40002691 = cRam40002691 + -1;
    }
  }
  else {
    cRam40002691 = '\x04';
  }
  if ((bRam40002690 & 0xf) == bRam40002690 >> 4) {
    return;
  }
  cVar2 = func_0x000fd168(bRam40002690 >> 4);
  if ((cVar2 == '\0') && (uVar1 = func_0x000957d4(4), 1 < uVar1)) {
    return;
  }
  bVar3 = bRam40002690 >> 4;
  if (bVar3 < 4) {
    if (bVar3 == 3) {
      uVar1 = func_0x000957d4(4);
      if (1 < uVar1) {
        func_0x000f2930();
        return;
      }
      bVar3 = 3;
      bRam40002690 = bRam40002690 & 0xf0 | 3;
      goto LAB_000fd392;
    }
    if (bVar3 != 1) {
      if (bVar3 != 2) {
        return;
      }
      func_0x000f2c24();
      func_0x000f95c8();
      FUN_000f5000();
      func_0x000f434c();
      func_0x000f1410();
      func_0x000f5908();
      func_0x000f69dc();
      FUN_000fab30();
      func_0x000f51f0();
      func_0x000f2930();
      bVar3 = 2;
      goto LAB_000fd36e;
    }
    func_0x000f2c20();
    func_0x000f4f68();
    func_0x000f4328();
    func_0x000f1424();
    func_0x000f5904();
    func_0x000f69d8();
    func_0x000fa97c();
    func_0x000f51f0();
    func_0x000f26c8();
    bVar3 = 1;
  }
  else {
    if (bVar3 == 4) {
      bRam4000266a = bRam4000266a & 0xf7;
      bRam4000267d = bRam4000267d & 3 | 100;
      func_0x000fce34();
      func_0x000fcde8();
      func_0x000f16dc();
      bVar3 = 4;
LAB_000fd36e:
      bRam40002690 = bRam40002690 & 0xf0 | bVar3;
      func_0x00095658(4);
      return;
    }
    if (bVar3 != 5) {
      return;
    }
    bVar3 = 5;
  }
  bRam40002690 = bRam40002690 & 0xf0 | bVar3;
LAB_000fd392:
  func_0x00095658(4,bVar3);
  return;
}


