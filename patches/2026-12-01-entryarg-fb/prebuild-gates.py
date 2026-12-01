#!/usr/bin/env python3
"""g0245d 预构建闸门：树里这几处本地补丁少一个就拒绝构建。

why: 2026-12-01 一整天都栽在"换树后本地补丁静默消失"上——
     SEC 丢了 EntryArg HOB（菜单 no boot entry found），
     SimpleFb 丢了 mFbFlip（画面 180 度倒）。
     两者都只存在于某次构建的树里，没有补丁文件、没有断言。

用法: python3 prebuild-gates.py [--wsl]
  在 WSL 里直接跑即可；退出码非 0 表示不可构建。
"""
import os
import sys

ROOT = "/home/myth/g0245d-clean/Mu-Silicium"

GATES = [
    (
        "SEC: EntryArg HOB（UniXNURamDiskDxe 靠它找到 initrd）",
        os.path.join(ROOT, "Silicon/Silicium/SiliciumPkg/Sec/Sec.c"),
        ["0xDAEE82E6", "BuildGuidDataHob", "EntryArg"],
    ),
    (
        "SEC: 入口 x0 保活（否则 x0 被当 scratch 覆盖）",
        os.path.join(ROOT, "Silicon/Silicium/SiliciumPkg/Sec/AArch64/ModuleEntryPoint.S"),
        ["mov   x19, x0", "mov   x0, x19"],
    ),
    (
        "GIC: EL3 移交（DS + 分组 + redistributor 唤醒）",
        os.path.join(ROOT, "Silicon/Silicium/SiliciumPkg/Sec/AArch64/Helper.S"),
        ["0x09bc", "0x09c0"],
    ),
    (
        "显示: UEFI 面板行翻转（否则画面 180 度倒）",
        os.path.join(ROOT, "Silicon/Silicium/SiliciumPkg/Drivers/SimpleFbDxe/SimpleFb.c"),
        ["G0245D_PANEL_TRANSFORM", "G0245dPanelStore"],
    ),
    (
        "payload 发现链：RamDisk + DiskIo + Fat",
        os.path.join(ROOT, "Platforms/Gree/g0245dPkg/g0245d.fdf"),
        ["UniXNURamDiskDxe.inf", "DiskIoDxe.inf", "Fat.inf"],
    ),
]

fail = 0
for name, path, needles in GATES:
    if not os.path.isfile(path):
        print("MISSING FILE  %-46s %s" % (name, path))
        fail += 1
        continue
    text = open(path, encoding="utf-8", errors="replace").read()
    missing = [n for n in needles if n not in text]
    if missing:
        print("FAIL          %-46s 缺: %s" % (name, ", ".join(missing)))
        fail += 1
    else:
        print("ok            %s" % name)

print()
if fail:
    print("结论: %d 项不满足，禁止构建（否则又会静默丢补丁）" % fail)
    sys.exit(1)
print("结论: 全部通过，可以构建")
