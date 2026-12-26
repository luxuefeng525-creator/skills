# -*- coding: utf-8 -*-
"""从模板初始化一个横屏或竖屏视频项目（starter + profile + timeline + captions + 自动导演 direction）。

用法:
  python init_project.py --path D:\\work\\my-video --profile douyin-vertical
  python init_project.py --path D:\\work\\my-video-h --profile douyin-landscape --timeline D:\\work\\my-video\\timeline.json
  python init_project.py --path D:\\work\\my-video --brief brief.json --teardown teardown.json   # 拆完同行爆款再建项目：自动对标
  python init_project.py --path D:\\work\\my-video --no-direction   # 只要布局模板，不要自动运镜/音效计划
"""
import argparse, json, os, shutil, sys

SKILL = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(SKILL, "scripts"))
from build_captions import build, write_js, write_srt
from plan_direction import plan, to_md
from scene_templates import apply_scene_template
from brand_kits import resolve_brand_kit, apply_brand_css


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--path", required=True)
    ap.add_argument("--profile", default="douyin-vertical")
    ap.add_argument("--profiles-file", default=os.path.join(SKILL, "assets", "platform-profiles.json"))
    ap.add_argument("--timeline", default="", help="可选：用自定义 timeline.json 覆盖模板示例")
    ap.add_argument("--brief", default="", help="可选：需求拆解 brief.json（类目/目标/人群/钩子/约束）")
    ap.add_argument("--teardown", default="", help="可选：同行爆款拆解 teardown.json（自动对标）")
    ap.add_argument("--category", default="", help="可选：强制类目（默认自动识别）")
    ap.add_argument("--scene-template", default="", help="可选 v2.18：场景模板 id（data-card/before-after/steps/chart/quote/alert/compare-table/summary）")
    ap.add_argument("--brand-kit", default="", help="可选 v2.18：品牌套件 id（amber/ocean/berry/forest/mono），优先于 brief.brand_kit")
    ap.add_argument("--no-direction", action="store_true", help="不生成 direction（保留纯布局模板）")
    a = ap.parse_args()
    profs = json.load(open(a.profiles_file, encoding="utf-8"))["profiles"]
    if a.profile not in profs:
        print("未知 profile:", a.profile, "可选:", list(profs)); sys.exit(1)
    profile = profs[a.profile]
    dst = os.path.abspath(a.path)
    os.makedirs(dst, exist_ok=True)
    starter = os.path.join(SKILL, "assets", "starter")
    for fn in ("index.html", "style.css", "app.js"):
        shutil.copyfile(os.path.join(starter, fn), os.path.join(dst, fn))
    # v2.18：brief 可选字段（scene_template / brand_kit）与 CLI 覆盖；不传时下面两步完全不执行，默认输出逐字节不变
    brief = json.load(open(a.brief, encoding="utf-8")) if a.brief else (json.load(open(os.path.join(dst, "brief.json"), encoding="utf-8")) if os.path.exists(os.path.join(dst, "brief.json")) else {})
    template_id = str(a.scene_template or brief.get("scene_template") or "").strip()
    scene_values = brief.get("scene_template_values")
    if template_id and template_id.lower() not in ("none", "default", "starter"):
        scene_warns = []
        try:
            tpl = apply_scene_template(dst, template_id, values=scene_values, warnings_out=scene_warns)
        except ValueError as e:
            print("场景模板错误:", e, file=sys.stderr); sys.exit(1)
        for w in scene_warns:
            print("  scene warn:", w, file=sys.stderr)
        print("  scene   :", tpl["id"], "·", tpl["name"], "-> scene.css / scene.js")
    elif scene_values:
        print("  scene warn: 未选择场景模板，scene_template_values 已忽略", file=sys.stderr)
    brand_value = a.brand_kit if a.brand_kit else brief.get("brand_kit")
    brand_kit, brand_warn = resolve_brand_kit(brand_value)
    if brand_warn:
        print("  brand warn:", brand_warn, file=sys.stderr)
    if brand_kit:
        apply_brand_css(dst, brand_kit)
        print("  brand   :", brand_kit["id"], "·", brand_kit["name"], "-> brand.css")
    tl_src = a.timeline or os.path.join(starter, "timeline.json")
    timeline = json.load(open(tl_src, encoding="utf-8"))
    tl = dict(timeline)
    tl["fps"] = profile["fps"]
    json.dump(profile, open(os.path.join(dst, "profile.json"), "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    write_js(profile, os.path.join(dst, "profile.js"), "PROFILE")
    json.dump(tl, open(os.path.join(dst, "timeline.json"), "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    write_js(tl, os.path.join(dst, "timeline.js"), "TIMELINE")
    caps = build(tl, profile)
    json.dump(caps, open(os.path.join(dst, "captions.json"), "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    write_js(caps, os.path.join(dst, "captions.js"), "CAPTIONS")
    write_srt(caps["pages"], os.path.join(dst, "captions.srt"))
    print("PROJECT READY:", dst)
    print("  profile :", profile["label"], "%dx%d@%d" % (profile["width"], profile["height"], profile["fps"]))
    print("  pages   :", len(caps["pages"]), "（每页 ≤%d 行 × ≤%d 字）" % (profile["caption"]["max_lines"], profile["caption"]["max_chars_per_line"]))
    for p in caps["pages"]:
        print("   ", p["id"], "%.2f-%.2f" % (p["start"], p["end"]), " / ".join(l.replace("[[", "").replace("]]", "") for l in p["lines"]))
    if not a.no_direction:
        if a.brand_kit and not brief.get("brand_kit"):
            brief = dict(brief); brief["brand_kit"] = a.brand_kit
        td = None
        if a.teardown:
            td = json.load(open(os.path.abspath(a.teardown), encoding="utf-8"))
        elif brief.get("reference_teardown"):
            rt = brief["reference_teardown"]
            td = rt if isinstance(rt, dict) else (json.load(open(os.path.abspath(str(rt)), encoding="utf-8")) if os.path.exists(os.path.abspath(str(rt))) else None)
        d = plan(tl, profile, caps, brief, td, a.category or "")
        json.dump(d, open(os.path.join(dst, "direction.json"), "w", encoding="utf-8"), ensure_ascii=False, indent=1)
        write_js(d, os.path.join(dst, "direction.js"), "DIRECTION")
        open(os.path.join(dst, "direction.md"), "w", encoding="utf-8").write(to_md(d))
        h = d["hook"]
        print("  director: category=%s(%s) beats=%d hook=%d(%s) sfx=%d(%.2f/10s) -> direction.json/js/md" % (
            d["category"], d["category_label"], len(d["beats"]), h["score"], h["type"], d["sfx_stats"]["count"], d["sfx_stats"]["density_per_10s"]))
        if d.get("alignment"):
            print("  alignment:", "PASS" if d["alignment"]["pass"] else "CHECK")
        if h.get("tips"):
            print("  hook tips:", "；".join(h["tips"]))


if __name__ == "__main__":
    main()