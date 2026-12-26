# -*- coding: utf-8 -*-
"""成片终检门禁：规格 / faststart / 首帧亮度 / 响度 / 抽帧联系表。
用法: python qa_final.py --video out.mp4 --project <dir> [--allow-black-start]
退出码 1 表示有硬性违规（首帧纯黑、规格不符、时长偏差等）。
"""
import argparse, json, math, os, subprocess, sys

from env_paths import WINGET_GLOB, find_bin  # noqa: F401  （保留 WINGET_GLOB / find_bin 导出名）


def parse_rate(s):
    try:
        a, b = s.split("/"); return float(a) / float(b)
    except Exception:
        return float(s)


def grab(ff, video, t, out):
    subprocess.run([ff, "-y", "-hide_banner", "-loglevel", "error", "-ss", "%.3f" % t, "-i", video, "-frames:v", "1", "-q:v", "2", out], check=True)
    return out


# —— v2.19：可选混音报告校验（仅在显式传 --mix-report 时启用；不传时输出与 v2.18 一致） ——
MIX_DURATION_TOLERANCE = 0.2
MIX_TRUE_PEAK_TOLERANCE = 0.0  # true-peak 硬上限：实测必须 ≤ 报告声明的上限（仅留 1e-9 浮点误差）


def _finite_num(v):
    return isinstance(v, (int, float)) and not isinstance(v, bool) and v == v and abs(v) != float("inf")


def evaluate_mix_report(report, video_duration, report_path=""):
    """校验 audio/mix_report.json：loudness.pass=true、true-peak 不超上限、duration/out_duration 与成片 ±0.2s。

    返回 (summary_dict, violations_list)；只读报告，不修改任何文件。
    """
    vios = []
    summary = {
        "path": report_path,
        "pass": False,
        "tolerance": {"duration_s": MIX_DURATION_TOLERANCE, "true_peak_db": MIX_TRUE_PEAK_TOLERANCE},
        "checks": {},
        "violations": vios,
    }
    if not isinstance(report, dict):
        vios.append({"type": "mix_report_invalid", "detail": "混音报告必须是 JSON 对象"})
        return summary, vios
    lo = report.get("loudness")
    if not isinstance(lo, dict):
        lo = {}
        vios.append({"type": "mix_loudness_missing", "detail": "混音报告缺少 loudness 对象"})
    # 1) loudness.pass 必须为 true
    lp = lo.get("pass")
    loud_pass = lp is True
    summary["checks"]["loudness_pass"] = {"pass": loud_pass, "got": lp}
    if not loud_pass:
        vios.append({"type": "mix_loudness_fail", "got": lp, "expect": True})
    # 2) true-peak 上限：measured_true_peak_db <= true_peak_limit_db + 容差
    measured_tp = lo.get("measured_true_peak_db")
    limit_tp = lo.get("true_peak_limit_db")
    tp_detail = {"pass": False, "measured_db": measured_tp, "limit_db": limit_tp, "tolerance_db": MIX_TRUE_PEAK_TOLERANCE}
    if not _finite_num(measured_tp):
        vios.append({"type": "mix_true_peak_missing", "got": measured_tp})
    elif not _finite_num(limit_tp):
        vios.append({"type": "mix_true_peak_limit_missing", "got": limit_tp})
    else:
        tp_pass = float(measured_tp) <= float(limit_tp) + MIX_TRUE_PEAK_TOLERANCE + 1e-9
        tp_detail["pass"] = tp_pass
        if not tp_pass:
            vios.append({"type": "mix_true_peak_exceeded", "got": measured_tp, "limit": limit_tp,
                         "tolerance": MIX_TRUE_PEAK_TOLERANCE})
    summary["checks"]["true_peak"] = tp_detail
    # 3) duration / out_duration 与成片时长偏差 <= 0.2s
    dur = report.get("duration")
    out_dur = report.get("out_duration")
    dur_detail = {"pass": False, "video_duration": round(float(video_duration), 3), "mix_duration": dur,
                  "out_duration": out_dur, "tolerance_s": MIX_DURATION_TOLERANCE}
    dur_ok = True
    if not _finite_num(dur):
        dur_ok = False
        vios.append({"type": "mix_duration_missing", "got": dur})
    elif abs(float(dur) - float(video_duration)) > MIX_DURATION_TOLERANCE + 1e-9:
        dur_ok = False
        vios.append({"type": "mix_duration_mismatch", "field": "duration", "got": dur,
                     "video_duration": round(float(video_duration), 3), "tolerance": MIX_DURATION_TOLERANCE})
    if out_dur is not None:
        if not _finite_num(out_dur):
            dur_ok = False
            vios.append({"type": "mix_duration_invalid", "field": "out_duration", "got": out_dur})
        elif abs(float(out_dur) - float(video_duration)) > MIX_DURATION_TOLERANCE + 1e-9:
            dur_ok = False
            vios.append({"type": "mix_duration_mismatch", "field": "out_duration", "got": out_dur,
                         "video_duration": round(float(video_duration), 3), "tolerance": MIX_DURATION_TOLERANCE})
    dur_detail["pass"] = dur_ok
    summary["checks"]["duration"] = dur_detail
    summary["pass"] = not vios
    return summary, vios


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--video", required=True)
    ap.add_argument("--project", required=True)
    ap.add_argument("--samples", type=int, default=12)
    ap.add_argument("--allow-black-start", action="store_true")
    ap.add_argument("--out", default="")
    ap.add_argument("--mix-report", nargs="?", const="", default=None, metavar="PATH",
                    help="可选 v2.19：显式校验混音报告；不带路径时读取 <project>/audio/mix_report.json，不传则行为与 v2.18 一致")
    a = ap.parse_args()
    from PIL import Image, ImageDraw
    ff, fp = find_bin("ffmpeg"), find_bin("ffprobe")
    proj = os.path.abspath(a.project)
    video = os.path.abspath(a.video)
    profile = json.load(open(os.path.join(proj, "profile.json"), encoding="utf-8"))
    tl = json.load(open(os.path.join(proj, "timeline.json"), encoding="utf-8"))
    exp_dur = float(tl["total"]); fps = int(profile.get("fps", 30))
    info = json.loads(subprocess.run([fp, "-v", "error", "-show_format", "-show_streams", "-of", "json", video], capture_output=True, text=True, encoding="utf-8").stdout)
    v = next(s for s in info["streams"] if s["codec_type"] == "video")
    au = next((s for s in info["streams"] if s["codec_type"] == "audio"), None)
    dur = float(info["format"]["duration"])
    vios, warns = [], []
    if v["codec_name"] != "h264": vios.append({"type": "codec", "got": v["codec_name"], "expect": "h264"})
    if (v["width"], v["height"]) != (profile["width"], profile["height"]):
        vios.append({"type": "resolution", "got": [v["width"], v["height"]], "expect": [profile["width"], profile["height"]]})
    if abs(parse_rate(v["r_frame_rate"]) - fps) > 0.05: vios.append({"type": "fps", "got": v["r_frame_rate"], "expect": fps})
    if v["pix_fmt"] != "yuv420p": vios.append({"type": "pix_fmt", "got": v["pix_fmt"]})
    if abs(dur - exp_dur) > 0.20: vios.append({"type": "duration", "got": round(dur, 3), "expect": round(exp_dur, 3)})
    # faststart: moov 必须在 mdat 之前
    with open(video, "rb") as f:
        head = f.read(8 * 1024 * 1024)
    p_moov, p_mdat = head.find(b"moov"), head.find(b"mdat")
    faststart = p_moov >= 0 and (p_mdat < 0 or p_moov < p_mdat)
    if not faststart: vios.append({"type": "faststart", "moov_at": p_moov, "mdat_at": p_mdat})

    tmp = os.path.join(proj, "qa_tmp"); os.makedirs(tmp, exist_ok=True)
    first = grab(ff, video, 0, os.path.join(tmp, "first.jpg"))
    im = Image.open(first).convert("RGB")
    gray = im.resize((64, 64)).convert("L").tobytes()
    first_mean = sum(gray) / max(1, len(gray))
    if first_mean < 3.0 and not a.allow_black_start:
        vios.append({"type": "first_frame_too_dark", "mean": round(first_mean, 2), "hint": "首帧不能纯黑：让模板首帧/首段内容可见，或加 --allow-black-start 显式放宽"})

    # 抽帧联系表
    n = a.samples
    ts = [dur * (i + 0.5) / n for i in range(n)]
    imgs = []
    for i, t in enumerate(ts):
        fn = grab(ff, video, t, os.path.join(tmp, "s_%02d.jpg" % i))
        imgs.append((t, Image.open(fn).convert("RGB")))
    cols = 4
    rows = math.ceil(n / cols)
    tw = 270 if profile["height"] > profile["width"] else 360
    th = round(tw * profile["height"] / profile["width"])
    pad, lab = 8, 22
    sheet = Image.new("RGB", (cols * tw + (cols + 1) * pad, rows * (th + lab + pad) + pad), (14, 16, 22))
    dr = ImageDraw.Draw(sheet)
    for i, (t, img) in enumerate(imgs):
        r, c = divmod(i, cols)
        x = pad + c * (tw + pad); y = pad + r * (th + lab + pad)
        sheet.paste(img.resize((tw, th), Image.LANCZOS), (x, y))
        dr.text((x + 4, y + th + 4), "t=%.2fs" % t, fill=(235, 230, 220))
    sheet_dir = os.path.join(proj, "qa"); os.makedirs(sheet_dir, exist_ok=True)
    sheet_path = os.path.join(sheet_dir, "contact_sheet.jpg")
    sheet.save(sheet_path, quality=88)

    # 响度（有音轨才测）
    loud = None
    if au:
        r = subprocess.run([ff, "-hide_banner", "-nostats", "-i", video, "-af", "loudnorm=print_format=json", "-f", "null", "-"], capture_output=True, text=True, encoding="utf-8", errors="replace")
        s = r.stderr; i0, i1 = s.rfind("{"), s.rfind("}")
        try:
            ln = json.loads(s[i0:i1 + 1])
            loud = {"input_i": float(ln["input_i"]), "input_tp": float(ln["input_tp"]), "input_lra": float(ln["input_lra"])}
            if abs(loud["input_i"] + 16) > 1.5: warns.append({"type": "loudness_i_off_target", "got": loud["input_i"], "target": -16})
            if loud["input_tp"] > -1.0: warns.append({"type": "true_peak_hot", "got": loud["input_tp"]})
        except Exception as e:
            warns.append({"type": "loudness_parse_failed", "err": str(e)})
    else:
        warns.append({"type": "no_audio_track", "hint": "演示片无音轨：发布前记得加上你自己的旁白/BGM"})

    # v2.19：仅在显式传 --mix-report 时读取并校验混音报告；不传时不读文件、不加字段
    mix_summary = None
    if a.mix_report is not None:
        mix_path = os.path.abspath(a.mix_report) if a.mix_report else os.path.join(proj, "audio", "mix_report.json")
        if not os.path.isfile(mix_path):
            mv = [{"type": "mix_report_missing", "path": mix_path}]
            mix_summary = {"path": mix_path, "pass": False, "violations": mv,
                           "tolerance": {"duration_s": MIX_DURATION_TOLERANCE, "true_peak_db": MIX_TRUE_PEAK_TOLERANCE},
                           "checks": {}}
        else:
            try:
                mrep = json.load(open(mix_path, encoding="utf-8"))
            except Exception as e:
                mv = [{"type": "mix_report_invalid", "detail": "%s: %s" % (type(e).__name__, e)}]
                mix_summary = {"path": mix_path, "pass": False, "violations": mv,
                               "tolerance": {"duration_s": MIX_DURATION_TOLERANCE, "true_peak_db": MIX_TRUE_PEAK_TOLERANCE},
                               "checks": {}}
            else:
                mix_summary, mv = evaluate_mix_report(mrep, dur, mix_path)
        vios.extend(mv)

    rep = {"video": video, "pass": len(vios) == 0, "violations": vios, "warnings": warns,
           "spec": {"codec": v["codec_name"], "profile": v.get("profile"), "width": v["width"], "height": v["height"], "fps": v["r_frame_rate"], "pix_fmt": v["pix_fmt"],
                    "color_space": v.get("color_space"), "duration": round(dur, 3), "size_mb": round(os.path.getsize(video) / 1048576, 2),
                    "bitrate_kbps": round(int(info["format"]["bit_rate"]) / 1000), "faststart": faststart,
                    "audio": None if not au else {"codec": au["codec_name"], "sample_rate": au["sample_rate"], "channels": au["channels"]}},
           "first_frame_mean_luma": round(first_mean, 2), "loudness": loud, "contact_sheet": sheet_path}
    if mix_summary is not None:
        rep["mix_report"] = mix_summary
    out = a.out or os.path.join(proj, "qa_final.json")
    json.dump(rep, open(out, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    print("QA_FINAL %s | %dx%d %.2fs faststart=%s first_luma=%.2f violations=%d warnings=%d" % ("PASS" if rep["pass"] else "FAIL", v["width"], v["height"], dur, faststart, first_mean, len(vios), len(warns)))
    if mix_summary is not None:
        print("  mix report: %s -> %s" % ("PASS" if mix_summary["pass"] else "FAIL", mix_summary["path"]))
    for x in vios: print("  !", json.dumps(x, ensure_ascii=False))
    for x in warns: print("  ~", json.dumps(x, ensure_ascii=False))
    print("  contact sheet ->", sheet_path)
    print("  report ->", out)
    sys.exit(0 if rep["pass"] else 1)


if __name__ == "__main__":
    main()