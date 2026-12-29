============================================================
// Function FUN_000f5a74 @ 0x000F5A74

byte FUN_000f5a74(int param_1)

{
  if (param_1 < 3) {
    if (param_1 == 2) {
      return bRam40002737 & 7;
    }
    if (param_1 == 0) {
      return bRam40002737 >> 5;
    }
    if (param_1 == 1) {
      return bRam40002737 >> 3 & 3;
    }
  }
  else if (param_1 == 3) {
    if (0 < sRam40002694) {
      return 1;
    }
  }
  else if (param_1 == 4) {
    return bRam40002738 >> 7;
  }
  return 0;
}


============================================================
// Function FUN_000f5adc @ 0x000F5ADC

uint FUN_000f5adc(void)

{
  char cVar1;
  int iVar2;
  uint uVar3;
  
  iVar2 = (int)sRam40005f54;
  uVar3 = 0;
  if (((sRam40005f54 < 500) &&
      (iVar2 = (int)sRam40005f54, uVar3 = 0, cVar1 = FUN_000f5a74(0), cVar1 != '\0')) ||
     (iVar2 < 400)) {
    uVar3 = 1;
  }
  return uVar3 & 0xff;
}


============================================================
// Function FUN_000f9280 @ 0x000F9280

byte FUN_000f9280(longlong param_1)

{
  sbyte sVar1;
  
  if (param_1 == 0) {
    sVar1 = 3;
  }
  else {
    if ((int)param_1 == 1) {
      return bRam40002795 >> 4;
    }
    if ((int)param_1 != 2) {
      return 0;
    }
    sVar1 = 2;
  }
  return bRam40002795 >> sVar1 & 1;
}


============================================================
// Function FUN_000f9374 @ 0x000F9374

undefined1 FUN_000f9374(void)

{
  undefined1 uVar1;
  
  uVar1 = 0;
  if (((((bRam40001e11 >> 5 == 3) && ((bRam40001e12 >> 1 & 1) == 0)) &&
       ((bRam40001707 >> 6 & 1) != 0)) && (((bRam40002796 & 1) != 0 && (sRam4000601a == 0)))) &&
     ((((((cRam40001a28 < '\0' || ((bRam40001a2b >> 3 & 1) != 0)) ||
         ((((char)bRam40001a29 < '\0' && (bRam4000471d >> 4 == 1)) && ((bRam4000471d & 0xf) == 1))))
        || ((((bRam40001a2e >> 6 & 1) != 0 && (bRam4000471d >> 4 == 1)) &&
            ((bRam4000471d & 0xf) == 1)))) ||
       ((((bRam40001a29 >> 6 & 1) != 0 && (bRam4000471d >> 4 == 1)) && ((bRam4000471d & 0xf) == 1)))
       ) || ((((bRam40001a2e >> 5 & 1) != 0 && (bRam4000471d >> 4 == 1)) &&
             ((bRam4000471d & 0xf) == 1)))))) {
    if ((bRam40002303 >> 3 & 1) == 0) {
      uVar1 = 1;
      if ((bRam400022f6 & 0x40) == 0) {
        uVar1 = 0;
      }
    }
    else {
      uVar1 = 2;
    }
  }
  return uVar1;
}


============================================================
// Function FUN_000f9b78 @ 0x000F9B78

void FUN_000f9b78(void)

{
  int iVar1;
  int iVar2;
  char cVar4;
  short sVar3;
  byte bVar5;
  int iVar6;
  byte bVar7;
  
  cRam4000279b = cRam4000279a;
  if (((cRam40002719 == '\x05') || (cRam40002719 == '\b')) || ((bRam40006013 >> 4 & 1) != 0)) {
    iVar2 = 10;
  }
  else {
    iVar2 = 0;
  }
  cRam4000279a = *(char *)(iVar2 + 0x400026ec);
  iVar2 = -(uint)uRam400027a2;
  bVar5 = (byte)((uint)iVar2 >> 0x1b) & 0x10;
  bVar7 = bRam40006014 & 0xef | bVar5;
  if ((cRam4000279a == '\x03') || (cRam4000279a == '\x02')) {
    if ((((cRam40005f84 == '\x03') && (cRam400026eb == '\x05')) ||
        ((cRam40005f84 == '\x05' && (cRam400026eb == '\x03')))) ||
       (((bRam40006014 & 0x20 | bVar5) == 0x20 ||
        ((cRam40005f84 == '\x02' && (cRam400026eb == '\x05')))))) {
      cVar4 = '\x01';
    }
    else {
      cVar4 = '\0';
    }
  }
  else {
    cVar4 = '\0';
  }
  bRam40006013 = bRam40006013 & 0xfd | cVar4 << 1;
  if (((((bRam400026e7 & 7) == 0) || (bRam400046ec >> 4 != 1)) || ((bRam400046ec & 0xf) != 1)) ||
     ((*(short *)((uint)bRam400013aa * 2 + 0x376d8) == 1 &&
      (((bRam400019e3 >> 5 != 1 && (bRam400019e3 >> 5 != 2)) || ((bRam400019e3 >> 1 & 1) != 0))))))
  {
    bVar5 = 0;
  }
  else {
    bVar5 = 1;
  }
  bRam40002796 = bRam40002796 & 0xfe | bVar5;
  if ((((bRam400022f6 >> 6 & 1) == 0) && ((bRam40002303 >> 3 & 1) == 0)) &&
     ((cRam40002722 == '\x01' && ((cRam4000272e == '\x01' && ((bRam4000289c >> 6 & 1) == 0)))))) {
    if (((bRam40002aa5 >> 6 & 1) == 0) || ((bRam40002aa7 >> 5 & 1) == 0)) {
      if ((bRam400019db >> 5 == 1) && ((bRam400019db >> 1 & 1) == 0)) {
        bRam40006014 = bVar7;
        FUN_000f5a74(0);
        bVar7 = bRam40006014;
      }
      goto LAB_000f9f48;
    }
    if ((((cRam400026e8 != '\x04') ||
         ((cRam4000279a != '\x04' &&
          ((-1 < iVar2 || ((cRam400026ec != '\x04' && (cRam400026ec != '\x02')))))))) ||
        ((cRam400026eb != '\x05' &&
         (((cRam400026eb != '\x03' && (cRam400026eb != '\a')) &&
          ((-1 < iVar2 || ((cRam400026ec != '\x04' && (cRam400026ec != '\x02')))))))))) ||
       (((((bRam40001707 >> 6 & 1) == 0 ||
          (((bRam40001e12 >> 1 & 1) != 0 ||
           (((cRam40002719 != '\x02' && (cRam40002719 != '\x05')) && (cRam40002719 != '\b')))))) ||
         (((*(short *)((uint)bRam400013aa * 2 + 0x376c4) != 0 && ((bRam40006014 & 1) != 0)) &&
          ((bRam400019f0 >> 5 & 1) == 0)))) ||
        (((((cRam4000271b != '\x03' && ((uRam000376c2 & 1) != 0)) &&
           ((bRam400026e7 == 1 && (cRam4000271b != '\x05')))) ||
          ((*(short *)((uint)bRam400013aa * 2 + 0x376d8) == 1 &&
           (((bRam400019e3 >> 5 != 1 && (bRam400019e3 >> 5 != 2)) || ((bRam400019e3 >> 1 & 1) != 0))
           )))) || (bRam40006014 = bVar7, cVar4 = func_0x001005a4(), bVar7 = bRam40006014,
                   cVar4 == '\x01')))))) goto LAB_000f9f48;
    if (bRam400026e7 == 4) {
      iVar2 = iRam400026c0;
      if (iRam400026c0 < 0) {
        iVar2 = 0x7fffffff;
        if (-0x7fffffff < iRam400026c0) {
          iVar2 = -iRam400026c0;
        }
      }
      iVar1 = iRam400026c4;
      iVar6 = iRam400026c4;
      if (iRam400026c4 < 0) {
        iVar6 = 0x7fffffff;
        if (-0x7fffffff < iRam400026c4) {
          iVar6 = -iRam400026c4;
        }
        if ((iRam400026c4 < 0) && (iVar1 = 0x7fffffff, -0x7fffffff < iRam400026c4)) {
          iVar1 = -iRam400026c4;
        }
      }
      iVar1 = func_0x00104fd8(0x376e6,iVar1 / 10);
      if (iVar1 + iVar6 <= iVar2) {
        if (bRam400026e7 != 4) goto LAB_000f9f06;
        goto LAB_000f9f36;
      }
    }
    else {
LAB_000f9f06:
      iVar2 = func_0x00104fd8(0x376e6,iRam400026c4 / 10);
      if (iVar2 + iRam400026c4 <= iRam400026c0) {
LAB_000f9f36:
        bVar7 = bRam40006014;
        if (*(char *)(bRam400013aa + 0x376e0) != '\0') goto LAB_000f9f48;
      }
    }
    cVar4 = '\x01';
  }
  else {
LAB_000f9f48:
    bRam40006014 = bVar7;
    cVar4 = '\0';
  }
  bRam40002796 = bRam40002796 & 0xfb | cVar4 << 2;
  if (((((((bRam40002aa5 >> 6 & 1) == 0) || ((bRam40002aa7 >> 5 & 1) == 0)) &&
        (((bRam400022f6 >> 6 & 1) != 0 || ((bRam40002303 >> 3 & 1) != 0)))) ||
       ((((sRam40002798 == 0 && (sRam400027a0 == 0)) && (uRam400027a2 == 0)) ||
        ((sRam4000279c == 0 || (sRam4000279e == 0)))))) ||
      ((((((bRam40002aa5 & 0x40) == 0 || ((bRam40002aa7 >> 5 & 1) == 0)) &&
         ((cRam4000272e == '\0' && (cVar4 = func_0x000f6fb8(), cVar4 != '\x01')))) ||
        ((((bRam40002aa5 >> 6 & 1) == 0 || ((bRam40002aa7 >> 5 & 1) == 0)) &&
         ((cRam4000272e == '\0' && (cVar4 = func_0x000f6fb8(), cVar4 == '\x01')))))) ||
       ((((bRam40002aa5 >> 6 & 1) == 0 || ((bRam40002aa7 >> 5 & 1) == 0)) &&
        ((bRam40001707 >> 6 & 1) == 0)))))) ||
     (((cRam40002719 == '\x03' || (cRam40002719 == '\x06')) ||
      (((bRam40006013 & 1) != 0 && (cVar4 = func_0x000f6fb8(), cVar4 != '\x01')))))) {
LAB_000fa152:
    cVar4 = '\x01';
  }
  else {
    if ((((((((bRam40002aa5 >> 6 & 1) == 0) || ((bRam40002aa7 >> 5 & 1) == 0)) &&
           (cRam4000271b == '\x02')) && (((uRam000376c2 & 1) != 0 && (bRam400026e7 == 1)))) ||
         ((((bRam40002aa5 & 0x40) == 0 || ((bRam40002aa7 >> 5 & 1) == 0)) &&
          (((cRam400026ec == '\x03' || (cRam400026ec == '\x02')) &&
           (((bRam40006014 >> 4 & 1) == 0 && ((bRam40006013 >> 1 & 1) != 0)))))))) ||
        ((((bRam40002aa5 & 0x40) == 0 || ((bRam40002aa7 >> 5 & 1) == 0)) &&
         (((cRam400026eb == '\x04' && (((bRam40006014 >> 4 & 1) == 0 || (cRam400026ec == '\x02'))))
          || (cRam400026eb == '\x02')))))) ||
       ((((0 < *(short *)((uint)bRam400013aa * 2 + 0x376c4) &&
          ((((bRam40002aa5 & 0x40) == 0 || ((bRam40002aa7 >> 5 & 1) == 0)) &&
           ((bRam40006014 & 1) != 0)))) && ((bRam400019f0 >> 5 & 1) == 0)) ||
        (((((bRam40002aa5 & 0x40) == 0 || ((bRam40002aa7 >> 5 & 1) == 0)) &&
          (*(short *)((uint)bRam400013aa * 2 + 0x376d8) == 1)) &&
         (((bRam400019e3 >> 5 != 1 && (bRam400019e3 >> 5 != 2)) || ((bRam400019e3 >> 1 & 1) != 0))))
        )))) goto LAB_000fa152;
    cVar4 = '\0';
  }
  bRam40002796 = bRam40002796 & 0xf7 | cVar4 << 3;
  if (((((bRam40002aa5 >> 6 & 1) == 0) || ((bRam40002aa7 >> 5 & 1) == 0)) ||
      (((bRam400022f6 >> 6 & 1) == 0 && ((bRam40002303 >> 3 & 1) == 0)))) && (sRam40006016 != 0)) {
    if ((bRam40002aa5 & 0x40) == 0) {
LAB_000fa212:
      if (cRam40002719 != '\x04') {
LAB_000fa21e:
        if ((bRam40002aa5 >> 6 & 1) == 0) {
LAB_000fa2f6:
          if ((cRam400026eb != '\x02') || ((bRam40006014 >> 4 & 1) != 0)) {
LAB_000fa30a:
            if (*(short *)((uint)bRam400013aa * 2 + 0x376c4) < 1) {
LAB_000fa344:
              if (((((bRam40002aa5 & 0x40) != 0) && ((bRam40002aa7 >> 5 & 1) != 0)) &&
                  (*(short *)((uint)bRam400013aa * 2 + 0x376d8) == 1)) &&
                 (((bRam400019e3 >> 5 != 1 && (bRam400019e3 >> 5 != 2)) ||
                  ((bRam400019e3 >> 1 & 1) != 0)))) goto LAB_000fa38a;
            }
            else if ((bRam40002aa5 & 0x40) != 0) {
              if ((((bRam40002aa7 >> 5 & 1) != 0) && ((bRam40006014 & 1) != 0)) &&
                 ((bRam400019f0 >> 5 & 1) == 0)) goto LAB_000fa38a;
              goto LAB_000fa344;
            }
            cVar4 = func_0x001005a4();
            if (cVar4 != '\x01') {
              cVar4 = '\0';
              goto LAB_000fa38c;
            }
          }
        }
        else if (((bRam40002aa7 >> 5 & 1) == 0) || ((bRam40001707 >> 6 & 1) != 0)) {
          if ((bRam40002aa5 & 0x40) == 0) goto LAB_000fa2f6;
          if (((bRam40002aa7 & 0x20) != 0) && (cRam400026e8 == '\x02')) goto LAB_000fa38a;
          if ((bRam40002aa5 & 0x40) == 0) goto LAB_000fa2f6;
          if (((((bRam40002aa7 & 0x20) != 0) && (cRam4000271b == '\x02')) &&
              ((uRam000376c2 & 1) != 0)) && (bRam400026e7 == 1)) goto LAB_000fa38a;
          if ((bRam40002aa5 & 0x40) == 0) goto LAB_000fa2f6;
          if (((((bRam40002aa7 & 0x20) != 0) &&
               ((cRam400026ec == '\x03' || (cRam400026ec == '\x02')))) &&
              ((bRam40006014 >> 4 & 1) == 0)) && ((bRam40006013 >> 1 & 1) != 0)) goto LAB_000fa38a;
          if ((bRam40002aa5 & 0x40) == 0) goto LAB_000fa2f6;
          if (((bRam40002aa7 & 0x20) != 0) &&
             (((cRam400026eb == '\x04' &&
               (((bRam40006014 >> 4 & 1) == 0 || (cRam400026ec == '\x02')))) ||
              (cRam400026eb == '\x02')))) goto LAB_000fa38a;
          if (((bRam40002aa5 & 0x40) == 0) || ((bRam40002aa7 & 0x20) == 0)) goto LAB_000fa2f6;
          goto LAB_000fa30a;
        }
      }
    }
    else if ((((bRam40002aa7 >> 5 & 1) == 0) || (cRam4000272e != '\0')) ||
            (cVar4 = func_0x000f6fb8(), cVar4 == '\x01')) {
      if ((bRam40002aa5 >> 6 & 1) == 0) goto LAB_000fa212;
      if ((((bRam40002aa7 >> 5 & 1) != 0) && (cRam4000272e == '\0')) &&
         (cVar4 = func_0x000f6fb8(), cVar4 == '\x01')) goto LAB_000fa38a;
      if ((bRam40002aa5 >> 6 & 1) == 0) goto LAB_000fa212;
      if (((bRam40002aa7 >> 5 & 1) != 0) && (cRam40002719 == '\x04')) goto LAB_000fa38a;
      if (((bRam40002aa5 & 0x40) == 0) || ((bRam40002aa7 & 0x20) == 0)) goto LAB_000fa212;
      goto LAB_000fa21e;
    }
  }
LAB_000fa38a:
  cVar4 = '\x01';
LAB_000fa38c:
  bRam40002796 = bRam40002796 & 0xef | cVar4 << 4;
  if ((((cRam4000279b == '\x04') &&
       (((cRam4000279a == '\x02' || (cRam4000279a == '\x03')) && (cRam40005f84 == cRam400026eb))))
      && ((cRam400026eb != '\x02' &&
          (sVar3 = func_0x00088f94(uRam40001c20), (int)sRam40002694 <= sVar3 + 100)))) ||
     ((bRam4000289c >> 6 & 1) != 0)) {
    cVar4 = '\x01';
  }
  else {
    cVar4 = '\0';
  }
  bRam40002796 = bRam40002796 & 0x7f | cVar4 << 7;
  func_0x00088f94(uRam40001c20);
  if (((bRam400026e7 == 8) || (bRam400026e7 == 0x10)) || (-1 < cRam40001e13)) {
    cVar4 = '\x01';
  }
  else {
    cVar4 = '\0';
  }
  bRam40002796 = bRam40002796 & 0xf | cVar4 << 6;
  return;
}


============================================================
// Function FUN_000fa490 @ 0x000FA490

void FUN_000fa490(void)

{
  return;
}


============================================================
// Function FUN_000fa498 @ 0x000FA498

void FUN_000fa498(void)

{
  undefined1 uVar2;
  char cVar3;
  short sVar1;
  undefined8 uVar4;
  undefined1 auStack_28 [4];
  undefined1 uStack_24;
  undefined1 uStack_20;
  undefined1 uStack_1c;
  short asStack_18 [12];
  
  uRam40006012 = uRam40002795;
  uVar2 = FUN_000f9280(1);
  switch(uVar2) {
  case 0:
    if (((bRam400022f6 >> 6 & 1) == 0) && ((bRam40002303 >> 3 & 1) == 0)) {
      if ((bRam40002796 >> 6 & 1) == 0) {
        if ((bRam40002796 & 1) == 0) {
          uVar4 = 8;
        }
        else {
          if ((bRam40002796 >> 2 & 1) == 0) goto LAB_000fa6b2;
          uVar4 = 1;
        }
      }
      else {
        uVar4 = 7;
      }
    }
    else {
      uVar4 = 4;
    }
    break;
  case 1:
    if ((bRam40002796 >> 4 & 1) == 0) {
      if ((bRam40002796 >> 3 & 1) == 0) {
        if ((char)bRam40002796 < '\0') {
          uVar4 = 0;
        }
        else if ((sRam40002694 < 1) && (cVar3 = func_0x000f6fb8(), cVar3 == '\x01')) {
          uVar4 = 0;
        }
        else {
          cVar3 = func_0x000f5d20(0);
          if ((cVar3 != '\x03') || (cVar3 = FUN_000f5a74(0), cVar3 != '\0')) goto LAB_000fa6b2;
          uVar4 = 0;
        }
      }
      else {
        uVar4 = 2;
      }
    }
    else {
      uVar4 = 6;
    }
    break;
  case 2:
    if ((char)bRam40002796 < '\0') {
code_r0x000fa62e:
      uVar4 = 0;
    }
    else if ((bRam40002796 >> 4 & 1) == 0) {
      if ((bRam40002796 & 0x24) != 0x24) {
        if ((sRam40002694 < 1) || ((bRam4000289c >> 6 & 1) != 0)) {
          uVar4 = 0;
          goto code_r0x000fa5fc;
        }
        goto LAB_000fa6b2;
      }
      uVar4 = 1;
    }
    else {
      uVar4 = 6;
    }
    break;
  default:
    goto LAB_000fa6b2;
  case 4:
    if ((bRam40002796 >> 6 & 1) == 0) {
      if (((bRam400022f6 >> 6 & 1) == 0) && ((bRam40002303 >> 3 & 1) == 0)) goto code_r0x000fa62e;
      if ((bRam40002303 >> 3 & 1) == 0) {
        if ((bRam40002796 & 1) != 0) goto LAB_000fa6b2;
        uVar4 = 8;
      }
      else {
        uVar4 = 5;
      }
    }
    else {
      uVar4 = 7;
    }
    break;
  case 5:
    if ((bRam40002796 >> 6 & 1) == 0) {
      if ((bRam40002796 & 1) != 0) goto LAB_000fa6b2;
      uVar4 = 8;
    }
    else {
      uVar4 = 7;
    }
    break;
  case 6:
    if (sRam40002694 < 1) {
      uVar4 = 0;
    }
    else if ((char)bRam40002796 < '\0') {
      uVar4 = 0;
    }
    else {
      if ((bRam40002796 & 0x24) != 0x24) goto LAB_000fa6b2;
      uVar4 = 1;
    }
    break;
  case 7:
    if ((bRam40002796 >> 6 & 1) == 0) {
      if ((bRam40002796 & 1) != 0) {
        uVar4 = 0;
        break;
      }
      uVar4 = 8;
code_r0x000fa5fc:
      func_0x000f92f8(1,uVar4);
    }
    goto LAB_000fa6b2;
  case 8:
    if ((bRam40002796 >> 6 & 1) == 0) {
      if ((bRam40002796 & 1) == 0) goto LAB_000fa6b2;
      uVar4 = 0;
    }
    else {
      uVar4 = 7;
    }
  }
  func_0x000f92f8(1,uVar4);
LAB_000fa6b2:
  uStack_24 = uRam0012fc2c;
  uStack_20 = uRam0012fc2d;
  uStack_1c = uRam0012fc2e;
  uVar2 = FUN_000f9280(1);
  switch(uVar2) {
  case 0:
    func_0x000f92f8(0,0);
    func_0x000f92f8(2,0);
    cVar3 = '\0';
    break;
  case 1:
    func_0x000f92f8(0,1);
    cVar3 = func_0x000f92bc(1);
    auStack_28[0] = uStack_24;
    if (cVar3 == '\x01') {
      FUN_000f5b14(3,1,auStack_28,1);
    }
    else {
      FUN_000f5b14(3,2,auStack_28,1);
      if ((cRam40002719 == '\x05') || (cRam40002719 == '\b')) {
        cVar3 = '\x01';
      }
      else {
        cVar3 = '\0';
      }
      bRam40006013 = bRam40006013 & 0xef | cVar3 << 4;
    }
    func_0x000f92f8(2,1);
    if (((cRam40002719 != '\x05') && (cRam40002719 != '\b')) && ((bRam40006013 >> 4 & 1) == 0)) {
      bRam40006013 = bRam40006013 & 0xef;
      goto LAB_000fa854;
    }
    cVar3 = '\x01';
    break;
  case 2:
    func_0x000f92f8(0,1);
    auStack_28[0] = uStack_20;
    FUN_000f5b14(3,4,auStack_28,1);
    uVar4 = 1;
    goto code_r0x000fa838;
  default:
    goto LAB_000fa854;
  case 4:
    func_0x000f92f8(0,0);
    uVar4 = 2;
    goto code_r0x000fa84c;
  case 5:
    func_0x000f92f8(0,0);
    goto code_r0x000fa824;
  case 6:
    func_0x000f92f8(0,1);
    auStack_28[0] = uStack_1c;
    FUN_000f5b14(3,4,auStack_28,1);
code_r0x000fa824:
    func_0x000f92f8(2,0);
    goto LAB_000fa854;
  case 7:
    func_0x000f92f8(2,0);
    uVar4 = 0;
code_r0x000fa84c:
    func_0x000f92f8(uVar4,0);
    goto LAB_000fa854;
  case 8:
    func_0x000f92f8(0,0);
    uVar4 = 0;
code_r0x000fa838:
    func_0x000f92f8(2,uVar4);
    goto LAB_000fa854;
  }
  bRam40006013 = bRam40006013 & 0xef | cVar3 << 4;
LAB_000fa854:
  cVar3 = func_0x000f6fb8();
  bRam40006014 = bRam40006014 & 0x8f | (bRam40006014 & 0x10) << 1;
  bRam40006013 = cVar3 == '\x01' | bRam40006013 & 0xe2 | (bRam40006013 & 4) << 1;
  sVar1 = func_0x000b744c(1,asStack_18);
  if ((sVar1 == 1) && (0 < asStack_18[0])) {
    cVar3 = '\x01';
  }
  else {
    cVar3 = '\0';
  }
  bRam40006013 = bRam40006013 & 0xfb | cVar3 << 2;
  return;
}


============================================================
// Function FUN_000fa8c8 @ 0x000FA8C8

void FUN_000fa8c8(void)

{
  return;
}


============================================================
// Function FUN_000fa8d2 @ 0x000FA8D2

void FUN_000fa8d2(void)

{
  char cVar2;
  undefined2 uVar1;
  
  cVar2 = FUN_000f9280(0);
  if ((cVar2 == '\x01') && (cVar2 = FUN_000f5a74(0), cVar2 != '\0')) {
    uVar1 = func_0x000890ec(uRam40002694);
    func_0x00098f58(0x17,2,uVar1,0xffffffffffffffff);
    func_0x000a9e68(0,0x17,uRam40002692);
    func_0x000a9e68(1,0x17,uRam40002692);
    if (sRam400026b2 != 0) {
      func_0x0009d6b8(0,0x17,sRam400026b2,1);
      func_0x0009d6b8(1,0x17,sRam400026b2,1);
    }
  }
  return;
}


============================================================
// Function FUN_000fa962 @ 0x000FA962

void FUN_000fa962(void)

{
  undefined1 uVar2;
  char cVar3;
  short sVar1;
  undefined8 uVar4;
  undefined1 auStack_28 [4];
  undefined1 uStack_24;
  undefined1 uStack_20;
  undefined1 uStack_1c;
  short asStack_18 [4];
  undefined1 *puStack_10;
  
  puStack_10 = (undefined1 *)register0x0000000c;
  FUN_000f96b4();
  FUN_000f9b78();
  uRam40006012 = uRam40002795;
  uVar2 = FUN_000f9280(1);
  switch(uVar2) {
  case 0:
    if (((bRam400022f6 >> 6 & 1) == 0) && ((bRam40002303 >> 3 & 1) == 0)) {
      if ((bRam40002796 >> 6 & 1) == 0) {
        if ((bRam40002796 & 1) == 0) {
          uVar4 = 8;
        }
        else {
          if ((bRam40002796 >> 2 & 1) == 0) goto LAB_000fa6b2;
          uVar4 = 1;
        }
      }
      else {
        uVar4 = 7;
      }
    }
    else {
      uVar4 = 4;
    }
    break;
  case 1:
    if ((bRam40002796 >> 4 & 1) == 0) {
      if ((bRam40002796 >> 3 & 1) == 0) {
        if ((char)bRam40002796 < '\0') {
          uVar4 = 0;
        }
        else if ((sRam40002694 < 1) && (cVar3 = func_0x000f6fb8(), cVar3 == '\x01')) {
          uVar4 = 0;
        }
        else {
          cVar3 = func_0x000f5d20(0);
          if ((cVar3 != '\x03') || (cVar3 = FUN_000f5a74(0), cVar3 != '\0')) goto LAB_000fa6b2;
          uVar4 = 0;
        }
      }
      else {
        uVar4 = 2;
      }
    }
    else {
      uVar4 = 6;
    }
    break;
  case 2:
    if ((char)bRam40002796 < '\0') {
code_r0x000fa62e:
      uVar4 = 0;
    }
    else if ((bRam40002796 >> 4 & 1) == 0) {
      if ((bRam40002796 & 0x24) != 0x24) {
        if ((sRam40002694 < 1) || ((bRam4000289c >> 6 & 1) != 0)) {
          uVar4 = 0;
          goto code_r0x000fa5fc;
        }
        goto LAB_000fa6b2;
      }
      uVar4 = 1;
    }
    else {
      uVar4 = 6;
    }
    break;
  default:
    goto LAB_000fa6b2;
  case 4:
    if ((bRam40002796 >> 6 & 1) == 0) {
      if (((bRam400022f6 >> 6 & 1) == 0) && ((bRam40002303 >> 3 & 1) == 0)) goto code_r0x000fa62e;
      if ((bRam40002303 >> 3 & 1) == 0) {
        if ((bRam40002796 & 1) != 0) goto LAB_000fa6b2;
        uVar4 = 8;
      }
      else {
        uVar4 = 5;
      }
    }
    else {
      uVar4 = 7;
    }
    break;
  case 5:
    if ((bRam40002796 >> 6 & 1) == 0) {
      if ((bRam40002796 & 1) != 0) goto LAB_000fa6b2;
      uVar4 = 8;
    }
    else {
      uVar4 = 7;
    }
    break;
  case 6:
    if (sRam40002694 < 1) {
      uVar4 = 0;
    }
    else if ((char)bRam40002796 < '\0') {
      uVar4 = 0;
    }
    else {
      if ((bRam40002796 & 0x24) != 0x24) goto LAB_000fa6b2;
      uVar4 = 1;
    }
    break;
  case 7:
    if ((bRam40002796 >> 6 & 1) == 0) {
      if ((bRam40002796 & 1) != 0) {
        uVar4 = 0;
        break;
      }
      uVar4 = 8;
code_r0x000fa5fc:
      func_0x000f92f8(1,uVar4);
    }
    goto LAB_000fa6b2;
  case 8:
    if ((bRam40002796 >> 6 & 1) == 0) {
      if ((bRam40002796 & 1) == 0) goto LAB_000fa6b2;
      uVar4 = 0;
    }
    else {
      uVar4 = 7;
    }
  }
  func_0x000f92f8(1,uVar4);
LAB_000fa6b2:
  uStack_24 = uRam0012fc2c;
  uStack_20 = uRam0012fc2d;
  uStack_1c = uRam0012fc2e;
  uVar2 = FUN_000f9280(1);
  switch(uVar2) {
  case 0:
    func_0x000f92f8(0,0);
    func_0x000f92f8(2,0);
    cVar3 = '\0';
    break;
  case 1:
    func_0x000f92f8(0,1);
    cVar3 = func_0x000f92bc(1);
    auStack_28[0] = uStack_24;
    if (cVar3 == '\x01') {
      FUN_000f5b14(3,1,auStack_28,1);
    }
    else {
      FUN_000f5b14(3,2,auStack_28,1);
      if ((cRam40002719 == '\x05') || (cRam40002719 == '\b')) {
        cVar3 = '\x01';
      }
      else {
        cVar3 = '\0';
      }
      bRam40006013 = bRam40006013 & 0xef | cVar3 << 4;
    }
    func_0x000f92f8(2,1);
    if (((cRam40002719 != '\x05') && (cRam40002719 != '\b')) && ((bRam40006013 >> 4 & 1) == 0)) {
      bRam40006013 = bRam40006013 & 0xef;
      goto LAB_000fa854;
    }
    cVar3 = '\x01';
    break;
  case 2:
    func_0x000f92f8(0,1);
    auStack_28[0] = uStack_20;
    FUN_000f5b14(3,4,auStack_28,1);
    uVar4 = 1;
    goto code_r0x000fa838;
  default:
    goto LAB_000fa854;
  case 4:
    func_0x000f92f8(0,0);
    uVar4 = 2;
    goto code_r0x000fa84c;
  case 5:
    func_0x000f92f8(0,0);
    goto code_r0x000fa824;
  case 6:
    func_0x000f92f8(0,1);
    auStack_28[0] = uStack_1c;
    FUN_000f5b14(3,4,auStack_28,1);
code_r0x000fa824:
    func_0x000f92f8(2,0);
    goto LAB_000fa854;
  case 7:
    func_0x000f92f8(2,0);
    uVar4 = 0;
code_r0x000fa84c:
    func_0x000f92f8(uVar4,0);
    goto LAB_000fa854;
  case 8:
    func_0x000f92f8(0,0);
    uVar4 = 0;
code_r0x000fa838:
    func_0x000f92f8(2,uVar4);
    goto LAB_000fa854;
  }
  bRam40006013 = bRam40006013 & 0xef | cVar3 << 4;
LAB_000fa854:
  cVar3 = func_0x000f6fb8();
  bRam40006014 = bRam40006014 & 0x8f | (bRam40006014 & 0x10) << 1;
  bRam40006013 = cVar3 == '\x01' | bRam40006013 & 0xe2 | (bRam40006013 & 4) << 1;
  sVar1 = func_0x000b744c(1,asStack_18);
  if ((sVar1 == 1) && (0 < asStack_18[0])) {
    cVar3 = '\x01';
  }
  else {
    cVar3 = '\0';
  }
  bRam40006013 = bRam40006013 & 0xfb | cVar3 << 2;
  return;
}


============================================================
// Function FUN_000faa30 @ 0x000FAA30

void FUN_000faa30(int param_1,int param_2,int param_3)

{
  byte bVar1;
  
  if (param_1 == 2) {
    if (param_2 == 1) {
      bVar1 = (byte)(param_3 << 7);
      bRam400027aa = bRam400027aa & 0x7f;
    }
    else if (param_2 == 3) {
      bVar1 = (byte)(param_3 << 5) & 0x60;
      bRam400027aa = bRam400027aa & 0xf;
    }
    else if (param_2 == 4) {
      bVar1 = (byte)(param_3 << 4) & 0x10;
      bRam400027aa = bRam400027aa & 0xef;
    }
    else {
      if (param_2 != 7) goto LAB_000faa98;
      bVar1 = (byte)(param_3 << 1) & 2;
      bRam400027aa = bRam400027aa & 0xfd;
    }
    bRam400027aa = bRam400027aa | bVar1;
  }
LAB_000faa98:
  if (param_1 == 1) {
    if (param_2 < 6) {
      if (param_2 == 5) {
        bVar1 = (byte)(param_3 << 3) & 8;
        bRam400027c4 = bRam400027c4 & 0xf7;
      }
      else if (param_2 == 1) {
        bVar1 = (byte)(param_3 << 7);
        bRam400027c4 = bRam400027c4 & 0x7f;
      }
      else if (param_2 == 3) {
        bVar1 = (byte)(param_3 << 5) & 0x60;
        bRam400027c4 = bRam400027c4 & 0xf;
      }
      else {
        if (param_2 != 4) {
          return;
        }
        bVar1 = (byte)(param_3 << 4) & 0x10;
        bRam400027c4 = bRam400027c4 & 0xef;
      }
    }
    else if (param_2 == 6) {
      bVar1 = (byte)(param_3 << 2) & 4;
      bRam400027c4 = bRam400027c4 & 0xfb;
    }
    else {
      if (param_2 != 7) {
        return;
      }
      bVar1 = (byte)(param_3 << 1) & 2;
      bRam400027c4 = bRam400027c4 & 0xfd;
    }
    bRam400027c4 = bVar1 | bRam400027c4;
  }
  return;
}


============================================================
// Function FUN_000fab30 @ 0x000FAB30

void FUN_000fab30(void)

{
  byte bVar1;
  
  bRam40004566 = bRam40004566 & 0xf0;
  uRam4000609a = 2;
  uRam400027ac = 0;
  uRam40004568 = 0xffff;
  FUN_000faa30(2,1,0);
  FUN_000faa30(2,3,1);
  bRam4000456a = bRam4000456a & 1;
  uRam4000606c = 0;
  uRam4000606e = 0x7fff;
  bRam400027a4 = bRam400027a4 & 5 | 0xa0;
  uRam4000609a = 1;
  uRam400027c6 = 0;
  uRam400027c8 = 0xffff;
  FUN_000faa30(1,1,0);
  FUN_000faa30(1,3,1);
  bVar1 = bRam400027a6;
  bRam400027a6 = bRam400027a6 & 0xfd;
  bRam400027dc = bRam400027dc & 1;
  FUN_000faa30(1,5,1);
  FUN_000faa30(1,6,0);
  uRam400027e0 = 0x7fff;
  uRam400027de = 0;
  bRam400027a6 = bVar1 & 5 | 0xa0;
  bRam400027a9 = bRam400027a9 & 0xf;
  uRam40002806 = uRam40006528;
  uRam40002808 = 0;
  uRam4000607c = 0;
  uRam4000607e = 0;
  uRam400027a8 = 0;
  uRam400027f4 = 0;
  uRam400027f6 = 0;
  uRam400027f8 = 0;
  uRam400027fa = 0;
  uRam400027fc = 0;
  uRam400027fe = 0;
  uRam40002800 = 0;
  uRam40006080 = 0;
  bRam400027f1 = bRam400027f1 & 3;
  uRam40002812 = 0;
  uRam400027f2 = 0;
  uRam400027c0 = 0;
  bRam400027c1 = bRam400027c1 & 0xf;
  uRam40006074 = 0xffffffff;
  uRam40006070 = 0;
  uRam40004570 = 0;
  uRam400027c3 = 0;
  uRam400027e2 = 0;
  bRam400027e3 = bRam400027e3 & 0xf;
  uRam400027ec = 0xffffffff;
  uRam400027e8 = 0;
  uRam4000607a = 0;
  uRam400027f0 = 0;
  return;
}


============================================================
// Function FUN_000fad68 @ 0x000FAD68

void FUN_000fad68(void)

{
  byte bVar1;
  char cVar3;
  uint uVar2;
  uint uVar4;
  char cVar5;
  
  bVar1 = 0;
  if (cRam4000609a == '\x02') {
    bVar1 = bRam400019b0 & 1;
  }
  if (cRam4000609a == '\x01') {
    bVar1 = bRam400019b0 >> 1 & 1;
  }
  if (bVar1 == 0) {
    uVar4 = bRam400027f1 & 0x3f;
  }
  else {
    uVar4 = (uint)bRam400027f1;
    if ((bRam400027f1 >> 6 & 1) != 0) {
      uVar4 = uVar4 & 0xffffffbf;
    }
    if (uVar4 >> 7 == 0) {
      uVar4 = uVar4 | 0x40;
    }
    uVar4 = uVar4 | 0x80;
  }
  cVar3 = cRam400019a4;
  if ((cRam4000609a != '\x02') && (cVar3 = cRam400019a3, cRam4000609a != '\x01')) {
    cVar3 = '\0';
  }
  if (cVar3 == '\0') {
    uVar4 = uVar4 & 0xffffff87;
  }
  else {
    uVar2 = uVar4 & 0xffffffc7;
    if ((uVar4 & 0x10) == 0) {
      uVar2 = uVar4;
    }
    if ((uVar2 & 0x20) == 0) {
      uVar2 = uVar2 | 0x10;
    }
    uVar4 = uVar2 | 0x20;
  }
  cVar3 = cRam400019a6;
  if (cRam4000609a != '\x02') {
    cVar3 = '\0';
  }
  cVar5 = cRam400019a5;
  if (cRam4000609a != '\x01') {
    cVar5 = cVar3;
  }
  if (cVar5 == '\0') {
    bRam400027f1 = (byte)uVar4 & 0xe1;
  }
  else {
    uVar2 = uVar4 & 0xfffffff1;
    if ((uVar4 & 4) == 0) {
      uVar2 = uVar4;
    }
    bRam400027f1 = (byte)uVar2;
    if ((uVar2 & 8) == 0) {
      bRam400027f1 = (byte)uVar2 | 4;
    }
    bRam400027f1 = bRam400027f1 | 8;
  }
  return;
}


============================================================
// Function FUN_000fae6c @ 0x000FAE6C

void FUN_000fae6c(undefined8 param_1,undefined8 param_2,ulonglong param_3)

{
  bool bVar1;
  short sVar2;
  longlong lVar3;
  longlong lVar4;
  byte bVar6;
  int iVar5;
  
  lVar3 = 0;
  bVar1 = false;
  if (cRam4000609a == '\x02') {
    bVar6 = bRam400027a4 >> 6;
  }
  else if (cRam4000609a == '\x01') {
    bVar6 = bRam400027a6 >> 6;
  }
  else {
    bVar6 = 0;
  }
  if (bVar6 == 1) {
    lVar4 = lVar3;
    if (cRam4000609a == '\x02') {
      if (cRam400019a4 == '\x01') {
        bVar1 = true;
      }
      else if ((cRam400019a4 == '\x02') && (-(longlong)sRam000371f2 < 1)) {
        lVar4 = (longlong)-sRam000371f2;
        goto LAB_000faee2;
      }
      goto LAB_000faf36;
    }
LAB_000faee2:
    lVar3 = lVar4;
    if (cRam4000609a != '\x01') goto LAB_000faf32;
    if (cRam400019a3 == '\x01') {
      bVar1 = true;
    }
    else {
      if (cRam400019a3 != '\x02') {
        if ((cRam400019a3 == '\x03') && (lVar3 = -100, (int)lVar4 < -100)) {
          lVar3 = lVar4;
        }
        goto LAB_000faf32;
      }
      if ((int)(~(int)sRam000371d8 + 1U) <= (int)lVar4) {
        lVar4 = (longlong)(short)(~(int)sRam000371d8 + 1U);
      }
    }
LAB_000faf48:
    bVar6 = bRam400027a6 >> 4 & 3;
  }
  else {
LAB_000faf32:
    lVar4 = lVar3;
    if (cRam4000609a == '\x02') {
LAB_000faf36:
      bVar6 = bRam400027a4 >> 4 & 3;
    }
    else {
      if (cRam4000609a == '\x01') goto LAB_000faf48;
      bVar6 = 0;
    }
  }
  if (bVar6 == 1) {
    if (cRam4000609a == '\x02') {
      iVar5 = (int)sRam400019ac;
    }
    else if (cRam4000609a == '\x01') {
      iVar5 = (int)sRam400019aa;
    }
    else {
      iVar5 = 0;
    }
    if (-iVar5 <= (int)lVar4) {
      sVar2 = sRam400019ac;
      if ((cRam4000609a != '\x02') && (sVar2 = sRam400019aa, cRam4000609a != '\x01')) {
        sVar2 = 0;
      }
      lVar4 = (longlong)-sVar2;
    }
  }
  if (cRam4000609a == '\x02') {
    if (((int)lVar4 < (int)(~(int)sRam000371f4 + 1U)) &&
       (param_3 = (ulonglong)(bRam400027a4 >> 1 & 1), (bRam400027a4 >> 1 & 1) == 0)) {
      lVar4 = (longlong)(short)(~(int)sRam000371f4 + 1U);
      goto LAB_000fafce;
    }
  }
  else {
LAB_000fafce:
    if ((cRam4000609a == '\x01') && ((bRam400027a6 >> 1 & 1) == 0)) {
      sVar2 = func_0x00105e48(uRam000371de,param_2,param_3);
      if ((int)lVar4 < (int)(~(int)sVar2 + 1U)) {
        lVar4 = (longlong)-sVar2;
      }
    }
  }
  if (cRam4000609a == '\x02') {
    bVar6 = bRam400027a4 >> 6;
  }
  else if (cRam4000609a == '\x01') {
    bVar6 = bRam400027a6 >> 6;
  }
  else {
    bVar6 = 0;
  }
  if ((bVar6 != 1) || (bVar1)) {
    if (cRam4000609a == '\x02') {
      bVar6 = bRam400027a4 >> 4 & 3;
    }
    else if (cRam4000609a == '\x01') {
      bVar6 = bRam400027a6 >> 4 & 3;
    }
    else {
      bVar6 = 0;
    }
    if (bVar6 != 1) goto LAB_000fb078;
  }
  if (cRam4000609a == '\x02') {
    func_0x000f4fa0(2,lVar4);
  }
  if (cRam4000609a == '\x01') {
    func_0x000f4fa0(3,lVar4);
  }
LAB_000fb078:
  uRam40002804 = (short)lVar4;
  return;
}


============================================================
// Function FUN_000fb08c @ 0x000FB08C

/* WARNING: Removing unreachable block (ram,0x000fb338) */
/* WARNING: Removing unreachable block (ram,0x000fb346) */
/* WARNING: Removing unreachable block (ram,0x000fb348) */
/* WARNING: Removing unreachable block (ram,0x000fb34c) */
/* WARNING: Removing unreachable block (ram,0x000fb34e) */
/* WARNING: Removing unreachable block (ram,0x000fb352) */
/* WARNING: Removing unreachable block (ram,0x000fb354) */
/* WARNING: Removing unreachable block (ram,0x000fb35a) */
/* WARNING: Removing unreachable block (ram,0x000fb35e) */
/* WARNING: Removing unreachable block (ram,0x000fb376) */
/* WARNING: Removing unreachable block (ram,0x000fb386) */
/* WARNING: Removing unreachable block (ram,0x000fb384) */

void FUN_000fb08c(void)

{
  undefined2 uVar1;
  undefined2 uVar2;
  char cVar5;
  short sVar3;
  short sVar4;
  undefined8 uVar6;
  byte bVar7;
  undefined8 uVar8;
  
  uVar2 = sRam400027ac;
  if ((*(byte *)(bRam400013a9 + 0x37480) & 0x70) == 0) {
    return;
  }
  cRam4000609a = '\x02';
  sRam400027ac = 0;
  sRam40004568 = -1;
  bVar7 = bRam400027a4 >> 6;
  if (bVar7 == 1) {
    cVar5 = func_0x000f4f6c(1);
    sVar4 = sRam400027ac;
    if ((cVar5 == '\x02') && (sVar3 = func_0x000f4f48(), sVar4 <= sVar3)) {
      sVar4 = func_0x000f4f48();
    }
    sRam400027ac = sVar4;
    sVar4 = sRam400027ac;
    uVar1 = uRam0003747e;
    cVar5 = cRam400019a4;
    if ((cRam4000609a != '\x02') && (cVar5 = cRam400019a3, cRam4000609a != '\x01')) {
      cVar5 = '\0';
    }
    if ((cVar5 == '\x01') && (sVar3 = func_0x000890ec(uRam0003747e), sVar4 <= sVar3)) {
      sVar4 = func_0x000890ec(uVar1);
    }
    sRam400027ac = sVar4;
    if (sRam4000606c < 0x7fff) {
      sRam4000606c = sRam4000606c + 1;
    }
  }
  else {
    if (bVar7 == 2) {
      sRam4000606c = 0;
      if (sRam4000606e < 0x7fff) {
        sRam4000606e = sRam4000606e + 1;
      }
      goto LAB_000fb1ce;
    }
    if (bVar7 == 0) {
      sRam4000606c = 0;
      sRam4000606e = 0x7fff;
      goto LAB_000fb1ce;
    }
    sRam4000606c = 0;
  }
  sRam4000606e = 0;
LAB_000fb1ce:
  if (cRam4000609a == '\x02') {
    bVar7 = bRam400027a4 >> 6;
  }
  else if (cRam4000609a == '\x01') {
    bVar7 = bRam400027a6 >> 6;
  }
  else {
    bVar7 = 0;
  }
  if (bVar7 == 1) {
    bRam400027a5 = bRam400027a5 | 0x80;
  }
  if (cRam4000609a == '\x02') {
    bVar7 = bRam400027a4 >> 4 & 3;
  }
  else if (cRam4000609a == '\x01') {
    bVar7 = bRam400027a6 >> 4 & 3;
  }
  else {
    bVar7 = 0;
  }
  if (bVar7 == 1) {
    cVar5 = func_0x000f4f6c(1);
    sVar4 = sRam400027ac;
    if ((cVar5 == '\x02') && (sVar3 = func_0x000f4f48(), sVar4 <= sVar3)) {
      sVar4 = func_0x000f4f48();
    }
    sRam400027ac = sVar4;
    bRam400027c1 = bRam400027c1 & 0x87;
    iRam40006074 = 0;
    if (iRam40006070 != -1) {
      iRam40006070 = iRam40006070 + 1;
    }
  }
  else {
    uRam400027c3 = uRam40001a35;
    iRam40006070 = 0;
    if (iRam40006074 != -1) {
      iRam40006074 = iRam40006074 + 1;
    }
    if ((bRam400027c1 & 0x30) == 0) {
      func_0x00105068(uVar2,0,0,1,1,0x400027b0);
      func_0x00105068(uVar2,0,0,1,1,0x400027b8);
    }
    func_0x000fa980(cRam4000609a,3);
    bRam400027c1 = bRam400027c1 & 0x87 | 0x20;
  }
  sVar4 = sRam400027ac;
  if (cRam4000609a == '\x02') {
    bVar7 = bRam400027a4 >> 4 & 3;
  }
  else if (cRam4000609a == '\x01') {
    bVar7 = bRam400027a6 >> 4 & 3;
  }
  else {
    bVar7 = 0;
  }
  if ((bVar7 == 1) || ((bRam400027c1 >> 4 & 3) == 1)) {
    bRam400027a5 = bRam400027a5 | 0x20;
  }
  if ((sRam400027ac < 1) && (sRam40004568 < 1)) {
    FUN_000faa30(2,1,0);
  }
  else {
    FUN_000faa30(2,1,1);
    uVar6 = 6;
    cRam4000609a = '\x02';
    uVar8 = 6;
    if (((bRam400027a4 >> 6 == 1) &&
        (((cRam400019a4 == '\x01' && ((bRam400027a6 >> 4 & 3) != 1)) &&
         ((bRam400027a6 >> 2 & 3) != 1)))) &&
       (((bRam400027a4 >> 4 & 3) != 1 && ((bRam400027a4 >> 2 & 3) != 1)))) {
      uVar6 = 0x11;
      uVar8 = 0x11;
    }
    func_0x00098f58(0x1d,2,sVar4,sRam40004568);
    func_0x000a9e68(0,0x1d,uVar6);
    func_0x000a9e68(1,0x1d,uVar8);
  }
  return;
}


