# -*- coding: utf-8 -*-
"""一键定稿：复用草稿已确认的 timeline/captions/direction，跑精渲染全链路。

步骤：qa_layout（全采样门禁）→ render_frames（默认 30fps / 高质量）→ assemble_video
      （--audio narration.wav --sfx sfx_mix.wav）→ qa_final → make_cover。
任一门禁 FAIL 返回非 0；输出 out/final.mp4 + out/cover.png。

--both：识别 <proj>-vertical 与 <proj>-landscape，分别跑上述全链路（与 make_draft --both 对称）。

用法: python finalize.py --project <dir> [--title <标题>] [--sub <副标题>] [--skip-cover] [--skip-qa] [--both]
"""
import argparse
import json
import os
import subprocess
import sys
import time

SCRIPTS = os.path.dirname(os.path.abspath(__file__))


def run(step, cmd, env):
    """跑一步并计时，返回 (耗时, 退出码)。"""
    t0 = time.time()
    r = subprocess.run(cmd, env=env, capture_output=True, text=True, encoding="utf-8", errors="replace")
    dt = time.time() - t0
    lines = (r.stdout or r.stderr or "").strip().splitlines()
    print("  [%s] %-9s %6.1fs  %s" % ("OK" if r.returncode == 0 else "FAIL", step, dt, lines[-1] if lines else ""), flush=True)
    return dt, r.returncode


def brief_texts(proj, title, sub):
    """标题/副标题：参数优先 → 项目/父目录 brief.json → timeline.json meta。"""
    t, s = title, sub
    for bp in (os.path.join(proj, "brief.json"), os.path.join(os.path.dirname(proj), "brief.json")):
        if os.path.isfile(bp):
            try:
                b = json.load(open(bp, encoding="utf-8"))
                t = t or str(b.get("topic") or "").strip()
                s = s or str(b.get("goal") or "").strip()
            except Exception:
                pass
            break
    if not t:
        try:
            tl = json.load(open(os.path.join(proj, "timeline.json"), encoding="utf-8"))
            meta = tl.get("meta") or {}
            t = str(meta.get("title") or "").strip()
            s = s or str(meta.get("sub") or "").strip()
        except Exception:
            pass
    return t, s


def finalize_steps(a, proj, py, title, sub):
    """组装精渲染全链路步骤。"""
    final = os.path.join(proj, "out", "final.mp4")
    cover = os.path.join(proj, "out", "cover.png")
    nar = os.path.join(proj, "audio", "narration.wav")
    sfx = os.path.join(proj, "audio", "sfx_mix.wav")
    steps = []
    if not a.skip_qa:
        steps.append(("qa_layout", [py, os.path.join(SCRIPTS, "qa_layout.py"), "--project", proj]))
    steps.append(("render", [py, os.path.join(SCRIPTS, "render_frames.py"), "--project", proj]))
    asm = [py, os.path.join(SCRIPTS, "assemble_video.py"), "--project", proj, "--out", final]
    if os.path.isfile(nar):
        asm += ["--audio", nar]
    if os.path.isfile(sfx):
        asm += ["--sfx", sfx]
    steps.append(("assemble", asm))
    if not a.skip_qa:
        steps.append(("qa_final", [py, os.path.join(SCRIPTS, "qa_final.py"), "--project", proj, "--video", final]))
    if not a.skip_cover:
        steps.append(("cover", [py, os.path.join(SCRIPTS, "make_cover.py"), "--project", proj,
                                 "--title", title or os.path.basename(proj), "--sub", sub, "--out", cover]))
    return steps


def run_chain(a, proj, py, title, sub, env):
    """跑一条定稿链，返回 (耗时, 失败步骤)。"""
    total, fails = 0.0, []
    for name, cmd in finalize_steps(a, proj, py, title, sub):
        dt, rc = run(name, cmd, env)
        total += dt
        if rc != 0:
            fails.append(name)
    return total, fails


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--project", required=True)
    ap.add_argument("--title", default="")
    ap.add_argument("--sub", default="")
    ap.add_argument("--skip-cover", action="store_true")
    ap.add_argument("--skip-qa", action="store_true", help="跳过 qa_layout / qa_final 门禁")
    ap.add_argument("--both", action="store_true", help="对 <proj>-vertical / <proj>-landscape 分别定稿")
    a = ap.parse_args()
    proj = os.path.abspath(a.project)
    env = dict(os.environ)
    env["PYTHONIOENCODING"] = "utf-8"
    subs = [proj + "-vertical", proj + "-landscape"] if a.both else [proj]
    all_fails = []
    for sub in subs:
        if a.both and not os.path.isdir(sub):
            print("FINALIZE skip 缺目录: %s" % sub, flush=True)
            all_fails.append("missing:" + sub)
            continue
        title, sub_t = brief_texts(sub, a.title, a.sub)
        print("FINALIZE project=%s" % sub, flush=True)
        total, fails = run_chain(a, sub, sys.executable, title, sub_t, env)
        print("FINALIZE_DONE project=%s total=%.1fs fails=%s" % (sub, total, fails or "none"), flush=True)
        all_fails += fails
    return 1 if all_fails else 0


if __name__ == "__main__":
    sys.exit(main())
