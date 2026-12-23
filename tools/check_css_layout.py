#!/usr/bin/env python3
"""ArkUI.Lite 布局硬约束检查（真机踩坑后加的防回归）。

检查项：
 1. 基础 CSS 里每个 <div class="..."> 至少有一个 class 显式写了 height。
    ArkUI.Lite 的 height 未设置默认为 0，容器不会被内容撑开；靠 padding/flex 撑高
    在 FIT3 真机上会导致整页内容高度塌成 0 -> 打开后“无法显示”。
 2. 禁用 flex-grow / flex-shrink（Lite 的 div 样式表里没有这两项）。
 3. 每个 @media 块里同一选择器的属性名/个数必须与基础规则一致（Lite 媒体查询限制）。

用法：python3 tools/check_css_layout.py <工程根目录>
"""
import os
import re
import sys

PROJ = sys.argv[1] if len(sys.argv) > 1 else "."
PAGE_DIR = os.path.join(PROJ, "entry/src/main/js/MainAbility/pages/index")
HML = os.path.join(PAGE_DIR, "index.hml")
CSS = os.path.join(PAGE_DIR, "index.css")
errors = []

hml = open(HML, encoding="utf-8").read()
css_raw = open(CSS, encoding="utf-8").read()
css_nc = re.sub(r"/\*.*?\*/", "", css_raw, flags=re.S)


def split_top(css):
    """返回 (去掉 @media 块后的基础 CSS, [每块 media 内部文本...])"""
    base = []
    blocks = []
    i = 0
    n = len(css)
    while i < n:
        m = re.search(r"@media[^{]*\{", css[i:])
        if not m:
            base.append(css[i:])
            break
        start = i + m.start()
        base.append(css[i:start])
        j = i + m.end()
        depth = 1
        while j < n and depth > 0:
            if css[j] == "{":
                depth += 1
            elif css[j] == "}":
                depth -= 1
            j += 1
        blocks.append(css[i + m.end():j - 1])
        i = j
    return "".join(base), blocks


def rules_of(text):
    out = []
    for m in re.finditer(r"\.([A-Za-z0-9_-]+)\s*\{([^}]*)\}", text):
        props = []
        for part in m.group(2).split(";"):
            if ":" in part:
                props.append(part.split(":", 1)[0].strip())
        out.append((m.group(1), props))
    return out


base_css, media_blocks = split_top(css_nc)
base_props = {}
for sel, props in rules_of(base_css):
    base_props.setdefault(sel, props)

# 1. div 必须显式 height
div_classes = re.findall(r'<div\b[^>]*\bclass="([^"]+)"[^>]*>', hml)
for cl in div_classes:
    cs = cl.split()
    if not any("height" in base_props.get(c, []) for c in cs):
        errors.append(f"div 未写显式 height（类：{cl}）")

# 2. 禁止 flex-grow / flex-shrink
for bad in ("flex-grow", "flex-shrink", "flex-basis"):
    if re.search(r"(?<![A-Za-z-])" + bad + r"\s*:", css_nc):
        errors.append(f"CSS 使用了 ArkUI.Lite 不支持的属性 {bad}")

# 3. media 属性集与基础规则一致
for bi, body in enumerate(media_blocks, 1):
    grouped = {}
    for sel, props in rules_of(body):
        grouped.setdefault(sel, []).append(props)
    for sel, plist in grouped.items():
        if sel not in base_props:
            errors.append(f"media#{bi} 覆盖了基础样式里不存在的 .{sel}")
            continue
        for props in plist:
            if sorted(props) != sorted(base_props[sel]):
                errors.append(
                    f"media#{bi} .{sel} 属性集与基础规则不一致："
                    f"{sorted(props)} != {sorted(base_props[sel])}"
                )

if errors:
    print(f"[ERROR] 布局硬约束检查失败 ({len(errors)} 项)")
    for e in errors:
        print("  -", e)
    sys.exit(1)
print(f"[ok] div 高度显式 {len(div_classes)} 个；无 flex-grow/shrink；media 属性集一致（{len(media_blocks)} 块）")
