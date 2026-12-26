# -*- coding: utf-8 -*-
"""合成成片：JPEG 帧序列 (+ 可选旁白音轨 + 可选音效轨) -> H.264 High / yuv420p / bt709 / faststart MP4。

用法:
  python assemble_video.py --project <dir> --out out/final.mp4
  python assemble_video.py --project <dir> --audio audio/narration.wav --out out/final.mp4
  python assemble_video.py --project <dir> --audio audio/narration.wav --sfx audio/sfx_mix.wav --out out/final.mp4
  （--sfx 由 build_sfx.py 生成；与旁白 amix 叠加，音效增益在设计时已压低，不抢人声；无 BGM）
"""
import argparse, glob, json, os, subprocess, sys

from env_paths import WINGET_GLOB, find_bin  # noqa: F401  （保留 WINGET_GLOB / find_bin 导出名）


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--project", required=True)
    ap.add_argument("--frames", default="")
    ap.add_argument("--audio", default="")
    ap.add_argument("--sfx", default="", help="可选：音效轨 wav（build_sfx.py 生成），与旁白叠加")
    ap.add_argument("--out", default="")
    ap.add_argument("--crf", type=int, default=18)
    ap.add_argument("--preset", default="slow")
    ap.add_argument("--draft", action="store_true", help="草稿档：读 frames_draft，低帧率/快速编码")
    ap.add_argument("--draft-fps", type=int, default=12)
    ap.add_argument("--draft-crf", type=int, default=28)
    ap.add_argument("--draft-preset", default="veryfast")
    a = ap.parse_args()
    proj = os.path.abspath(a.project)
    profile = json.load(open(os.path.join(proj, "profile.json"), encoding="utf-8"))
    tl = json.load(open(os.path.join(proj, "timeline.json"), encoding="utf-8"))
    ff, fp = find_bin("ffmpeg"), find_bin("ffprobe")
    if not ff or not fp:
        print("找不到 ffmpeg/ffprobe，请设置 FFMPEG_PATH / FFPROBE_PATH"); sys.exit(1)
    fps = a.draft_fps if a.draft else int(profile.get("fps", 30))
    if a.draft:
        a.crf, a.preset = a.draft_crf, a.draft_preset
    total = float(tl["total"])
    prefix = "d_" if a.draft else "f_"
    frames = a.frames or os.path.join(proj, "frames_draft" if a.draft else "frames")
    have = sorted(glob.glob(os.path.join(frames, prefix + "*.jpg")))
    idx = sorted(int(os.path.basename(f)[2:7]) for f in have)
    if not idx:
        print("frames 目录为空:", frames); sys.exit(1)
    N = idx[-1]
    miss = [i for i in range(1, N + 1) if i not in set(idx)]
    min_bytes = 800 if a.draft else 2500
    bad = [f for f in have if os.path.getsize(f) < min_bytes]
    if miss or bad:
        print("帧序列不连续或有坏帧 missing=%d bad=%d" % (len(miss), len(bad))); sys.exit(1)
    dur = N / fps
    out = a.out or os.path.join(proj, "out", "final_draft.mp4" if a.draft else "final.mp4")
    os.makedirs(os.path.dirname(os.path.abspath(out)), exist_ok=True)
    have_audio = bool(a.audio and os.path.exists(a.audio))
    have_sfx = bool(a.sfx and os.path.exists(a.sfx))
    vf = "[0:v]scale=out_color_matrix=bt709:out_range=tv,format=yuv420p,setsar=1[v]"
    tail = "atrim=0:%.4f,asetpts=PTS-STARTPTS,afade=t=out:st=%.3f:d=%.3f" % (dur, max(0, dur - 0.6), min(0.6, dur / 4))
    cmd = [ff, "-y", "-hide_banner", "-loglevel", "warning",
           "-framerate", str(fps), "-start_number", "1", "-i", os.path.join(frames, prefix + "%05d.jpg")]
    if have_audio:
        cmd += ["-i", a.audio]
    if have_sfx:
        cmd += ["-i", a.sfx]
    if have_audio and have_sfx:
        vf += ";[1:a]%s[nar];[2:a]%s[sfx2];[nar][sfx2]amix=inputs=2:duration=first:dropout_transition=0:normalize=0[a]" % (tail, tail)
        cmd += ["-filter_complex", vf, "-map", "[v]", "-map", "[a]", "-c:a", "aac", "-b:a", "192k", "-ar", "44100", "-ac", "2"]
    elif have_audio:
        vf += ";[1:a]%s[a]" % tail
        cmd += ["-filter_complex", vf, "-map", "[v]", "-map", "[a]", "-c:a", "aac", "-b:a", "192k", "-ar", "44100", "-ac", "2"]
    elif have_sfx:
        vf += ";[1:a]%s[a]" % tail
        cmd += ["-filter_complex", vf, "-map", "[v]", "-map", "[a]", "-c:a", "aac", "-b:a", "192k", "-ar", "44100", "-ac", "2"]
    else:
        cmd += ["-filter_complex", vf, "-map", "[v]", "-an"]
    cmd += ["-c:v", "libx264", "-preset", a.preset, "-crf", str(a.crf), "-profile:v", "high", "-level", "4.2",
            "-x264-params", "keyint=%d:min-keyint=%d:bframes=2:ref=4:aq-mode=3" % (fps * 2, fps),
            "-pix_fmt", "yuv420p", "-r", str(fps),
            "-color_primaries", "bt709", "-color_trc", "bt709", "-colorspace", "bt709",
            "-movflags", "+faststart", "-shortest", "-t", "%.4f" % dur, out]
    print("ASSEMBLE %dx%d@%d frames=%d dur=%.2fs audio=%s sfx=%s -> %s" % (profile["width"], profile["height"], fps, N, dur, bool(have_audio), bool(have_sfx), out), flush=True)
    r = subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8", errors="replace")
    if r.returncode != 0:
        print(r.stderr[-1500:]); sys.exit(1)
    pr = subprocess.run([fp, "-v", "error", "-show_format", "-show_streams", "-of", "json", out], capture_output=True, text=True, encoding="utf-8")
    info = json.loads(pr.stdout)
    v = next(s for s in info["streams"] if s["codec_type"] == "video")
    au = next((s for s in info["streams"] if s["codec_type"] == "audio"), None)
    rep = {"file": out, "size_mb": round(os.path.getsize(out) / 1048576, 2), "duration": float(info["format"]["duration"]),
           "bitrate_kbps": round(int(info["format"]["bit_rate"]) / 1000),
           "video": {"codec": v["codec_name"], "profile": v.get("profile"), "width": v["width"], "height": v["height"], "fps": v["r_frame_rate"], "pix_fmt": v["pix_fmt"], "frames": v.get("nb_frames"), "color": v.get("color_space")},
           "audio": None if not au else {"codec": au["codec_name"], "sample_rate": au["sample_rate"], "channels": au["channels"], "bit_rate": au.get("bit_rate")},
           "inputs": {"narration": bool(have_audio), "sfx": bool(have_sfx)}}
    json.dump(rep, open(os.path.join(proj, "assemble_report.json"), "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    print(json.dumps(rep, ensure_ascii=False, indent=1))


if __name__ == "__main__":
    main()