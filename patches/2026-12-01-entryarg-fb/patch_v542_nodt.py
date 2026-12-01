import sys

P = "/home/myth/g0245d-clean/UniXNU/package/UniXNUPkg/Library/UniXNULib/Boot.c"
s = open(P, encoding="utf-8").read()

if "G0245D_NOT_PASS_FDT" in s:
    print("已打过补丁")
    sys.exit(0)

old = """  Request.DeviceTree     = Fdt;
  Request.DeviceTreeSize = FdtSize;
  Request.Ramdisk        = Ramdisk;"""

new = """  //
  // g0245d: the DarwinBoot revision shipped in this tree builds the Apple
  // device tree itself and rejects any caller-supplied one with
  // EFI_UNSUPPORTED ("unsupported inputs or exception level").  Hand it NULL
  // so the firmware FDT that UniXNUPrepareDeviceTree() produced is simply not
  // forwarded; without this the menu entry 'xnu' returns Unsupported and never
  // reaches the kernel.
  //
#define G0245D_NOT_PASS_FDT  1
#if G0245D_NOT_PASS_FDT
  Request.DeviceTree     = NULL;
  Request.DeviceTreeSize = 0;
#else
  Request.DeviceTree     = Fdt;
  Request.DeviceTreeSize = FdtSize;
#endif
  Request.Ramdisk        = Ramdisk;"""

if old not in s:
    print("锚点未命中")
    sys.exit(1)
s = s.replace(old, new, 1)

# Fdt/FdtSize 变成未使用会成为 -Werror，保底用一下
s = s.replace("  UniXNULog (\"xnu: handing off %u staged kext(s) to loader\", (UINT32)KextCount);",
              "  UniXNULog (\"xnu: handing off %u staged kext(s) to loader (fdt %lu bytes dropped)\", (UINT32)KextCount, (UINT64)FdtSize);")

open(P, "w", encoding="utf-8").write(s)
print("已改为不传 DT（保留 FdtSize 供日志）")
