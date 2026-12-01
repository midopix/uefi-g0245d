# 2026-12-01 — SEC EntryArg HOB, GIC hand-off, panel transform, loader DT

Four independent defects were fixed or isolated on 2026-12-01. This directory
carries the patched files exactly as they build today, so a fresh machine can
be brought to the same state without rediscovering any of it.

The tree these came from is a Mu-Silicium checkout plus the UniXNU package
tree; both are external to this repository. Files are full copies, not diffs,
because the Mu-Silicium checkout here is not a git work tree.

## Install

Copy each file to its destination inside the Mu-Silicium checkout:

| file | destination |
|---|---|
| `Sec.c` | `Silicon/Silicium/SiliciumPkg/Sec/Sec.c` |
| `ModuleEntryPoint.S` | `Silicon/Silicium/SiliciumPkg/Sec/AArch64/ModuleEntryPoint.S` |
| `Helper.S` | `Silicon/Silicium/SiliciumPkg/Sec/AArch64/Helper.S` |
| `SimpleFb.c` | `Silicon/Silicium/SiliciumPkg/Drivers/SimpleFbDxe/SimpleFb.c` |
| `Boot.c` | `<UniXNU>/package/UniXNUPkg/Library/UniXNULib/Boot.c` |

`patch_v537_sec.py`, `patch_v538_fb.py` and `patch_v542_nodt.py` are the
scripts that produced them; they are idempotent and refuse to run when their
anchor text is missing, so they double as a description of the diff. The
paths inside them are absolute for the machine that wrote them — adjust the
`P`/`SEC_C`/`ENTRY_S` constants, or just copy the files above.

## What each change is for

### 1. `Sec.c` + `ModuleEntryPoint.S` — entry-argument HOB (blocker, fixed)

`UniXNURamDiskDxe` publishes the initrd as a block device by reading the
device-tree pointer that the Android bootloader passes in `x0`, stored as a
`UINT64` in HOB `DAEE82E6-8090-4E72-BFB9-78C13CD4E359`. Nothing in the tree
built that HOB, and `_ModuleEntryPoint` used `x0` as scratch, so the pointer
was gone before C code ran.

Symptoms without it: the boot menu shows `no boot entry found`, the probe line
reports `fs=0 blk=0 ld=1`, and the firmware exits to ABL, which prints
"Failed to Find an Operating System!".

Fix: `mov x19, x0` at the top of `_ModuleEntryPoint`, pass it to `SecEntry`,
and `BuildGuidDataHob()` after `BuildCpuHob()`.

Same fix as `donyanchen/UniXNU-piano` `patches/uefi/mu-sec-entry-arg.patch`
and `3364789753/UniXNU-odin` `Resources/Patches/Sec-EntryArg.patch`; those use
a `.quad` slot in the entry section instead of `x19` and therefore also need
`InvalidateDataCacheRange` changed to `WriteBackInvalidateDataCacheRange`,
because a plain invalidate discards the store. The register form avoids that.

### 2. `Helper.S` — GIC hand-off at EL3 (unverified)

`GICD_CTLR.DS`, distributor `ARE`/`EnableGrp1`, `IGROUPR0 = ~0` for SPIs, and
per-redistributor `WAKER.Sleep=0` / `IGROUPR0=~0` / `IGROMODR0=0`, guarded by
`CurrentEL == EL3`. Reason: from EL1 a write of PPI 27 is ignored
(`w=80000002`), `IGROUPR0` reads 0, and `GICD_CTLR.DS` cannot be set — the
signature of a two-security-state GIC seen from the non-secure side, which is
exactly what `docs/devices/r11-appleipodtouch4.md` documents upstream.

**This has never been observed working.** It was briefly blamed for the
`no boot entry found` regression, which was wrong: that was defect 1, present
with and without this patch. Once the menu came back with this patch in place
(v537 onward) the GIC fields have not yet been read.

Read `ds=`, `g=`, `w=` and `irq=` on the kernel dashboard to decide:
`ds=1` and a rising `irq` means the hand-off worked; `ds` still 0 means SEC is
not running at EL3 and the kernel-side route is the only one left
(`docs/devices/sirius*.md`: do not quiesce the GIC state the firmware set up).

### 3. `SimpleFb.c` — panel transform (fixed)

This panel does not scan the framebuffer out linearly: it needs a 180-degree
rotation plus a 300 px column rotation, the same map the XNU console applies in
`g0245d_con_px` (`fx = (W-1-x) - 300`, `fy = H-1-y`). Upstream `SimpleFbDxe`
writes straight through `FrameBufferBlt`, so the UEFI UI came out upside down
and split by the wrap.

```c
#define G0245D_PANEL_TRANSFORM  1
#define G0245D_PANEL_XOFF       300   /* panel_x = (W-1-x) - 300 */
#define G0245D_PANEL_MIRROR     1     /* both axes: 180 degrees */
```

`G0245dPanelStore()` handles `EfiBltVideoFill` and `EfiBltBufferToVideo`; every
other operation falls back to `FrameBufferBlt`. Verified on the device: logo
centred, `config:` on one continuous line, entry badges on the left.

Two wasted rounds are worth recording: flipping Y only mirrors the text, and
negating `XOFF` moves the image the wrong way and splits it at mid-screen.
`MIRROR` decides mirroring, `XOFF` decides the wrap offset; they are
independent.

### 4. `Boot.c` — loader request carries no device tree (workaround)

`DarwinBoot.c` `Boot()` begins with

```c
if ((Request->KextCount != 0) || (Request->DeviceTree != NULL) ||
    (Request->DeviceTreeSize != 0) || (DarwinCurrentEl () != 4)) {
  Print (L"DARWINBOOT: unsupported inputs or exception level; firmware retained\n");
  return EFI_UNSUPPORTED;
}
```

and the application always forwards whatever `UniXNUPrepareDeviceTree()`
produced, which is non-NULL as soon as the entry names a `dtb`. The result is
`'UniXNU' returned: Unsupported` in the menu and no kernel hand-off.

The `Boot.c` here forces `DeviceTree = NULL` / `DeviceTreeSize = 0`
(`G0245D_NOT_PASS_FDT`), so the driver takes its own ADT-building path
(`Args->DeviceTree = Kernel.Base + TreeAddress - Address`).

**This alone did not fix it** (v542, md5 `2a087b94…`, flashed and still
`Unsupported`), which leaves the last term of that condition: `DarwinCurrentEl
() != 4`. The firmware runs at EL2 and this DarwinBoot revision only accepts a
hand-off from EL1. See `docs/bringup/HANDOFF-2026-12-01.md` in
`UniXNU-g0245d-ios` for the three candidate routes.

## Gate before every build

```sh
python3 prebuild-gates.py      # five checks, exits non-zero if any is missing
```

The two blockers above were both silent losses of local patches when the build
tree was re-created: the source tree looked healthy, the firmware built, and
only the device showed the difference. Never build a flashable image without
this gate passing.
