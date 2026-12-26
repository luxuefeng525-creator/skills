# -*- coding: utf-8 -*-
"""v2.18 品牌套件：5 套配色 / 字幕样式 / 圆角 / 光效（brief 可选字段 brand_kit）。

不传 brand_kit 时不写 brand.css、不改 index.html，默认输出与 v2.17 逐字节一致。
"""
import argparse
import copy
import json
import os
import re
import sys

SKILL = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
ASSETS = os.path.join(SKILL, "assets")
BRAND_KITS_FILE = os.path.join(ASSETS, "brand-kits.json")


def load_brand_kits():
    data = json.load(open(BRAND_KITS_FILE, encoding="utf-8"))
    return data.get("brand_kits") or []


def brand_kit_map():
    return {k["id"]: k for k in load_brand_kits()}


def resolve_brand_kit(value):
    """value 可为 id 字符串 / {'id': ...} / None；返回 (kit|None, warning|'')。"""
    if isinstance(value, dict):
        value = value.get("id") or value.get("brand_kit") or ""
    if value is None:
        return None, ""
    sid = str(value).strip().lower()
    if not sid or sid in ("none", "default", "starter"):
        return None, ""
    kits = brand_kit_map()
    if sid not in kits:
        return None, "未知品牌套件 %r，已回退默认样式；可选: %s" % (value, ", ".join(kits))
    return kits[sid], ""


def brand_payload(kit):
    return copy.deepcopy({k: kit[k] for k in ("id", "name", "desc", "palette", "caption", "radius", "glow") if k in kit})


def render_brand_css(kit):
    p, c, r, g = kit["palette"], kit["caption"], kit["radius"], kit["glow"]
    rgb = p["accent_rgb"]
    lines = [
        "/* v2.18 品牌套件：%s（%s）· 由 brand_kits.py 生成，可重新选择覆盖 */" % (kit["name"], kit["id"]),
        ":root{",
        "  --amber:%s;--amber2:%s;--ink:%s;" % (p["accent"], p["accent2"], p["ink"]),
        "  --brand-accent:%s;--brand-accent-2:%s;--brand-accent-rgb:%s;" % (p["accent"], p["accent2"], rgb),
        "  --brand-accent-ink:%s;--brand-soft:%s;--brand-bg:%s;--brand-panel:%s;--brand-ink:%s;" % (
            p["accent_ink"], p["soft"], p["bg"], p["panel"], p["ink"]),
        "  --brand-radius:%s;--brand-glow:%s;" % (r["window"], g["color"]),
        "}",
        "#stage{background:%s;color:%s}" % (p["bg"], p["ink"]),
        ".bg{background:%s}" % p["bg"],
        ".o1{background:%s}" % g["orb1"],
        ".o2{background:%s}" % g["orb2"],
        ".o3{background:%s}" % g["orb3"],
        "#pbar{background:linear-gradient(90deg,%s,%s);box-shadow:0 0 16px %s}" % (p["accent"], p["accent2"], g["color"]),
        "#header .eyebrow{color:%s}" % p["accent2"],
        "#header .eyebrow i{background:linear-gradient(90deg,%s,%s)}" % (p["accent"], p["accent2"]),
        "#header #sub{color:%s}" % p["muted"],
        "#win{background:%s;border-radius:%s;box-shadow:0 40px 84px rgba(0,0,0,.62),0 0 0 1px rgba(255,255,255,.11),0 0 76px %s}" % (
            p["panel"], r["window"], g["color"]),
        ".winbar{background:linear-gradient(%s,%s)}" % (p["winbar_top"], p["winbar_bottom"]),
        ".viewport{background:%s;border-radius:0 0 %s %s}" % (p["viewport"], r["window"], r["window"]),
        "#sheen{border-radius:0 0 %s %s}" % (r["window"], r["window"]),
        "#rail .ritem{border-radius:%s}" % r["rail"],
        ".ritem.on{border-color:rgba(%s,.55);box-shadow:0 0 0 1px rgba(%s,.25),0 14px 34px rgba(0,0,0,.30)}" % (rgb, rgb),
        ".ritem .chip{background:rgba(%s,.15);border-color:rgba(%s,.45);color:%s}" % (rgb, rgb, p["accent2"]),
        "#caption{color:%s;font-weight:%s;text-shadow:%s}" % (c["color"], c["weight"], c["shadow"]),
        "#caption .kw{color:%s;font-weight:800}" % c["highlight"],
        "",
    ]
    return "\n".join(lines)


def apply_brand_css(project_dir, kit):
    """把品牌套件写成项目 brand.css，并在 index.html 中注入引用（幂等）。"""
    css_path = os.path.join(project_dir, "brand.css")
    open(css_path, "w", encoding="utf-8", newline="\n").write(render_brand_css(kit))
    index_path = os.path.join(project_dir, "index.html")
    if not os.path.isfile(index_path):
        return css_path
    text = open(index_path, encoding="utf-8").read()
    link = '<link rel="stylesheet" href="brand.css">'
    if link not in text:
        anchor = None
        for candidate in ('<link rel="stylesheet" href="scene.css">', '<link rel="stylesheet" href="style.css">'):
            if candidate in text:
                anchor = candidate
                break
        if anchor is None:
            raise ValueError("index.html 缺少 style.css 引用，无法注入品牌套件")
        text = text.replace(anchor, anchor + "\n" + link, 1)
        open(index_path, "w", encoding="utf-8", newline="\n").write(text)
    return css_path


# —— v2.19：品牌套件对比度 / 字幕可读性静态检查（只读，不改 brand.css 默认输出与配色） ——
# WCAG 2.x 相对亮度对比度阈值：正文/字幕正文按 AAA 7.0，辅助文字/强调文字/字幕高亮按 AA 4.5。
# 每个元组：(检查名, 前景色路径, 背景色路径, 阈值)
CONTRAST_RULES = (
    ("正文主文字 / 舞台背景", ("palette", "ink"), ("palette", "bg"), 7.0),
    ("正文主文字 / 窗口面板", ("palette", "ink"), ("palette", "panel"), 7.0),
    ("次要文字 / 舞台背景", ("palette", "muted"), ("palette", "bg"), 4.5),
    ("强调文字 / 舞台背景", ("palette", "accent2"), ("palette", "bg"), 4.5),
    ("强调文字 / 窗口面板", ("palette", "accent2"), ("palette", "panel"), 4.5),
    ("胶囊文字 / 柔和底色", ("palette", "accent_ink"), ("palette", "soft"), 4.5),
    ("字幕正文 / 舞台背景", ("caption", "color"), ("palette", "bg"), 7.0),
    ("字幕高亮 / 舞台背景", ("caption", "highlight"), ("palette", "bg"), 4.5),
)
CAPTION_MIN_WEIGHT = 600
CAPTION_MIN_SHADOW_ALPHA = 0.5


def _pick_path(obj, path):
    cur = obj
    for key in path:
        if not isinstance(cur, dict) or key not in cur:
            return None
        cur = cur[key]
    return cur


def hex_to_rgb(value):
    """#rgb 或 #rrggbb → (r,g,b)；非法返回 None。"""
    if not isinstance(value, str):
        return None
    s = value.strip()
    if re.fullmatch(r"#[0-9a-fA-F]{3}", s):
        s = "#" + "".join(ch * 2 for ch in s[1:])
    if not re.fullmatch(r"#[0-9a-fA-F]{6}", s):
        return None
    return tuple(int(s[i:i + 2], 16) for i in (1, 3, 5))


def relative_luminance(rgb):
    """WCAG 2.x 相对亮度。"""
    vals = []
    for c in rgb:
        x = c / 255.0
        vals.append(x / 12.92 if x <= 0.03928 else ((x + 0.055) / 1.055) ** 2.4)
    return 0.2126 * vals[0] + 0.7152 * vals[1] + 0.0722 * vals[2]


def contrast_ratio(fg, bg):
    """WCAG 2.x 对比度（1.0~21.0）；任一颜色非法抛 ValueError。"""
    frgb, brgb = hex_to_rgb(fg), hex_to_rgb(bg)
    if frgb is None or brgb is None:
        raise ValueError("非法十六进制颜色: %r / %r" % (fg, bg))
    l1, l2 = relative_luminance(frgb), relative_luminance(brgb)
    hi, lo = max(l1, l2), min(l1, l2)
    return (hi + 0.05) / (lo + 0.05)


def shadow_strength(shadow):
    """提取 text-shadow 中最强一层的不透明度（0~1）；无阴影/全透明返回 0。"""
    if not isinstance(shadow, str) or not shadow.strip():
        return 0.0
    alphas = [float(x) for x in re.findall(r"rgba\(\s*\d+\s*,\s*\d+\s*,\s*\d+\s*,\s*([0-9]*\.?[0-9]+)\s*\)", shadow)]
    if re.search(r"(?:^|,)\s*(?:#[0-9a-fA-F]{3,6}|rgb\()", shadow):
        alphas.append(1.0)
    return max(alphas) if alphas else 0.0


def check_brand_kit(kit):
    """静态检查一套品牌套件：8 组文字/底色对比度 + 字幕字重/阴影/描边 CSS 存在性。"""
    contrasts, issues = [], []
    for name, fg_path, bg_path, threshold in CONTRAST_RULES:
        fg = _pick_path(kit, fg_path)
        bg = _pick_path(kit, bg_path)
        try:
            ratio = round(contrast_ratio(fg, bg), 2)
            ok = ratio >= threshold
            item = {"name": name, "fg": fg, "bg": bg, "ratio": ratio, "threshold": threshold, "pass": ok}
            if not ok:
                issues.append("%s 对比度 %.2f < %.2f" % (name, ratio, threshold))
        except ValueError as e:
            item = {"name": name, "fg": fg, "bg": bg, "ratio": None, "threshold": threshold, "pass": False, "error": str(e)}
            issues.append("%s 颜色非法: %s" % (name, e))
        contrasts.append(item)
    cap = kit.get("caption") if isinstance(kit.get("caption"), dict) else {}
    weight = cap.get("weight")
    try:
        weight_num = float(weight)
    except (TypeError, ValueError):
        weight_num = 0.0
    weight_pass = weight_num >= CAPTION_MIN_WEIGHT
    if not weight_pass:
        issues.append("字幕字重 %r < %d" % (weight, CAPTION_MIN_WEIGHT))
    shadow = cap.get("shadow", "")
    strength = round(shadow_strength(shadow), 3)
    shadow_pass = isinstance(shadow, str) and bool(shadow.strip()) and strength >= CAPTION_MIN_SHADOW_ALPHA
    if not shadow_pass:
        issues.append("字幕阴影缺失或过淡（最强层 alpha %.2f < %.2f）" % (strength, CAPTION_MIN_SHADOW_ALPHA))
    try:
        css = render_brand_css(kit)
        css_shadow = bool(re.search(r"#caption\{[^}]*text-shadow:\s*[^;}]+", css))
    except Exception as e:  # 配色字段缺失时 render 可能 KeyError
        css_shadow = False
        issues.append("brand.css 生成失败: %s" % e)
    if not css_shadow:
        issues.append("brand.css 的 #caption 未输出 text-shadow")
    return {
        "id": kit.get("id", ""),
        "name": kit.get("name", ""),
        "pass": not issues,
        "contrasts": contrasts,
        "caption": {
            "color": cap.get("color"), "highlight": cap.get("highlight"), "weight": weight,
            "weight_pass": weight_pass, "shadow": shadow, "shadow_alpha": strength,
            "shadow_pass": shadow_pass, "css_text_shadow": css_shadow,
            "thresholds": {"min_weight": CAPTION_MIN_WEIGHT, "min_shadow_alpha": CAPTION_MIN_SHADOW_ALPHA},
        },
        "issues": issues,
    }


def check_all_brand_kits():
    """检查全部品牌套件，返回汇总（5 套全 PASS 时 pass=true）。"""
    kits = [check_brand_kit(k) for k in load_brand_kits()]
    passed = sum(1 for k in kits if k["pass"])
    return {
        "version": "2.19",
        "pass": len(kits) > 0 and passed == len(kits),
        "total": len(kits),
        "passed": passed,
        "thresholds": {name: th for name, _, _, th in CONTRAST_RULES},
        "caption_thresholds": {"min_weight": CAPTION_MIN_WEIGHT, "min_shadow_alpha": CAPTION_MIN_SHADOW_ALPHA},
        "kits": kits,
    }


def main(argv=None):
    ap = argparse.ArgumentParser(description="douyin-video-studio 品牌套件静态可读性检查（v2.19）")
    ap.add_argument("--check", action="store_true", help="运行 5 套品牌套件对比度/字幕可读性静态检查")
    ap.add_argument("--json", action="store_true", help="输出 JSON")
    a = ap.parse_args(argv)
    if not a.check:
        ap.print_help()
        return 0
    res = check_all_brand_kits()
    if a.json:
        out = json.dumps(res, ensure_ascii=True, indent=1)
        sys.stdout.buffer.write(out.encode("utf-8"))
        sys.stdout.buffer.write(b"\n")
    else:
        print("BRAND READABILITY CHECK %s | %d/%d PASS" % ("PASS" if res["pass"] else "FAIL", res["passed"], res["total"]))
        for k in res["kits"]:
            worst = min((c["ratio"] for c in k["contrasts"] if c["ratio"] is not None), default=0)
            print("  [%s] %s（%s） 最低对比度 %.2f | 字幕字重 %s | 阴影 alpha %.2f" % (
                "PASS" if k["pass"] else "FAIL", k["name"], k["id"], worst, k["caption"]["weight"], k["caption"]["shadow_alpha"]))
            for msg in k["issues"]:
                print("      - " + msg)
    return 0 if res["pass"] else 1


if __name__ == "__main__":
    sys.exit(main())