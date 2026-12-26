# -*- coding: utf-8 -*-
"""v2.18 可选 BGM 库：读取 assets/bgm-library.json，纯标准库确定性合成（无随机数、无外部素材、无版权风险）。"""
import json
import math
import os
from array import array

SKILL = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
ASSETS = os.path.join(SKILL, "assets")
BGM_FILE = os.path.join(ASSETS, "bgm-library.json")
SR = 44100


def load_tracks():
    data = json.load(open(BGM_FILE, encoding="utf-8"))
    return data.get("tracks") or []


def track_map():
    return {t["id"]: t for t in load_tracks()}


def track_list_text():
    rows = ["可用 BGM 曲目（--bgm <id>；默认不启用 BGM）："]
    for t in load_tracks():
        rows.append("  %-12s %-8s bpm=%s  %s" % (t["id"], t["name"], t.get("bpm"), t.get("mood", "")))
    return "\n".join(rows)


def midi_hz(n):
    return 440.0 * (2.0 ** ((float(n) - 69.0) / 12.0))


def synth_track(track, duration, sr=SR):
    """合成 track 的立体声浮点数组 (L, R)，时长 duration 秒，峰值归一化到 0.82 并做首尾淡入淡出。"""
    n = max(1, int(round(float(duration) * sr)))
    L = array("d", [0.0]) * n
    R = array("d", [0.0]) * n
    bpm = float(track.get("bpm") or 80)
    beat_s = 60.0 / bpm
    bars_per = max(1, int(track.get("bars_per_chord") or 1))
    chord_len = 4.0 * bars_per * beat_s
    prog = track.get("progression") or [[48, 52, 55, 59]]
    chord_hz = [[midi_hz(x) for x in c] for c in prog]
    bass_hz = [midi_hz(c[0] - 12) for c in prog]
    pulse_hz = [midi_hz(c[0] + 12) for c in prog]
    arp_hz = [[midi_hz(x + 12) for x in c] for c in prog]
    pad_g = float(track.get("pad_gain") or 0.14)
    bass_g = float(track.get("bass_gain") or 0.10)
    pulse_g = float(track.get("pulse_gain") or 0.05)
    hat_g = float(track.get("hat_gain") or 0.0)
    kick_g = float(track.get("kick_gain") or 0.0)
    arp_on = bool(track.get("arp"))
    twopi = 2.0 * math.pi
    seg_len = max(1, int(round(chord_len * sr)))
    two_pi_over_sr = twopi / sr
    fade_in = min(int(0.5 * sr), n // 4)
    fade_out = min(int(1.2 * sr), n // 3)

    for seg_start in range(0, n, seg_len):
        ci = (seg_start // seg_len) % len(prog)
        ch = chord_hz[ci]
        bh = bass_hz[ci]
        ph_hz = pulse_hz[ci]
        ah = arp_hz[ci]
        seg_samples = min(seg_len, n - seg_start)
        for j in range(seg_samples):
            i = seg_start + j
            t = i / sr
            beat = t / beat_s
            seg_pos = j / float(seg_len)
            # 和弦切换时做短淡入淡出，避免爆音
            cenv = min(1.0, seg_pos * 14.0, (1.0 - seg_pos) * 14.0)
            if cenv < 0.0:
                cenv = 0.0
            lfo = 0.86 + 0.14 * math.sin(twopi * 0.17 * t)
            pad_l = 0.0
            pad_r = 0.0
            # 四个和弦音：左右轻微相位/声像差异，形成宽度
            for k, f in enumerate(ch):
                ang = two_pi_over_sr * f * i
                s = math.sin(ang)
                side = 0.14 if (k % 2 == 0) else -0.14
                pad_l += s * (0.92 + side)
                pad_r += s * (0.92 - side)
            pad_amp = pad_g * cenv * lfo * 0.25
            # 低音
            bass_amp = bass_g * (0.72 + 0.28 * math.sin(twopi * 0.11 * t))
            bass = math.sin(two_pi_over_sr * bh * i) * bass_amp
            # 拍点软拨弦
            bph = beat - math.floor(beat)
            pulse_env = math.exp(-5.2 * bph) * (1.0 - math.exp(-70.0 * bph))
            pulse = math.sin(two_pi_over_sr * ph_hz * i) * pulse_env * pulse_g
            # 16 分琶音（tech/pop）
            arp = 0.0
            if arp_on:
                stepf = beat * 4.0
                sph = stepf - math.floor(stepf)
                step = int(math.floor(stepf)) % 16
                note = ah[(step * 3) % len(ah)]
                arp = math.sin(two_pi_over_sr * note * i) * math.exp(-7.0 * sph) * (1.0 - math.exp(-90.0 * sph)) * 0.055
            # 软底鼓（每拍）
            kick = 0.0
            if kick_g > 0.0:
                kd = min(1.0, math.exp(-19.0 * bph))
                kick = math.sin(twopi * 52.0 * (bph * beat_s)) * kd * kick_g
            # 轻踩镲（反拍八分）
            hat = 0.0
            if hat_g > 0.0 and bph >= 0.5:
                hd = math.exp(-16.0 * (bph - 0.5))
                # 确定性伪噪声（非随机数模块；逐样本固定）
                hat = math.sin(i * 1.93) * math.sin(i * 0.37) * hd * hat_g
            vl = (pad_l * pad_amp) + bass + pulse + arp + kick + (hat * 0.85)
            vr = (pad_r * pad_amp) + bass + pulse + arp + kick + (hat * 0.65)
            L[i] = vl
            R[i] = vr

    peak = 0.0
    for i in range(n):
        al = L[i] if L[i] >= 0 else -L[i]
        ar = R[i] if R[i] >= 0 else -R[i]
        if al > peak:
            peak = al
        if ar > peak:
            peak = ar
    scale = (0.82 / peak) if peak > 1e-9 else 1.0
    for i in range(n):
        g = scale
        if fade_in > 0 and i < fade_in:
            g *= i / float(fade_in)
        if fade_out > 0 and i >= n - fade_out:
            g *= (n - 1 - i) / float(fade_out)
        L[i] *= g
        R[i] *= g
    return L, R