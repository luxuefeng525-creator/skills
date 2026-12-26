# -*- coding: utf-8 -*-
"""按 brief 自动生成 timeline.json：把 key_points 变成逐句口播 cue 与时间轴。

草稿链路用：让草稿内容对上需求，而不是套 starter 模板示例。只如实转写 brief，不编造数据。
可选读 direction.json 的 hook.rewrite_best，若评分更高则采纳为钩子句并重新分配时间。

用法: python autotime.py --project <dir> --brief brief.json [--duration 25]
                         [--direction direction.json] [--out timeline.json]
"""
import argparse
import json
import os
import re

MAX_KEY_POINTS = 4
MIN_SENT = 1.5
MAX_SENT = 6.0
GAP = 0.4
LEAD = 0.3
TAIL = 0.4


def clip(text, n):
    """压缩空白并截断到 n 字。"""
    text = re.sub(r"\s+", " ", str(text or "")).strip()
    return text[:n] + ("…" if len(text) > n else "")


def pick_points(brief, topic):
    """取 key_points（≤4），为空时退回 topic 一句，不编造。"""
    pts = [clip(p, 60) for p in (brief.get("key_points") or []) if str(p).strip()]
    pts = pts[:MAX_KEY_POINTS]
    return pts or [clip(topic or "这条视频讲一件事", 60)]


def polish_first(brief, direction_path):
    """读 direction.json 的 hook.rewrite_best，评分更高则返回改写句，否则 None。"""
    if not direction_path or not os.path.isfile(direction_path):
        return None
    hook = (json.load(open(direction_path, encoding="utf-8")).get("hook") or {})
    rb = hook.get("rewrite_best") or {}
    text = str(rb.get("text") or "").strip()
    if not text:
        return None
    try:
        if float(rb.get("score", 0)) <= float(hook.get("score", 0)):
            return None
    except (TypeError, ValueError):
        return None
    return clip(text, 60)


def alloc(points, total):
    """按字数比例分配句长，夹紧到 [MIN_SENT, MAX_SENT]。"""
    avail = max(1.0, total - LEAD - TAIL - GAP * (len(points) - 1))
    weights = [max(1, len(p)) for p in points]
    s = sum(weights)
    return [min(MAX_SENT, max(MIN_SENT, avail * w / s)) for w in weights]


def build(brief, duration, points, max_title=11, max_rail=16, max_sub=24):
    """生成 timeline 结构（version/total/meta/rail/cues）。"""
    topic = str(brief.get("topic") or "").strip()
    durs = alloc(points, duration)
    cues, t = {}, LEAD
    for i, (p, d) in enumerate(zip(points, durs), 1):
        cues["N%02d" % i] = {"id": "N%02d" % i, "start": round(t, 2), "end": round(t + d, 2), "text": p}
        t += d + GAP
    total = round(t - GAP + TAIL, 2)
    rail = [{"chip": clip(p, 6), "head": clip(p, max_rail), "sub": ""} for p in points[:3]]
    meta = {"chapter": "01", "chapterName": "需求速览", "title": clip(topic, max_title),
            "sub": clip(brief.get("goal") or brief.get("audience") or "", max_sub)}
    return {"version": 1, "total": total, "meta": meta, "rail": rail, "cues": cues}


def write_js(tl, path, fps):
    """写 timeline.js（window.TIMELINE = {...};，含 app.js 需要的 fps 字段）。"""
    obj = dict(tl)
    obj["fps"] = fps
    with open(path, "w", encoding="utf-8") as f:
        f.write("window.TIMELINE = %s;\n" % json.dumps(obj, ensure_ascii=False))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--project", required=True)
    ap.add_argument("--brief", required=True)
    ap.add_argument("--duration", type=float, default=0, help="缺省取 brief.duration_target")
    ap.add_argument("--direction", default="", help="可选：读 hook.rewrite_best 采纳钩子改写")
    ap.add_argument("--out", default="")
    a = ap.parse_args()
    brief = json.load(open(a.brief, encoding="utf-8"))
    duration = a.duration or float(brief.get("duration_target") or 25)
    points = pick_points(brief, str(brief.get("topic") or "").strip())
    new_first = polish_first(brief, a.direction)
    changed = bool(new_first) and new_first != points[0]
    if changed:
        points[0] = new_first
    proj = os.path.abspath(a.project)
    fps_path = os.path.join(proj, "profile.json")
    prof = json.load(open(fps_path, encoding="utf-8")) if os.path.isfile(fps_path) else {}
    fps = int(prof.get("fps", 30))
    hdr_w = prof.get("zones", {}).get("header", {}).get("w", 880)
    tpx = prof.get("type", {}).get("title_px", 74)
    max_title = max(6, int(hdr_w / max(1, tpx) * 0.82))   # 标题按 header 宽度限长（留余量），避免溢出
    rail_w = prof.get("zones", {}).get("rail", {}).get("w", 880)
    rpx = prof.get("type", {}).get("rail_title_px", 30)
    max_rail = max(6, int(rail_w * 0.55 / max(1, rpx)))   # rail 标题按 rail 宽度限长，兼容横屏
    sub_px = prof.get("type", {}).get("sub_px", 33)
    max_sub = max(8, int(hdr_w / max(1, sub_px) * 0.85))   # 副标题按 header 宽度限长，兼容横屏
    tl = build(brief, duration, points, max_title, max_rail, max_sub)
    out = a.out or os.path.join(proj, "timeline.json")
    with open(out, "w", encoding="utf-8") as f:
        json.dump(tl, f, ensure_ascii=False, indent=2)
    js = os.path.splitext(out)[0] + ".js"
    write_js(tl, js, fps)
    print("AUTOTIME cues=%d total=%.2fs changed=%d -> %s / %s"
          % (len(tl["cues"]), tl["total"], int(changed), out, js), flush=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
