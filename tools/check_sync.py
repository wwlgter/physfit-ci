#!/usr/bin/env python3
"""单 Module 单包工程结构检查。

用法: python3 tools/check_sync.py <工程根目录>

规则（腕连单包多机型方案）：
  - 只有一个 Module：entry（entry_rect / entry_circle 旧目录必须已删除）
  - config.json 的 moduleName = entry，screenShape 同时含 rect/circle，
    screenWindow 覆盖全部目标 Lite Wearable 分辨率
  - build-profile.json5 只声明 entry，compatibleSdkVersion = 4.0.0(10)
  - 版本号三处一致：config.json / AppScope/app.json5 / oh-package.json5
  - 页面 JS/HML/CSS 与 common 源码文件齐全
"""
import json
import os
import sys

PROJ = sys.argv[1] if len(sys.argv) > 1 else "."
EXPECT_WINDOWS = [
    "280*456", "336*480", "408*480", "410*502",
    "390*390", "396*396", "454*454", "466*466",
]
EXPECT_VERSION = ("1.3.1", 1000301)
errors = []
info = []

entry = os.path.join(PROJ, "entry")
for stale in ("entry_rect", "entry_circle"):
    if os.path.exists(os.path.join(PROJ, stale)):
        errors.append(f"旧 Module 目录仍然存在: {stale}")
if not os.path.isdir(entry):
    errors.append("缺少 entry Module 目录")
else:
    info.append("只有一个 entry Module（旧的双 Module 目录已删除）")

cfg_path = os.path.join(entry, "src/main/config.json")
if not os.path.exists(cfg_path):
    errors.append("缺少 entry/src/main/config.json")
else:
    cfg = json.load(open(cfg_path, encoding="utf-8"))
    mod = cfg.get("module", {})
    mn = (mod.get("distro") or {}).get("moduleName")
    if mn != "entry":
        errors.append(f"module.distro.moduleName 应为 entry，实际 {mn}")
    df = mod.get("distroFilter") or {}
    shapes = ((df.get("screenShape") or {}).get("value") or [])
    if "rect" not in shapes or "circle" not in shapes:
        errors.append(f"screenShape 应同时含 rect/circle，实际 {shapes}")
    wins = ((df.get("screenWindow") or {}).get("value") or [])
    missing = [w for w in EXPECT_WINDOWS if w not in wins]
    if missing:
        errors.append(f"screenWindow 缺少: {missing}")
    if " " in "".join(wins):
        errors.append(f"screenWindow 含空格: {wins}")
    ver = (cfg.get("app") or {}).get("version") or {}
    if (ver.get("name"), ver.get("code")) != EXPECT_VERSION:
        errors.append(f"config.json 版本应为 {EXPECT_VERSION}，实际 {ver}")
    info.append(f"config: moduleName={mn}, version={ver.get('name')}/{ver.get('code')}, "
                f"shapes={shapes}, windows={wins}")

jsroot = os.path.join(entry, "src/main/js/MainAbility")
need = [
    "pages/index/index.hml",
    "pages/index/index.js",
    "pages/index/index.css",
    "common/store.js",
    "common/bank.js",
    "common/file.js",
    "common/session.js",
    "common/util.js",
]
for rel in need:
    if not os.path.exists(os.path.join(jsroot, rel)):
        errors.append(f"缺少源码文件: {rel}")
if os.path.isdir(jsroot):
    count = sum(1 for dp, _dn, fs in os.walk(jsroot)
                for f in fs if f.endswith((".js", ".hml", ".css")))
    info.append(f"源码文件 {count} 个（JS/HML/CSS）")

bp_path = os.path.join(PROJ, "build-profile.json5")
if os.path.exists(bp_path):
    bp = json.load(open(bp_path, encoding="utf-8"))
    mods = [m.get("name") for m in bp.get("modules", [])]
    if mods != ["entry"]:
        errors.append(f"build-profile.json5 modules 应只有 entry，实际 {mods}")
    compat = bp.get("app", {}).get("products", [{}])[0].get("compatibleSdkVersion")
    if compat != "4.0.0(10)":
        errors.append(f"compatibleSdkVersion 应为 4.0.0(10)，实际 {compat}")
    info.append(f"build-profile: modules={mods}, compatibleSdkVersion={compat}")
else:
    errors.append("缺少 build-profile.json5")

# 版本三处一致
for rel in ("AppScope/app.json5", "oh-package.json5", "entry/oh-package.json5"):
    p = os.path.join(PROJ, rel)
    if not os.path.exists(p):
        errors.append(f"缺少 {rel}")
        continue
    try:
        d = json.load(open(p, encoding="utf-8"))
    except Exception as e:  # noqa: BLE001
        errors.append(f"{rel} 解析失败: {e}")
        continue
    if rel == "AppScope/app.json5":
        a = d.get("app", {})
        if (a.get("versionName"), a.get("versionCode")) != EXPECT_VERSION:
            errors.append(f"{rel} 版本应为 {EXPECT_VERSION}，实际 {a.get('versionName')}/{a.get('versionCode')}")
    else:
        if d.get("version") != EXPECT_VERSION[0]:
            errors.append(f"{rel} version 应为 {EXPECT_VERSION[0]}，实际 {d.get('version')}")

print("=" * 60)
print("单 Module 单包结构检查")
print("=" * 60)
for i in info:
    print("  [info]", i)
for e in errors:
    print("  [ERROR]", e)
print("=" * 60)
print(f"错误 {len(errors)} 项")
sys.exit(1 if errors else 0)
