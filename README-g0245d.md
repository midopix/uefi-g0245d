# uefi-g0245d — Mu-Silicium UEFI firmware for the Gree G0245D (MSM8996)

UEFI firmware repository for the G0245D, used by UniXNU as `UEFI_REPOSITORY`.
Fork of [Project-Silicium/Mu-Silicium](https://github.com/Project-Silicium/Mu-Silicium);
the platform package below is new work.

## What this repository adds

| Path | Purpose |
|---|---|
| `Platforms/Qualcomm/g0245dPkg/` | Board platform package: DSC, FDF, platform libraries, ACPI tables |
| `Silicon/Qualcomm/Msm8996Pkg/` | MSM8996 SoC package: `Msm8996Pkg.dsc.inc`, `PlatformSecLib`, `AcpiTableUpdateLib` |
| `Resources/Configs/g0245d.toml` | BootShim / FD base+size / boot image parameters read by `unixnu` |

Both packages were derived from the closest in-tree MSM8998 (`NapaliPkg`) platform, since
MSM8996 shares the pre-ACPI, GICv3, ARMv8.0 generation layout. Every board-specific value
still has to be verified against the actual device.

UniXNU requires these modules in the DSC `[Components]` and in the FDF volume
(see [uefi-firmware integration](https://unixnu.com/porting/uefi-firmware#required-integration));
they are already appended to `g0245d.dsc` and `Platforms/Qualcomm/g0245dPkg/Include/DXE.inc`:

- `UniXNUPkg/Application/UniXNU/UniXNU.inf`
- `UniXNUPkg/Driver/UniXNUDxe/UniXNUDxe.inf`
- `UniXNUPkg/Driver/UniXNURamDiskDxe/UniXNURamDiskDxe.inf`
- `DarwinBootPkg/Driver/DarwinBoot.inf`
- `MdeModulePkg/Universal/Disk/DiskIoDxe/DiskIoDxe.inf`
- `FatPkg/EnhancedFatDxe/Fat.inf`

## Status

Builds are **not** expected to succeed yet. Outstanding items, in order:

1. **Vendor DXE binaries.** `Include/DXE.inc` references `Binaries/g0245d/QcomPkg/Drivers/*.inf`
   (SmemDxe, ULogDxe, TzDxe, ChipInfoDxe, ...). They must come from the device's own firmware
   through the device repository `proprietary-files.txt` flow, not from another board.
2. **`MemoryMapLib`.** Still the MSM8998 map. Needs the G0245D map: DDR base, reserved regions,
   ACPI/NSS/UEFI regions, and the `[bootimg.dtb_node]` reservations used by the kernel.
3. **`Resources/Configs/g0245d.toml`.** `uefi_fd.base/size` (`0x8FC00000`/`0x300000`) is a
   placeholder; it must match the address the stock `aboot` leaves free and the BootShim build.
4. **Platform devices.** UART base/clock, GIC distributor addresses, SDCC/UFS host, MDSS display
   and the panel, GPIO/touch, PMIC (pmi8994) regulators and the PON/reset path.
5. **ACPI tables.** `g0245dPkg/AcpiTables.inf` inherits MSM8998 tables; only `GTDT`, `MADT`,
   `SPCR`, `DBG2` and `FACP` matter until the ACPI path is used.
6. **`DeviceBuild.py`.** Contains the old platform name and display resolution (1080x2280);
   G0245D is a 1080x2160 panel.

## Build

From a UniXNU checkout with the device repository selected:

```sh
./unixnu defconfig g0245d_defconfig -D ../UniXNU-g0245d
./unixnu build firmware --uefi ../uefi-g0245d
./unixnu build payload
./unixnu bootimg --uefi ../uefi-g0245d
```

`CLANG_BIN` must provide `clang`, `lld-link`, `llvm-lib`, `llvm-rc` of the same release.

## Submodules

Submodules are the upstream Mu-Silicium ones (`Common/Mu`, `Mu_Basecore`,
`Silicon/Silicium/OpensslPkg/Library/OpensslLib/openssl`, `Silicium-ACPI`). Clone with
`--recurse-submodules`.
