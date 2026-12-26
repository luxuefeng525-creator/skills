# -*- coding: utf-8 -*-
"""自动音效轨：读 direction.json 的 sfx 事件表 → 程序化合成音效 → 混成完整时长的 stereo 音效轨 sfx_mix.wav。

流程位置：plan_direction.py（决定何时加什么音效、多大声）→ build_sfx.py（生成音效 WAV 与混音轨）
→ assemble_video.py --audio 旁白.wav --sfx audio/sfx_mix.wav（与旁白叠加；音效增益都很低，不抢人声）。

用法:
  python build_sfx.py --project <proj> [--out audio/sfx_mix.wav] [--sfx-dir audio/sfx] [--gain-offset 0]
输出:
  <proj>/audio/sfx/<kind>.wav        用到的音效素材（可单独复用）
  <proj>/audio/sfx_mix.wav           完整时长立体声音效轨（44.1kHz 16-bit）
  <proj>/audio/sfx_report.json       事件数、构成、峰值、密度
"""
import argparse, json, math, os, sys
from array import array

SCRIPTS = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, SCRIPTS)
import sfx_lib

SR = sfx_lib.SR


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--project", required=True)
    ap.add_argument("--out", default="")
    ap.add_argument("--sfx-dir", default="")
    ap.add_argument("--report", default="")
    ap.add_argument("--gain-offset", type=float, default=0.0, help="整体增益偏移 dB（默认 0；觉得太吵填 -2）")
    a = ap.parse_args()
    proj = os.path.abspath(a.project)
    tl = json.load(open(os.path.join(proj, "timeline.json"), encoding="utf-8"))
    dpath = os.path.join(proj, "direction.json")
    if not os.path.exists(dpath):
        print("缺少 direction.json：先跑 plan_direction.py --project", proj); sys.exit(1)
    d = json.load(open(dpath, encoding="utf-8"))
    events = d.get("sfx") or []
    total = float(tl["total"])
    audio_dir = os.path.join(proj, "audio"); os.makedirs(audio_dir, exist_ok=True)
    sfx_dir = os.path.abspath(a.sfx_dir) if a.sfx_dir else os.path.join(audio_dir, "sfx")
    out = os.path.abspath(a.out) if a.out else os.path.join(audio_dir, "sfx_mix.wav")
    rep_path = os.path.abspath(a.report) if a.report else os.path.join(audio_dir, "sfx_report.json")
    os.makedirs(sfx_dir, exist_ok=True)
    n = int(round(total * SR))
    L = array("f", bytes(4 * n)); R = array("f", bytes(4 * n))
    cache, used = {}, {}
    peak = 0.0
    for e in events:
        kind = e.get("kind")
        if kind not in sfx_lib.KINDS:
            print("  skip unknown sfx kind:", kind); continue
        if kind not in cache:
            wav = os.path.join(sfx_dir, kind + ".wav")
            if not os.path.exists(wav):
                sl, sr_ = sfx_lib.generate(kind)
                sfx_lib.write_wav(wav, sl, sr_)
            # 读回已落盘 WAV（保证后续重跑/手改素材可复现）
            import wave
            w = wave.open(wav, "rb"); raw = w.readframes(w.getnframes()); w.close()
            arr = array("h"); arr.frombytes(raw)
            sl = [arr[i] / 32768.0 for i in range(0, len(arr), 2)]
            sr_ = [arr[i + 1] / 32768.0 for i in range(0, len(arr), 2)]
            cache[kind] = (sl, sr_)
        sl, sr_ = cache[kind]
        g = 10 ** ((float(e.get("gain", -18)) + a.gain_offset) / 20.0)
        pan = max(-1.0, min(1.0, float(e.get("pan", 0.0))))
        th = (pan + 1) * math.pi / 4
        gl, gr = g * math.cos(th) * 1.4142, g * math.sin(th) * 1.4142
        i0 = int(round(float(e["t"]) * SR))
        m = min(len(sl), n - i0)
        for i in range(max(0, m)):
            idx = i0 + i
            vl = L[idx] + sl[i] * gl; vr = R[idx] + sr_[i] * gr
            L[idx] = vl; R[idx] = vr
            al, ar = abs(vl), abs(vr)
            if al > peak: peak = al
            if ar > peak: peak = ar
        used[kind] = used.get(kind, 0) + 1
    # 峰值保护：超过 -1 dBFS 才整体压回
    lim = 0.89
    if peak > lim:
        s = lim / peak
        for i in range(n):
            L[i] *= s; R[i] *= s
        peak = lim
    buf = array("h", bytes(4 * n)); j = 0
    for i in range(n):
        buf[j] = int(max(-1.0, min(1.0, L[i])) * 32767); buf[j + 1] = int(max(-1.0, min(1.0, R[i])) * 32767); j += 2
    import wave
    w = wave.open(out, "wb"); w.setnchannels(2); w.setsampwidth(2); w.setframerate(SR); w.writeframes(buf.tobytes()); w.close()
    peak_db = round(20 * math.log10(max(1e-9, peak)), 2)
    rep = {"project": proj, "file": out, "duration": round(total, 3), "events": len(events), "by_kind": used,
           "density_per_10s": round(len(events) / max(0.1, total) * 10.0, 2), "peak_dbfs": peak_db,
           "gain_offset_db": a.gain_offset, "sfx_dir": sfx_dir, "sfx_events": events}
    json.dump(rep, open(rep_path, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    print("SFX_MIX | events=%d kinds=%s density=%.2f/10s peak=%.1fdBFS dur=%.2fs -> %s" % (
        len(events), ",".join("%s×%d" % kv for kv in sorted(used.items())) or "-", rep["density_per_10s"], peak_db, total, out))


if __name__ == "__main__":
    main()