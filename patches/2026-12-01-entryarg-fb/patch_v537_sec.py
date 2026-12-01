import sys

SEC_C   = "/home/myth/g0245d-clean/Mu-Silicium/Silicon/Silicium/SiliciumPkg/Sec/Sec.c"
SEC_H   = "/home/myth/g0245d-clean/Mu-Silicium/Silicon/Silicium/SiliciumPkg/Sec/Sec.h"
ENTRY_S = "/home/myth/g0245d-clean/Mu-Silicium/Silicon/Silicium/SiliciumPkg/Sec/AArch64/ModuleEntryPoint.S"

def edit(path, old, new, tag, must=True):
    s = open(path, encoding="utf-8").read()
    if new in s:
        print("  [skip] %s 已应用" % tag)
        return
    if old not in s:
        print("  [FAIL] %s 锚点未命中" % tag)
        if must:
            sys.exit(1)
        return
    open(path, "w", encoding="utf-8").write(s.replace(old, new, 1))
    print("  [ok]   %s" % tag)

# ---------- 1. ModuleEntryPoint.S：保住入口 x0 ----------
edit(ENTRY_S,
"""ASM_FUNC (_ModuleEntryPoint)
  // Do Platform Specific Initialization
  bl    ASM_PFX (PlatformAssemblyInitialize)""",
"""ASM_FUNC (_ModuleEntryPoint)
  // g0245d v537: keep the bootloader's entry argument (the FDT pointer that
  // LK hands us in x0). Everything below uses x0 as scratch, and Sec.c has to
  // store this value in the EntryArg HOB (DAEE82E6-...) that
  // UniXNURamDiskDxe reads to publish the initrd as a block device.
  mov   x19, x0

  // Do Platform Specific Initialization
  bl    ASM_PFX (PlatformAssemblyInitialize)""",
"entry: save x0")

edit(ENTRY_S,
"""  // Set Jump Location
  ldr   x0, =ASM_PFX (SecEntry)

  // Clear Frame Pointer
  mov   x29, xzr

  // Jump to C Code
  blr   x0""",
"""  // g0245d v537: pass the saved entry argument to SecEntry (x0), and the
  // target address in x1, so the FDT pointer survives the indirect call.
  mov   x0, x19
  ldr   x1, =ASM_PFX (SecEntry)

  // Clear Frame Pointer
  mov   x29, xzr

  // Jump to C Code
  blr   x1""",
"entry: pass arg")

# ---------- 2. Sec.c：把入口参数写进 HOB ----------
edit(SEC_C,
"""STATIC
EFI_STATUS
InitializeMemory (VOID)""",
"""//
// g0245d v537: the bootloader passes the device tree pointer in x0. Preserve
// it here so the value can be published in the EntryArg HOB below; without it
// UniXNURamDiskDxe cannot find /chosen/linux,initrd-start and the payload
// volume never appears (firmware menu shows "no boot entry found").
//
STATIC CONST EFI_GUID  mEntryArgHobGuid = {
  0xDAEE82E6, 0x8090, 0x4E72, { 0xBF, 0xB9, 0x78, 0xC1, 0x3C, 0xD4, 0xE3, 0x59 }
};

STATIC
EFI_STATUS
InitializeMemory (VOID)""",
"sec.c: guid")

edit(SEC_C,
"""STATIC
VOID
SecMain (VOID)""",
"""STATIC
VOID
SecMain (
  IN UINT64  EntryArg
  )""",
"sec.c: SecMain sig")

edit(SEC_C,
"""  // Build CPU HOB
  BuildCpuHob (ArmGetPhysicalAddressBits (), PcdGet8 (PcdPrePiCpuIoSize));""",
"""  // Build CPU HOB
  BuildCpuHob (ArmGetPhysicalAddressBits (), PcdGet8 (PcdPrePiCpuIoSize));

  // Build EntryArg HOB (Mu-Silicium FDT handoff -> UniXNURamDiskDxe)
  BuildGuidDataHob (&mEntryArgHobGuid, &EntryArg, sizeof (EntryArg));""",
"sec.c: build hob")

edit(SEC_C,
"""VOID
SecEntry (VOID)
{""",
"""VOID
SecEntry (
  IN UINT64  EntryArg
  )
{""",
"sec.c: SecEntry sig")

edit(SEC_C,
"""  // Enter Main SEC Function
  SecMain ();""",
"""  // Enter Main SEC Function
  SecMain (EntryArg);""",
"sec.c: call SecMain")

# ---------- 3. Sec.h 里的原型（若有）----------
try:
    h = open(SEC_H, encoding="utf-8").read()
    if "SecEntry" in h:
        print("  [note] Sec.h 提到 SecEntry，需人工确认原型")
        for line in h.splitlines():
            if "SecEntry" in line:
                print("        ", line)
    else:
        print("  [ok]   Sec.h 无 SecEntry 原型")
except FileNotFoundError:
    print("  [ok]   无 Sec.h")
