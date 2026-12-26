# -*- coding: utf-8 -*-
"""v2.22 可选情感旁白装配：按 narration_spec.json 与外部 clips 裁静音、调增益、
回写 timeline.json/timeline.js（按真实片段时长排版）并混出 narration.wav。

设计约束：
  · 必须显式传 --emotion-spec 才启用；不传时本脚本不运行，默认 starter/出片链路完全不变。
  · 只处理外部已合成好的本地 clips（默认 <clips_dir>/<cue_id>.wav），不调用 TTS、不联网、
    不读取 voice_pack、不写死密钥；所有片段先校验/解码成功后才写 timeline 与音频。
  · 输出 44.1kHz 立体声 16-bit PCM WAV；裁首尾静音（-40dB、20ms/5ms）与 10ms 淡入淡出口径与
    v2.21 验证样片一致，逐句 volume_db 增益后峰值超 0.97 自动压回，整轨峰值上限 0.99。

用法:
  python build_voice.py --project <proj> --emotion-spec <proj>/narration_spec.json
  python build_voice.py --project <proj> --emotion-spec spec.json --clips-dir audio/voice_clips --out audio/narration.wav
  python build_voice.py --project <proj> --emotion-spec spec.json --gap-ms 520 --lead-in-ms 250 --tail-ms 550
"""
import argparse
import array
import json
import math
import os
import shutil
import subprocess
import sys
import wave

SKILL = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SCRIPTS = os.path.join(SKILL, "scripts")
sys.path.insert(0, SCRIPTS)
from build_captions import write_js

VERSION = "2.22"
SR = 44100
CHANNELS = 2


def find_ffmpeg():
    env = os.environ.get("FFMPEG_PATH", "")
    if env and os.path.isfile(env):
        return env
    return shutil.which("ffmpeg")


def _decode_clip(path):
    """解码任意音频为 44.1k 立体声 16-bit 交错数组；优先 ffmpeg，WAV 可回退标准库。"""
    if not os.path.isfile(path):
        raise FileNotFoundError("缺少旁白片段: %s" % path)
    ff = find_ffmpeg()
    if ff:
        r = subprocess.run([ff, "-v", "error", "-i", path, "-ar", str(SR), "-ac", str(CHANNELS),
                            "-f", "s16le", "-"], capture_output=True)
        if r.returncode != 0:
            msg = r.stderr.decode("utf-8", "replace").strip()[-300:]
            raise RuntimeError("片段解码失败 %s: %s" % (os.path.basename(path), msg))
        if not r.stdout:
            raise RuntimeError("片段为空: %s" % os.path.basename(path))
        vals = array.array("h")
        vals.frombytes(r.stdout)
        if sys.byteorder == "big":
            vals.byteswap()
        return vals
    try:
        with wave.open(path, "rb") as w:
            if w.getnchannels() != CHANNELS or w.getsampwidth() != 2 or w.getframerate() != SR:
                raise RuntimeError("无 ffmpeg 时要求 44.1k/16-bit/立体声 WAV: %s" % os.path.basename(path))
            raw = w.readframes(w.getnframes())
    except wave.Error as e:
        raise RuntimeError("无法解码片段 %s（请安装 ffmpeg）: %s" % (os.path.basename(path), e))
    vals = array.array("h")
    vals.frombytes(raw)
    if sys.byteorder == "big":
        vals.byteswap()
    if not vals:
        raise RuntimeError("片段为空: %s" % os.path.basename(path))
    return vals


def active_bounds(vals, sr=SR, thr_db=-40.0):
    """返回首尾有效语音的帧索引（20ms 窗 / 5ms 移，RMS < -40dB 视为静音）。"""
    n_frames = len(vals) // CHANNELS
    win = int(0.02 * sr)
    hop = int(0.005 * sr)
    if n_frames <= win:
        return 0, n_frames
    pref = [0.0] * (n_frames + 1)
    acc = 0.0
    for f in range(n_frames):
        l = vals[2 * f] / 32768.0
        r = vals[2 * f + 1] / 32768.0
        acc += l * l + r * r
        pref[f + 1] = acc
    active = []
    for i in range(0, n_frames - win + 1, hop):
        energy = pref[i + win] - pref[i]
        rms = math.sqrt(energy / (2.0 * win))
        db = 20.0 * math.log10(rms + 1e-9)
        if db > thr_db:
            active.append(i)
    if not active:
        return 0, n_frames
    s = max(0, active[0] - int(0.02 * sr))
    e = min(n_frames, active[-1] + win + int(0.05 * sr))
    return s, e


def process_clip(vals, volume_db=0.0, sr=SR):
    """裁首尾静音、应用逐句增益与 10ms 淡入淡出；返回 (array('h'), 报告行)。"""
    n_frames_raw = len(vals) // CHANNELS
    s, e = active_bounds(vals)
    seg = vals[s * CHANNELS:e * CHANNELS]
    n_frames = len(seg) // CHANNELS
    if n_frames <= 0:
        raise RuntimeError("片段裁静音后为空")
    gain = 10.0 ** (float(volume_db) / 20.0)
    raw_peak = max((abs(v) for v in seg), default=0) / 32768.0
    norm = gain
    if raw_peak * gain > 0.97:
        norm = 0.97 / raw_peak if raw_peak > 0 else 0.0
    fade = max(1, int(0.010 * sr))
    out = array.array("h")
    out.extend([0] * (n_frames * CHANNELS))
    for f in range(n_frames):
        env = 1.0
        if f < fade:
            env *= f / float(fade)
        if f >= n_frames - fade:
            env *= max(0.0, (n_frames - 1 - f) / float(fade))
        for c in range(CHANNELS):
            v = seg[f * CHANNELS + c] / 32768.0 * norm * env
            v = max(-1.0, min(1.0, v))
            out[f * CHANNELS + c] = int(round(v * 32767.0))
    peak_after = max((abs(v) for v in out), default=0) / 32768.0
    row = {
        "raw_duration_s": round(n_frames_raw / float(sr), 2),
        "trim_lead_s": round(s / float(sr), 2),
        "trim_tail_s": round((n_frames_raw - e) / float(sr), 2),
        "out_duration_s": round(n_frames / float(sr), 3),
        "gain_db": round(float(volume_db), 2),
        "peak_after": round(peak_after, 3),
    }
    return out, row


def mix_narration(placed, total_frames):
    """placed: [(start_frame, array('h'))]；按采样点叠加并做 0.99 全局峰值保护。"""
    buf = array.array("h", [0]) * (total_frames * CHANNELS)
    for start_frame, clip in placed:
        off = int(start_frame) * CHANNELS
        limit = min(len(clip), len(buf) - off)
        if limit <= 0:
            continue
        for i in range(limit):
            nv = buf[off + i] + clip[i]
            buf[off + i] = 32767 if nv > 32767 else (-32768 if nv < -32768 else nv)
    peak = max((abs(v) for v in buf), default=0) / 32768.0
    if peak > 0.99:
        scale = 0.99 / peak
        for i in range(len(buf)):
            buf[i] = int(round(buf[i] * scale))
        peak = max((abs(v) for v in buf), default=0) / 32768.0
    return buf, round(peak, 3)


def write_wav_stereo16(path, vals, sr=SR):
    os.makedirs(os.path.dirname(os.path.abspath(path)), exist_ok=True)
    if sys.byteorder == "big":
        vals = array.array("h", vals)
        vals.byteswap()
    with wave.open(path, "wb") as w:
        w.setnchannels(CHANNELS)
        w.setsampwidth(2)
        w.setframerate(sr)
        w.writeframes(vals.tobytes())


def _safe_ref(path, base):
    try:
        rel = os.path.relpath(os.path.abspath(path), os.path.abspath(base))
        if not rel.startswith(".."):
            return rel.replace("\\", "/")
    except Exception:
        pass
    return os.path.basename(path)


def _safe_dir_ref(path):
    if os.path.isabs(path):
        return os.path.basename(os.path.normpath(path))
    return path.replace("\\", "/")


def build(project_dir, spec_path, timeline_path=None, clips_dir=None, out_path=None,
          report_path=None, gap_ms=None, lead_in_ms=None, tail_ms=None):
    project_dir = os.path.abspath(project_dir)
    spec_path = os.path.abspath(spec_path)
    spec = json.load(open(spec_path, encoding="utf-8"))
    timeline_path = os.path.abspath(timeline_path or os.path.join(project_dir, "timeline.json"))
    timeline = json.load(open(timeline_path, encoding="utf-8"))
    out_path = os.path.abspath(out_path or os.path.join(project_dir, "audio", "narration.wav"))
    report_path = os.path.abspath(report_path or os.path.join(project_dir, "audio", "voice_report.json"))

    if clips_dir is None:
        clips_dir = spec.get("clips_dir") or "audio/voice_clips"
    if not os.path.isabs(clips_dir):
        clips_dir = os.path.join(os.path.dirname(spec_path), clips_dir)
    clips_dir = os.path.abspath(clips_dir)

    raw_cues = timeline.get("cues")
    if isinstance(raw_cues, dict):
        items = list(raw_cues.values())
    elif isinstance(raw_cues, list):
        items = list(raw_cues)
    else:
        raise ValueError("timeline.cues 为空或格式错误")
    if not items:
        raise ValueError("timeline.cues 为空")
    items.sort(key=lambda c: float(c.get("start", 0.0)))
    spec_cues = spec.get("cues")
    if not isinstance(spec_cues, list) or not spec_cues:
        raise ValueError("narration_spec.json 缺少 cues 列表")
    spec_map = {}
    for sc in spec_cues:
        cid = str(sc.get("id", ""))
        if not cid:
            raise ValueError("narration_spec.json 存在缺少 id 的 cue")
        if cid in spec_map:
            raise ValueError("narration_spec.json 存在重复 cue id: %s" % cid)
        spec_map[cid] = sc
    tl_ids = [str(c.get("id", "")) for c in items]
    if len(set(tl_ids)) != len(tl_ids):
        raise ValueError("timeline.cues 存在重复 id")
    if set(tl_ids) != set(spec_map.keys()):
        missing = [i for i in tl_ids if i not in spec_map]
        extra = [i for i in spec_map if i not in tl_ids]
        raise ValueError("timeline 与 narration_spec cue 不一致：spec 缺少 %r，timeline 缺少 %r" % (missing, extra))

    # 先全部解码/处理，任何片段缺失或失败都不写输出文件
    processed = []
    for cue in items:
        cid = str(cue["id"])
        sc = spec_map[cid]
        clip_name = sc.get("clip") or (cid + ".wav")
        clip_path = clip_name if os.path.isabs(clip_name) else os.path.join(clips_dir, clip_name)
        vals = _decode_clip(clip_path)
        volume_db = float(sc.get("volume_db", 0.0))
        pcm, row = process_clip(vals, volume_db=volume_db)
        processed.append({"cue": cue, "spec": sc, "pcm": pcm, "row": row})

    fixed_gap = gap_ms if gap_ms is not None else (spec.get("gap_ms") if spec.get("gap_ms") is not None else None)
    gap_policy = "fixed_gap_ms" if fixed_gap is not None else "per_cue_pause_after_ms"
    lead_ms = int(lead_in_ms if lead_in_ms is not None else spec.get("lead_in_ms", 250))
    tail_ms = int(tail_ms if tail_ms is not None else spec.get("tail_ms", 550))
    if lead_ms < 0 or tail_ms < 0:
        raise ValueError("lead_in_ms / tail_ms 不能为负")

    cursor = round(lead_ms / 1000.0, 3)
    placed = []
    rows = []
    for idx, item in enumerate(processed):
        cue, sc, pcm, row = item["cue"], item["spec"], item["pcm"], item["row"]
        dur = len(pcm) / float(CHANNELS * SR)
        start = round(cursor, 2)
        end = round(start + dur, 2)
        if end <= start:
            end = round(start + 0.01, 2)
        cue["start"] = start
        cue["end"] = end
        gap_after = int(sc.get("pause_after_ms", 480)) if fixed_gap is None else int(fixed_gap)
        gap_after = max(0, gap_after)
        clip_name = sc.get("clip") or (str(cue["id"]) + ".wav")
        row.update({"id": str(cue["id"]), "start": start, "end": end,
                    "pause_after_ms": gap_after, "clip": os.path.basename(clip_name)})
        rows.append(row)
        placed.append((int(round(start * SR)), pcm))
        cursor = round(end + gap_after / 1000.0, 3)

    last_end = rows[-1]["end"] if rows else 0.0
    total = round(last_end + tail_ms / 1000.0, 2)
    timeline["total"] = total
    total_frames = max(1, int(round(total * SR)))
    mixed, peak = mix_narration(placed, total_frames)

    # 全部处理完成后再落盘
    os.makedirs(os.path.dirname(timeline_path), exist_ok=True)
    json.dump(timeline, open(timeline_path, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    write_js(timeline, os.path.join(os.path.dirname(timeline_path), "timeline.js"), "TIMELINE")
    write_wav_stereo16(out_path, mixed)
    report = {
        "version": VERSION,
        "timeline": _safe_ref(timeline_path, project_dir),
        "narration": _safe_ref(out_path, project_dir),
        "sample_rate": SR,
        "channels": CHANNELS,
        "gap_policy": gap_policy,
        "lead_in_ms": lead_ms,
        "tail_ms": tail_ms,
        "total_s": total,
        "peak": peak,
        "cues": rows,
    }
    os.makedirs(os.path.dirname(report_path), exist_ok=True)
    json.dump(report, open(report_path, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    return report, timeline, out_path, timeline_path, report_path


def main():
    ap = argparse.ArgumentParser(description="v2.22 可选情感旁白装配（显式 --emotion-spec 才启用）")
    ap.add_argument("--project", default="", help="项目目录（缺省取 timeline 或 spec 所在目录）")
    ap.add_argument("--emotion-spec", required=True, help="narration_spec.json 路径（显式启用开关）")
    ap.add_argument("--timeline", default="", help="可选：timeline.json 路径（默认 <project>/timeline.json）")
    ap.add_argument("--clips-dir", default="", help="可选：覆盖 spec.clips_dir（相对 spec 目录或绝对路径）")
    ap.add_argument("--out", default="", help="旁白输出 WAV（默认 <project>/audio/narration.wav）")
    ap.add_argument("--report", default="", help="装配报告 JSON（默认 <project>/audio/voice_report.json）")
    ap.add_argument("--gap-ms", type=int, default=None, help="可选：固定句后留白 ms（覆盖逐句 pause_after_ms）")
    ap.add_argument("--lead-in-ms", type=int, default=None, help="可选：开头留白 ms（默认取 spec 或 250）")
    ap.add_argument("--tail-ms", type=int, default=None, help="可选：结尾留白 ms（默认取 spec 或 550）")
    a = ap.parse_args()
    try:
        spec_path = os.path.abspath(a.emotion_spec)
        project = a.project or (os.path.dirname(os.path.abspath(a.timeline)) if a.timeline else os.path.dirname(spec_path))
        report, timeline, out_path, timeline_path, report_path = build(
            project_dir=project, spec_path=spec_path,
            timeline_path=a.timeline or None, clips_dir=a.clips_dir or None,
            out_path=a.out or None, report_path=a.report or None,
            gap_ms=a.gap_ms, lead_in_ms=a.lead_in_ms, tail_ms=a.tail_ms)
        print("VOICE BUILT cues=%d total=%.2fs gap_policy=%s peak=%.3f -> %s / %s" % (
            len(report["cues"]), report["total_s"], report["gap_policy"], report["peak"],
            os.path.basename(timeline_path), os.path.basename(out_path)))
        for row in report["cues"]:
            print("  %-4s %.2f-%.2f (out %.2fs, trim %.2f/%.2fs) %+.1f dB pause=%dms" % (
                row["id"], row["start"], row["end"], row["out_duration_s"],
                row["trim_lead_s"], row["trim_tail_s"], row["gain_db"], row["pause_after_ms"]))
        return 0
    except Exception as e:
        print("错误: %s" % e, file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())