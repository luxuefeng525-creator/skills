# -*- coding: utf-8 -*-
"""字幕安全区 / 内容遮挡 / 文本溢出 自动验收（布局门禁）。
在关键时间点调用页面 window.auditLayout()，逐条校验：
  1) 内容块（header / stage / rail）全部落在平台安全区内
  2) 内容块与专属字幕带零相交
  3) 字幕实际包围盒在字幕带内、行数/行宽/字号合规、与内容零相交
  4) 标题/副标题/标注卡文字不溢出
用法: python qa_layout.py --project <项目目录>
退出码 1 表示存在违规，必须先修布局再渲染。
"""
import argparse, json, os, sys

EDGE_CANDS = [
    os.environ.get("BROWSER_PATH", ""), os.environ.get("EDGE_PATH", ""),
    r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe",
    r"C:\Program Files\Microsoft\Edge\Application\msedge.exe",
    r"C:\Program Files\Google\Chrome\Application\chrome.exe",
    r"C:\Program Files (x86)\Google\Chrome\Application\chrome.exe",
    "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome",
    "/Applications/Microsoft Edge.app/Contents/MacOS/Microsoft Edge",
    "/Applications/Chromium.app/Contents/MacOS/Chromium",
    "/usr/bin/google-chrome", "/usr/bin/chromium", "/usr/bin/chromium-browser",
]


def launch(p):
    args = ["--disable-gpu", "--force-color-profile=srgb", "--hide-scrollbars", "--allow-file-access-from-files",
            "--disable-background-timer-throttling", "--disable-renderer-backgrounding"]
    exe = next((c for c in EDGE_CANDS if c and os.path.exists(c)), None)
    kw = dict(headless=True, args=args)
    if exe:
        kw["executable_path"] = exe
    return p.chromium.launch(**kw)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--project", required=True)
    ap.add_argument("--out", default="")
    ap.add_argument("--max-samples", type=int, default=None)
    ap.add_argument("--draft", action="store_true", help="草稿档：减采样 + 关重滤镜；判定与精渲染同口径")
    ap.add_argument("--shots-dir", default="", help="可选：在字幕页中点导出静帧 + 一张 debug 叠层图，便于目检")
    a = ap.parse_args()
    from playwright.sync_api import sync_playwright
    proj = os.path.abspath(a.project)
    profile = json.load(open(os.path.join(proj, "profile.json"), encoding="utf-8"))
    tl = json.load(open(os.path.join(proj, "timeline.json"), encoding="utf-8"))
    caps = json.load(open(os.path.join(proj, "captions.json"), encoding="utf-8"))
    total = float(tl["total"])
    max_samples = a.max_samples or (8 if a.draft else 24)
    times = set()
    for pg in caps["pages"]:
        times.add(round((pg["start"] + pg["end"]) / 2, 3))
        times.add(round(max(0, pg["start"] + 0.12), 3))
        times.add(round(max(0, pg["end"] - 0.08), 3))
    n = max(6, max_samples - len(times))
    for i in range(n):
        times.add(round(0.05 + (total - 0.1) * i / max(1, n - 1), 3))
    for c in (tl["cues"].values() if isinstance(tl["cues"], dict) else tl["cues"]):
        times.add(round(max(0, c["start"] - 0.04), 3))
        times.add(round(max(0, c["end"] - 0.05), 3))
    times = sorted(t for t in times if 0 <= t <= total - 0.01)

    url = "file:///" + os.path.join(proj, "index.html").replace("\\", "/")
    results, vios = [], []
    with sync_playwright() as p:
        b = launch(p)
        pg = b.new_page(viewport={"width": profile["width"], "height": profile["height"]}, device_scale_factor=1)
        errs = []
        pg.on("pageerror", lambda e: errs.append(str(e)))
        pg.goto(url, wait_until="load")
        if a.draft:   # 关重滤镜加速采样；不缩放视口，避免 getBoundingClientRect 坐标等比变化破坏判定
            pg.add_style_tag(content=".orb{filter:none!important}#grain,#vig,#sheen,#flash{display:none!important}")
        pg.wait_for_function("window.TL_READY === true", timeout=20000)
        for t in times:
            pg.evaluate("(t)=>window.setTime(t)", t)
            r = pg.evaluate("()=>window.auditLayout()")
            results.append(r)
            for v in r["violations"]:
                vv = dict(v); vv["t"] = t; vios.append(vv)
        shots = []
        if a.shots_dir:
            os.makedirs(a.shots_dir, exist_ok=True)
            mids = [round((p["start"] + p["end"]) / 2, 3) for p in caps["pages"]]
            for i, t in enumerate(mids[:4]):
                pg.evaluate("(t)=>window.setTime(t)", t)
                fn = os.path.join(a.shots_dir, "shot_%02d.jpg" % (i + 1))
                pg.screenshot(path=fn, type="jpeg", quality=92)
                shots.append({"file": fn, "t": t})
            if mids:
                dp = b.new_page(viewport={"width": profile["width"], "height": profile["height"]}, device_scale_factor=1)
                dp.goto(url + "?debug=1", wait_until="load")
                dp.wait_for_function("window.TL_READY === true", timeout=20000)
                dp.evaluate("(t)=>window.setTime(t)", mids[0])
                fn = os.path.join(a.shots_dir, "debug_overlay.jpg")
                dp.screenshot(path=fn, type="jpeg", quality=92)
                shots.append({"file": fn, "t": mids[0], "debug": True})
        b.close()
    vis = [r["caption"] for r in results if r["caption"]["visible"]]
    summary = {
        "project": proj, "profile": profile["id"], "canvas": [profile["width"], profile["height"]],
        "samples": len(times), "violations_count": len(vios), "violations": vios[:60],
        "page_errors": errs,
        "caption_stats": {
            "visible_samples": len(vis),
            "max_lines_seen": max([c["line_count"] for c in vis], default=0),
            "min_font_px_seen": min([c["font_px"] for c in vis], default=None),
            "max_line_width_seen": max([max([l["w"] for l in c["lines"]], default=0) for c in vis], default=0),
            "shelf": results[0]["shelf"] if results else None, "safe": results[0]["safe"] if results else None,
        },
        "samples_detail": [{"t": r["t"], "caption_visible": r["caption"]["visible"], "lines": r["caption"]["line_count"], "violations": r["violations"]} for r in results],
        "shots": shots if a.shots_dir else [],
    }
    ok = (len(vios) == 0 and len(errs) == 0)
    out = a.out or os.path.join(proj, "qa_layout.json")
    json.dump(summary, open(out, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    print("QA_LAYOUT %s | mode=%s profile=%s samples=%d violations=%d page_errors=%d"
          % ("PASS" if ok else "FAIL", "draft" if a.draft else "final", profile["id"], len(times), len(vios), len(errs)))
    print("  caption stats:", json.dumps(summary["caption_stats"], ensure_ascii=False))
    for v in vios[:12]:
        print("  !", json.dumps(v, ensure_ascii=False))
    print("  report ->", out)
    sys.exit(0 if ok else 1)


if __name__ == "__main__":
    main()