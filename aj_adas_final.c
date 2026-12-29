============================================================
// FUN_000f5098 @ 0x000F5098

void FUN_000f5098(void)

{
  short sVar1;
  char cVar2;
  uint uVar3;
  short sVar4;
  uint uVar5;
  
  sVar4 = 0x7fff;
  uVar3 = 0;
  if (uRam40005f7e != 0) {
    uVar5 = 0;
    do {
      sVar1 = *(short *)(uVar5 * 4 + 0x40004552);
      if (sVar1 < sVar4) {
        uVar3 = (uint)*(byte *)(uVar5 * 4 + 0x40004550);
        sVar4 = sVar1;
      }
      uVar5 = uVar5 + 1 & 0xffff;
    } while (uVar5 < uRam40005f7e);
  }
  func_0x000f4f84(1,uVar3);
  sRam40002656 = sVar4;
  sRam40002654 = sVar4;
  if (uVar3 == 1) {
    sRam40002654 = sRam40002670;
    sRam40002656 = sRam40002672;
  }
  sRam40002652 = sVar4;
  cVar2 = func_0x000f4f6c(1);
  if (cVar2 == '\x01') {
    func_0x000f3f50(0x40002658,0x4000265a,0x4000265c,0x4000265e,0x40002660,0x40002662,0x40002651,
                    0x40002664,0x40002666,0x40002668);
  }
  else if ((cVar2 == '\x02') || (cVar2 == '\x03')) {
    func_0x000fbfd8(0x40002658,0x4000265a,0x4000265c,0x4000265e,0x40002660,0x40002662,0x40002651,
                    0x40002664,0x40002666,0x40002668);
  }
  return;
}


============================================================
// FUN_000f1316 @ 0x000F1316

void FUN_000f1316(void)

{
  byte bVar1;
  int iVar2;
  
  iVar2 = func_0x000db5a0();
  if (iVar2 == 1) {
    func_0x000f14bc();
  }
  func_0x000fd240();
  if (((bRam40002690 & 0xf) == 2) || ((bRam40002690 & 0xf) == 3)) {
    func_0x000f1654();
  }
  bVar1 = bRam40002690 & 0xf;
  if ((((bVar1 == 2) || (bVar1 == 3)) || (bVar1 == 4)) || (bVar1 == 5)) {
    func_0x000f16f8();
  }
  if ((bRam40002690 & 0xf) == 3) {
    func_0x000f4fd4();
    func_0x000f1870();
    func_0x000f8588();
    func_0x000f2be4();
    func_0x000fd058();
    func_0x000fa960();
    FUN_000f5098();
    func_0x000f5898();
    func_0x000f41c0();
    func_0x000f5790();
    func_0x000f33f0();
    func_0x000f4010();
    func_0x000fa8d0();
    FUN_000fb08c();
    func_0x000fb488();
  }
  return;
}


