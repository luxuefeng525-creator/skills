# -*- coding: utf-8 -*-
"""v2.18 可选混音：旁白 + 音效 + 可选 BGM（5 首库）→ 旁白 ducking → -14/-16 LUFS 自动归一 + true-peak 限制。

默认出片流程不受影响：不运行本脚本、不传 --bgm 时，assemble_video.py 仍按 v2.17 原逻辑输出无 BGM 成片。
用法:
  python build_mix.py --list-bgm
  python build_mix.py --project <proj> --audio <proj>/audio/narration.wav --sfx <proj>/audio/sfx_mix.wav --bgm clean-tech --lufs -16 --out <proj>/audio/mix.wav
  python build_mix.py --project <proj> --audio <proj>/audio/narration.wav --bgm none --lufs -14 --out <proj>/audio/mix.wav
"""
import argparse
import array
import glob
import hashlib
import json
import math
import os
import re
import shutil
import subprocess
import sys
import tempfile
import wave

SKILL = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SCRIPTS = os.path.join(SKILL, "scripts")
sys.path.insert(0, SCRIPTS)
from bgm_lib import SR, load_tracks, synth_track, track_map, track_list_text
from env_paths import WINGET_GLOB, find_bin  # noqa: F401  （保留 WINGET_GLOB / find_bin 导出名）

# v2.20 修复：alimiter 限制的是采样峰值，192k→44.1k 重采样后真峰值可能高出约 0.03–0.1 dB；
# 预留 0.25 dB 余量并在超限时自动再压，确保报告实测 true-peak 严格 ≤ true_peak_limit_db（与 qa_final --mix-report 硬口径一致）。
TP_LIMITER_MARGIN_DB = 0.25
TP_MAX_ATTEMPTS = 3


def _run(cmd):
    r = subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8", errors="replace")
    if r.returncode != 0:
        raise RuntimeError("命令失败 (%d): %s\n%s" % (r.returncode, " ".join(os.path.basename(c) if i == 0 else c for i, c in enumerate(cmd)), (r.stderr or r.stdout)[-1200:]))
    return r


def decode_to_wav(ff, src, dst, duration=None):
    cmd = [ff, "-y", "-hide_banner", "-loglevel", "error", "-i", src]
    if duration:
        cmd += ["-t", "%.4f" % float(duration)]
    cmd += ["-ar", str(SR), "-ac", "2", "-c:a", "pcm_s16le", dst]
    _run(cmd)


def read_wav(path, target_n=None):
    with wave.open(path, "rb") as w:
        nch, sw, sr, nframes = w.getnchannels(), w.getsampwidth(), w.getframerate(), w.getnframes()
        if sw != 2 or sr != SR or nch not in (1, 2):
            raise RuntimeError("内部音频格式不符: %s (%dch/%dbit/%dHz)" % (path, nch, sw * 8, sr))
        raw = w.readframes(nframes)
    vals = array.array("h")
    vals.frombytes(raw)
    if os.sys.byteorder == "big":
        vals.byteswap()
    n = nframes if target_n is None else target_n
    L = array.array("d", [0.0]) * n
    R = array.array("d", [0.0]) * n
    if nch == 2:
        for i in range(min(nframes, n)):
            L[i] = vals[i * 2] / 32768.0
            R[i] = vals[i * 2 + 1] / 32768.0
    else:
        for i in range(min(nframes, n)):
            v = vals[i] / 32768.0
            L[i] = v
            R[i] = v
    return L, R


def write_wav(path, L, R):
    n = len(L)
    out = array.array("h")
    out.extend([0] * (n * 2))
    for i in range(n):
        l = int(max(-1.0, min(1.0, L[i])) * 32767.0)
        r = int(max(-1.0, min(1.0, R[i])) * 32767.0)
        out[i * 2] = l
        out[i * 2 + 1] = r
    if os.sys.byteorder == "big":
        out.byteswap()
    with wave.open(path, "wb") as w:
        w.setnchannels(2)
        w.setsampwidth(2)
        w.setframerate(SR)
        w.writeframes(out.tobytes())


def compute_duck_gain(narr_l, narr_r, n, duck_db=-9.0, block=441):
    """旁白侧链 ducking：按 10ms 块计算包络，快起慢放，返回每样本增益数组（无旁白时全 1）。"""
    if narr_l is None or narr_r is None:
        return array.array("d", [1.0]) * n
    target = 10.0 ** (float(duck_db) / 20.0)
    out = array.array("d", [1.0]) * n
    g = 1.0
    prev = 1.0
    for start in range(0, n, block):
        end = min(n, start + block)
        acc = 0.0
        for i in range(start, end):
            acc += narr_l[i] * narr_l[i] + narr_r[i] * narr_r[i]
        rms = math.sqrt(acc / max(1, (end - start) * 2))
        want = target if rms > 0.015 else 1.0
        if want < g:
            g += (want - g) * 0.55  # attack
        else:
            g += (want - g) * 0.08  # release
        for i in range(start, end):
            out[i] = prev + (g - prev) * ((i - start) / float(max(1, end - start)))
        prev = g
    return out


def parse_loudnorm_json(stderr):
    ms = re.findall(r'\{\s*"input_i".*?\}', stderr, re.S)
    if not ms:
        raise RuntimeError("ffmpeg loudnorm 未输出可解析的 JSON 测量结果")
    j = json.loads(ms[-1])
    for k in ("input_i", "input_tp", "input_lra", "input_thresh", "target_offset"):
        v = float(j[k])
        if not math.isfinite(v):
            raise RuntimeError("音频无有效响度读数（%s=%r），无法归一" % (k, j[k]))
    return j


def measure_loudness(ff, path, target_lufs, target_tp):
    r = _run([ff, "-hide_banner", "-nostats", "-i", path, "-af",
              "loudnorm=I=%.2f:TP=%.2f:LRA=11:print_format=json" % (target_lufs, target_tp), "-f", "null", "-"])
    return parse_loudnorm_json(r.stderr)


def normalize_two_pass(ff, premix, out, target_lufs, target_tp, duration):
    m = measure_loudness(ff, premix, target_lufs, target_tp)
    limit_db = float(target_tp) - TP_LIMITER_MARGIN_DB
    # v2.20 修复：按采样点（而非秒）收口长度，避免 atrim 秒制在 44.1k 下把 26.01s 截成 25.92s（−0.09s）
    end_sample = max(1, int(round(float(duration) * SR)))
    v = None
    for _attempt in range(TP_MAX_ATTEMPTS):
        limit_lin = min(0.999, 10.0 ** (limit_db / 20.0))
        af = (
            "loudnorm=I=%.2f:TP=%.2f:LRA=11:measured_I=%s:measured_TP=%s:measured_LRA=%s:measured_thresh=%s:offset=%s:"
            "linear=true:print_format=json,aresample=192000,alimiter=limit=%.6f:attack=5:release=50:level=disabled,"
            "aresample=44100,apad=whole_len=%d,atrim=end_sample=%d,asetpts=PTS-STARTPTS"
        ) % (target_lufs, target_tp, m["input_i"], m["input_tp"], m["input_lra"], m["input_thresh"],
             m["target_offset"], limit_lin, end_sample, end_sample)
        _run([ff, "-y", "-hide_banner", "-nostats", "-i", premix, "-af", af,
              "-ar", str(SR), "-ac", "2", "-c:a", "pcm_s16le", out])
        v = measure_loudness(ff, out, target_lufs, target_tp)
        if float(v["input_tp"]) <= float(target_tp) + 1e-9:
            break
        limit_db -= (float(v["input_tp"]) - float(target_tp) + 0.05)
    return {
        "measured_lufs": float(v["input_i"]),
        "measured_true_peak_db": float(v["input_tp"]),
        "measured_lra": float(v["input_lra"]),
        "normalization_type": m.get("normalization_type", ""),
    }


def sha256_file(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def build_mix(project, audio, sfx, bgm_id, bgm_gain_db, duck, duck_db, target_lufs, target_tp,
              out_path, report_path, duration=None, verbose=True):
    proj = os.path.abspath(project) if project else ""
    ff = find_bin("ffmpeg")
    if not ff:
        raise RuntimeError("找不到 ffmpeg，请设置 FFMPEG_PATH")
    if duration is None:
        tl_path = os.path.join(proj, "timeline.json") if proj else ""
        if not tl_path or not os.path.isfile(tl_path):
            raise RuntimeError("需要 --project（含 timeline.json）或 --duration")
        duration = float(json.load(open(tl_path, encoding="utf-8")).get("total") or 0.0)
    duration = float(duration)
    if duration <= 0:
        raise RuntimeError("时长必须 > 0")
    audio = os.path.abspath(audio) if audio else (os.path.join(proj, "audio", "narration.wav") if proj and os.path.isfile(os.path.join(proj, "audio", "narration.wav")) else "")
    sfx = os.path.abspath(sfx) if sfx else ""
    if audio and not os.path.isfile(audio):
        raise RuntimeError("旁白文件不存在: %s" % os.path.basename(audio))
    if sfx and not os.path.isfile(sfx):
        raise RuntimeError("音效轨文件不存在: %s" % os.path.basename(sfx))
    bgm_id = (bgm_id or "").strip().lower()
    if bgm_id in ("none", "off"):
        bgm_id = ""
    track = None
    if bgm_id:
        tracks = track_map()
        if bgm_id not in tracks:
            raise RuntimeError("未知 BGM: %s（可选: %s）" % (bgm_id, ", ".join(tracks)))
        track = tracks[bgm_id]
    if not audio and not sfx and not track:
        raise RuntimeError("至少提供一个音频输入：--audio / --sfx / --bgm")
    n = max(1, int(round(duration * SR)))
    with tempfile.TemporaryDirectory(prefix="dv_build_mix_") as td:
        narr_l = narr_r = None
        if audio:
            p = os.path.join(td, "narration.wav")
            decode_to_wav(ff, audio, p, duration)
            narr_l, narr_r = read_wav(p, n)
        sfx_l = sfx_r = None
        if sfx:
            p = os.path.join(td, "sfx.wav")
            decode_to_wav(ff, sfx, p, duration)
            sfx_l, sfx_r = read_wav(p, n)
        bgm_l = bgm_r = None
        if track:
            bgm_l, bgm_r = synth_track(track, duration)
            if len(bgm_l) != n:
                tmp_l = array.array("d", [0.0]) * n
                tmp_r = array.array("d", [0.0]) * n
                for i in range(min(n, len(bgm_l))):
                    tmp_l[i] = bgm_l[i]
                    tmp_r[i] = bgm_r[i]
                bgm_l, bgm_r = tmp_l, tmp_r
        duck_gain = compute_duck_gain(narr_l, narr_r, n, duck_db=duck_db) if (track and duck and narr_l is not None) else None
        bgm_gain = 10.0 ** (float(bgm_gain_db) / 20.0) if track else 0.0
        L = array.array("d", [0.0]) * n
        R = array.array("d", [0.0]) * n
        peak = 0.0
        for i in range(n):
            l = (narr_l[i] if narr_l is not None else 0.0) + (sfx_l[i] if sfx_l is not None else 0.0)
            r = (narr_r[i] if narr_r is not None else 0.0) + (sfx_r[i] if sfx_r is not None else 0.0)
            if track:
                dg = duck_gain[i] if duck_gain is not None else 1.0
                l += bgm_l[i] * bgm_gain * dg
                r += bgm_r[i] * bgm_gain * dg
            L[i], R[i] = l, r
            al = l if l >= 0 else -l
            ar = r if r >= 0 else -r
            if al > peak:
                peak = al
            if ar > peak:
                peak = ar
        premix_peak = peak
        if peak > 0.98:  # 归一前留 headroom，避免乘法前削波
            sc = 0.98 / peak
            for i in range(n):
                L[i] *= sc
                R[i] *= sc
        pre = os.path.join(td, "premix.wav")
        write_wav(pre, L, R)
        out_path = os.path.abspath(out_path)
        os.makedirs(os.path.dirname(out_path), exist_ok=True)
        norm = normalize_two_pass(ff, pre, out_path, target_lufs, target_tp, duration)
    with wave.open(out_path, "rb") as w:
        out_frames, out_sr, out_ch = w.getnframes(), w.getframerate(), w.getnchannels()
    out_duration = out_frames / float(out_sr)
    loud_ok = abs(norm["measured_lufs"] - float(target_lufs)) <= 1.0
    # 与 qa_final.py --mix-report 的硬口径一致：按报告里保留两位小数的实测值判定，true-peak 不得超上限
    tp_ok = round(norm["measured_true_peak_db"], 2) <= float(target_tp) + 1e-9
    report = {
        "version": 1,
        "generated_by": "douyin-video-studio/build_mix.py",
        "duration": round(duration, 3),
        "out_duration": round(out_duration, 3),
        "sample_rate": out_sr,
        "channels": out_ch,
        "inputs": {"narration": os.path.basename(audio) if audio else "", "sfx": os.path.basename(sfx) if sfx else ""},
        "bgm": {
            "track": track["id"] if track else "",
            "name": track["name"] if track else "",
            "gain_db": float(bgm_gain_db) if track else None,
            "ducked": bool(track and duck and narr_l is not None),
            "duck_db": float(duck_db) if (track and duck and narr_l is not None) else 0.0,
        },
        "loudness": {
            "target_lufs": float(target_lufs),
            "true_peak_limit_db": float(target_tp),
            "measured_lufs": round(norm["measured_lufs"], 2),
            "measured_true_peak_db": round(norm["measured_true_peak_db"], 2),
            "measured_lra": round(norm["measured_lra"], 2),
            "normalization_type": norm["normalization_type"],
            "pass": bool(loud_ok and tp_ok),
        },
        "premix_peak": round(premix_peak, 4),
        "out_sha256": sha256_file(out_path) if os.path.isfile(out_path) else "",
    }
    if report_path:
        report_path = os.path.abspath(report_path)
        os.makedirs(os.path.dirname(report_path), exist_ok=True)
        json.dump(report, open(report_path, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    if verbose:
        b = report["bgm"]
        l = report["loudness"]
        print("MIX | bgm=%s duck=%s | target=%.1f LUFS TP<=%.1f | measured=%.2f LUFS TP=%.2f | %s" % (
            b["track"] or "none", b["ducked"], l["target_lufs"], l["true_peak_limit_db"],
            l["measured_lufs"], l["measured_true_peak_db"], "PASS" if l["pass"] else "FAIL"))
        print("  ->", out_path)
        if report_path:
            print("  ->", report_path)
    if not report["loudness"]["pass"]:
        raise RuntimeError("响度/true-peak 验收未通过: %r" % report["loudness"])
    return report


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--list-bgm", action="store_true", help="只读列出 5 首可选 BGM，不写文件")
    ap.add_argument("--project", default="", help="项目目录（默认读取 timeline.json 的 total 作为时长）")
    ap.add_argument("--audio", default="", help="旁白 wav（默认 <project>/audio/narration.wav）")
    ap.add_argument("--sfx", default="", help="可选：build_sfx.py 生成的 sfx_mix.wav")
    ap.add_argument("--bgm", default="", help="可选：BGM id（warm-lofi/clean-tech/soft-piano/bright-pop/calm-ambient）或 none")
    ap.add_argument("--bgm-gain", type=float, default=-22.0, help="BGM 增益 dB（默认 -22，垫底不抢人声）")
    ap.add_argument("--duck-db", type=float, default=-9.0, help="旁白 ducking 压低量 dB（默认 -9）")
    ap.add_argument("--no-duck", action="store_true", help="关闭旁白 ducking")
    ap.add_argument("--lufs", type=float, default=-16.0, help="目标综合响度 LUFS（推荐 -14 或 -16，默认 -16）")
    ap.add_argument("--true-peak", type=float, default=-1.0, help="true-peak 上限 dBTP（默认 -1.0）")
    ap.add_argument("--duration", type=float, default=0.0, help="可选：覆盖时长（秒）；默认读 project/timeline.json total")
    ap.add_argument("--out", default="", help="输出 wav（默认 <project>/audio/mix.wav）")
    ap.add_argument("--report", default="", help="报告 JSON（默认 <project>/audio/mix_report.json）")
    a = ap.parse_args()
    if a.list_bgm:
        print(track_list_text())
        return
    if not a.project:
        ap.error("--project 必填（除非使用 --list-bgm）")
    if not (-24.0 <= a.lufs <= -8.0):
        ap.error("--lufs 需在 -24 到 -8 之间")
    if not (-9.0 <= a.true_peak <= 0.0):
        ap.error("--true-peak 需在 -9 到 0 之间")
    proj = os.path.abspath(a.project)
    out = a.out or os.path.join(proj, "audio", "mix.wav")
    rep = a.report or os.path.join(proj, "audio", "mix_report.json")
    try:
        build_mix(proj, a.audio, a.sfx, a.bgm, a.bgm_gain, not a.no_duck, a.duck_db,
                  a.lufs, a.true_peak, out, rep, duration=(a.duration if a.duration > 0 else None))
    except Exception as e:
        print("MIX FAILED:", e, file=sys.stderr)
        sys.exit(1)


if __name__ == "__main__":
    main()