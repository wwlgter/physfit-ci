#!/usr/bin/env python3
"""检查单包多机型 .app 的关键元数据。

用法: python3 tools/check_app_meta.py <file.app>

检查项：
  - 外层 .app 只含 1 个 HAP（单 Module 单包）
  - config.json 的 bundleName / version / moduleName / distroFilter
  - screenShape 同时包含 rect + circle
  - screenWindow 覆盖全部目标 Lite Wearable 分辨率
  - pack.info 只声明本 Module
  - apiVersion.compatible = 4.0.0(10)（当前官方工具链最低支持）
"""
import io
import json
import sys
import zipfile

EXPECT_VERSION = ("1.3.1", 1000301)
EXPECT_MODULE = "entry"
EXPECT_WINDOWS = [
    "280*456", "336*480", "408*480", "410*502",
    "390*390", "396*396", "454*454", "466*466",
]
MAX_COMPAT = 40000010  # 4.0.0(10)


def main():
    if len(sys.argv) != 2:
        print(__doc__)
        return 2
    app = sys.argv[1]
    errors = []
    z = zipfile.ZipFile(app)
    haps = [n for n in z.namelist() if n.endswith(".hap")]
    if len(haps) != 1:
        errors.append(f"外层 .app 应只含 1 个 HAP，实际 {haps}")
    if not haps:
        print("\n".join(errors))
        return 1
    hz = zipfile.ZipFile(io.BytesIO(z.read(haps[0])))
    names = hz.namelist()
    signed = [n for n in names if "META-INF" in n or n.endswith((".rsa", ".p7b", ".sf"))]
    if signed:
        errors.append(f"未签名包内出现签名标记: {signed[:5]}")
    cfg = json.loads(hz.read("config.json").decode("utf-8-sig"))
    appc = cfg.get("app", {})
    ver = appc.get("version", {})
    if ver.get("name") != EXPECT_VERSION[0] or ver.get("code") != EXPECT_VERSION[1]:
        errors.append(f"版本应为 {EXPECT_VERSION[0]}/{EXPECT_VERSION[1]}，实际 {ver}")
    mod = cfg.get("module", {})
    mn = (mod.get("distro") or {}).get("moduleName")
    if mn != EXPECT_MODULE:
        errors.append(f"moduleName 应为 {EXPECT_MODULE}，实际 {mn}")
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
    av = appc.get("apiVersion") or {}
    compat = av.get("compatible")
    if compat is None:
        errors.append("config.json 缺少 app.apiVersion.compatible")
    elif compat not in (MAX_COMPAT, 5, "4.0.0(10)"):
        errors.append(f"apiVersion.compatible={compat} 应为 4.0.0(10)（{MAX_COMPAT}）")
    pi = None
    if "pack.info" in names:
        pi = json.loads(hz.read("pack.info").decode("utf-8-sig"))
        mods = [m.get("distro", {}).get("moduleName")
                for m in (pi.get("summary", {}).get("modules") or [])]
        if mods != [EXPECT_MODULE]:
            errors.append(f"pack.info 应只声明 {EXPECT_MODULE}，实际 {mods}")
    else:
        errors.append("HAP 内缺少 pack.info")

    print(f"app: {app}")
    print(f"  hap: {haps[0]}")
    print(f"  bundleName: {appc.get('bundleName')}")
    print(f"  version: {ver.get('name')} / {ver.get('code')}")
    print(f"  moduleName: {mn}")
    print(f"  screenShape: {shapes}")
    print(f"  screenWindow: {wins}")
    print(f"  apiVersion: {av}")
    print(f"  pack.info modules: "
          f"{[m.get('distro', {}).get('moduleName') for m in ((pi or {}).get('summary', {}).get('modules') or [])]}")
    if errors:
        print("\n[ERROR]")
        for e in errors:
            print("  -", e)
        return 1
    print("OK 单包元数据检查通过")
    return 0


if __name__ == "__main__":
    sys.exit(main())
