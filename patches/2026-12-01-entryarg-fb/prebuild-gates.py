#!/usr/bin/env python3
"""g0245d 预构建闸门 + 一键安装（2026-12-02 改为路径自适应）

why: 2026-12-01 一整天都栽在"换树后本地补丁静默消失"上——
     SEC 丢了 EntryArg HOB（菜单 no boot entry found），
     SimpleFb 丢了 mFbFlip（画面 180 度倒）。
     两者都只存在于某次构建的树里，没有补丁文件、没有断言。

用法:
  # 1) 新机器：先把这 5 个文件装进 Mu-Silicium 检出
  python3 prebuild-gates.py --install --root ~/g0245d-clean/Mu-Silicium

  # 2) 构建前：五项闸门必须全绿
  python3 prebuild-gates.py --root ~/g0245d-clean/Mu-Silicium
  # 或在 WSL 里直接跑（自动探测 $G0245D_MU / ~/g0245d-clean/Mu-Silicium / ~/Mu-Silicium）
  python3 prebuild-gates.py

退出码非 0 表示不可构建。
"""
import argparse
import os
import shutil
import sys

HERE = os.path.dirname(os.path.abspath(__file__))

# README 里的 file -> destination 表（相对 Mu-Silicium 根）
INSTALL = [
    ("Sec.c",               "Silicon/Silicium/SiliciumPkg/Sec/Sec.c"),
    ("ModuleEntryPoint.S",  "Silicon/Silicium/SiliciumPkg/Sec/AArch64/ModuleEntryPoint.S"),
    ("Helper.S",            "Silicon/Silicium/SiliciumPkg/Sec/AArch64/Helper.S"),
    ("SimpleFb.c",          "Silicon/Silicium/SiliciumPkg/Drivers/SimpleFbDxe/SimpleFb.c"),
    ("Boot.c",              "@UNIXNU@/package/UniXNUPkg/Library/UniXNULib/Boot.c"),
]

GATES = [
    (
        "SEC: EntryArg HOB（UniXNURamDiskDxe 靠它找到 initrd）",
        "Silicon/Silicium/SiliciumPkg/Sec/Sec.c",
        ["0xDAEE82E6", "BuildGuidDataHob", "EntryArg"],
    ),
    (
        "SEC: 入口 x0 保活（否则 x0 被当 scratch 覆盖）",
        "Silicon/Silicium/SiliciumPkg/Sec/AArch64/ModuleEntryPoint.S",
        ["mov   x19, x0", "mov   x0, x19"],
    ),
    (
        "GIC: EL3 移交（DS + 分组 + redistributor 唤醒）",
        "Silicon/Silicium/SiliciumPkg/Sec/AArch64/Helper.S",
        ["0x09bc", "0x09c0"],
    ),
    (
        "显示: UEFI 面板行翻转（否则画面 180 度倒）",
        "Silicon/Silicium/SiliciumPkg/Drivers/SimpleFbDxe/SimpleFb.c",
        ["G0245D_PANEL_TRANSFORM", "G0245dPanelStore"],
    ),
    (
        "payload 发现链：RamDisk + DiskIo + Fat",
        "Platforms/Gree/g0245dPkg/g0245d.fdf",
        ["UniXNURamDiskDxe.inf", "DiskIoDxe.inf", "Fat.inf"],
    ),
]


def default_root():
    cands = [
        os.environ.get("G0245D_MU"),
        os.path.expanduser("~/g0245d-clean/Mu-Silicium"),
        os.path.expanduser("~/Mu-Silicium"),
        os.path.join(os.getcwd(), "Mu-Silicium"),
    ]
    for c in cands:
        if c and os.path.isdir(c):
            return c
    return None


def do_install(root, unixnu):
    print("install -> %s" % root)
    missing = 0
    for src, dst in INSTALL:
        target = dst.replace("@UNIXNU@", unixnu) if "@UNIXNU@" in dst else os.path.join(root, dst)
        if not os.path.isdir(os.path.dirname(target)):
            print("  SKIP (dir missing) %s" % target)
            missing += 1
            continue
        if os.path.exists(target) and not args.force:
            # 已存在且内容相同就跳过；不同则备份后覆盖
            same = open(target, "rb").read() == open(os.path.join(HERE, src), "rb").read()
            if same:
                print("  same  %s" % target)
                continue
            shutil.copy2(target, target + ".preinstall-bak")
            print("  backup %s.preinstall-bak" % os.path.basename(target))
        shutil.copy2(os.path.join(HERE, src), target)
        print("  copy  %s" % target)
    return missing


p = argparse.ArgumentParser()
p.add_argument("--root", default=None, help="Mu-Silicium 检出根目录（默认 $G0245D_MU 或常见路径）")
p.add_argument("--unixnu", default=os.environ.get("G0245D_UNIXNU", ""), help="UniXNU 包树根（Boot.c 的目的地）")
p.add_argument("--install", action="store_true", help="按 README 的表格把 5 个文件装进树")
p.add_argument("--force", action="store_true", help="即使内容相同也覆盖")
args = p.parse_args()

ROOT = args.root or default_root()
if not ROOT or not os.path.isdir(ROOT):
    print("找不到 Mu-Silicium 根目录；用 --root 或设置 G0245D_MU")
    sys.exit(2)

if args.install:
    do_install(ROOT, args.unixnu)
    print()

fail = 0
for name, rel, needles in GATES:
    path = os.path.join(ROOT, rel)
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
