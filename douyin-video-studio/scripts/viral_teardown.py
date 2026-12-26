# -*- coding: utf-8 -*-
"""同行爆款拆解：把一条对标视频的「钩子 / 镜头 / 节奏 / 音效 / 文案」量化成可执行的对标基准。

用法:
  python viral_teardown.py --in teardown_input.json --out teardown.json --md teardown.md
  python viral_teardown.py --example --out teardown.json --md teardown.md   # 用内置示例自测

输入字段见 assets/templates/teardown.template.json；输出 teardown.json 可直接传给 plan_direction.py --teardown。
所有评分口径是确定性的规则（无随机、无网络），目的是把“感觉爆”翻译成可对标的数字：钩子时长、平均镜头时长、音效密度、公式节拍。
"""
import argparse, json, os, re, sys

SKILL = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
ASSETS = os.path.join(SKILL, "assets")

HOOK_TYPES = {
    "pain_point": "痛点直击", "contrarian": "反常识", "result_first": "结果前置", "curiosity": "悬念好奇",
    "number_list": "数字清单", "identity_callout": "点名人群", "benefit": "利益承诺", "question": "提问共鸣",
}

# ---- v2.1 钩子改写模板（analyze_hook 内置；缺数字 / 缺 2–3 秒回报时给可直接用的改法）----
HOOK_REWRITE_TIPS = {
    "number": "给一个具体数字（3 步 / 10 秒 / 省了 XX），可信度更高",
    "payoff": "2–3 秒内亮出回报/结果，让观众知道看下去能得到什么",
}
HOOK_REWRITE_TAILS = {"number": "3 步搞定", "payoff": "照着做就能搞定", "both": "3 步搞定"}
HOOK_REWRITE_TEMPLATES = {
    "number": "在原句后补「数字 + 结果词」：`{example}`（数字可换 10 秒 / 省下 XX；结果词可换 一眼看懂 / 直接解决）",
    "payoff": "在原句后补结果词：`{example}`（结果词可换 少走弯路 / 一眼看懂 / 直接省事）",
    "both": "在原句后补「数字 + 结果词」，一次补齐两条：`{example}`（数字可换 10 秒 / 省下 XX；结果词可换 一眼看懂 / 直接解决）",
}

# ---- v2.1 评分口径校准 ----
WEIGHTS = {"hook": 0.30, "rhythm": 0.22, "sound": 0.16, "info": 0.16, "packaging": 0.16}
ORAL_SOUND_BASELINE = 60   # 口播教程类：全片无音效时声音设计按中性基准计（旧口径只有 10 分）
SCORING_VERSION = "2.1"


def load_json(p, default=None):
    try:
        return json.load(open(p, encoding="utf-8"))
    except Exception:
        return default


def clean(s):
    return re.sub(r"\[\[|\]\]", "", str(s or ""))


def cjk_len(s):
    s = clean(s)
    return len(re.findall(r"[\u4e00-\u9fffA-Za-z0-9]", s))


def clamp(x, a, b):
    return max(a, min(b, x))


def load_formulas():
    return load_json(os.path.join(ASSETS, "viral-formulas.json"), {}).get("formulas", [])


def _score_hook_text(text, end, payoff, visual):
    """钩子打分核心（纯函数；analyze_hook 与改写示例打分共用同一把尺）。"""
    d = {}
    d["hook_sec"] = 25 if end <= 3.05 else (15 if end <= 4.0 else 5)
    d["payoff"] = 20 if payoff <= 3.2 else (12 if payoff <= 4.5 else 4)
    p = 0
    if "你" in text: p += 7
    if re.search(r"别|不要|千万|竟然|其实|原来|误区|真相|居然", text): p += 8
    if re.search(r"\d", text): p += 7
    if re.search(r"[?？]|吗|为什么|怎么|到底", text): p += 6
    if re.search(r"卡|慢|烦|怕|错|难|坑|亏|痛|失败|不行|问题|麻烦", text): p += 8
    if re.search(r"省|赚|提升|搞定|告别|再也不|免费|一眼|直接|只需|变成", text): p += 8
    if 0 < len(text) <= 18: p += 6
    if len(text) > 28: p -= 5
    d["text_power"] = clamp(p, 0, 30)
    v = 0
    if len(visual) >= 6: v += 10
    if re.search(r"特写|大字|对比|失败|卡|错误|红|满|故障|前后", visual): v += 5
    d["visual"] = clamp(v, 0, 15)
    return clamp(sum(d.values()), 0, 100), d


def _hook_gaps(text):
    """钩子文案缺口：缺数字 / 缺回报（2–3 秒亮结果）。"""
    gaps = []
    if not re.search(r"\d", text):
        gaps.append("number")
    if not re.search(r"省|赚|搞定|解决|一眼|直接|告别|再也不|提升|变成", text):
        gaps.append("payoff")
    return gaps


def _append_hook_tail(text, tail):
    """把「数字/结果词」尾巴接到原句上：先试带逗号，再试紧贴句尾；仍超 28 字时顺手去掉「那么/其实/的话」等口头填充词，尽量不触发长句扣分。"""
    t = str(text or "").strip()
    compact = tail.replace(" ", "")
    if re.search(r"[?？!！。.，,]$", t):
        return t + compact
    for base in (t,):
        for cand in (base + "，" + compact, base + compact):
            if len(cand) <= 28:
                return cand
    for fw in ("那么", "其实", "的话"):
        if fw in t:
            t2 = t.replace(fw, "", 1)
            for cand in (t2 + "，" + compact, t2 + compact):
                if len(cand) <= 28:
                    return cand
    return t + "，" + compact


def analyze_hook(hook, texts):
    """返回 (hook_score, 明细)。规则透明、可解释。

    明细里额外带 v2.1 的钩子改写：
      · missing    ：缺失项 ["number", "payoff"]
      · tips       ：对应改进建议文案（与旧版措辞一致）
      · rewrites   ：每条缺失项的改写模板 + 具体示例 + 规则预估分/增幅
      · rewrite_best：可直接采用的一条改写示例（同时补齐缺数字与缺回报）
    改写只改文案，不改钩子时长/画面/人工分，预估分与原始分用同一把尺（_score_hook_text）。
    """
    hook = hook or {}
    text = clean(hook.get("text", ""))
    end = float(hook.get("end", 3.0) or 3.0)
    payoff = float(hook.get("payoff_at", end) or end)
    visual = str(hook.get("visual", "") or "")
    score, d = _score_hook_text(text, end, payoff, visual)
    gaps = _hook_gaps(text)
    tips = [HOOK_REWRITE_TIPS[g] for g in gaps]
    d["missing"] = gaps
    d["tips"] = tips
    rewrites = []
    rewrite_best = None
    if gaps:
        if len(gaps) == 2:
            code = "both"
        elif gaps[0] == "number":
            code = "number"
        else:
            code = "payoff"
        example = _append_hook_tail(text, HOOK_REWRITE_TAILS[code])
        ex_score, ex_detail = _score_hook_text(example, end, payoff, visual)
        ex_score = int(round(ex_score))
        base_score = int(round(score))
        rewrite_best = {"text": example, "score": ex_score, "delta": ex_score - base_score, "fixes": gaps}
        for g in gaps:
            tmpl_code = "both" if len(gaps) == 2 else g
            rewrites.append({
                "code": g, "fixes": gaps, "tip": HOOK_REWRITE_TIPS[g],
                "template": HOOK_REWRITE_TEMPLATES[tmpl_code].replace("{example}", example),
                "example": example, "example_score": ex_score, "example_delta": ex_score - base_score,
                "example_detail": ex_detail,
            })
    d["rewrites"] = rewrites
    d["rewrite_best"] = rewrite_best
    # 如果输入方给了人工评分，取人工与规则的平均（改写示例分只按规则尺，不含人工分）
    if isinstance(hook.get("score"), (int, float)):
        score = round((score + float(hook["score"])) / 2)
    return int(round(score)), d


def grade_of(v):
    return "S" if v >= 85 else ("A" if v >= 75 else ("B" if v >= 62 else "C"))


def viral_verification(ref):
    """结合公开互动数据给出「爆款验证」标注（只做标注，不参与打分）。"""
    m = (ref or {}).get("metrics") or {}
    likes, comments = m.get("likes"), m.get("comments")
    out = {"likes": likes, "comments": comments}
    if not isinstance(likes, (int, float)):
        out.update({"level": "unknown", "label": "未提供点赞数据，不做爆款验证", "verified": False})
        return out
    likes = int(likes)
    comments = int(comments) if isinstance(comments, (int, float)) else None
    if likes >= 1000000:
        level, label = "phenomenon", "现象级爆款（100 万+赞）"
    elif likes >= 100000:
        level, label = "verified", "爆款已验证（10 万+赞）"
    elif likes >= 10000:
        level, label = "hit", "高互动（1 万+赞）"
    elif likes >= 1000:
        level, label = "rising", "小爆款（1 千+赞）"
    else:
        level, label = "plain", "常规互动（不足 1 千赞）"
    ratio = round(comments / float(likes), 4) if comments and likes else None
    out.update({"level": level, "label": label, "verified": likes >= 100000, "comment_like_ratio": ratio})
    return out


def match_formula(formulas, ref, hook, shots, strengths, hint):
    full = " ".join([str(hook.get("text", "")), str(hook.get("visual", "")), ref.get("title", "")] +
                    [str(s.get("text", "")) + " " + str(s.get("visual", "")) for s in shots] + list(strengths or []))
    cat = str(ref.get("category", "") or "")
    if hint:
        for f in formulas:
            if f["id"] == hint:
                return {"id": f["id"], "name": f["name"], "confidence": 1.0, "matched_signals": ["人工指定"],
                        "beats": [b["role"] for b in f["beats"]], "beat_labels": [b["label"] for b in f["beats"]],
                        "rhythm": f.get("rhythm", {})}
    best, best_s = None, -1.0
    for f in formulas:
        hits = [s for s in f.get("signals", []) if s and s in full]
        s = len(hits) * 1.0 + (2.0 if cat and cat in f.get("best_for", []) else 0.0)
        if s > best_s:
            best, best_s = f, s
    hits = [s for s in best.get("signals", []) if s and s in full]
    conf = round(len(hits) / (len(hits) + 2.5), 2)
    return {"id": best["id"], "name": best["name"], "confidence": conf, "matched_signals": hits[:8],
            "beats": [b["role"] for b in best["beats"]], "beat_labels": [b["label"] for b in best["beats"]],
            "rhythm": best.get("rhythm", {})}


def analyze(data):
    ref = data.get("reference", {}) or {}
    hook = data.get("hook", {}) or {}
    shots = sorted(data.get("shots", []) or [], key=lambda s: float(s.get("t0", 0)))
    strengths = data.get("strengths", []) or []
    weak = data.get("weak_spots", []) or []
    if not shots:
        raise SystemExit("teardown 输入缺少 shots[]：至少填 3 个镜头（t0/t1/camera/text/sfx/transition）")
    dur = float(ref.get("duration") or max(float(s.get("t1", 0)) for s in shots))
    n = len(shots)
    lens = [max(0.1, float(s.get("t1", 0)) - float(s.get("t0", 0))) for s in shots]
    avg_len, max_len = dur / n, max(lens)
    cams = [str(s.get("camera", "static")) for s in shots]
    cam_mix = {}
    for c in cams:
        cam_mix[c] = cam_mix.get(c, 0) + 1
    trans = [str(s.get("transition", "cut")) for s in shots[1:] if str(s.get("transition", "cut")) != "cut"]
    sizes = sorted(set(str(s.get("shot_size", "")) for s in shots if s.get("shot_size")))
    sfx = [str(s.get("sfx", "none")) for s in shots if str(s.get("sfx", "none")) not in ("", "none")]
    sfx_density = len(sfx) / dur * 10.0
    chars = sum(cjk_len(s.get("text", "")) for s in shots)
    cps = chars / dur
    texts_ratio = sum(1 for s in shots if cjk_len(s.get("text", "")) > 0) / n

    hook_score, hook_detail = analyze_hook(hook, [s.get("text", "") for s in shots])
    r = 0
    r += 40 if 2.2 <= avg_len <= 4.2 else (30 if 1.6 <= avg_len <= 5.0 else 18)
    r += 20 if len(sizes) >= 3 else (12 if len(sizes) == 2 else 6)
    u = len(set(trans))
    r += 20 if u >= 3 else (14 if u == 2 else (8 if u == 1 else 0))
    r += 20 if max_len <= 6 else (12 if max_len <= 8 else 6)
    rhythm_score = clamp(r, 0, 100)

    s = 30 if sfx else 0
    s += 30 if 2.0 <= sfx_density <= 9.0 else (20 if 1.0 <= sfx_density <= 12.0 else 10)
    s += 15 if any(x in ("impact", "whoosh") for x in sfx) else 0
    s += 15 if any(x in ("chime", "ding") for x in sfx) else 0
    s += 10 if "riser" in sfx else ((5 if "pop" in sfx else 0))
    sound_score = clamp(s, 0, 100)

    i = 50 if 3.0 <= cps <= 6.5 else (35 if 2.0 <= cps <= 8.0 else 20)
    i += 30 if texts_ratio >= 0.95 else (18 if texts_ratio >= 0.7 else 8)
    i += 20 if (chars / n) <= 22 else 10
    info_score = clamp(i, 0, 100)

    static_ratio = sum(1 for c in cams if c == "static") / n
    p_cam = 40 if len(cam_mix) >= 3 else (25 if len(cam_mix) == 2 else 10)
    p_move = 30 if (1 - static_ratio) >= 0.6 else 15
    p_open = 15 if str(shots[0].get("sfx", "none")) not in ("", "none") else 0
    p_trans = 15 if len(trans) >= 2 else (8 if len(trans) == 1 else 0)
    p = p_cam + p_move + p_open + p_trans
    packaging_score = clamp(p, 0, 100)

    overall = int(round(0.30 * hook_score + 0.22 * rhythm_score + 0.16 * sound_score + 0.16 * info_score + 0.16 * packaging_score))
    grade = grade_of(overall)
    legacy = {"version": "2.0", "scores": {
        "hook": hook_score, "rhythm": rhythm_score, "sound": sound_score, "info": info_score,
        "packaging": packaging_score, "overall": overall, "grade": grade}}

    # ---- v2.1 校准口径（新旧并存；旧分完整保留在 legacy 里）----
    opt = str(data.get("scoring_profile") or "auto").strip().lower()
    if opt in ("oral_tutorial", "oral-tutorial", "oral", "tutorial"):
        profile = "oral_tutorial"
    elif opt in ("standard", "legacy", "v2.0", "v20"):
        profile = "standard"
    else:
        # 自动判定：全片 0 音效 + 0 转场（纯口播/硬切教程的典型形态）→ 口播教程类宽容口径；否则等同 v2.0
        profile = "oral_tutorial" if (not sfx and not trans) else "standard"
    cal = {"hook": hook_score, "rhythm": rhythm_score, "sound": sound_score, "info": info_score, "packaging": packaging_score}
    notes, adjusted = [], []
    if profile == "oral_tutorial":
        if not sfx:
            cal["sound"] = ORAL_SOUND_BASELINE
            adjusted.append("sound")
            notes.append("声音设计：全片无音效（口播教程类常态），不再按 0 分惩罚，改按中性基准 %d 计（旧口径 %d）" % (ORAL_SOUND_BASELINE, sound_score))
        if not trans:
            core, core_max = p_cam + p_move + p_open, 85   # 40 + 30 + 15（去掉已被节奏维扣过的转场 15 分）
            cal["packaging"] = int(round(100.0 * core / core_max))
            adjusted.append("packaging")
            notes.append("包装质量：无转场已在「镜头节奏」扣过分，包装维度不再重复扣分，按剩余 85 分制折算为 %d（旧口径 %d）" % (cal["packaging"], packaging_score))
        if not notes:
            notes.append("命中口播教程类宽容口径，但本片有音效也有转场，各项与旧口径一致")
    else:
        notes.append("未触发口播教程类宽容口径（%s），沿用 v2.0 规则" % ("显式指定 standard" if opt in ("standard", "legacy", "v2.0", "v20") else "有音效或有转场"))
    overall_new = int(round(sum(WEIGHTS[k] * cal[k] for k in WEIGHTS)))
    grade_new = grade_of(overall_new)
    cal_scores = dict(cal, overall=overall_new, grade=grade_new, profile=profile,
                      profile_label=("口播教程类宽容口径 v2.1" if profile == "oral_tutorial" else "标准口径 v2.1（等同 v2.0）"),
                      adjusted=adjusted, legacy_overall=overall, legacy_grade=grade)
    vv = viral_verification(ref)
    formula = match_formula(load_formulas(), ref, hook, shots, strengths, str(data.get("formula_hint", "") or ""))

    benchmarks = {
        "hook_sec": round(float(hook.get("end", 3.0) or 3.0), 2),
        "payoff_at": round(float(hook.get("payoff_at", hook.get("end", 3.0)) or 3.0), 2),
        "avg_shot_sec": round(avg_len, 2),
        "max_shot_sec": round(max_len, 2),
        "sfx_density_per_10s": round(sfx_density, 2),
        "chars_per_sec": round(cps, 2),
        "transitions": sorted(set(trans)),
        "camera_mix": cam_mix,
        "formula_id": formula["id"],
        "formula_name": formula["name"],
        "formula_beats": formula["beats"],
    }
    playbook = []
    playbook.append("黄金三秒：前 %.1fs 用「%s」钩子（%s），第 %.1fs 前必须给到第一个结果/反转。" % (
        benchmarks["hook_sec"], HOOK_TYPES.get(str(hook.get("type", "")), "自定义钩子"), clean(hook.get("text", "")) or "一句话钩子", benchmarks["payoff_at"]))
    playbook.append("镜头节奏：平均 %.2fs 一镜（最长 %.2fs），全片 %d 镜；每镜只讲一件事。" % (avg_len, max_len, n))
    playbook.append("运镜配比：%s；至少 3 种运镜交替，避免连续同景别。" % "、".join("%s×%d" % (k, v) for k, v in sorted(cam_mix.items(), key=lambda kv: -kv[1])))
    if trans:
        playbook.append("转场词表：%s；转场只服务节拍，不要每镜都炫技。" % "、".join(sorted(set(trans))))
    playbook.append("音效密度：每 10 秒约 %.1f 个（全片 %d 个：%s）；开场冲击 → 切场 whoosh → 强调 ding/pop → 收尾 chime。" % (
        sfx_density, len(sfx), "、".join(sorted(set(sfx))) or "无"))
    playbook.append("文案密度：每秒 %.1f 字，配速适合口语朗读；单镜字幕别超过 2 行。" % cps)
    playbook.append("公式套用：%s（%s）→ 节拍 %s。" % (formula["name"], formula["id"], " → ".join(formula["beats"])))
    if strengths:
        playbook.append("必须继承的优点：" + "；".join(strengths))
    if weak:
        playbook.append("不要照抄的弱点：" + "；".join(weak))

    return {
        "schema_version": 2, "generated_by": "douyin-video-studio/viral_teardown.py", "scoring_version": SCORING_VERSION,
        "reference": ref, "hook": dict(hook, score=hook_score, score_detail=hook_detail, type_label=HOOK_TYPES.get(str(hook.get("type", "")), "自定义")),
        "formula": formula, "benchmarks": benchmarks,
        "scores": cal_scores,
        "legacy": legacy,
        "scoring": {"version": SCORING_VERSION, "profile": profile, "notes": notes, "weights": WEIGHTS},
        "viral_verification": vv,
        "playbook": playbook, "strengths": strengths, "weak_spots": weak, "shots": shots,
    }


def to_md(t):
    r = t["reference"]; b = t["benchmarks"]; s = t["scores"]; f = t["formula"]
    leg = (t.get("legacy") or {}).get("scores") or {}
    sc = t.get("scoring") or {}
    vv = t.get("viral_verification") or {}
    adjusted = s.get("adjusted") or []
    L = []
    L.append("# 爆款拆解报告：%s" % (r.get("title") or "未命名对标视频"))
    L.append("")
    L.append("> 作者：%s ｜ 平台：%s ｜ 时长：%.1fs ｜ 类目：%s ｜ 综合 **%s 分（%s 级）** ｜ 旧口径 v2.0：%s 分（%s 级） ｜ 爆款验证：**%s**" % (
        r.get("author") or "-", r.get("platform") or "-", float(r.get("duration") or 0), r.get("category") or "-",
        s["overall"], s["grade"], leg.get("overall", s["overall"]), leg.get("grade", s["grade"]), vv.get("label") or "-"))
    L.append("")
    L.append("## 一、五项评分（%s；括号内为 v2.0 旧口径）" % (s.get("profile_label") or "v2.1 校准口径"))
    L.append("")
    L.append("| 维度 | 得分（v2.1） | 旧口径（v2.0） | 说明 |")
    L.append("| --- | --- | --- | --- |")
    L.append("| 黄金三秒 | %d | %d | 时长 %.1fs / 首结果 %.1fs / 文案力度 %d/30 / 画面 %d/15 |" % (
        s["hook"], leg.get("hook", s["hook"]), b["hook_sec"], b["payoff_at"], t["hook"]["score_detail"]["text_power"], t["hook"]["score_detail"]["visual"]))
    L.append("| 镜头节奏 | %d | %d | 平均 %.2fs 一镜，最长 %.2fs，%d 个镜头 |" % (
        s["rhythm"], leg.get("rhythm", s["rhythm"]), b["avg_shot_sec"], b["max_shot_sec"], len(t["shots"])))
    L.append("| 声音设计 | %d | %d | 每 10 秒 %.1f 个音效，类型：%s%s |" % (
        s["sound"], leg.get("sound", s["sound"]), b["sfx_density_per_10s"],
        "、".join(sorted(set(x.get("sfx", "") for x in t["shots"] if x.get("sfx") not in (None, "", "none")))) or "无",
        "；全片无音效按中性基准 60 计" if "sound" in adjusted else ""))
    L.append("| 信息密度 | %d | %d | 每秒 %.1f 字 |" % (s["info"], leg.get("info", s["info"]), b["chars_per_sec"]))
    L.append("| 包装质量 | %d | %d | 运镜 %s，转场 %s%s |" % (
        s["packaging"], leg.get("packaging", s["packaging"]), b["camera_mix"], "、".join(b["transitions"]) or "无",
        "；无转场不在包装重复扣分（按剩余 85 分制折算）" if "packaging" in adjusted else ""))
    L.append("| **综合** | **%d（%s）** | %d（%s） | 权重 30 / 22 / 16 / 16 / 16 |" % (
        s["overall"], s["grade"], leg.get("overall", s["overall"]), leg.get("grade", s["grade"])))
    L.append("")
    if (sc.get("notes") or []):
        L.append("**口径校准说明**（评分口径：%s；版本 v%s，旧分保留在 `legacy.scores`）" % (
            "口播教程类宽容口径" if sc.get("profile") == "oral_tutorial" else "标准口径（未触发宽容）", sc.get("version", SCORING_VERSION)))
        for x in sc["notes"]:
            L.append("- %s" % x)
        L.append("")
    L.append("**爆款验证**：%s（点赞 %s · 评论 %s）—— 工艺分衡量「做得好不好」，爆款验证看「市场认不认」，两者分开读。" % (
        vv.get("label") or "-", vv.get("likes") if vv.get("likes") is not None else "未提供",
        vv.get("comments") if vv.get("comments") is not None else "未提供"))
    L.append("")
    L.append("## 二、黄金三秒")
    L.append("")
    L.append("- 钩子类型：**%s**（%s）" % (t["hook"].get("type_label") or "-", t["hook"].get("type") or "-"))
    L.append("- 钩子文案：%s" % clean(t["hook"].get("text", "")))
    L.append("- 钩子画面：%s" % (t["hook"].get("visual") or "-"))
    L.append("- 承诺/回报点：t=%.2fs（钩子时长 %.2fs）" % (b["payoff_at"], b["hook_sec"]))
    hd = t["hook"].get("score_detail") or {}
    if hd.get("tips"):
        L.append("- 改进建议：")
        for x in hd["tips"]:
            L.append("  - %s" % x)
        rws = hd.get("rewrites") or []
        if rws:
            L.append("- 改写模板：%s" % rws[0]["template"])
        if hd.get("rewrite_best"):
            rb = hd["rewrite_best"]
            L.append("- 改写示例：「%s」→ 规则预估 **%d 分**（%+d；只改文案，不动时长/画面/人工分）" % (rb["text"], rb["score"], rb["delta"]))
    L.append("")
    L.append("## 三、爆款公式")
    L.append("")
    L.append("**%s**（`%s`，匹配度 %.2f，命中信号：%s）" % (f["name"], f["id"], f["confidence"], "、".join(f["matched_signals"]) or "-"))
    L.append("")
    for i, lab in enumerate(f["beat_labels"]):
        L.append("%d. `%s` %s" % (i + 1, f["beats"][i], lab))
    L.append("")
    L.append("## 四、逐镜记录")
    L.append("")
    L.append("| # | 时间 | 景别 | 运镜 | 转场 | 音效 | 文案 |")
    L.append("| --- | --- | --- | --- | --- | --- | --- |")
    for i, x in enumerate(t["shots"]):
        L.append("| %d | %.1f–%.1f | %s | %s | %s | %s | %s |" % (i + 1, float(x.get("t0", 0)), float(x.get("t1", 0)), x.get("shot_size") or "-", x.get("camera") or "-", x.get("transition") or "-", x.get("sfx") or "-", clean(x.get("text", ""))[:26]))
    L.append("")
    L.append("## 五、对标执行清单（直接喂给 plan_direction.py --teardown）")
    L.append("")
    for x in t["playbook"]:
        L.append("- %s" % x)
    L.append("")
    L.append("## 六、优点 / 不照抄的弱点")
    L.append("")
    for x in t["strengths"]:
        L.append("- ✅ %s" % x)
    for x in t["weak_spots"]:
        L.append("- ⚠️ %s" % x)
    return "\n".join(L) + "\n"


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--in", dest="inp", default="")
    ap.add_argument("--example", action="store_true")
    ap.add_argument("--out", default="")
    ap.add_argument("--md", default="")
    ap.add_argument("--quiet", action="store_true")
    a = ap.parse_args()
    if a.example and not a.inp:
        a.inp = os.path.join(ASSETS, "templates", "teardown.example.json")
    if not a.inp:
        ap.error("需要 --in teardown_input.json 或 --example")
    data = load_json(os.path.abspath(a.inp))
    if not data:
        raise SystemExit("读不到输入: " + a.inp)
    t = analyze(data)
    out = os.path.abspath(a.out) if a.out else os.path.join(os.path.dirname(os.path.abspath(a.inp)), "teardown.json")
    md = os.path.abspath(a.md) if a.md else os.path.splitext(out)[0] + ".md"
    json.dump(t, open(out, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    open(md, "w", encoding="utf-8").write(to_md(t))
    if not a.quiet:
        s = t["scores"]; leg = (t.get("legacy") or {}).get("scores") or {}; vv = t.get("viral_verification") or {}
        print("TEARDOWN | 综合 %d（%s）[旧口径 v2.0 %d（%s）] | 爆款验证 %s | 钩子 %d 节奏 %d 声音 %d 信息 %d 包装 %d | 口径 %s | 公式 %s | 平均镜头 %.2fs | 音效密度 %.1f/10s" % (
            s["overall"], s["grade"], leg.get("overall", s["overall"]), leg.get("grade", s["grade"]), vv.get("label") or "-",
            s["hook"], s["rhythm"], s["sound"], s["info"], s["packaging"], s.get("profile"), t["formula"]["id"], t["benchmarks"]["avg_shot_sec"], t["benchmarks"]["sfx_density_per_10s"]))
        hd = t["hook"].get("score_detail") or {}
        if hd.get("rewrite_best"):
            rb = hd["rewrite_best"]
            print("  hook rewrite: 「%s」 -> 规则预估 %d 分（%+d，补齐 %s）" % (rb["text"], rb["score"], rb["delta"], "+".join(rb["fixes"])))
        print("  ->", out)
        print("  ->", md)


if __name__ == "__main__":
    main()