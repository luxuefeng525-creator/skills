# -*- coding: utf-8 -*-
"""v2.22 情感旁白规格与声学自检（只读生成建议，不改默认出片链路）。

能力：
  1) 基于 timeline.json + assets/voice-emotion-presets.json 生成逐句情感/韵律规格
     （role / preset / rate / pitch / volume_db / pause_after_ms / intra_pause_ms），
     只读 timeline，不调用 TTS、不联网、不写死密钥、不改变默认 timeline 输出。
  2) --check 对已装配旁白 WAV 做声学自检：F0 起伏、语速、句内/句间停顿、RMS 动态，
     输出 JSON / Markdown 摘要；可用 --compare 对比参考报告或参考音频。

用法:
  python voice_emotion.py --list-presets [--json]
  python voice_emotion.py --timeline <proj>/timeline.json --out <proj>/narration_spec.json [--md narration_spec.md] [--clips-dir audio/voice_clips] [--preset auto|question-hook|疑问钩子|...]
  python voice_emotion.py --check --audio <proj>/audio/narration.wav --timeline <proj>/timeline.json [--spec narration_spec.json] [--out acoustic_report.json] [--md acoustic_report.md] [--compare baseline.json|baseline.wav] [--compare-timeline baseline_timeline.json] [--json]

退出码：0 成功；1 输入/分析错误；2 argparse 参数错误。
"""
import argparse
import array
import json
import math
import os
import re
import shutil
import subprocess
import sys
import wave

try:  # numpy 可选：有则走 FFT-YIN（更快、与 v2.21 口径一致），无则用纯标准库回退
    import numpy as np
except Exception:  # pragma: no cover - 取决于宿主环境
    np = None

SKILL = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
ASSETS = os.path.join(SKILL, "assets")
PRESETS_FILE = os.path.join(ASSETS, "voice-emotion-presets.json")
VERSION = "2.22"
SR = 16000
PUNCT_RE = re.compile(r"[，。？！、；：,!?.;:\s]")
QUESTION_WORDS = ("？", "?", "为什么", "怎么", "难道", "吗")


def find_ffmpeg():
    env = os.environ.get("FFMPEG_PATH", "")
    if env and os.path.isfile(env):
        return env
    return shutil.which("ffmpeg")


def load_presets(path=None):
    """读取 5 类情感预设，返回按文件顺序排列的列表；校验必填字段。"""
    src = path or PRESETS_FILE
    data = json.load(open(src, encoding="utf-8"))
    presets = data.get("presets")
    if not isinstance(presets, list) or not presets:
        raise ValueError("情感预设文件缺少 presets 列表: %s" % src)
    seen = set()
    required = ("id", "name", "role", "desc", "emotion", "rate", "pitch_st",
                "volume_db", "pause_after_ms", "intra_pause_ms", "pause_note")
    for p in presets:
        if not isinstance(p, dict):
            raise ValueError("情感预设项必须为对象: %r" % (p,))
        for k in required:
            if k not in p:
                raise ValueError("情感预设 %r 缺少字段 %s" % (p.get("id"), k))
        pid = str(p["id"])
        if pid in seen:
            raise ValueError("情感预设 id 重复: %s" % pid)
        seen.add(pid)
    return presets


def preset_maps(presets=None):
    presets = presets if presets is not None else load_presets()
    by_id = {str(p["id"]): p for p in presets}
    return presets, by_id


def resolve_preset_id(value, presets=None):
    """把预设 id / 中文名解析成 id；auto/空返回 None；未知返回 None。"""
    if value is None:
        return None
    s = str(value).strip()
    if not s or s.lower() in ("auto", "none", "default"):
        return None
    presets, by_id = preset_maps(presets)
    if s in by_id:
        return s
    if s.lower() in by_id:
        return s.lower()
    for p in presets:
        if s == str(p["name"]) or s.casefold() == str(p["name"]).casefold():
            return str(p["id"])
    return None


def plain_text(text):
    return str(text or "").replace("[[", "").replace("]]", "")


def format_pitch(pitch_st):
    return "%+.2fst" % float(pitch_st)


def _cue_items(timeline):
    cues = timeline.get("cues")
    if isinstance(cues, dict):
        items = list(cues.values())
    elif isinstance(cues, list):
        items = list(cues)
    else:
        items = []
    items.sort(key=lambda c: float(c.get("start", 0.0)))
    return items


def pick_preset_id(cue, idx, total, text, presets=None, override="", warnings=None):
    """确定性预设选择：显式 cue.emotion_preset > CLI --preset > 关键词/位置启发式。"""
    presets, by_id = preset_maps(presets)
    for key in ("emotion_preset", "voice_preset"):
        val = cue.get(key)
        if val:
            rid = resolve_preset_id(val, presets)
            if rid:
                return rid
            if warnings is not None:
                warnings.append("未知情感预设 %r（%s），已回退关键词自动匹配" % (val, cue.get("id", "?")))
            break
    if override and str(override).strip().lower() not in ("auto", "none", "default"):
        rid = resolve_preset_id(override, presets)
        if rid:
            return rid
        raise ValueError("未知情感预设: %r；可选: %s" % (override, ", ".join(p["id"] for p in presets)))

    # 关键词/位置启发式：钩子疑问 -> 最后一句收尾 -> 痛点 -> 首句钩子 -> 转折 -> 数据 -> 收尾词 -> 交替
    if any(k in text for k in QUESTION_WORDS):
        return "question-hook"
    if idx == total - 1:
        return "warm-close"
    pain_kw = by_id.get("pain-low", {}).get("keywords", [])
    if any(k and k in text for k in pain_kw):
        return "pain-low"
    if idx == 0:
        return "question-hook"
    turn_kw = by_id.get("turn-bright", {}).get("keywords", [])
    if any(k and k in text for k in turn_kw):
        return "turn-bright"
    data_kw = by_id.get("data-steady", {}).get("keywords", [])
    if any(k and k in text for k in data_kw):
        return "data-steady"
    close_kw = by_id.get("warm-close", {}).get("keywords", [])
    if any(k and k in text for k in close_kw):
        return "warm-close"
    return "turn-bright" if idx % 2 == 1 else "data-steady"


def generate_spec(timeline, presets=None, clips_dir="audio/voice_clips", lead_in_ms=250,
                  tail_ms=550, preset_override="", gap_ms=None, timeline_ref="timeline.json",
                  warnings_out=None):
    """根据 timeline 生成可选 narration_spec.json 结构；不修改 timeline 输入。"""
    presets, by_id = preset_maps(presets)
    items = _cue_items(timeline)
    if not items:
        raise ValueError("timeline.cues 为空，无法生成情感旁白规格")
    warnings = []
    cues = []
    for idx, cue in enumerate(items):
        cid = str(cue.get("id") or "N%02d" % (idx + 1))
        text = plain_text(cue.get("text", ""))
        pid = pick_preset_id(cue, idx, len(items), text, presets, preset_override, warnings)
        p = by_id[pid]
        pause_after = int(round(float(gap_ms))) if gap_ms is not None else int(p["pause_after_ms"])
        row = {
            "id": cid,
            "role": str(cue.get("role") or p["role"]),
            "preset": pid,
            "preset_name": str(p["name"]),
            "emotion": str(cue.get("emotion") or p["emotion"]),
            "text": text,
            "rate": round(float(p["rate"]), 2),
            "pitch": format_pitch(p["pitch_st"]),
            "pitch_st": round(float(p["pitch_st"]), 2),
            "volume_db": round(float(p["volume_db"]), 2),
            "pause_after_ms": pause_after,
            "intra_pause_ms": int(p["intra_pause_ms"]),
            "pause_note": str(p["pause_note"]),
            "clip": cid + ".wav",
        }
        cues.append(row)
    spec = {
        "version": VERSION,
        "note": "情感旁白规格建议：rate/pitch/volume_db/pause 为逐句导演目标；需外部合成 clips 后用 build_voice.py 装配，本脚本不调用 TTS，不读取 voice_pack。",
        "timeline": timeline_ref,
        "clips_dir": clips_dir,
        "gap_policy": "fixed_gap_ms" if gap_ms is not None else "per_cue_pause_after_ms",
        "lead_in_ms": int(lead_in_ms),
        "tail_ms": int(tail_ms),
        "cues": cues,
    }
    if gap_ms is not None:
        spec["gap_ms"] = int(round(float(gap_ms)))
    if warnings:
        spec["warnings"] = warnings
    if warnings_out is not None:
        warnings_out.extend(warnings)
    return spec


def spec_to_md(spec):
    lines = [
        "# 情感旁白规格（v%s）" % spec.get("version", VERSION),
        "",
        "- 说明：%s" % spec.get("note", ""),
        "- 片段目录：`%s`（相对规格文件目录解析）" % spec.get("clips_dir", "audio/voice_clips"),
        "- 节奏：%s；开头留白 %s ms；结尾留白 %s ms" % (
            spec.get("gap_policy", "per_cue_pause_after_ms"), spec.get("lead_in_ms", 250), spec.get("tail_ms", 550)),
        "",
        "| 句 | 角色 | 预设 | 情绪 | rate | pitch | volume | 句后 pause | 句内建议 pause | 文案 |",
        "|---|---|---|---|---|---|---|---|---|---|",
    ]
    for c in spec.get("cues", []):
        lines.append("| %s | %s | %s（%s） | %s | %.2f | %s | %+.1f dB | %d ms | %d ms | %s |" % (
            c["id"], c.get("role", ""), c.get("preset_name", ""), c.get("preset", ""), c.get("emotion", ""),
            float(c.get("rate", 1.0)), c.get("pitch", "+0.00st"), float(c.get("volume_db", 0.0)),
            int(c.get("pause_after_ms", 0)), int(c.get("intra_pause_ms", 0)), c.get("text", "")))
    lines.append("")
    lines.append("> 预设只给建议参数，实际 F0/停顿/响度以合成后的波形与 `voice_emotion.py --check` 实测为准。")
    return "\n".join(lines) + "\n"


# ---------------------------------------------------------------------------
# 声学自检：加载、有效段、停顿、F0、RMS
# ---------------------------------------------------------------------------
def _read_wav_mono_fallback(path, sr=SR):
    with wave.open(path, "rb") as w:
        nch, sw, orig_sr, nframes = w.getnchannels(), w.getsampwidth(), w.getframerate(), w.getnframes()
        raw = w.readframes(nframes)
    if sw != 2:
        raise RuntimeError("无 ffmpeg 时仅支持 16-bit PCM WAV: %s（%d-bit）" % (os.path.basename(path), sw * 8))
    vals = array.array("h")
    vals.frombytes(raw)
    if sys.byteorder == "big":
        vals.byteswap()
    if nch <= 0:
        raise RuntimeError("非法声道数: %s" % nch)
    mono = []
    for i in range(nframes):
        base = i * nch
        mono.append(sum(vals[base + c] for c in range(nch)) / (nch * 32768.0))
    if orig_sr == sr:
        return mono
    if not mono:
        return mono
    step = orig_sr / float(sr)
    n_out = max(1, int(len(mono) / step))
    return [mono[min(len(mono) - 1, int(i * step))] for i in range(n_out)]


def load_mono(path, sr=SR):
    if not os.path.isfile(path):
        raise FileNotFoundError("音频文件不存在: %s" % path)
    ff = find_ffmpeg()
    if ff:
        r = subprocess.run([ff, "-v", "error", "-i", path, "-ac", "1", "-ar", str(sr),
                            "-f", "s16le", "-"], capture_output=True)
        if r.returncode == 0 and r.stdout:
            if np is not None:
                return np.frombuffer(r.stdout, dtype=np.int16).astype(np.float64) / 32768.0
            vals = array.array("h")
            vals.frombytes(r.stdout)
            if sys.byteorder == "big":
                vals.byteswap()
            return [v / 32768.0 for v in vals]
    try:
        return _read_wav_mono_fallback(path, sr=sr)
    except wave.Error as e:
        raise RuntimeError("无法解码音频 %s（请安装 ffmpeg）: %s" % (os.path.basename(path), e))


def _char_count(text):
    return len(PUNCT_RE.sub("", plain_text(text)))


def _pct(vals, p):
    if not vals:
        return None
    s = sorted(vals)
    if len(s) == 1:
        return s[0]
    k = (len(s) - 1) * p / 100.0
    f = int(math.floor(k))
    c = int(math.ceil(k))
    if f == c:
        return s[f]
    return s[f] * (c - k) + s[c] * (k - f)


def _std(vals):
    if not vals:
        return 0.0
    m = sum(vals) / len(vals)
    return math.sqrt(sum((v - m) ** 2 for v in vals) / len(vals))


def _active_bounds_np(x, sr=SR, thr_db=-38.0):
    win = int(0.02 * sr)
    hop = int(0.005 * sr)
    if len(x) < win:
        return 0, len(x)
    db = []
    for i in range(0, max(1, len(x) - win + 1), hop):
        fr = x[i:i + win]
        db.append(20 * math.log10(math.sqrt(float(np.mean(fr * fr))) + 1e-9))
    db = np.array(db)
    idx = np.where(db > thr_db)[0]
    if len(idx) == 0:
        return 0, len(x)
    s = max(0, int(idx[0]) * hop - int(0.02 * sr))
    e = min(len(x), int(idx[-1]) * hop + win + int(0.04 * sr))
    return s, e


def _active_bounds_py(x, sr=SR, thr_db=-38.0):
    win = int(0.02 * sr)
    hop = int(0.005 * sr)
    if len(x) < win:
        return 0, len(x)
    db = []
    for i in range(0, max(1, len(x) - win + 1), hop):
        fr = x[i:i + win]
        rms = math.sqrt(sum(v * v for v in fr) / max(1, len(fr)))
        db.append(20 * math.log10(rms + 1e-9))
    idx = [i for i, v in enumerate(db) if v > thr_db]
    if not idx:
        return 0, len(x)
    s = max(0, idx[0] * hop - int(0.02 * sr))
    e = min(len(x), idx[-1] * hop + win + int(0.04 * sr))
    return s, e


def _internal_pauses_np(x, sr=SR, thr_db=-36.0, min_pause=0.14):
    win = int(0.02 * sr)
    hop = int(0.01 * sr)
    db = []
    for i in range(0, max(1, len(x) - win + 1), hop):
        fr = x[i:i + win]
        db.append(20 * math.log10(math.sqrt(float(np.mean(fr * fr))) + 1e-9))
    quiet = np.array(db) < thr_db
    hop_s = hop / float(sr)
    pauses = []
    i, n = 0, len(quiet)
    while i < n:
        if quiet[i]:
            j = i
            while j < n and quiet[j]:
                j += 1
            dur = (j - i) * hop_s
            if dur >= min_pause and i > 0 and j < n:
                pauses.append(round(dur, 2))
            i = j
        else:
            i += 1
    return pauses


def _internal_pauses_py(x, sr=SR, thr_db=-36.0, min_pause=0.14):
    win = int(0.02 * sr)
    hop = int(0.01 * sr)
    db = []
    for i in range(0, max(1, len(x) - win + 1), hop):
        fr = x[i:i + win]
        rms = math.sqrt(sum(v * v for v in fr) / max(1, len(fr)))
        db.append(20 * math.log10(rms + 1e-9))
    quiet = [v < thr_db for v in db]
    hop_s = hop / float(sr)
    pauses = []
    i, n = 0, len(quiet)
    while i < n:
        if quiet[i]:
            j = i
            while j < n and quiet[j]:
                j += 1
            dur = (j - i) * hop_s
            if dur >= min_pause and i > 0 and j < n:
                pauses.append(round(dur, 2))
            i = j
        else:
            i += 1
    return pauses


def _yin_f0_np(x, sr=SR, fmin=75.0, fmax=420.0):
    win = int(0.045 * sr)
    hop = int(0.01 * sr)
    lo = int(sr / fmax)
    hi = int(sr / fmin)
    f0s = []
    for i in range(0, max(1, len(x) - win + 1), hop):
        fr = x[i:i + win]
        if np.sqrt(np.mean(fr * fr)) < 0.012:
            continue
        fr = fr - fr.mean()
        n = len(fr)
        size = 1
        while size < 2 * n:
            size *= 2
        F = np.fft.rfft(fr, size)
        ac = np.fft.irfft(F * np.conj(F), size)[:n]
        sq = np.cumsum(fr * fr)
        d = np.zeros(hi + 1)
        for tau in range(1, hi + 1):
            d[tau] = sq[n - tau - 1] + (sq[n - 1] - sq[tau - 1]) - 2 * ac[tau]
        cm = np.ones(hi + 1)
        run = 0.0
        for tau in range(1, hi + 1):
            run += d[tau]
            cm[tau] = d[tau] * tau / run if run > 0 else 1.0
        seg = cm[lo:hi + 1]
        tau = None
        for k in range(len(seg)):
            if (seg[k] < 0.15 and lo + k + 1 <= hi and seg[k] <= seg[max(0, k - 1)]
                    and seg[k] <= seg[min(len(seg) - 1, k + 1)]):
                tau = lo + k
                break
        if tau is None:
            tau = lo + int(np.argmin(seg))
        if cm[tau] > 0.35:
            continue
        if lo < tau < hi:
            a, b, c = cm[tau - 1], cm[tau], cm[tau + 1]
            den = a - 2 * b + c
            delta = 0.5 * (a - c) / den if abs(den) > 1e-9 else 0.0
        else:
            delta = 0.0
        f0s.append(float(sr / (tau + delta)))
    if f0s:
        med = _pct(f0s, 50)
        f0s = [v for v in f0s if med * 0.55 < v < med * 1.85]
    return f0s


def _yin_f0_py(x, sr=SR, fmin=75.0, fmax=420.0):
    """纯标准库回退（8k 降采样、15ms 帧移），用于无 numpy 宿主，口径近似。"""
    y = x[::2]
    sr2 = sr / 2.0
    win = int(0.04 * sr2)
    hop = int(0.015 * sr2)
    lo = int(sr2 / fmax)
    hi = int(sr2 / fmin)
    if len(y) < win:
        return []
    f0s = []
    for i in range(0, len(y) - win + 1, hop):
        fr = y[i:i + win]
        rms = math.sqrt(sum(v * v for v in fr) / len(fr))
        if rms < 0.012:
            continue
        m = sum(fr) / len(fr)
        fr = [v - m for v in fr]
        d = [0.0] * (hi + 1)
        for tau in range(1, hi + 1):
            s = 0.0
            for j in range(len(fr) - tau):
                diff = fr[j] - fr[j + tau]
                s += diff * diff
            d[tau] = s
        cm = [1.0] * (hi + 1)
        run = 0.0
        for tau in range(1, hi + 1):
            run += d[tau]
            cm[tau] = d[tau] * tau / run if run > 0 else 1.0
        tau = None
        for t in range(lo, hi + 1):
            if cm[t] < 0.15 and t + 1 <= hi and cm[t] <= cm[max(lo, t - 1)] and cm[t] <= cm[min(hi, t + 1)]:
                tau = t
                break
        if tau is None:
            tau = lo + min(range(hi - lo + 1), key=lambda k: cm[lo + k])
        if cm[tau] > 0.35:
            continue
        if lo < tau < hi:
            a, b, c = cm[tau - 1], cm[tau], cm[tau + 1]
            den = a - 2 * b + c
            delta = 0.5 * (a - c) / den if abs(den) > 1e-9 else 0.0
        else:
            delta = 0.0
        f0s.append(float(sr2 / (tau + delta)))
    if f0s:
        med = _pct(f0s, 50)
        f0s = [v for v in f0s if med * 0.55 < v < med * 1.85]
    return f0s


def _rms_db_np(seg):
    win = int(0.02 * SR)
    hop = int(0.01 * SR)
    vals = []
    for i in range(0, max(1, len(seg) - win + 1), hop):
        fr = seg[i:i + win]
        vals.append(20 * math.log10(math.sqrt(float(np.mean(fr * fr))) + 1e-9))
    arr = np.array(vals)
    active = arr[arr > -38] if np.any(arr > -38) else arr
    if len(active) == 0:
        return 0.0, 0.0
    return round(float(np.std(active)), 2), round(float(np.percentile(active, 90) - np.percentile(active, 10)), 2)


def _rms_db_py(seg):
    win = int(0.02 * SR)
    hop = int(0.01 * SR)
    vals = []
    for i in range(0, max(1, len(seg) - win + 1), hop):
        fr = seg[i:i + win]
        rms = math.sqrt(sum(v * v for v in fr) / max(1, len(fr)))
        vals.append(20 * math.log10(rms + 1e-9))
    active = [v for v in vals if v > -38] or vals
    if not active:
        return 0.0, 0.0
    p90 = _pct(active, 90)
    p10 = _pct(active, 10)
    return round(_std(active), 2), round(p90 - p10, 2)


def measure_segment(seg, text, slot_s=None):
    """测量一段音频（尽量为单句切片）：F0 起伏、语速、句内停顿、RMS 动态。"""
    empty = {
        "slot_s": round(float(slot_s), 2) if slot_s is not None else 0.0,
        "active_s": 0.0, "chars": _char_count(text), "chars_per_s": None,
        "f0_frames": 0, "f0_median_hz": None, "f0_std_hz": None, "f0_std_st": None,
        "f0_p5_p95_st": None, "f0_range_st": None,
        "rms_db_std": 0.0, "rms_db_range": 0.0,
        "internal_pauses_s": [], "internal_pause_total_s": 0.0,
    }
    if len(seg) == 0:
        return empty
    if np is not None and not isinstance(seg, np.ndarray):
        seg = np.asarray(seg, dtype=np.float64)
    use_np = np is not None
    if use_np:
        s, e = _active_bounds_np(seg)
        active = seg[s:e]
        if len(active) == 0:
            return empty
        f0 = _yin_f0_np(active)
        pauses = _internal_pauses_np(active)
        rms_std, rms_range = _rms_db_np(active)
    else:
        s, e = _active_bounds_py(seg)
        active = seg[s:e]
        if len(active) == 0:
            return empty
        f0 = _yin_f0_py(active)
        pauses = _internal_pauses_py(active)
        rms_std, rms_range = _rms_db_py(active)

    active_s = len(active) / float(SR)
    chars = _char_count(text)
    res = dict(empty)
    res["active_s"] = round(active_s, 2)
    res["chars"] = chars
    res["chars_per_s"] = round(chars / active_s, 2) if active_s > 0 else None
    res["f0_frames"] = len(f0)
    if f0:
        med = _pct(f0, 50)
        st = [12.0 * math.log(v / med, 2) for v in f0]
        res.update({
            "f0_median_hz": round(med, 1),
            "f0_std_hz": round(_std(f0), 1),
            "f0_std_st": round(_std(st), 2),
            "f0_p5_p95_st": [round(_pct(st, 5), 2), round(_pct(st, 95), 2)],
            "f0_range_st": round(_pct(st, 95) - _pct(st, 5), 2),
        })
    res["rms_db_std"] = rms_std
    res["rms_db_range"] = rms_range
    res["internal_pauses_s"] = pauses
    res["internal_pause_total_s"] = round(sum(pauses), 2)
    return res


def _mean(rows, key):
    vals = [float(r[key]) for r in rows if r.get(key) is not None]
    if not vals:
        return None
    return round(sum(vals) / len(vals), 2)


def summarize(rows, inter_pauses, duration_s):
    return {
        "duration_s": round(float(duration_s), 2),
        "f0_std_hz_mean": _mean(rows, "f0_std_hz"),
        "f0_median_hz_mean": _mean(rows, "f0_median_hz"),
        "f0_std_st_mean": _mean(rows, "f0_std_st"),
        "f0_range_st_mean": _mean(rows, "f0_range_st"),
        "chars_per_s_mean": _mean(rows, "chars_per_s"),
        "rms_db_std_mean": _mean(rows, "rms_db_std"),
        "rms_db_range_mean": _mean(rows, "rms_db_range"),
        "intra_pause_total_s_mean": _mean(rows, "internal_pause_total_s"),
        "intra_pause_count_mean": _mean(rows, "internal_pause_count"),
        "inter_cue_pause_s_mean": round(sum(inter_pauses) / len(inter_pauses), 2) if inter_pauses else None,
    }


COMPARE_FIELDS = (
    ("f0_std_hz_mean", "F0 标准差（Hz）"),
    ("f0_std_st_mean", "F0 标准差（半音）"),
    ("f0_range_st_mean", "5–95% 音域（半音）"),
    ("chars_per_s_mean", "语速（字/秒）"),
    ("rms_db_std_mean", "RMS 动态（dB）"),
    ("intra_pause_total_s_mean", "句内停顿合计（s）"),
    ("inter_cue_pause_s_mean", "句间停顿（s）"),
)


def compare_summaries(base, cur, baseline_source=""):
    metrics = []
    for key, label in COMPARE_FIELDS:
        b, c = base.get(key), cur.get(key)
        delta = pct = improved = None
        if b is not None and c is not None:
            delta = round(c - b, 2)
            pct = round((c - b) / b * 100.0, 1) if abs(b) > 1e-12 else None
            improved = bool(c > b + 1e-9)
        metrics.append({"metric": key, "label": label, "baseline": b, "current": c,
                        "delta": delta, "delta_pct": pct, "improved": improved})
    gate = {
        "f0_std_hz_higher": bool(base.get("f0_std_hz_mean") is not None and cur.get("f0_std_hz_mean") is not None
                                 and cur["f0_std_hz_mean"] > base["f0_std_hz_mean"]),
        "inter_cue_pause_higher": bool(base.get("inter_cue_pause_s_mean") is not None
                                       and cur.get("inter_cue_pause_s_mean") is not None
                                       and cur["inter_cue_pause_s_mean"] > base["inter_cue_pause_s_mean"]),
    }
    gate["pass"] = gate["f0_std_hz_higher"] and gate["inter_cue_pause_higher"]
    return {"baseline_source": baseline_source, "metrics": metrics, "emotion_gate": gate}


def _plan_from_spec(spec_cue):
    if not spec_cue:
        return None
    keys = ("preset", "preset_name", "role", "emotion", "rate", "pitch", "pitch_st",
            "volume_db", "pause_after_ms", "intra_pause_ms", "pause_note")
    return {k: spec_cue[k] for k in keys if k in spec_cue}


def analyze_narration(audio_path, timeline=None, spec=None):
    """分析已装配旁白；timeline 提供逐句起止时间与文案，spec 提供逐句规划参数。"""
    x = load_mono(audio_path)
    duration = len(x) / float(SR)
    if timeline is not None:
        items = _cue_items(timeline)
    elif spec is not None and all("start" in c and "end" in c for c in spec.get("cues", [])):
        items = list(spec.get("cues", []))
    else:
        raise ValueError("声学自检需要 --timeline（逐句起止时间），或带 start/end 的 --spec")
    if not items:
        raise ValueError("timeline.cues 为空，无法做逐句声学自检")
    spec_map = {str(c.get("id")): c for c in (spec.get("cues", []) if spec else [])}
    rows = []
    for c in items:
        cid = str(c.get("id") or "")
        start = float(c["start"])
        end = float(c["end"])
        s = max(0, min(len(x), int(round(start * SR))))
        e = max(s, min(len(x), int(round(end * SR))))
        seg = x[s:e]
        text = plain_text(c.get("text", ""))
        m = measure_segment(seg, text, slot_s=max(0.0, end - start))
        row = {"id": cid, "start": round(start, 2), "end": round(end, 2), "text": text}
        plan = _plan_from_spec(spec_map.get(cid))
        if plan:
            row["plan"] = plan
        row.update(m)
        row["internal_pause_count"] = len(row.get("internal_pauses_s", []))
        rows.append(row)
    inter = []
    for i in range(len(items) - 1):
        gap = max(0.0, float(items[i + 1]["start"]) - float(items[i]["end"]))
        inter.append(round(gap, 2))
    summary = summarize(rows, inter, duration)
    return {
        "version": VERSION,
        "method": {
            "f0": "YIN 45ms/10ms, 75-420Hz, octave-jump filtered" if np is not None else "autocorrelation 40ms fallback, 75-420Hz",
            "pause": "RMS < -36dB, >=0.14s",
            "rms": "active frames > -38dB, 20ms/10ms",
            "rate": "non-punctuation chars / active seconds",
        },
        "audio": os.path.basename(audio_path),
        "duration_s": round(duration, 2),
        "cues": rows,
        "inter_cue_pauses": {"count": len(inter), "list_s": inter,
                             "mean_s": summary["inter_cue_pause_s_mean"]},
        "summary": summary,
    }


def load_comparison_source(path, timeline=None):
    """读取参考报告 JSON 或参考音频，返回 (summary, source_label)。"""
    if not os.path.isfile(path):
        raise FileNotFoundError("对照文件不存在: %s" % path)
    if path.lower().endswith(".json"):
        j = json.load(open(path, encoding="utf-8"))
        s = j.get("summary")
        if not isinstance(s, dict):
            raise ValueError("对照报告缺少 summary 字段: %s" % os.path.basename(path))
        return s, os.path.basename(path)
    rep = analyze_narration(path, timeline=timeline)
    return rep["summary"], os.path.basename(path)


def report_to_md(report):
    s = report["summary"]
    lines = [
        "# 情感旁白声学自检报告（v%s）" % report.get("version", VERSION),
        "",
        "- 音频：`%s`；总时长 %.2f s；逐句 %d 条" % (report.get("audio", ""), report.get("duration_s", 0.0), len(report.get("cues", []))),
        "- 口径：F0 = %s；停顿 = %s；RMS = %s；语速 = %s。" % (
            report["method"]["f0"], report["method"]["pause"], report["method"]["rms"], report["method"]["rate"]),
        "",
        "## 逐句指标",
        "",
        "| 句 | 时间段 | 预设 | 规划 rate/pitch/volume/pause | F0 中位/标准差（Hz） | 半音标准差 | 语速（字/s） | RMS 动态（dB） | 句内停顿（s） |",
        "|---|---|---|---|---|---|---|---|---|",
    ]
    for c in report.get("cues", []):
        p = c.get("plan") or {}
        plan_txt = ("%.2f / %s / %+.1f dB / %d ms" % (
            float(p.get("rate", 1.0)), p.get("pitch", "+0.00st"), float(p.get("volume_db", 0.0)),
            int(p.get("pause_after_ms", 0)))) if p else "—"
        preset = ("%s（%s）" % (p.get("preset_name", ""), p.get("preset", ""))) if p else "—"
        f0_txt = ("%s / %s" % (c.get("f0_median_hz"), c.get("f0_std_hz"))) if c.get("f0_std_hz") is not None else "—"
        pauses = "、".join("%.2f" % v for v in c.get("internal_pauses_s", [])) or "无"
        lines.append("| %s | %.2f–%.2f s | %s | %s | %s | %s | %s | %s（%s） | %s |" % (
            c.get("id", ""), c.get("start", 0.0), c.get("end", 0.0), preset, plan_txt, f0_txt,
            c.get("f0_std_st", "—"), c.get("chars_per_s", "—"), c.get("rms_db_std", "—"),
            c.get("rms_db_range", "—"), pauses))
    lines += ["", "## 汇总", "",
              "- F0 标准差（句均）：%s Hz；半音标准差：%s；5–95%% 音域：%s 半音。" % (
                  s.get("f0_std_hz_mean"), s.get("f0_std_st_mean"), s.get("f0_range_st_mean")),
              "- 语速（句均）：%s 字/s；RMS 动态：%s dB；句内停顿合计（句均）：%s s。" % (
                  s.get("chars_per_s_mean"), s.get("rms_db_std_mean"), s.get("intra_pause_total_s_mean")),
              "- 句间停顿：%s s（%s 处，明细 %s）。" % (
                  s.get("inter_cue_pause_s_mean"), report["inter_cue_pauses"]["count"],
                  report["inter_cue_pauses"]["list_s"] or "无")]
    comp = report.get("comparison")
    if comp:
        lines += ["", "## 对照摘要（vs %s）" % comp.get("baseline_source", "baseline"), "",
                  "| 指标 | 参考 | 当前 | 变化 | 变化% | 提高 |", "|---|---|---|---|---|---|"]
        for m in comp.get("metrics", []):
            lines.append("| %s | %s | %s | %s | %s | %s |" % (
                m["label"], m["baseline"], m["current"], m["delta"],
                ("%+.1f%%" % m["delta_pct"]) if m["delta_pct"] is not None else "—",
                "是" if m["improved"] else ("—" if m["improved"] is None else "否")))
        gate = comp.get("emotion_gate", {})
        lines += ["", "- 情绪起伏门禁（F0 标准差与句间停顿均高于参考）：**%s**" % ("PASS" if gate.get("pass") else "FAIL")]
    return "\n".join(lines) + "\n"


def _print_presets(presets, as_json):
    if as_json:
        print(json.dumps({"version": VERSION, "total": len(presets), "presets": presets},
                         ensure_ascii=False, indent=1))
        return
    print("VOICE EMOTION PRESETS | total=%d" % len(presets))
    for p in presets:
        print("  %-14s %s | rate=%.2f pitch=%s volume=%+.1f dB pause=%d ms | %s" % (
            p["id"], p["name"], float(p["rate"]), format_pitch(p["pitch_st"]),
            float(p["volume_db"]), int(p["pause_after_ms"]), p["desc"]))


def main():
    ap = argparse.ArgumentParser(description="v2.22 情感旁白规格与声学自检")
    ap.add_argument("--list-presets", action="store_true", help="只读列出 5 类情感预设")
    ap.add_argument("--json", action="store_true", help="机器可读输出")
    ap.add_argument("--timeline", default="", help="timeline.json 路径")
    ap.add_argument("--out", default="", help="生成规格或声学报告的 JSON 输出路径")
    ap.add_argument("--md", default="", help="可选 Markdown 输出路径")
    ap.add_argument("--clips-dir", default="audio/voice_clips", help="规格中的 clips 目录（相对规格文件目录或绝对路径）")
    ap.add_argument("--preset", default="auto", help="强制预设 id/中文名，或 auto")
    ap.add_argument("--gap-ms", type=int, default=None, help="可选：所有句后停顿固定毫秒数")
    ap.add_argument("--lead-in-ms", type=int, default=250, help="规格开头留白（ms）")
    ap.add_argument("--tail-ms", type=int, default=550, help="规格结尾留白（ms）")
    ap.add_argument("--check", action="store_true", help="声学自检模式")
    ap.add_argument("--audio", default="", help="--check 的已装配旁白音频路径")
    ap.add_argument("--spec", default="", help="--check 的 narration_spec.json 路径（可选，用于对照规划参数）")
    ap.add_argument("--compare", default="", help="--check 对照：参考报告 JSON 或参考音频")
    ap.add_argument("--compare-timeline", default="", help="--compare 为音频时可指定其 timeline.json")
    a = ap.parse_args()

    try:
        if a.list_presets:
            _print_presets(load_presets(), a.json)
            return 0

        if a.check:
            if not a.audio:
                ap.error("--check 需要 --audio <旁白.wav>")
            if not a.timeline and not a.spec:
                ap.error("--check 需要 --timeline <timeline.json>（或带起止时间的 --spec）")
            timeline = json.load(open(a.timeline, encoding="utf-8")) if a.timeline else None
            spec = json.load(open(a.spec, encoding="utf-8")) if a.spec else None
            report = analyze_narration(a.audio, timeline=timeline, spec=spec)
            if a.compare:
                cmp_tl = timeline
                if a.compare_timeline:
                    cmp_tl = json.load(open(a.compare_timeline, encoding="utf-8"))
                base_summary, source_label = load_comparison_source(a.compare, timeline=cmp_tl)
                report["comparison"] = compare_summaries(base_summary, report["summary"], baseline_source=source_label)
            if a.out:
                os.makedirs(os.path.dirname(os.path.abspath(a.out)), exist_ok=True)
                json.dump(report, open(a.out, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
            if a.md:
                os.makedirs(os.path.dirname(os.path.abspath(a.md)), exist_ok=True)
                open(a.md, "w", encoding="utf-8").write(report_to_md(report))
            if a.json:
                print(json.dumps(report, ensure_ascii=False, indent=1))
            else:
                s = report["summary"]
                msg = ("ACOUSTIC CHECK cues=%d dur=%.2fs F0std=%sHz rate=%s字/s rmsStd=%sdB "
                       "intraPause=%ss interPause=%ss" % (
                           len(report["cues"]), report["duration_s"], s["f0_std_hz_mean"],
                           s["chars_per_s_mean"], s["rms_db_std_mean"],
                           s["intra_pause_total_s_mean"], s["inter_cue_pause_s_mean"]))
                if report.get("comparison"):
                    g = report["comparison"]["emotion_gate"]
                    msg += " | compare_gate=%s" % ("PASS" if g["pass"] else "FAIL")
                if a.out:
                    msg += " -> %s" % os.path.basename(a.out)
                print(msg)
            return 0

        if not a.timeline:
            ap.error("生成情感旁白规格需要 --timeline <timeline.json>")
        timeline_path = os.path.abspath(a.timeline)
        timeline = json.load(open(timeline_path, encoding="utf-8"))
        out = a.out or os.path.join(os.path.dirname(timeline_path), "narration_spec.json")
        spec = generate_spec(timeline, clips_dir=a.clips_dir, lead_in_ms=a.lead_in_ms,
                             tail_ms=a.tail_ms, preset_override=a.preset, gap_ms=a.gap_ms,
                             timeline_ref=os.path.basename(timeline_path))
        os.makedirs(os.path.dirname(os.path.abspath(out)), exist_ok=True)
        json.dump(spec, open(out, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
        if a.md:
            os.makedirs(os.path.dirname(os.path.abspath(a.md)), exist_ok=True)
            open(a.md, "w", encoding="utf-8").write(spec_to_md(spec))
        if a.json:
            print(json.dumps(spec, ensure_ascii=False, indent=1))
        else:
            print("VOICE SPEC cues=%d -> %s" % (len(spec["cues"]), os.path.basename(out)))
            for c in spec["cues"]:
                print("  %-4s %-12s %s rate=%.2f pitch=%s vol=%+.1f pause=%dms" % (
                    c["id"], c["preset"], c["preset_name"], c["rate"], c["pitch"], c["volume_db"], c["pause_after_ms"]))
        return 0
    except Exception as e:
        print("错误: %s" % e, file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())