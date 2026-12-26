# -*- coding: utf-8 -*-
"""程序化音效合成库（纯标准库，无外部音频素材/版权风险；同一 kind 每次生成结果完全一致）。

9 种影视常用提示音（立体声 44.1kHz 16-bit WAV）：
  whoosh  切场/过渡风噪（整体左→右轻扫）
  whip    快节奏甩镜（更快更亮）
  pop     标注卡/关键词弹出（短促音高点）
  click   步骤/按钮确认（机械轻点）
  tick    字幕翻页（极轻高频点，增益很低）
  ding    数据/结论强调（清亮铃音）
  impact  开场/重音冲击（低频下潜+噪声瞬态）
  riser   揭示前的上扬音（1.15s，收在切点上）
  chime   收尾/揭晓（三音铃和声）
  sparkle 结果闪现（高频碎光）

用法（一般由 build_sfx.py 调用）:
  from sfx_lib import generate, write_wav
  L, R = generate("whoosh"); write_wav("whoosh.wav", L, R)
"""
import math, random, wave
from array import array

SR = 44100


def _norm(x, peak=0.85):
    m = max(1e-9, max(abs(v) for v in x))
    return [v * peak / m for v in x]


def _sweep_phase(f0, f1, n, shape=1.0):
    ph, out = 0.0, []
    for i in range(n):
        u = (i / max(1, n - 1)) ** shape
        f = f0 + (f1 - f0) * u
        ph += 2 * math.pi * f / SR
        out.append(ph)
    return out


def _whoosh(seed, dur, bright, sweeps, sharp):
    n = int(dur * SR); rng = random.Random(seed)
    out, lp, dc, prev_lp = [], 0.0, 0.0, 0.0
    for i in range(n):
        u = i / max(1, n - 1)
        x = rng.uniform(-1, 1)
        k = 0.05 + bright * (math.sin(math.pi * (u ** 1.1)) ** 1.4)
        lp += k * (x - lp)
        hp = lp - prev_lp; prev_lp = lp
        dc += 0.012 * (hp - dc)
        z = hp - dc
        env = (math.sin(math.pi * u) ** sharp)
        out.append(z * env)
    out = _norm(out, 0.82)
    L, R = [], []
    for i, v in enumerate(out):
        u = i / max(1, n - 1)
        g = (u - 0.5) * sweeps
        L.append(v * min(1.0, 0.72 - g)); R.append(v * min(1.0, 0.72 + g))
    return L, R


def _pop():
    n = int(0.09 * SR); out = []
    ph = 0.0
    for i in range(n):
        t = i / SR
        u = i / max(1, n - 1)
        f = 900 + (420 - 900) * (u ** 0.7)
        ph += 2 * math.pi * f / SR
        env = math.exp(-t / 0.022) * min(1.0, t / 0.002)
        out.append((math.sin(ph) + 0.22 * math.sin(2.01 * ph)) * env)
    return _norm(out, 0.8), _norm(out, 0.8)


def _click():
    n = int(0.062 * SR); out = [0.0] * n
    rng = random.Random(5)
    for start in (0, int(0.02 * SR)):
        for i in range(int(0.016 * SR)):
            if start + i >= n: break
            t = i / SR
            v = math.sin(2 * math.pi * 1600 * t) * math.exp(-t / 0.004) + 0.3 * rng.uniform(-1, 1) * math.exp(-t / 0.0018)
            out[start + i] += v * min(1.0, t / 0.0006)
    return _norm(out, 0.72), _norm(out, 0.72)


def _tick():
    n = int(0.036 * SR); out = []
    rng = random.Random(7)
    for i in range(n):
        t = i / SR
        v = math.sin(2 * math.pi * 2600 * t) * math.exp(-t / 0.005) + 0.25 * rng.uniform(-1, 1) * math.exp(-t / 0.002)
        out.append(v * min(1.0, t / 0.0008))
    return _norm(out, 0.62), _norm(out, 0.62)


def _ding():
    n = int(0.8 * SR); out = []
    parts = [(1318.5, 1.0, 0.22), (2637.0, 0.42, 0.14), (3635.0, 0.2, 0.09), (5260.0, 0.09, 0.05)]
    for i in range(n):
        t = i / SR
        v = sum(a * math.sin(2 * math.pi * f * t) * math.exp(-t / tau) for f, a, tau in parts)
        out.append(v * min(1.0, t / 0.003))
    out = _norm(out, 0.72)
    return out, out


def _chime():
    n = int(1.3 * SR); L = [0.0] * n; R = [0.0] * n
    notes = [(1046.5, 0.0, 0.95, 0.30), (1318.5, 0.09, 0.85, 0.5), (1568.0, 0.18, 0.8, 0.70), (523.25, 0.0, 0.32, 0.5)]
    for f, t0, amp, pan in notes:
        i0 = int(t0 * SR); gl = math.cos(pan * math.pi / 2); gr = math.sin(pan * math.pi / 2)
        for i in range(n - i0):
            t = i / SR
            v = amp * (math.sin(2 * math.pi * f * t) * math.exp(-t / 0.42)
                       + 0.28 * math.sin(2 * math.pi * 2.0 * f * t) * math.exp(-t / 0.2)
                       + 0.09 * math.sin(2 * math.pi * 3.01 * f * t) * math.exp(-t / 0.1))
            v *= min(1.0, t / 0.004)
            L[i0 + i] += v * gl; R[i0 + i] += v * gr
    m = max(1e-9, max(max(abs(v) for v in L), max(abs(v) for v in R)))
    return [v * 0.82 / m for v in L], [v * 0.82 / m for v in R]


def _impact():
    n = int(0.42 * SR); out = []; rng = random.Random(19)
    ph = 0.0; lp = 0.0
    for i in range(n):
        t = i / SR
        u = i / max(1, n - 1)
        f = 86 + (44 - 86) * (u ** 0.6)
        ph += 2 * math.pi * f / SR
        e = math.exp(-t / 0.115) * min(1.0, t / 0.003)
        x = rng.uniform(-1, 1)
        lp += 0.09 * (x - lp)
        v = math.sin(ph) * e + lp * math.exp(-t / 0.028) * 0.42
        out.append(math.tanh(1.5 * v))
    return _norm(out, 0.92), _norm(out, 0.92)


def _riser():
    n = int(1.15 * SR); out = []; rng = random.Random(29)
    lp = 0.0; ph = 0.0
    for i in range(n):
        u = i / max(1, n - 1)
        k = 0.02 + 0.46 * (u ** 2.2)
        lp += k * (rng.uniform(-1, 1) - lp)
        f = 200 + (760 - 200) * (u ** 1.6)
        ph += 2 * math.pi * f / SR
        env = (u ** 2.1)
        v = lp * env * 1.1 + math.sin(ph) * env * 0.22
        if i > n - int(0.04 * SR):
            v *= max(0.0, (n - i) / (0.04 * SR))
        out.append(v)
    out = _norm(out, 0.78)
    return out, out


def _sparkle():
    n = int(0.72 * SR); L = [0.0] * n; R = [0.0] * n
    rng = random.Random(31)
    for j in range(7):
        f = rng.uniform(4200, 7200); t0 = rng.uniform(0.0, 0.36); tau = rng.uniform(0.05, 0.12); amp = rng.uniform(0.45, 0.9)
        pan = 0.3 + 0.6 * (j % 3) / 2.0
        gl = math.cos(pan * math.pi / 2); gr = math.sin(pan * math.pi / 2)
        i0 = int(t0 * SR)
        for i in range(n - i0):
            t = i / SR
            v = amp * math.sin(2 * math.pi * f * t) * math.exp(-t / tau) * min(1.0, t / 0.002)
            L[i0 + i] += v * gl; R[i0 + i] += v * gr
    m = max(1e-9, max(max(abs(v) for v in L), max(abs(v) for v in R)))
    return [v * 0.78 / m for v in L], [v * 0.78 / m for v in R]


KINDS = ["whoosh", "whip", "pop", "click", "tick", "ding", "impact", "riser", "chime", "sparkle"]


def generate(kind):
    """返回 (L, R) 两个 float 列表（44.1kHz）。"""
    if kind == "whoosh": return _whoosh(11, 0.42, 0.44, 0.55, 1.5)
    if kind == "whip": return _whoosh(23, 0.26, 0.62, 0.95, 1.9)
    if kind == "pop": return _pop()
    if kind == "click": return _click()
    if kind == "tick": return _tick()
    if kind == "ding": return _ding()
    if kind == "chime": return _chime()
    if kind == "impact": return _impact()
    if kind == "riser": return _riser()
    if kind == "sparkle": return _sparkle()
    raise ValueError("unknown sfx kind: " + str(kind))


def write_wav(path, L, R, peak=0.89):
    """写 16-bit 立体声 WAV；超过 peak 时整体等比压回，不改变音色。"""
    n = min(len(L), len(R))
    m = max(1e-9, max(max(abs(v) for v in L[:n]), max(abs(v) for v in R[:n])))
    g = (peak / m) if m > peak else 1.0
    buf = array("h", bytes(4 * n))
    j = 0
    for i in range(n):
        a = L[i] * g; b = R[i] * g
        buf[j] = int(max(-1.0, min(1.0, a)) * 32767); buf[j + 1] = int(max(-1.0, min(1.0, b)) * 32767); j += 2
    w = wave.open(path, "wb"); w.setnchannels(2); w.setsampwidth(2); w.setframerate(SR); w.writeframes(buf.tobytes()); w.close()
    return path


if __name__ == "__main__":
    import os, sys
    outdir = sys.argv[1] if len(sys.argv) > 1 else "."
    os.makedirs(outdir, exist_ok=True)
    for k in KINDS:
        L, R = generate(k)
        p = os.path.join(outdir, k + ".wav")
        write_wav(p, L, R)
        print("%-8s %.2fs  %d bytes" % (k, len(L) / SR, os.path.getsize(p)))