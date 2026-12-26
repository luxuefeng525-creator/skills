# -*- coding: utf-8 -*-
"""逐帧渲染：多进程 × 无头浏览器，读取 profile.json + timeline.json，输出 f_00001.jpg ...

draft 档（--draft）：低帧率 + 低 JPEG 质量 + 可选缩放 + 更多并发，输出 frames_draft/d_*.jpg，
用于「先确认内容/节奏/字幕」的快速预览，定稿仍走默认精渲染。默认（不传 --draft）行为逐字节不变。

用法: python render_frames.py --project <dir> --workers 6 [--start 0 --end N] [--quality 90] [--resume]
      python render_frames.py --project <dir> --draft [--draft-fps 12] [--draft-quality 50] [--draft-scale 0.5]
"""
import argparse, json, math, os, sys, time
from multiprocessing import Process, Queue

# draft 档注入：关掉软件渲染下最贵的多层模糊/混合/颗粒，并整体缩放舞台
DRAFT_CSS = ".orb{filter:none!important}#grain,#vig,#sheen,#flash{display:none!important}"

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


def worker(wid, jobs, q, proj, outdir, quality, resume, prefix, vw, vh, css):
    from playwright.sync_api import sync_playwright
    try:
        exe = next((c for c in EDGE_CANDS if c and os.path.exists(c)), None)
        with sync_playwright() as p:
            kw = dict(headless=True, args=["--disable-gpu", "--force-color-profile=srgb", "--hide-scrollbars",
                                           "--allow-file-access-from-files", "--disable-background-timer-throttling",
                                           "--disable-renderer-backgrounding", "--disable-backgrounding-occluded-windows"])
            if exe:
                kw["executable_path"] = exe
            b = p.chromium.launch(**kw)
            pg = b.new_page(viewport={"width": vw, "height": vh}, device_scale_factor=1)
            errs = []
            pg.on("pageerror", lambda e: errs.append(str(e)))
            pg.goto("file:///" + os.path.join(proj, "index.html").replace("\\", "/"), wait_until="load")
            if css:
                pg.add_style_tag(content=css)
            pg.wait_for_function("window.TL_READY === true", timeout=30000)
            n = 0
            for idx, t in jobs:
                fn = os.path.join(outdir, "%s%05d.jpg" % (prefix, idx + 1))
                if resume and os.path.exists(fn) and os.path.getsize(fn) > 3000:
                    continue
                pg.evaluate("(t)=>window.setTime(t)", t)
                pg.screenshot(path=fn, type="jpeg", quality=quality)
                n += 1
                if n % 30 == 0:
                    q.put(("prog", wid, n))
            if errs:
                q.put(("err", wid, errs[:5]))
            b.close()
        q.put(("done", wid, n))
    except Exception as e:
        q.put(("fail", wid, repr(e)))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--project", required=True)
    ap.add_argument("--frames", default="")
    ap.add_argument("--workers", type=int, default=None)
    ap.add_argument("--start", type=int, default=0)
    ap.add_argument("--end", type=int, default=-1)
    ap.add_argument("--quality", type=int, default=90)
    ap.add_argument("--resume", action="store_true")
    ap.add_argument("--draft", action="store_true", help="草稿档：低帧率/低质量/可选缩放，输出 frames_draft")
    ap.add_argument("--draft-fps", type=int, default=10)
    ap.add_argument("--draft-quality", type=int, default=50)
    ap.add_argument("--draft-scale", type=float, default=0.4)
    a = ap.parse_args()
    proj = os.path.abspath(a.project)
    profile = json.load(open(os.path.join(proj, "profile.json"), encoding="utf-8"))
    tl = json.load(open(os.path.join(proj, "timeline.json"), encoding="utf-8"))
    fps = a.draft_fps if a.draft else int(profile.get("fps", 30))
    vw, vh = int(profile["width"]), int(profile["height"])
    css = ""
    if a.draft:
        a.quality = a.draft_quality
        vw = max(1, int(vw * a.draft_scale)); vh = max(1, int(vh * a.draft_scale))
        css = DRAFT_CSS
        if a.draft_scale != 1.0:
            css += "#stage{transform:scale(%g);transform-origin:0 0}" % a.draft_scale
    total = float(tl["total"])
    N = int(math.ceil(total * fps - 1e-6))
    if a.end < 0 or a.end > N:
        a.end = N
    prefix = "d_" if a.draft else "f_"
    out = a.frames or os.path.join(proj, "frames_draft" if a.draft else "frames")
    os.makedirs(out, exist_ok=True)
    if not a.resume:   # 重渲时清掉同前缀旧帧，避免残留帧污染时长与末尾画面
        for f in os.listdir(out):
            if f.startswith(prefix) and f.endswith(".jpg"):
                os.remove(os.path.join(out, f))
    # 实测（1080×1920@30 精渲染 624 帧）：4 workers ~85-100s 最优，6 ~100-115s，10-12 反而更慢（并发竞争）。
    # draft 帧轻（低分辨率/去滤镜），8-16 已饱和，故 draft 仍用 16。
    workers = a.workers or (16 if a.draft else 4)
    idxs = list(range(a.start, a.end))
    W = max(1, min(workers, len(idxs)))
    size = math.ceil(len(idxs) / W)
    q, procs = Queue(), []
    t0 = time.time()
    for w in range(W):
        chunk = idxs[w * size:(w + 1) * size]
        if not chunk:
            continue
        pr = Process(target=worker, args=(w, [(i, i / fps) for i in chunk], q, proj, out, a.quality, a.resume, prefix, vw, vh, css))
        pr.start(); procs.append(pr)
    done = 0; finished = 0; fails = 0
    while finished < len(procs):
        msg = q.get()
        if msg[0] == "prog":
            done += 30; el = time.time() - t0
            print("  [w%d] %d frames | %d/%d | %.1fs | %.1f fps" % (msg[1], msg[2], done, len(idxs), el, done / max(el, 0.1)), flush=True)
        elif msg[0] == "done":
            finished += 1
        elif msg[0] == "err":
            print("  !! page errors worker", msg[1], msg[2], flush=True); fails += 1; finished += 1
        elif msg[0] == "fail":
            print("  !! worker failed", msg[1], msg[2], flush=True); fails += 1; finished += 1
    for pr in procs:
        pr.join()
    got = len([f for f in os.listdir(out) if f.startswith(prefix) and f.endswith(".jpg")])
    missing = [i + 1 for i in idxs if not os.path.exists(os.path.join(out, "%s%05d.jpg" % (prefix, i + 1)))]
    mode = "draft" if a.draft else "final"
    print("RENDER_DONE mode=%s frames=%d missing=%d existing=%d fails=%d elapsed=%.1fs" % (mode, len(idxs), len(missing), got, fails, time.time() - t0), flush=True)
    if missing or fails:
        sys.exit(1)


if __name__ == "__main__":
    main()
