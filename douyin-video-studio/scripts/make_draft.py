# -*- coding: utf-8 -*-
"""一键草稿流水线：从需求到草稿成片（一句话 → 字幕 → 导演 → 音效 → draft 渲染 → draft 合成）。

三种入口：
  python make_draft.py --topic "电脑变慢怎么只读体检" --project <dir>   # 一句话需求，自动生成最小 brief
  python make_draft.py --brief brief.json --project <dir>                # 现成 brief
  python make_draft.py --project <dir>                                   # 已有项目，只重跑制作链路

无 --teardown 时经 `teardown_fast.py` 智能选源：`--teardown-input`（Agent 采集的真实输入）或
`--teardown-provider "python collect.py --topic ..." --teardown-provider-out real.json`（采集命令，
契约与骨架见 `collect_teardown.example.py`）优先，失败 / 超时 / `--offline` 自动降级示例。
draft 只写 frames_draft/ 与 out/final_draft.mp4，不动 frames/ 与 out/final.mp4。
"""
import argparse
import json
import os
import subprocess
import sys
import time

SCRIPTS = os.path.dirname(os.path.abspath(__file__))
INIT = os.path.join(SCRIPTS, "init_project.py")
TEARDOWN = os.path.join(SCRIPTS, "viral_teardown.py")
AUTOTIME = os.path.join(SCRIPTS, "autotime.py")
TEARDOWN_FAST = os.path.join(SCRIPTS, "teardown_fast.py")
QA_LAYOUT = os.path.join(SCRIPTS, "qa_layout.py")
MAKE_COVER = os.path.join(SCRIPTS, "make_cover.py")
FINALIZE = os.path.join(SCRIPTS, "finalize.py")


def run(step, cmd, env):
    """跑一步并计时，返回 (耗时, 退出码, 末行输出)。"""
    t0 = time.time()
    r = subprocess.run(cmd, env=env, capture_output=True, text=True, encoding="utf-8", errors="replace")
    dt = time.time() - t0
    lines = (r.stdout or r.stderr or "").strip().splitlines()
    tail = lines[-1] if lines else ""
    print("  [%s] %-9s %6.1fs  %s" % ("OK" if r.returncode == 0 else "FAIL", step, dt, tail), flush=True)
    return dt, r.returncode, tail


def write_min_brief(path, topic):
    """按 brief.template.json 结构生成最小可用 brief（topic 必填，其余走默认）。"""
    brief = {
        "topic": topic, "category": "", "goal": "", "audience": "", "platform": "douyin",
        "duration_target": 25, "tone": "克制、可信、不喊口号", "key_points": [], "must_show": [],
        "avoid": [], "constraints": {"no_ad": True, "no_cta": True, "bgm": False, "sfx": True, "sfx_max_gain_db": 0},
        "scene_template": "", "scene_template_values": {}, "brand_kit": "",
        "bgm": {"track": "", "gain_db": -22, "duck": True, "lufs": -16, "true_peak_db": -1.0},
        "hook": {"text": "", "type": ""}, "reference_teardown": "",
    }
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w", encoding="utf-8") as f:
        json.dump(brief, f, ensure_ascii=False, indent=2)


def direction_cmd(py, proj, brief, teardown):
    """plan_direction 命令（评分与最终方向共用）。"""
    cmd = [py, os.path.join(SCRIPTS, "plan_direction.py"), "--project", proj]
    if brief:
        cmd += ["--brief", brief]
    if teardown:
        cmd += ["--teardown", teardown]
    return cmd


def build_steps(a, proj, py, profile, brief, teardown, sfx, aout):
    """init（可选）→ autotime → [direction → polish] → captions → direction → sfx → render → assemble。"""
    steps = []
    if not os.path.isfile(os.path.join(proj, "index.html")):
        cmd = [py, INIT, "--path", proj, "--profile", profile]
        if brief:
            cmd += ["--brief", brief]
        if teardown:
            cmd += ["--teardown", teardown]
        steps.append(("init", cmd))
    if not a.skip_build:
        if brief and not a.no_autotime:
            steps.append(("autotime", [py, AUTOTIME, "--project", proj, "--brief", brief]))
        if brief and not a.no_hook_polish:
            steps.append(("direction", direction_cmd(py, proj, brief, teardown)))
            steps.append(("polish", [py, AUTOTIME, "--project", proj, "--brief", brief,
                                      "--direction", os.path.join(proj, "direction.json")]))
        steps.append(("captions", [py, os.path.join(SCRIPTS, "build_captions.py"),
                                    "--timeline", os.path.join(proj, "timeline.json"),
                                    "--profile", os.path.join(proj, "profile.json"),
                                    "--out", os.path.join(proj, "captions.json"),
                                    "--srt", os.path.join(proj, "captions.srt")]))
        steps.append(("direction", direction_cmd(py, proj, brief, teardown)))
    if not a.skip_sfx:
        steps.append(("sfx", [py, os.path.join(SCRIPTS, "build_sfx.py"), "--project", proj]))
    steps.append(("render", [py, os.path.join(SCRIPTS, "render_frames.py"), "--project", proj, "--draft",
                           "--draft-fps", str(a.draft_fps), "--draft-quality", str(a.draft_quality),
                           "--draft-scale", str(a.draft_scale)]))
    asm = [py, os.path.join(SCRIPTS, "assemble_video.py"), "--project", proj, "--draft",
           "--draft-fps", str(a.draft_fps), "--out", aout]
    nar = os.path.join(proj, "audio", "narration.wav")
    if os.path.isfile(nar):
        asm += ["--audio", nar]
    if os.path.isfile(sfx):
        asm += ["--sfx", sfx]
    steps.append(("assemble", asm))
    if not a.no_draft_qa:
        steps.append(("qa_layout", [py, QA_LAYOUT, "--project", proj, "--draft"]))
        title, sub = "", ""
        if brief and os.path.isfile(brief):
            b = json.load(open(brief, encoding="utf-8"))
            title, sub = str(b.get("topic") or "").strip(), str(b.get("goal") or "").strip()
        steps.append(("cover", [py, MAKE_COVER, "--project", proj, "--draft",
                                "--title", title or os.path.basename(proj), "--sub", sub]))
    return steps


def run_chain(a, proj, profile, brief, teardown, env):
    """跑一条完整草稿链，返回 (耗时, 失败步骤列表, 成片路径)。"""
    py = sys.executable
    sfx = os.path.join(proj, "audio", "sfx_mix.wav")
    aout = os.path.join(proj, "out", "final_draft.mp4") if a.both else (a.out or os.path.join(proj, "out", "final_draft.mp4"))
    total, fails = 0.0, []
    for name, cmd in build_steps(a, proj, py, profile, brief, teardown, sfx, aout):
        dt, rc, _ = run(name, cmd, env)
        total += dt
        if rc != 0:
            fails.append(name)
    return total, fails, aout


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--project", default="", help="项目目录（缺省 <cwd>/douyin-draft）")
    ap.add_argument("--brief", default="", help="brief.json 路径（与 --topic 二选一，brief 优先）")
    ap.add_argument("--topic", default="", help="一句话需求，自动生成最小 brief")
    ap.add_argument("--profile", default="douyin-vertical")
    ap.add_argument("--both", action="store_true", help="横竖屏一键双出：同一 timeline 出竖屏+横屏两条草稿")
    ap.add_argument("--final", action="store_true", help="草稿链后自动调用 finalize.py 出精渲染成片（可配 --both）")
    ap.add_argument("--teardown", default="", help="teardown.json；缺省用 --example 示例拆解")
    ap.add_argument("--no-example-teardown", action="store_true", help="无 teardown 时不生成拆解")
    ap.add_argument("--teardown-input", default="", help="Agent 采集的真实 teardown_input.json")
    ap.add_argument("--teardown-provider", default="", help="采集命令，产出 --teardown-provider-out")
    ap.add_argument("--teardown-provider-out", default="")
    ap.add_argument("--teardown-timeout", type=float, default=5.0, help="采集超时秒数（真实采集建议 60+）")
    ap.add_argument("--offline", action="store_true", help="强制示例拆解，不尝试真实采集")
    ap.add_argument("--draft-fps", type=int, default=10)
    ap.add_argument("--draft-quality", type=int, default=50)
    ap.add_argument("--draft-scale", type=float, default=0.4)
    ap.add_argument("--skip-build", action="store_true")
    ap.add_argument("--skip-sfx", action="store_true")
    ap.add_argument("--no-autotime", action="store_true", help="不按 brief 自动生成 timeline")
    ap.add_argument("--no-hook-polish", action="store_true", help="不采纳 plan_direction 的钩子改写")
    ap.add_argument("--no-draft-qa", action="store_true", help="草稿链末尾不跑 qa_layout --draft 与 make_cover --draft")
    ap.add_argument("--out", default="")
    a = ap.parse_args()
    if not (a.brief or a.topic or a.project):
        ap.error("至少提供 --project / --brief / --topic 之一")
    proj = os.path.abspath(a.project) if a.project else os.path.join(os.getcwd(), "douyin-draft")
    brief = os.path.abspath(a.brief) if a.brief else ""
    env = dict(os.environ)
    env["PYTHONIOENCODING"] = "utf-8"
    if a.topic and not brief:
        brief = os.path.join(proj, "brief.json")
        write_min_brief(brief, a.topic)
    print("MAKE_DRAFT project=%s brief=%s teardown=%s fps=%d scale=%.2f"
          % (proj, bool(brief), bool(a.teardown), a.draft_fps, a.draft_scale), flush=True)
    teardown = os.path.abspath(a.teardown) if a.teardown else ""
    if not teardown and (a.topic or a.brief) and not a.no_example_teardown:
        ex = os.path.join(proj, "teardown.json")
        if not os.path.isfile(ex):
            cmd = [sys.executable, TEARDOWN_FAST, "--project", proj, "--out", ex, "--md", ex[:-5] + ".md"]
            if a.teardown_input:
                cmd += ["--in", a.teardown_input]
            if a.teardown_provider:
                cmd += ["--provider", a.teardown_provider]
            if a.teardown_provider_out:
                cmd += ["--provider-out", a.teardown_provider_out]
            cmd += ["--timeout", str(a.teardown_timeout)]
            if a.offline:
                cmd += ["--offline"]
            run("teardown", cmd, env)
        teardown = ex
    profiles = [("douyin-vertical", "vertical"), ("douyin-landscape", "landscape")] if a.both else [(a.profile, "")]
    all_fails, draft_total = [], 0.0
    for prof, suffix in profiles:
        sub = proj + "-" + suffix if suffix else proj
        print("MAKE_DRAFT profile=%s project=%s" % (prof, sub), flush=True)
        total, fails, aout = run_chain(a, sub, prof, brief, teardown, env)
        print("MAKE_DRAFT_DONE profile=%s total=%.1fs fails=%s out=%s" % (prof, total, fails or "none", aout), flush=True)
        draft_total += total
        all_fails += fails
    fdt = 0.0
    if a.final:
        print("MAKE_DRAFT 定稿中（finalize%s）..." % (" --both" if a.both else ""), flush=True)
        fcmd = [sys.executable, FINALIZE, "--project", proj] + (["--both"] if a.both else [])
        t0 = time.time()
        fr = subprocess.run(fcmd, env=env)
        fdt = time.time() - t0
        if fr.returncode != 0:
            all_fails.append("finalize")
        print("FINALIZE_DONE total=%.1fs" % fdt, flush=True)
        for s in ([proj + "-vertical", proj + "-landscape"] if a.both else [proj]):
            print("  final: %s" % os.path.join(s, "out", "final.mp4"), flush=True)
            print("  cover: %s" % os.path.join(s, "out", "cover.png"), flush=True)
    print("MAKE_DRAFT_ALL drafts=%.1fs final=%.1fs total=%.1fs fails=%s"
          % (draft_total, fdt, draft_total + fdt, all_fails or "none"), flush=True)
    return 1 if all_fails else 0


if __name__ == "__main__":
    sys.exit(main())
