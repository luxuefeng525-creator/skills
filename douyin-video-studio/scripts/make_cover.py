# -*- coding: utf-8 -*-
"""生成封面 PNG（竖屏 1080×1920 / 横屏 1920×1080，沿用当前项目 profile 画幅）。
用法: python make_cover.py --project <dir> --title "标题" --sub "一句副标题" [--kicker "真机实录 · 完整演示"] [--foot "完整演示 03:31"] [--shot 截图.jpg] [--out cover.png]
原则：不写平台账号名；默认无广告 CTA。
"""
import argparse, base64, html, json, os, sys

EDGE_CANDS = [os.environ.get("BROWSER_PATH", ""), os.environ.get("EDGE_PATH", ""),
              r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe",
              r"C:\Program Files\Microsoft\Edge\Application\msedge.exe",
              r"C:\Program Files\Google\Chrome\Application\chrome.exe",
              r"C:\Program Files (x86)\Google\Chrome\Application\chrome.exe",
              "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome",
              "/Applications/Microsoft Edge.app/Contents/MacOS/Microsoft Edge",
              "/usr/bin/google-chrome", "/usr/bin/chromium", "/usr/bin/chromium-browser"]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--project", required=True)
    ap.add_argument("--title", required=True)
    ap.add_argument("--sub", default="")
    ap.add_argument("--kicker", default="真机实录 · 完整演示")
    ap.add_argument("--foot", default="")
    ap.add_argument("--shot", default="")
    ap.add_argument("--out", default="")
    ap.add_argument("--draft", action="store_true", help="草稿档：按 --draft-scale 缩小输出分辨率")
    ap.add_argument("--draft-scale", type=float, default=0.5)
    a = ap.parse_args()
    from playwright.sync_api import sync_playwright
    proj = os.path.abspath(a.project)
    p = json.load(open(os.path.join(proj, "profile.json"), encoding="utf-8"))
    W, H, vert = p["width"], p["height"], p["height"] > p["width"]
    vw = max(1, int(W * a.draft_scale)) if a.draft else W
    vh = max(1, int(H * a.draft_scale)) if a.draft else H
    scale_css = "#cv{transform:scale(%g);transform-origin:0 0}" % a.draft_scale if a.draft else ""
    out = a.out or os.path.join(proj, "out", "cover_draft.png" if a.draft else "cover.png")
    os.makedirs(os.path.dirname(os.path.abspath(out)), exist_ok=True)
    shot_html = ""
    if a.shot and os.path.exists(a.shot):
        ext = os.path.splitext(a.shot)[1].lower().lstrip(".") or "jpeg"
        mime = "image/jpeg" if ext in ("jpg", "jpeg") else ("image/png" if ext == "png" else "image/webp")
        b64 = base64.b64encode(open(a.shot, "rb").read()).decode("ascii")
        shot_html = '<div class="shot"><img src="data:%s;base64,%s"></div>' % (mime, b64)
    else:
        shot_html = ('<div class="shot ph"><div class="phbar"><i></i><i></i><i></i></div>'
                     '<div class="phbody"><div class="phrow"><span>录屏 / 截图放这里</span><b>--shot 截图.jpg</b></div>'
                     '<div class="phcards"><i></i><i></i><i></i></div><div class="phlines"><em></em><em></em><em></em></div></div></div>')
    foot_html = ('<div class="foot"><span class="dot"></span>%s</div>' % html.escape(a.foot)) if a.foot else ""
    pad = "96px 84px 90px" if vert else "56px 96px 54px"
    kick = 30 if vert else 24
    tmax = 120 if vert else 92
    tmin = 64 if vert else 56
    smax = 42 if vert else 32
    layout = "column" if vert else "row"
    shot_w = "100%" if vert else "46%"
    txt_w = "100%" if vert else "50%"
    shot_h = "620px" if vert else "100%"
    # v2.20 修复：竖屏封面用 9:16 整帧截图时，100% 宽的图片高约 1620px 会把标题区挤出并与 kicker 重叠；
    # 竖屏改为固定高度取景框 + object-fit 裁切（横屏保持原样）。
    shot_css = (f"\n    .shot{{width:100%;height:{shot_h};max-height:none}}\n"
                "    .shot img{width:100%;height:100%;object-fit:cover;object-position:center 40%}") if vert else ""
    css = """
    *{box-sizing:border-box}html,body{margin:0;padding:0;background:#0b0d12;overflow:hidden}
    #cv{position:relative;width:%(W)dpx;height:%(H)dpx;overflow:hidden;color:#f6f1e7;font-family:"Microsoft YaHei UI","Microsoft YaHei","PingFang SC","Segoe UI",sans-serif;
      background:radial-gradient(60%% 50%% at 12%% 4%%,rgba(246,170,60,.36),rgba(246,170,60,0) 70%%),radial-gradient(50%% 46%% at 96%% 88%%,rgba(56,190,178,.20),rgba(56,190,178,0) 70%%),linear-gradient(160deg,#11141c,#0a0c11 58%%,#0e1016);
      padding:%(pad)s;display:flex;flex-direction:column;justify-content:space-between}
    #cv:before{content:"";position:absolute;inset:0;background-image:radial-gradient(rgba(255,255,255,.10) 1.5px,transparent 1.8px);background-size:48px 48px;opacity:.35;pointer-events:none}
    #cv:after{content:"";position:absolute;left:0;top:0;width:100%%;height:8px;background:linear-gradient(90deg,#ff9f2e,#ffd58a 60%%,rgba(255,213,138,0));box-shadow:0 0 28px rgba(255,184,77,.75)}
    .top{position:relative;z-index:2;display:flex;align-items:center;gap:18px;font-size:%(kick)dpx;font-weight:800;letter-spacing:.14em;color:#ffbe55;white-space:nowrap}
    .top i{display:block;width:54px;height:6px;border-radius:4px;background:linear-gradient(90deg,#ffb84d,#ffd98f)}
    .main{position:relative;z-index:2;display:flex;flex-direction:%(layout)s;justify-content:center;gap:%(gap)s;align-items:stretch;flex:1;min-height:0;padding:%(mainpad)s 0}
    .txt{width:%(txt_w)s;display:flex;flex-direction:column;justify-content:center;min-width:0}
    h1{margin:0;font-size:%(tmax)dpx;line-height:1.12;font-weight:900;letter-spacing:.01em;text-shadow:0 10px 34px rgba(0,0,0,.5);word-break:break-word}
    h1 .accent{color:#ffbe55}
    .rule{width:120px;height:8px;border-radius:5px;margin:%(rulem)dpx 0;background:linear-gradient(90deg,#ffb84d,#ffd98f 70%%,rgba(255,217,143,0))}
    .sub{font-size:%(smax)dpx;line-height:1.45;color:#b9bfcc;font-weight:500;max-width:%(subw)s}
    .shot{width:%(shot_w)s;height:auto;max-height:100%%;border-radius:26px;overflow:hidden;background:#10141d;border:1.5px solid rgba(255,255,255,.14);
      box-shadow:0 40px 90px rgba(0,0,0,.62),0 0 80px rgba(246,177,67,.12);position:relative;flex:none;align-self:center}
    .shot img{width:100%%;height:auto;display:block}
    .ph{background:#f4f1ea;color:#242a38}
    .phbar{height:44px;background:#1a1f2a;display:flex;align-items:center;gap:9px;padding:0 18px}
    .phbar i{width:12px;height:12px;border-radius:50%%;background:#ff6b5e}.phbar i:nth-child(2){background:#ffbd2e}.phbar i:nth-child(3){background:#28c840}
    .phbody{padding:30px;display:flex;flex-direction:column;gap:24px;height:calc(100%% - 44px)}
    .phrow{display:flex;align-items:center;justify-content:space-between;font-weight:800;font-size:26px;color:#9a5b08}
    .phrow span{background:#fff0d6;border:1.5px solid #f1b04a;border-radius:30px;padding:8px 18px}
    .phrow b{font-weight:700;font-size:22px;color:#7a8496}
    .phcards{display:grid;grid-template-columns:repeat(3,1fr);gap:20px;flex:1}
    .phcards i{display:block;border-radius:18px;background:#fff;border:1.5px solid #e6dfd0;box-shadow:0 8px 20px rgba(80,60,20,.07)}
    .phlines{display:flex;flex-direction:column;gap:14px;background:#fff;border:1.5px solid #e6dfd0;border-radius:16px;padding:20px 24px}
    .phlines em{display:block;height:14px;border-radius:10px;background:linear-gradient(90deg,#f09a2b,#ffcf78)}
    .phlines em:nth-child(2){width:72%%}.phlines em:nth-child(3){width:48%%}
    .foot{position:relative;z-index:2;display:flex;align-items:center;gap:14px;font-size:%(foot)dpx;color:#aab0be;font-weight:600;letter-spacing:.05em;white-space:nowrap}
    .foot .dot{width:14px;height:14px;border-radius:50%%;background:#ff5b4d;box-shadow:0 0 0 6px rgba(255,91,77,.18)}%(shot_css)s
    """ % dict(W=W, H=H, pad=pad, kick=kick, layout=layout, gap="40px" if not vert else "34px", mainpad="10px 0", txt_w=txt_w,
               tmax=tmax, smax=smax, shot_w=shot_w, shot_h=shot_h, rulem=26 if vert else 20, subw="100%" if vert else "92%%", foot=30 if vert else 26, shot_css=shot_css)
    if scale_css:
        css += "\n    " + scale_css
    page_html = """<!doctype html><html><head><meta charset="utf-8"><style>%s</style></head><body>
    <div id="cv"><div class="top"><i></i>%s</div>
    <div class="main"><div class="txt"><h1 id="tt">%s</h1><div class="rule"></div><div class="sub">%s</div></div>%s</div>
    %s</div></body></html>""" % (css, html.escape(a.kicker), html.escape(a.title), html.escape(a.sub), shot_html, foot_html)
    exe = next((c for c in EDGE_CANDS if c and os.path.exists(c)), None)
    with sync_playwright() as pw:
        kw = dict(headless=True, args=["--disable-gpu", "--force-color-profile=srgb", "--hide-scrollbars", "--allow-file-access-from-files"])
        if exe: kw["executable_path"] = exe
        b = pw.chromium.launch(**kw)
        pg = b.new_page(viewport={"width": vw, "height": vh}, device_scale_factor=1)
        pg.set_content(page_html, wait_until="load")
        # 标题自适应：超高/超宽就逐级缩字号
        pg.evaluate("""(limit)=>{const el=document.getElementById('tt');const box=el.parentElement;let fs=parseFloat(getComputedStyle(el).fontSize);
          while(fs>limit && (el.scrollHeight>el.clientHeight+2 || el.scrollWidth>el.clientWidth+2 || el.getBoundingClientRect().height>box.clientHeight*0.62)){fs-=3;el.style.fontSize=fs+'px';}}""", tmin)
        pg.wait_for_timeout(200)
        pg.screenshot(path=out, type="png")
        b.close()
    print("COVER %s -> %s (%dx%d)" % ("draft" if a.draft else "final", out, vw, vh))


if __name__ == "__main__":
    main()