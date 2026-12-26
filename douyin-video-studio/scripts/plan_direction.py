# -*- coding: utf-8 -*-
"""自动导演：读 timeline + brief(+爆款拆解 teardown) → 输出 direction.json / direction.js / direction.md。

全自动决定：
  · 黄金三秒：首句钩子评分、钩子类型、首结果时间点、改进建议（0–3s 规则）
  · 影视级运镜：每个节拍用哪种镜头语言（hook_punch / dolly_in / snap_zoom / pull_out / pan_right / orbit / rack_focus …）+ 缩放强度 k + 变焦锚点 (fx,fy)
  · 转场：每拍入场用 cut / push_up / zoom_punch / whip_left / whip_right / flash / blur_dissolve（flash 10s 内最多 1 次）
  · 音效：什么时候加什么（impact / riser / whoosh / whip / pop / click / tick / ding / chime / sparkle）与增益、声像、密度上限
  · 字幕入场动画、震动强调
  · 对标校验：与 teardown 的钩子时长 / 平均镜头 / 音效密度逐项比对
确定性：无随机数、无网络；同一输入永远得到同一输出。app.js 在 window.setTime(t) 里按 direction 计算变换（无 CSS 动画）。

用法:
  python plan_direction.py --project <proj> [--brief brief.json] [--teardown teardown.json] [--category tech]
  python plan_direction.py --print-hook-strategies [--hook-strategies path] [--json] [--compare-default]   # v2.6-v2.8 只读诊断，不写文件
"""
import argparse, copy, json, os, re, sys

SKILL = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SCRIPTS = os.path.join(SKILL, "scripts")
ASSETS = os.path.join(SKILL, "assets")
sys.path.insert(0, SCRIPTS)
from build_captions import write_js
from viral_teardown import (analyze_hook, clean, match_formula, HOOK_TYPES,
                            _score_hook_text, _hook_gaps, _append_hook_tail, HOOK_REWRITE_TAILS)
from brand_kits import resolve_brand_kit, apply_brand_css, brand_payload

ROLE_LABELS = {"hook": "开场钩子", "pain": "痛点/放大", "demo": "演示/步骤", "proof": "实证/数据",
               "reveal": "揭示/结论", "ending": "收口", "info": "说明"}
ROLE_K = {"hook": 1.15, "pain": 1.0, "demo": 1.0, "proof": 1.05, "reveal": 1.0, "ending": 0.8, "info": 0.9}
TRANS_DUR = {"cut": 0.0, "push_up": 0.32, "zoom_punch": 0.26, "whip_left": 0.30, "whip_right": 0.30, "flash": 0.30, "blur_dissolve": 0.38}
PRIORITY = {"impact": 100, "chime": 95, "riser": 85, "whip": 80, "whoosh": 78, "ding": 76, "pop": 75, "click": 74, "sparkle": 50, "tick": 20}
SFX_GAIN_RANGE = (-30.0, -8.0)
CAT_ORDER = ["general", "tech", "knowledge", "food", "beauty", "ecommerce", "travel", "story", "finance", "education"]
HOOK_VISUAL = "首帧大字或核心画面直接可见（模板首帧即有标题与窗口动效）"
HOOK_BG_RE = re.compile(
    r"^(?:(?:大家好|哈喽|hello|hi|各位|今天|最近|很多人|有人问|本期|给大家|跟大家|给大家分享一下|分享一下|介绍一下)[，,、\s]*)+",
    re.I,
)
HOOK_TAIL_FILLER_RE = re.compile(r"(?:真的很重要|非常重要|特别重要|很重要|真的|非常|特别)[。！!？?]*$")
HOOK_QEND_RE = re.compile(r"(?:吗)?[?？。.!！]+$")
# v2.3 多候选改写：每类缺口给 4 种结果词/数字尾，全部用 analyze_hook 同一把规则尺打分后选最优
HOOK_CANDIDATE_TAILS = {
    "number": ["3步搞定", "10秒搞定", "3步看懂", "10秒直接解决"],
    "payoff": ["照着做就能搞定", "一眼看懂", "直接解决", "直接少走弯路"],
    "both": ["3步搞定", "10秒搞定", "3步直接解决", "10秒一眼看懂"],
}
# v2.4 按类目/钩子类型追加候选尾与提示：仍只用 _score_hook_text 同一把尺，不改阈值与 JSON 键集合
HOOK_CATEGORY_TAILS = {
    "tech": ["3步直接搞定卡顿", "10秒一键搞定", "3步直接搞定", "10秒直接省事"],
    "knowledge": ["3步一眼看懂不踩坑", "3步直接解决", "10秒一眼看懂"],
    "food": ["3步搞定不踩坑", "10秒直接搞定", "3步一眼看懂"],
    "beauty": ["7天直接变美不踩坑", "3步搞定", "10秒直接搞定"],
    "ecommerce": ["3步省钱不踩坑", "10秒搞定", "39元直接省下"],
    "travel": ["3步避坑直接省下", "10秒搞定路线", "3步一眼看懂"],
    "story": ["3步告别遗憾不再痛", "3句话直接讲透", "3步搞定"],
    "finance": ["3步省下不亏", "10步搞定", "10秒一眼看懂"],
    "education": ["3步搞定作业不踩坑", "10秒一眼看懂", "3步直接解决"],
    "general": [],
}
HOOK_TYPE_TAILS = {
    "question": ["3步直接解决", "10秒一眼看懂"],
    "contrarian": ["3步直接搞定", "10秒直接省事"],
    "number_list": ["3步搞定", "10步搞定"],
    "result_first": ["3步直接省下", "10秒搞定"],
    "identity_callout": ["3步搞定", "10秒直接解决"],
    "pain_point": ["3步直接搞定痛点", "10秒直接搞定"],
    "benefit": ["3步直接省下", "10秒搞定"],
    "curiosity": ["3步搞定", "10秒一眼看懂"],
}
HOOK_CATEGORY_TIPS = {
    "tech": "科技类钩子：先点具体痛点（卡顿/占空间/弹窗），再补数字步骤与结果，首句别塞参数",
    "knowledge": "知识类钩子：先抛反常识或提问，再给数字与明确回报，别从定义讲起",
    "food": "美食类钩子：先亮口感/结果或点名人群，再补数字做法，别先做自我介绍",
    "beauty": "美妆类钩子：用前后对比或反常识开场，再补数字与变美结果",
    "ecommerce": "电商类钩子：先亮到手价/省钱结果与数字，别先用参数铺垫",
    "travel": "旅行类钩子：结果或避坑前置，再补数字路线/省钱回报",
    "story": "故事类钩子：先给冲突或情绪痛点，再留结果悬念，仍要补数字与回报",
    "finance": "财经类钩子：先给数字收益或损失，再补反常识/痛点，别先讲背景",
    "education": "教育类钩子：先点家长/孩子痛点，再补数字结果与具体做法",
    "general": "通用类钩子：优先痛点/提问 + 数字结果，首句别做背景铺垫",
}
HOOK_TYPE_TIPS = {
    "question": "提问类钩子：问句后 2–3 秒内必须接数字或结果词，别只问不给答案",
    "contrarian": "反常识类钩子：先破误区，再补数字和结果词",
    "number_list": "数字清单类钩子：数字放前半句，并补一个明确结果词",
    "result_first": "结果前置类钩子：第一句直接给数字结果，再补受众「你」",
    "identity_callout": "点名人群类钩子：点名「你/某类人」后立刻补数字与结果",
    "pain_point": "痛点类钩子：先点具体痛点，再补数字与结果词",
    "benefit": "利益承诺类钩子：把好处量化成数字，并加受众「你」",
    "curiosity": "悬念类钩子：悬念后尽快给数字/结果回报，别拖到 3 秒后",
}


def load_json(p, default=None):
    try:
        return json.load(open(p, encoding="utf-8"))
    except Exception:
        return default


def clamp(x, a, b):
    return max(a, min(b, x))


def detect_category(cats, corpus_text, category_hint=""):
    if category_hint and category_hint in cats:
        return category_hint, "指定"
    low = corpus_text.lower()
    best, best_n = "general", 0
    for cid in CAT_ORDER:
        c = cats[cid]
        n = sum(1 for kw in c.get("keywords", []) if kw and kw.lower() in low)
        if n > best_n:
            best, best_n = cid, n
    return best, ("关键词命中 %d 个" % best_n if best_n else "无关键词命中，用通用包")


def infer_role(text):
    t = clean(text)
    if re.search(r"其实|关键|真正|核心|原来|记住|总结|一句话|归根结底|所以|本质", t):
        return "reveal"
    if re.search(r"数据|实测|结果|统计|准确率|提升|省了|省下|一共|万|％|%|倍|条|帧", t):
        return "proof"
    if re.search(r"看|演示|点|打开|步骤|先|然后|再|这里|设置|操作|直接|试试|首页|页面|按钮|扫描|检查", t):
        return "demo"
    if re.search(r"痛|怕|烦|难|错|坑|风险|问题|麻烦|亏|卡|慢|脏|乱", t):
        return "pain"
    return "info"


def build_beats(timeline):
    cues = timeline.get("cues", {})
    cues = sorted(cues.values() if isinstance(cues, dict) else cues, key=lambda c: float(c.get("start", 0)))
    total = float(timeline.get("total", 12.0))
    meta = timeline.get("meta", {}) or {}
    raw = []
    if meta.get("scenes"):
        for i, sc in enumerate(sorted(meta["scenes"], key=lambda s: float(s.get("t0", 0)))):
            raw.append({"t0": float(sc.get("t0", 0)), "t1": float(sc.get("t1", total)), "text": sc.get("text", ""), "cue_id": sc.get("id", "S%d" % (i + 1)),
                        "role": sc.get("role", ""), "focus": sc.get("focus"), "title": sc.get("title", "")})
    else:
        n = len(cues)
        for i, c in enumerate(cues):
            s = 0.0 if i == 0 else max(0.0, float(c.get("start", 0)) - 0.25)
            e = total if i == n - 1 else max(s + 0.8, float(cues[i + 1].get("start", 0)) - 0.25)
            raw.append({"t0": s, "t1": e, "text": c.get("text", ""), "cue_id": c.get("id", "N%02d" % (i + 1)),
                        "role": c.get("role", ""), "focus": c.get("focus"), "cue_start": float(c.get("start", 0))})
        if raw and raw[0]["t1"] > 3.35:
            f = raw[0]
            hook = dict(f, t0=0.0, t1=3.0, cont=False)
            rest = dict(f, t0=3.0, t1=f["t1"], role=f.get("role") or "pain", cont=True)
            raw = [hook, rest] + raw[1:]
    if not raw:
        raw = [{"t0": 0.0, "t1": total, "text": meta.get("sub", "") or meta.get("title", ""), "cue_id": "S1", "role": "hook"}]
    # 角色
    n = len(raw)
    for i, b in enumerate(raw):
        b["t0"] = max(0.0, round(float(b["t0"]), 3)); b["t1"] = round(min(total, max(b["t0"] + 0.4, float(b["t1"]))), 3)
        if n == 1:
            b["role"] = "hook"
        elif i == 0:
            b["role"] = "hook"
        elif i == n - 1:
            b["role"] = "ending"
        else:
            b["role"] = b.get("role") if b.get("role") in ROLE_LABELS else infer_role(b.get("text", ""))
    raw[-1]["t1"] = round(total, 3)
    return raw


def plan_cameras(beats, cat):
    prefs = cat.get("camera_prefs") or ["push_in", "pan_right", "dolly_in", "pull_out"]
    prev, pi = None, 0
    for i, b in enumerate(beats):
        role = b["role"]
        if role == "hook":
            preset = "hook_punch"
        elif role == "ending":
            preset = "pull_out" if prev != "pull_out" else "breathe"
        elif role in ("demo", "info"):
            preset = prefs[pi % len(prefs)]; pi += 1
            if preset == prev and len(prefs) > 1:
                preset = prefs[pi % len(prefs)]; pi += 1
        elif role == "proof":
            preset = "snap_zoom" if prev != "snap_zoom" else "dolly_in"
        elif role == "reveal":
            preset = "pull_out" if prev != "pull_out" else "snap_zoom"
        else:  # pain
            preset = "push_in" if prev != "push_in" else "rack_focus"
        k = round(clamp(float(cat.get("intensity", 0.8)) * ROLE_K.get(role, 1.0), 0.55, 1.5), 2)
        focus = b.get("focus")
        if isinstance(focus, (list, tuple)) and len(focus) == 2:
            fx, fy = float(focus[0]), float(focus[1])
        elif role == "hook":
            fx, fy = 0.5, 0.5
        else:
            fx = [0.5, 0.42, 0.58][i % 3] if role in ("demo", "info", "proof") else 0.5
            fy = 0.48 if role == "proof" else 0.5
        b["camera"] = {"preset": preset, "k": k, "fx": round(fx, 2), "fy": round(fy, 2)}
        prev = preset


def plan_transitions(beats, cat):
    allowed = [t for t in (cat.get("transitions") or ["push_up", "blur_dissolve"]) if t != "cut"]
    last_flash, ci = -99.0, 0
    for i, b in enumerate(beats):
        role = b["role"]
        t0 = b["t0"]
        if i == 0:
            tr = "cut"
        else:
            prev_role = beats[i - 1]["role"]
            if role == "ending":
                tr = "blur_dissolve" if "blur_dissolve" in allowed else allowed[0]
            elif role == "reveal" and float(cat.get("intensity", 0.8)) >= 0.85 and t0 - last_flash > 10.0:
                tr = "flash"
            elif prev_role == "hook":
                tr = "zoom_punch" if "zoom_punch" in allowed else allowed[0]
            elif role == prev_role and role in ("demo", "info"):
                tr = "whip_left" if (ci % 2 == 0) else "whip_right"
                if tr not in allowed:
                    tr = allowed[ci % len(allowed)]
                ci += 1
            elif {role, prev_role} & {"pain"} and {role, prev_role} & {"demo", "reveal"}:
                tr = "blur_dissolve" if "blur_dissolve" in allowed else allowed[ci % len(allowed)]
            else:
                tr = allowed[ci % len(allowed)]; ci += 1
            if prev_role == "hook" and role == "ending":
                tr = "blur_dissolve" if "blur_dissolve" in allowed else allowed[0]
        if tr == "flash":
            last_flash = t0
        b["transition_in"] = tr
        b["transition_dur"] = TRANS_DUR.get(tr, 0.3)


def _rewrite_variants(text, hook_type=""):
    """v2.3/v2.4 改写基底：原句 / 去开场铺垫 / 去口头填充 / 疑问收尾 / 保留首个子句 + 按钩子类型的受众/反常识/提问补全（仅候选，不改旁白）。"""
    raw = clean(text).strip()

    def strip_fillers(s):
        s = HOOK_TAIL_FILLER_RE.sub("", s).strip()
        for w in ("那么", "其实", "的话"):
            s = s.replace(w, "")
        return re.sub(r"[，,、]\s*$", "", s).strip(" ，,、")

    def first_clause(s):
        c = re.split(r"[，,。；;！!？?]", s, maxsplit=1)[0].strip(" ，,、")
        return c if len(c) >= 4 else ""

    opened = HOOK_BG_RE.sub("", raw).strip(" ，,、")
    variants, seen = [], set()

    def add(label, s):
        s = (s or "").strip(" ，,、")
        if s and s not in seen:
            seen.add(s)
            variants.append((label, s))

    add("原句直补", raw)
    if opened and opened != raw:
        add("去开场铺垫", opened)
    filled = strip_fillers(raw)
    if filled and filled != raw:
        add("去口头填充", filled)
    opened_filled = strip_fillers(opened) if opened else ""
    if opened_filled and opened_filled not in (raw, opened, filled):
        add("去开场+去填充", opened_filled)
    if HOOK_QEND_RE.search(raw):
        qcore = HOOK_QEND_RE.sub("", raw).strip(" ，,、")
        if qcore and qcore != raw:
            add("疑问收尾改写", qcore)
    short = first_clause(raw)
    if short and short != raw:
        add("保留首个子句", short)
    short_open = first_clause(opened) if opened else ""
    if short_open and short_open not in (raw, short):
        add("去开场+保留首个子句", short_open)
    # v2.4：按钩子类型补「你」/ 反常识 / 提问基底（仍由同一规则尺择优）
    if "我的" in raw:
        add("改成受众「你」", raw.replace("我的", "你的", 1))
    if ("你" not in raw and hook_type in ("identity_callout", "benefit", "result_first", "pain_point", "question")
            and not raw.startswith(("我", "我们", "今天", "大家", "给大家"))):
        add("补受众「你」", "你" + raw)
    if hook_type == "contrarian" and not re.search(r"别|不要|千万|其实|原来|竟然|误区|真相|居然", raw):
        add("反常识前缀", "其实" + raw)
    if hook_type == "question" and not re.search(r"[?？]|吗|为什么|怎么|到底|是不是", raw):
        qbase = raw.rstrip("。.!！，, ")
        if qbase:
            add("提问前缀", "为什么" + qbase + "？")
    return variants


HOOK_STRATEGIES_PATH = os.path.join(ASSETS, "hook-strategies.json")
HOOK_STRATEGY_SECTIONS = ("category_tails", "type_tails", "category_tips", "type_tips")
HOOK_STRATEGY_META_KEYS = ("version", "note")
HOOK_CATEGORY_KEYS = list(HOOK_CATEGORY_TAILS.keys())
HOOK_TYPE_KEYS = list(HOOK_TYPE_TAILS.keys())


def _add_strategy_warning(warnings, msg):
    if warnings is not None and msg not in warnings:
        warnings.append(msg)
    return msg


def _clean_tail_map(value, section="category_tails", warnings=None):
    out = {}
    is_category = section.startswith("category")
    known = set(HOOK_CATEGORY_KEYS if is_category else HOOK_TYPE_KEYS)
    kind = "类目" if is_category else "钩子类型"
    if not isinstance(value, dict):
        _add_strategy_warning(warnings, "%s 必须是对象，已忽略该节并回退内置默认" % section)
        return out
    for k, v in value.items():
        key = str(k).strip()
        if not key:
            _add_strategy_warning(warnings, "%s 含空键名，已忽略" % section)
            continue
        if key not in known:
            _add_strategy_warning(warnings, "%s 含未知%s键 '%s'，已忽略" % (section, kind, key))
            continue
        if not isinstance(v, list):
            _add_strategy_warning(warnings, "%s.%s 必须是字符串数组，已忽略该键并回退内置默认" % (section, key))
            continue
        cleaned, bad = [], 0
        for x in v:
            if isinstance(x, str) and x.strip():
                cleaned.append(x.strip())
            else:
                bad += 1
        if bad:
            _add_strategy_warning(warnings, "%s.%s 含 %d 个非字符串或空项，已忽略非法项" % (section, key, bad))
            if v and not cleaned:
                _add_strategy_warning(warnings, "%s.%s 无有效尾词，已忽略该键并回退内置默认" % (section, key))
                continue
        out[key] = cleaned
    return out


def _clean_tip_map(value, section="category_tips", warnings=None):
    out = {}
    is_category = section.startswith("category")
    known = set(HOOK_CATEGORY_KEYS if is_category else HOOK_TYPE_KEYS)
    kind = "类目" if is_category else "钩子类型"
    if not isinstance(value, dict):
        _add_strategy_warning(warnings, "%s 必须是对象，已忽略该节并回退内置默认" % section)
        return out
    for k, v in value.items():
        key = str(k).strip()
        if not key:
            _add_strategy_warning(warnings, "%s 含空键名，已忽略" % section)
            continue
        if key not in known:
            _add_strategy_warning(warnings, "%s 含未知%s键 '%s'，已忽略" % (section, kind, key))
            continue
        if not isinstance(v, str):
            _add_strategy_warning(warnings, "%s.%s 必须是字符串，已忽略该键并回退内置默认" % (section, key))
            continue
        out[key] = v.strip()
    return out


def hook_strategies_path():
    """钩子策略配置路径：显式环境变量 > 资产目录 hook-strategies.json。"""
    return os.environ.get("DOUYIN_HOOK_STRATEGIES_PATH") or HOOK_STRATEGIES_PATH


def _default_hook_strategies():
    return {
        "category_tails": copy.deepcopy(HOOK_CATEGORY_TAILS),
        "type_tails": copy.deepcopy(HOOK_TYPE_TAILS),
        "category_tips": copy.deepcopy(HOOK_CATEGORY_TIPS),
        "type_tips": copy.deepcopy(HOOK_TYPE_TIPS),
    }


DEFAULT_HOOK_STRATEGIES = _default_hook_strategies()


def _strategies_diff(effective):
    """与内置默认逐键对比，返回实际生效的覆写项（仅列有差异的键）。"""
    out = {}
    for section in HOOK_STRATEGY_SECTIONS:
        eff = effective.get(section) if isinstance(effective, dict) and isinstance(effective.get(section), dict) else {}
        dflt = DEFAULT_HOOK_STRATEGIES[section]
        changed = {}
        for k in sorted(set(dflt) | set(eff)):
            if eff.get(k, "__missing__") != dflt.get(k, "__missing__"):
                changed[k] = eff.get(k)
        if changed:
            out[section] = changed
    return out


def hook_strategies_default_diff(effective):
    """与内置默认逐键对比，返回按策略表分组的确定性差异摘要（只读，不修改入参）。"""
    src = effective if isinstance(effective, dict) else {}
    sections = {}
    added_keys, changed_keys, missing_keys = [], [], []
    total = 0
    for section in HOOK_STRATEGY_SECTIONS:
        eff_sec = src.get(section) if isinstance(src.get(section), dict) else {}
        dflt_sec = DEFAULT_HOOK_STRATEGIES[section]
        added = sorted(set(eff_sec) - set(dflt_sec))
        missing = sorted(set(dflt_sec) - set(eff_sec))
        changed = []
        for k in sorted(set(eff_sec) & set(dflt_sec)):
            if eff_sec[k] != dflt_sec[k]:
                changed.append({"key": k, "default": copy.deepcopy(dflt_sec[k]),
                                "effective": copy.deepcopy(eff_sec[k])})
        added_keys.extend("%s.%s" % (section, k) for k in added)
        changed_keys.extend("%s.%s" % (section, item["key"]) for item in changed)
        missing_keys.extend("%s.%s" % (section, k) for k in missing)
        count = len(added) + len(changed) + len(missing)
        total += count
        sections[section] = {
            "identical": count == 0,
            "diff_count": count,
            "added": added,
            "changed": changed,
            "missing": missing,
        }
    return {
        "identical": total == 0,
        "total_diff_keys": total,
        "added_keys": added_keys,
        "changed_keys": changed_keys,
        "missing_keys": missing_keys,
        "sections": sections,
    }


def format_hook_strategies_default_diff(effective):
    """把生效策略与内置默认的逐键差异渲染为确定性只读文本（--compare-default）。"""
    src = effective if isinstance(effective, dict) else {}
    diff = hook_strategies_default_diff(src)
    if diff["identical"]:
        lines = ["diff_vs_default: identical（与内置默认一致）"]
    else:
        lines = ["diff_vs_default: %d changed, %d added, %d missing" % (
            len(diff["changed_keys"]), len(diff["added_keys"]), len(diff["missing_keys"]))]
    for section in HOOK_STRATEGY_SECTIONS:
        sec = diff["sections"][section]
        lines.append("  - %s: diff=%d (added=%d changed=%d missing=%d)" % (
            section, sec["diff_count"], len(sec["added"]), len(sec["changed"]), len(sec["missing"])))
        eff_sec = src.get(section) if isinstance(src.get(section), dict) else {}
        for k in sec["added"]:
            lines.append("    + %s = %s" % (k, json.dumps(eff_sec.get(k), ensure_ascii=False)))
        for item in sec["changed"]:
            lines.append("    ~ %s: %s -> %s" % (
                item["key"], json.dumps(item["default"], ensure_ascii=False),
                json.dumps(item["effective"], ensure_ascii=False)))
        for k in sec["missing"]:
            lines.append("    - %s (default = %s)" % (
                k, json.dumps(DEFAULT_HOOK_STRATEGIES[section].get(k), ensure_ascii=False)))
    return "\n".join(lines)


def _strategies_counts(effective):
    cat_tails = effective.get("category_tails") or {}
    cat_tips = effective.get("category_tips") or {}
    type_tails = effective.get("type_tails") or {}
    type_tips = effective.get("type_tips") or {}
    category_counts, type_counts = {}, {}
    for k in HOOK_CATEGORY_KEYS:
        tv = cat_tails.get(k) if isinstance(cat_tails.get(k), list) else []
        pv = cat_tips.get(k) if isinstance(cat_tips.get(k), str) else ""
        category_counts[k] = {"tails": len(tv), "tips": 1 if pv else 0}
    for k in HOOK_TYPE_KEYS:
        tv = type_tails.get(k) if isinstance(type_tails.get(k), list) else []
        pv = type_tips.get(k) if isinstance(type_tips.get(k), str) else ""
        type_counts[k] = {"tails": len(tv), "tips": 1 if pv else 0}
    return {
        "category_tails": {"keys": len(HOOK_CATEGORY_KEYS), "tails": sum(v["tails"] for v in category_counts.values())},
        "category_tips": {"keys": len(HOOK_CATEGORY_KEYS), "tips": sum(v["tips"] for v in category_counts.values())},
        "type_tails": {"keys": len(HOOK_TYPE_KEYS), "tails": sum(v["tails"] for v in type_counts.values())},
        "type_tips": {"keys": len(HOOK_TYPE_KEYS), "tips": sum(v["tips"] for v in type_counts.values())},
    }, category_counts, type_counts


def _make_strategy_report(resolved_path, origin, loaded, fallback_reason, warnings, strategies):
    if loaded:
        source = origin if origin in ("explicit", "env") else "default"
        source_label = {
            "explicit": "指定路径（--hook-strategies）",
            "env": "环境变量 DOUYIN_HOOK_STRATEGIES_PATH 指定",
            "default": "默认资产配置（assets/hook-strategies.json）",
        }[source]
    else:
        source = "fallback_builtin"
        source_label = "内置回退（%s）" % (fallback_reason or "配置不可用")
    overrides = _strategies_diff(strategies)
    counts, category_counts, type_counts = _strategies_counts(strategies)
    return {
        "source": source,
        "source_label": source_label,
        "path": resolved_path,
        "origin": origin,
        "loaded": bool(loaded),
        "fallback_reason": fallback_reason or "",
        "warnings": list(warnings or []),
        "overrides": overrides,
        "override_keys": sorted("%s.%s" % (sec, k) for sec, sec_map in overrides.items() for k in sec_map),
        "counts": counts,
        "category_counts": category_counts,
        "type_counts": type_counts,
    }


def load_hook_strategies_with_report(path=None, warnings_out=None, emit_warnings=True):
    """读取钩子策略配置并返回 (strategies, report)；默认行为与 v2.4/v2.5 逐字节一致。

    - 优先显式 path，其次环境变量 DOUYIN_HOOK_STRATEGIES_PATH，最后资产目录 hook-strategies.json。
    - 文件缺失/JSON 损坏/顶层不是对象：回退内置默认（source=fallback_builtin）。
    - 非法字段类型、未知类目/类型键、未知配置节：逐项告警并忽略，合法项继续生效；告警同时写入 warnings_out 并按需输出到 stderr。
    """
    warnings = []
    base = _default_hook_strategies()
    if path:
        resolved = os.path.abspath(path)
        origin = "explicit"
    else:
        env_path = os.environ.get("DOUYIN_HOOK_STRATEGIES_PATH")
        if env_path:
            resolved = os.path.abspath(env_path)
            origin = "env"
        else:
            resolved = os.path.abspath(HOOK_STRATEGIES_PATH)
            origin = "default"
    raw, loaded, fallback_reason = None, False, ""
    parse_ok = True
    if not os.path.isfile(resolved):
        fallback_reason = "配置文件不存在"
        parse_ok = False
    else:
        try:
            raw = json.load(open(resolved, encoding="utf-8"))
        except Exception:
            raw = None
            parse_ok = False
            fallback_reason = "JSON 解析失败"
    if parse_ok and not isinstance(raw, dict):
        fallback_reason = "顶层不是 JSON 对象"
    elif parse_ok:
        loaded = True
    if loaded:
        for k in sorted(raw.keys()):
            if k not in HOOK_STRATEGY_SECTIONS and k not in HOOK_STRATEGY_META_KEYS:
                _add_strategy_warning(warnings, "未知配置节 '%s'，已忽略" % k)
        for section, cleaner in (("category_tails", _clean_tail_map), ("type_tails", _clean_tail_map),
                                 ("category_tips", _clean_tip_map), ("type_tips", _clean_tip_map)):
            if section in raw:
                base[section].update(cleaner(raw.get(section), section=section, warnings=warnings))
    else:
        _add_strategy_warning(warnings, "%s：%s，已回退内置默认" % (fallback_reason, resolved))
    for msg in warnings:
        if warnings_out is not None:
            warnings_out.append(msg)
        if emit_warnings:
            print("[hook-strategies] 告警: " + msg, file=sys.stderr)
    report = _make_strategy_report(resolved, origin, loaded, fallback_reason, warnings, base)
    return base, report


def load_hook_strategies(path=None, warnings_out=None, emit_warnings=True):
    """读取钩子策略配置；兼容 v2.5 API，返回策略 dict（详细来源/告警见 load_hook_strategies_with_report）。"""
    strategies, _ = load_hook_strategies_with_report(path=path, warnings_out=warnings_out, emit_warnings=emit_warnings)
    return strategies


def format_hook_strategies_diagnostic(report):
    """把策略报告渲染为确定性只读诊断文本（供 --print-hook-strategies 与回归测试使用）。"""
    r = report or {}
    lines = ["HOOK_STRATEGIES | source=%s | label=%s | warnings=%d" % (
        r.get("source", "-"), r.get("source_label", "-"), len(r.get("warnings") or []))]
    lines.append("path: %s" % r.get("path", "-"))
    lines.append("loaded: %s | fallback: %s" % ("true" if r.get("loaded") else "false", r.get("fallback_reason") or "-"))
    overrides = r.get("overrides") or {}
    if overrides:
        lines.append("overrides:")
        for section in HOOK_STRATEGY_SECTIONS:
            for k in sorted(overrides.get(section) or {}):
                lines.append("  - %s.%s = %s" % (section, k, json.dumps(overrides[section][k], ensure_ascii=False)))
    else:
        lines.append("overrides: none（与内置默认一致）")
    counts = r.get("counts") or {}
    lines.append("counts:")
    for section in HOOK_STRATEGY_SECTIONS:
        c = counts.get(section) or {}
        if section.endswith("tails"):
            lines.append("  %s: keys=%d tails=%d" % (section, int(c.get("keys", 0)), int(c.get("tails", 0))))
        else:
            lines.append("  %s: keys=%d tips=%d" % (section, int(c.get("keys", 0)), int(c.get("tips", 0))))
    lines.append("categories:")
    for k in HOOK_CATEGORY_KEYS:
        c = (r.get("category_counts") or {}).get(k) or {}
        lines.append("  - %s: tails=%d tips=%d" % (k, int(c.get("tails", 0)), int(c.get("tips", 0))))
    lines.append("types:")
    for k in HOOK_TYPE_KEYS:
        c = (r.get("type_counts") or {}).get(k) or {}
        lines.append("  - %s: tails=%d tips=%d" % (k, int(c.get("tails", 0)), int(c.get("tips", 0))))
    warns = r.get("warnings") or []
    if warns:
        lines.append("warnings:")
        for w in warns:
            lines.append("  - %s" % w)
    else:
        lines.append("warnings: none")
    return "\n".join(lines)


def hook_strategies_diagnostic_payload(report, strategies, compare_default=False):
    """构造与文本诊断同源的机器可读诊断对象（只读，不修改入参）。

    v2.8 起可选 compare_default=True 时额外附带 diff_vs_default；默认不附带，键集合与 v2.7 完全一致。
    """
    r = report or {}
    src = strategies if isinstance(strategies, dict) else {}
    tables = {}
    for section in HOOK_STRATEGY_SECTIONS:
        sec = src.get(section)
        tables[section] = copy.deepcopy(sec) if isinstance(sec, dict) else {}
    payload = {
        "version": 1,
        "skill": "douyin-video-studio",
        "source": r.get("source", "-"),
        "source_label": r.get("source_label", "-"),
        "origin": r.get("origin", ""),
        "path": r.get("path", "-"),
        "loaded": bool(r.get("loaded")),
        "fallback_reason": r.get("fallback_reason") or "",
        "overrides": copy.deepcopy(r.get("overrides") or {}),
        "override_keys": list(r.get("override_keys") or []),
        "warnings": list(r.get("warnings") or []),
        "counts": copy.deepcopy(r.get("counts") or {}),
        "category_counts": copy.deepcopy(r.get("category_counts") or {}),
        "type_counts": copy.deepcopy(r.get("type_counts") or {}),
        "strategies": tables,
    }
    if compare_default:
        payload["diff_vs_default"] = hook_strategies_default_diff(src)
    return payload


def format_hook_strategies_json(report, strategies, compare_default=False):
    """把策略报告与生效策略表渲染为确定性 JSON 文本（--print-hook-strategies --json）。"""
    return json.dumps(hook_strategies_diagnostic_payload(report, strategies, compare_default=compare_default),
                      ensure_ascii=False, indent=2, sort_keys=True)


HOOK_STRATEGIES = load_hook_strategies()


def _strategy_map(strategies, key, fallback):
    src = HOOK_STRATEGIES if strategies is None else strategies
    if isinstance(src, dict) and isinstance(src.get(key), dict):
        return src[key]
    return fallback


def hook_rewrite_candidates(text, end, payoff_at, visual, gaps=None, base_score=None, category="", hook_type="", strategies=None):
    """生成多条钩子改写候选，用 _score_hook_text 同一把尺打分并确定性排序。

    候选必须补齐原有缺口；排序：规则分高者优先 → 更短者优先 → 生成顺序（无随机）。
    v2.4 起可按 category / hook_type 追加候选尾与改写基底；v2.5 起候选策略优先读 assets/hook-strategies.json，
    缺省/无效回退内置默认；评分阈值与输出结构不变。
    """
    raw = clean(text).strip()
    if not raw:
        return []
    gaps = list(gaps) if gaps is not None else _hook_gaps(raw)
    if not gaps:
        return []
    if base_score is None:
        base_score = int(round(_score_hook_text(raw, float(end), float(payoff_at), str(visual or ""))[0]))
    gap_set = set(gaps)
    if "number" in gap_set and "payoff" in gap_set:
        tails = list(HOOK_CANDIDATE_TAILS["both"])
    elif "number" in gap_set:
        tails = list(HOOK_CANDIDATE_TAILS["number"])
    else:
        tails = list(HOOK_CANDIDATE_TAILS["payoff"])
    cat_tails = _strategy_map(strategies, "category_tails", HOOK_CATEGORY_TAILS)
    type_tails = _strategy_map(strategies, "type_tails", HOOK_TYPE_TAILS)
    # v2.4/v2.5：类目/钩子类型候选尾追加（去重，仍按同一规则尺过滤与排序）
    for tail in cat_tails.get(str(category or "").strip(), []) + type_tails.get(str(hook_type or "").strip(), []):
        if tail and tail not in tails:
            tails.append(tail)
    out, seen = [], set()
    order = 0
    for label, base in _rewrite_variants(raw, hook_type=hook_type):
        for tail in tails:
            cand = _append_hook_tail(base, tail).strip()
            if not cand or cand in seen or _hook_gaps(cand):
                continue
            sc, _ = _score_hook_text(cand, float(end), float(payoff_at), str(visual or ""))
            sc = int(round(sc))
            seen.add(cand)
            out.append({"label": label, "text": cand, "score": sc, "delta": sc - base_score,
                        "fixes": list(gaps), "order": order})
            order += 1
    out.sort(key=lambda c: (-c["score"], len(c["text"]), c["order"]))
    return out


def pick_rewrite_best(candidates):
    """选最优候选并返回与旧版 rewrite_best 完全相同的 4 个字段。"""
    if not candidates:
        return None
    c = candidates[0]
    return {"text": c["text"], "score": c["score"], "delta": c["delta"], "fixes": list(c["fixes"])}


def plan_hook(brief, beats, hook_end, category="", strategies=None):
    text = (brief.get("hook") or {}).get("text") or beats[0].get("text", "")
    category = str(category or brief.get("category") or "").strip()
    h = {"end": round(hook_end, 2), "payoff_at": round(min(hook_end - 0.1, 2.6), 2), "text": text, "visual": HOOK_VISUAL,
         "type": (brief.get("hook") or {}).get("type") or ""}
    score, detail = analyze_hook(h, [])
    t = clean(text)
    htype = h["type"]
    if not htype or htype not in HOOK_TYPES:
        if re.search(r"[?？]|吗|为什么|怎么|到底|是不是", t): htype = "question"
        elif re.search(r"其实|不是|千万别|误区|真相|原来|才是", t): htype = "contrarian"
        elif re.search(r"别急|先别|不用|告别|再也不", t): htype = "contrarian"
        elif re.search(r"\d.*(个|招|步|种|条)|[一二三四五六七八九十].*(个|招|步|种)", t): htype = "number_list"
        elif re.search(r"省|赚|搞定|变成|提升|一眼|只用|直接", t): htype = "result_first"
        elif re.search(r"新手|小白|宝妈|学生|打工人|上班族|谁|的人", t): htype = "identity_callout"
        elif re.search(r"痛|卡|慢|烦|怕|错|难|坑|问题|麻烦", t): htype = "pain_point"
        else: htype = "question"
    # v2.3/v2.4：基于同一把规则尺跑多条改写候选并选最优（按类目/钩子类型扩展，只更新示例与提示，JSON 结构与阈值不变）
    orig_rb = detail.get("rewrite_best")
    if orig_rb:
        base_rule = orig_rb["score"] - orig_rb["delta"]
        cands = hook_rewrite_candidates(t, h["end"], h["payoff_at"], h["visual"], detail.get("missing"), base_rule,
                                        category=category, hook_type=htype, strategies=strategies)
        best = pick_rewrite_best(cands)
        if best:
            old_example = orig_rb.get("text", "")
            detail["rewrite_best"] = best
            _, best_detail = _score_hook_text(best["text"], h["end"], h["payoff_at"], h["visual"])
            for r in detail.get("rewrites") or []:
                if old_example:
                    r["template"] = r.get("template", "").replace(old_example, best["text"])
                r["example"] = best["text"]
                r["example_score"] = best["score"]
                r["example_delta"] = best["delta"]
                r["example_detail"] = best_detail
    tips, tip_details = [], []
    if len(t) > 18: tips.append("首句压到 18 字以内（当前 %d 字），3 秒内必须说完" % len(t))
    if "你" not in t: tips.append("加入「你」点名观众自己的场景")
    # v2.1：缺数字 / 缺 2–3 秒回报这两条，由 analyze_hook 统一给出「建议 + 改写模板 + 示例 + 规则预估分」
    rw_map = {r["code"]: r for r in (detail.get("rewrites") or [])}
    for code in ("number", "payoff"):
        if code in rw_map:
            r = rw_map[code]
            tips.append(r["tip"])
            if r["template"] not in [x["template"] for x in tip_details]:   # 两条缺口共用一条模板时只列一次
                tip_details.append({"code": code, "template": r["template"], "example": r["example"],
                                    "example_score": r["example_score"], "example_delta": r["example_delta"]})
    if not re.search(r"别|不要|千万|其实|原来|竟然|误区|\?|？|吗|为什么|怎么", t): tips.append("开头用痛点、反常识或提问，别用背景介绍开场")
    # v2.2：补充黄金三秒时长与开场铺垫检查，给可直接照做的提示（不改评分阈值与输出结构）
    if hook_end > 3.05:
        tips.append("黄金三秒收口在 %.2fs，超过 3.0s；把首句压到 3 秒内说完" % hook_end)
    if re.match(r"^(大家好|哈喽|hello|hi|各位|今天|最近|很多人|有人问|本期|给大家|跟大家)", t, re.I) or re.search(r"给大家(分享|介绍)|跟大家(分享|介绍)|介绍一下|分享一下", t):
        tips.append("删掉开场背景铺垫，第一句直接上痛点、结果或提问，别让观众等")
    if score < 62:
        tips.append("当前规则分 %d/100 偏弱，优先按改写示例把数字和结果词提到首句" % int(round(score)))
    # v2.4/v2.5：类目/钩子类型策略提示只在需要改写或已有建议时追加，强钩子保持 tips=[] 不变
    if orig_rb or tips:
        cat_tips = _strategy_map(strategies, "category_tips", HOOK_CATEGORY_TIPS)
        type_tips = _strategy_map(strategies, "type_tips", HOOK_TYPE_TIPS)
        ctip = cat_tips.get(category)
        if ctip:
            tips.append(ctip)
        ttip = type_tips.get(htype)
        if ttip:
            tips.append(ttip)
    # 去重并保持确定性顺序
    seen, uniq = set(), []
    for tip in tips:
        if tip not in seen:
            seen.add(tip); uniq.append(tip)
    tips = uniq
    return {"t0": 0.0, "t1": round(hook_end, 2), "type": htype, "type_label": HOOK_TYPES.get(htype, "自定义"),
            "text": t, "score": score, "score_detail": detail, "tips": tips,
            "tip_details": tip_details, "rewrite_best": detail.get("rewrite_best")}


def plan_sfx(beats, cat, caps, timeline, brief, total, rows=2, cap_override=None):
    cons = brief.get("constraints") or {}
    if cons.get("sfx") is False:
        return [], {"count": 0, "by_kind": {}, "density_per_10s": 0.0, "note": "brief.constraints.sfx=false，关闭音效"}
    goff = float(cons.get("sfx_gain_offset_db", 0) or 0)
    gcap = float(cons.get("sfx_max_gain_db", -10) or -10)
    sf = cat.get("sfx") or {}
    acc = sf.get("accent", "pop")
    acc_gain = float(sf.get("accent_gain", -19)) + goff
    events = []

    def add(t, kind, gain, pan=0.0):
        t = round(clamp(float(t), 0.0, max(0.0, total - 0.06)), 2)
        gain = round(clamp(float(gain) + goff, SFX_GAIN_RANGE[0], min(SFX_GAIN_RANGE[1], gcap)), 1)
        pan = round(clamp(float(pan), -0.6, 0.6), 2)
        for e in events:
            if abs(e["t"] - t) < 0.30:
                if PRIORITY.get(kind, 0) > PRIORITY.get(e["kind"], 0):
                    e.update({"t": t, "kind": kind, "gain": gain, "pan": pan})
                return
        events.append({"t": t, "kind": kind, "gain": gain, "pan": pan})

    inten = float(cat.get("intensity", 0.8))
    # 开场
    add(0.03, sf.get("open", "whoosh"), -18, -0.15)
    hb = beats[0]
    if hb["role"] == "hook":
        if inten >= 0.8:
            add(0.10, "impact", -14, 0.0)
        else:
            add(0.10, acc, -21, 0.0)
        if hb["t1"] >= 1.7:
            add(hb["t1"] - 1.18, "riser", -18, 0.0)
    # 节拍入场
    for i, b in enumerate(beats):
        if i == 0: continue
        tr = b["transition_in"]
        if tr == "cut": continue
        t = b["t0"] + 0.02
        if tr in ("whip_left", "whip_right"):
            add(t, "whip", -15, -0.28 if tr == "whip_left" else 0.28)
        else:
            add(t, sf.get("transition", "whoosh") if tr != "zoom_punch" else "whoosh", -17, 0.0)
    # 标注卡激活（只算会被显示的行：rail[:rows]，时刻规则与 app.js 的 railSched 一致）
    rail = (timeline.get("rail") or [])[:max(1, int(rows))]
    nr = len(rail)
    for i, it in enumerate(rail):
        ti = it.get("t") if isinstance(it, dict) and it.get("t") is not None else (i * total / nr if nr else 0)
        if i == 0: ti = 0.28
        add(float(ti) + 0.05, acc, acc_gain, 0.15 if i % 2 else -0.15)
    # 字幕翻页 tick（类目允许时）
    pages = (caps or {}).get("pages", [])
    if sf.get("tick"):
        for pg in pages:
            add(float(pg["start"]) + 0.02, "tick", -26, 0.0)
    # 高亮/数据强调 ding
    for b in beats:
        if not b.get("accent"): continue
        hit = None
        for pg in pages:
            if float(pg["start"]) >= b["t0"] - 0.2 and float(pg["start"]) < b["t1"] and "[[" in "".join(pg.get("lines", [])):
                hit = float(pg["start"]) + 0.06
                break
        add(hit if hit is not None else min(b["t1"] - 0.3, b["t0"] + 0.45), sf.get("reveal", "ding"), -20, 0.0)
    # 收尾
    end_t = max(beats[-1]["t0"] + 0.15, total - 2.3) if beats[-1]["role"] == "ending" else total - 1.2
    add(min(end_t, total - 0.8), sf.get("ending", "chime"), -16, 0.0)
    if inten >= 0.9:
        add(min(end_t + 0.14, total - 0.6), "sparkle", -21, 0.12)
    # 密度上限
    cap = int(round(float(sf.get("density_per_10s", 7)) * total / 10.0))
    cap = max(2, cap)
    if cap_override:
        cap = max(3, min(cap, int(cap_override)))
    if len(events) > cap:
        keep = sorted(events, key=lambda e: (-PRIORITY.get(e["kind"], 0), e["t"]))[:cap]
        events = keep
    events.sort(key=lambda e: e["t"])
    by = {}
    for e in events:
        by[e["kind"]] = by.get(e["kind"], 0) + 1
    return events, {"count": len(events), "by_kind": by, "density_per_10s": round(len(events) / total * 10.0, 2), "cap": cap}


def align(teardown, beats, hook, sfx_events, total):
    if not teardown:
        return None
    bm = teardown.get("benchmarks") or {}
    our_avg = total / max(1, len(beats))
    our_d = round(len(sfx_events) / total * 10.0, 2)
    ref_avg = float(bm.get("avg_shot_sec") or 0) or 1.0
    ref_d_raw = float(bm.get("sfx_density_per_10s") or 0)
    # 同行纯口播/无音效（0.0）时按 1.0 的宽容基线校验（上限 2.0/10s），但表格里如实显示 0.0
    ref_d = ref_d_raw if ref_d_raw > 0 else 1.0
    checks = [
        {"item": "黄金三秒", "ours": hook["t1"], "ref": bm.get("hook_sec"), "ok": hook["t1"] <= max(3.2, float(bm.get("hook_sec") or 3.0) + 0.2)},
        {"item": "平均节拍时长(s)", "ours": round(our_avg, 2), "ref": ref_avg, "ok": 0.65 <= our_avg / ref_avg <= 1.55},
        {"item": "音效密度(/10s)", "ours": our_d, "ref": round(ref_d_raw, 2), "ok": our_d <= max(ref_d * 1.35, ref_d + 1.0)},
        {"item": "公式节拍", "ours": " → ".join(b["role"] for b in beats), "ref": " → ".join(bm.get("formula_beats") or []), "ok": True},
    ]
    return {"reference_title": (teardown.get("reference") or {}).get("title", ""), "formula_id": bm.get("formula_id", ""),
            "formula_name": bm.get("formula_name", ""), "checks": checks, "pass": all(c["ok"] for c in checks[:3])}


def plan(timeline, profile, caps, brief=None, teardown=None, category="", strategies=None):
    brief = brief or {}
    cats = (load_json(os.path.join(ASSETS, "categories.json"), {}) or {}).get("categories", {})
    formulas = (load_json(os.path.join(ASSETS, "viral-formulas.json"), {}) or {}).get("formulas", [])
    meta = timeline.get("meta", {}) or {}
    cues = timeline.get("cues", {})
    cue_list = list(cues.values()) if isinstance(cues, dict) else list(cues)
    corpus = " ".join([str(brief.get("topic", "")), str(meta.get("title", "")), str(meta.get("chapterName", "")), str(meta.get("sub", ""))] +
                      [str(c.get("text", "")) for c in cue_list] + [str(r.get("head", "")) + " " + str(r.get("sub", "")) for r in (timeline.get("rail") or []) if isinstance(r, dict)])
    cat_id, cat_why = detect_category(cats, corpus, category or brief.get("category", ""))
    cat = cats[cat_id]
    total = float(timeline.get("total", 12.0))
    beats = build_beats(timeline)
    plan_cameras(beats, cat)
    plan_transitions(beats, cat)
    hook = plan_hook(brief, beats, beats[0]["t1"], category=cat_id, strategies=strategies)
    for i, b in enumerate(beats):
        b["id"] = "B%d" % (i + 1)
        b["role_label"] = ROLE_LABELS.get(b["role"], b["role"])
        b["caption_anim"] = "pop" if (i == 0 or b["role"] in ("proof", "reveal")) and cat.get("caption_anim") == "pop" else cat.get("caption_anim", "fade_up")
        b["shake"] = 1.0 if b["role"] == "hook" else (0.35 if b["role"] == "proof" else 0.0)
        txt = b.get("text", "")
        # 强调音（ding）只落在 实证/揭示 或 带数字的演示拍；被切成续拍的 beat 不重复给
        b["accent"] = bool((not b.get("cont")) and (b["role"] in ("proof", "reveal") or (b["role"] == "demo" and re.search(r"\d", txt))))
    # 对标预算：拆过同行爆款时，音效总数不超过 同行密度×时长×1.2（既对标又不至于太寡淡）
    cap_override = None
    if teardown:
        ref_d = float(((teardown.get("benchmarks") or {}).get("sfx_density_per_10s")) or 0)
        # 有 teardown 就按同行密度收紧预算；同行是纯口播/无音效（ref_d=0）时，用最低 3 个克制音效兜底，
        # 否则不设上限会让 alignment 的「音效密度」必 FAIL（真实数据：口播+硬切爆款常无音效）。
        cap_override = max(3, int(round(ref_d * total / 10.0 * 1.2)))
    sfx, sfx_stats = plan_sfx(beats, cat, caps, timeline, brief, total, ((profile.get("zones") or {}).get("rail") or {}).get("rows", 2), cap_override)
    # 公式建议（有 teardown 用拆解结果；否则按文案关键词匹配）
    if teardown:
        fm = teardown.get("formula") or {}
        formula = {"id": fm.get("id"), "name": fm.get("name"), "confidence": fm.get("confidence"), "source": "teardown",
                   "beats": fm.get("beats", [])}
    else:
        fm = match_formula(formulas, {"category": cat_id, "title": brief.get("topic", "")},
                           {"text": (brief.get("hook") or {}).get("text") or (beats[0].get("text", ""))},
                           [{"text": b.get("text", "")} for b in beats], [], "")
        formula = {"id": fm.get("id"), "name": fm.get("name"), "confidence": fm.get("confidence"), "source": "auto-match", "beats": fm.get("beats", [])}
    brand_kit, _ = resolve_brand_kit(brief.get("brand_kit"))
    out = {
        "version": 1, "generated_by": "douyin-video-studio/plan_direction.py",
        "project_profile": profile.get("id"), "total": total, "fps": profile.get("fps", 30),
        "category": cat_id, "category_label": cat.get("label"), "category_why": cat_why, "intensity": cat.get("intensity"),
        "brief": {k: brief.get(k) for k in ("topic", "goal", "audience", "tone") if brief.get(k)},
        "formula": formula, "hook": hook, "beats": beats, "sfx": sfx, "sfx_stats": sfx_stats,
        "alignment": align(teardown, beats, hook, sfx, total),
    }
    if brand_kit:  # v2.18：仅在 brief.brand_kit 显式选择时新增 brand 字段；不传时键集合/输出与 v2.17 一致
        out["brand"] = brand_payload(brand_kit)
    return out


def to_md(d, strategies=None):
    L = ["# 自动导演阐述（plan_direction.py 生成）", ""]
    L.append("> 类目：**%s**（%s；%s）｜ 总时长 %.2fs ｜ 节奏强度 %.2f ｜ 公式：%s（%s）" % (
        d["category_label"], d["category"], d["category_why"], d["total"], d["intensity"],
        (d.get("formula") or {}).get("name") or "-", (d.get("formula") or {}).get("id") or "-"))
    L.append("")
    if d.get("brief"):
        L.append("**一句话需求**：%s ｜ 目标：%s ｜ 人群：%s" % (d["brief"].get("topic", "-"), d["brief"].get("goal", "-"), d["brief"].get("audience", "-")))
        L.append("")
    if d.get("brand"):
        L.append("**品牌套件**：%s（%s）" % (d["brand"].get("name", "-"), d["brand"].get("id", "-")))
        L.append("")
    h = d["hook"]
    L.append("## 一、黄金三秒")
    L.append("")
    L.append("- 钩子：**%s**（%s）｜ 评分 **%d/100** ｜ 时长 %.2fs" % (h["type_label"], h["type"], h["score"], h["t1"]))
    L.append("- 首句：%s" % h["text"])
    hd = h.get("score_detail") or {}
    checks = [
        ("首句收口 ≤3.0s", h["t1"] <= 3.05, "%.2fs" % h["t1"]),
        ("首句 ≤18 字", 0 < len(h["text"]) <= 18, "%d 字" % len(h["text"])),
        ("点名受众「你」", "你" in h["text"], "有" if "你" in h["text"] else "无"),
        ("具体数字", bool(re.search(r"\d", h["text"])), "有" if re.search(r"\d", h["text"]) else "无"),
        ("结果/回报词", bool(re.search(r"省|赚|提升|搞定|告别|再也不|免费|一眼|直接|只需|变成|解决", h["text"])),
         "有" if re.search(r"省|赚|提升|搞定|告别|再也不|免费|一眼|直接|只需|变成|解决", h["text"]) else "无"),
        ("钩子句式", bool(re.search(r"别|不要|千万|竟然|其实|原来|误区|真相|居然|[?？]|吗|为什么|怎么|到底", h["text"])),
         "有" if re.search(r"别|不要|千万|竟然|其实|原来|误区|真相|居然|[?？]|吗|为什么|怎么|到底", h["text"]) else "无"),
        ("首帧画面有信息", int(hd.get("visual", 0) or 0) >= 10, "%d/15" % int(hd.get("visual", 0) or 0)),
    ]
    L.append("- 钩子体检：")
    for label, ok, val in checks:
        L.append("  - %s %s（%s）" % ("✅" if ok else "⚠️", label, val))
    if h.get("tips"):
        L.append("- 改进建议：")
        for t in h["tips"]:
            L.append("  - %s" % t)
        if h.get("tip_details"):
            L.append("- 改写模板（缺数字 / 缺 2–3 秒回报时可直接套用）：%s" % h["tip_details"][0]["template"])
            rb = h.get("rewrite_best")
            if rb:
                L.append("- 改写示例（仅规则预估，未改旁白/成片）：「%s」→ 规则预估 **%d 分**（%+d）" % (rb["text"], rb["score"], rb["delta"]))
                payoff_at = round(min(float(h["t1"]) - 0.1, 2.6), 2)
                cands = hook_rewrite_candidates(h["text"], h["t1"], payoff_at, HOOK_VISUAL,
                                                category=d.get("category") or "", hook_type=h.get("type") or "",
                                                strategies=strategies)
                if len(cands) > 1:
                    L.append("- 候选改写（类目 `%s` / 类型 `%s`；按同一规则尺排序，仅改文案建议，未改旁白/成片）：" % (
                        d.get("category") or "general", h.get("type") or "-"))
                    for ci, c in enumerate(cands[:3], 1):
                        mark = "（当前选用）" if c["text"] == rb["text"] else ""
                        L.append("  %d. [%s]「%s」→ 规则预估 **%d 分**（%+d）%s" % (
                            ci, c["label"], c["text"], c["score"], c["delta"], mark))
    else:
        L.append("- 钩子达标：痛点/人群/结果/节奏四项齐全。")
    L.append("")
    L.append("## 二、逐拍分镜（运镜 / 转场 / 音效 / 字幕动效）")
    L.append("")
    L.append("| 拍 | 时间 | 角色 | 文案 | 运镜（k / 焦点） | 入场转场 | 字幕动效 | 强调 |")
    L.append("| --- | --- | --- | --- | --- | --- | --- | --- |")
    for b in d["beats"]:
        c = b["camera"]
        L.append("| %s | %.2f–%.2f | %s | %s | `%s` k=%.2f (%0.2f,%0.2f) | %s | %s | %s |" % (
            b["id"], b["t0"], b["t1"], b["role_label"], clean(b.get("text", ""))[:30], c["preset"], c["k"], c["fx"], c["fy"],
            b["transition_in"], b["caption_anim"], "震动+ding" if b.get("shake", 0) >= 1 else ("轻震" if b.get("shake", 0) > 0 else "-")))
    L.append("")
    L.append("## 三、自动音效表（何时 / 什么声 / 多大声）")
    L.append("")
    st = d["sfx_stats"]
    L.append("共 **%d** 个音效，密度 %.2f 个/10 秒（上限 %s）；构成：%s" % (
        st["count"], st["density_per_10s"], st.get("cap", "-"), "、".join("%s×%d" % kv for kv in sorted(st.get("by_kind", {}).items())) or "无"))
    L.append("")
    if d["sfx"]:
        L.append("| 时间 | 音效 | 增益(dB) | 声像 |")
        L.append("| --- | --- | --- | --- |")
        for e in d["sfx"]:
            L.append("| %.2fs | `%s` | %.1f | %+.2f |" % (e["t"], e["kind"], e["gain"], e["pan"]))
        L.append("")
    a = d.get("alignment")
    if a:
        L.append("## 四、对标校验（teardown → 本片）")
        L.append("")
        L.append("对标：**%s**（公式 `%s`）｜ 结果：**%s**" % (a.get("reference_title") or "-", a.get("formula_id") or "-", "PASS" if a["pass"] else "需调整"))
        L.append("")
        L.append("| 指标 | 本片 | 同行爆款 | 是否达标 |")
        L.append("| --- | --- | --- | --- |")
        for c in a["checks"]:
            L.append("| %s | %s | %s | %s |" % (c["item"], c["ours"], c["ref"], "✅" if c["ok"] else "❌"))
        L.append("")
        L.append("## 五、出片顺序")
    else:
        L.append("## 四、出片顺序")
    L.append("")
    L.append("```text")
    L.append("build_captions.py → plan_direction.py → build_sfx.py（生成音效轨）→ qa_layout.py → render_frames.py → assemble_video.py（--audio 旁白 --sfx 音效轨）→ qa_final.py → make_cover.py")
    L.append("```")
    return "\n".join(L) + "\n"


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--project", default="")
    ap.add_argument("--brief", default="")
    ap.add_argument("--teardown", default="")
    ap.add_argument("--category", default="")
    ap.add_argument("--hook-strategies", default="", help="钩子候选策略 JSON 路径（缺省读 assets/hook-strategies.json）")
    ap.add_argument("--print-hook-strategies", action="store_true", help="只读诊断当前生效钩子策略（来源/覆写项/数量/告警），不写任何文件")
    ap.add_argument("--json", action="store_true", help="配合 --print-hook-strategies 输出机器可读 JSON 诊断（不写任何文件）")
    ap.add_argument("--compare-default", action="store_true", help="配合 --print-hook-strategies 只读输出与内置默认的逐键差异摘要")
    ap.add_argument("--out", default="")
    ap.add_argument("--md", default="")
    ap.add_argument("--quiet", action="store_true")
    a = ap.parse_args()
    if a.json and not a.print_hook_strategies:
        ap.error("--json 仅用于 --print-hook-strategies")
    if a.compare_default and not a.print_hook_strategies:
        ap.error("--compare-default 仅用于 --print-hook-strategies")
    if a.print_hook_strategies:
        strategies, report = load_hook_strategies_with_report(a.hook_strategies or None, emit_warnings=False)
        if a.json:
            print(format_hook_strategies_json(report, strategies, compare_default=a.compare_default))
        else:
            print(format_hook_strategies_diagnostic(report))
            if a.compare_default:
                print()
                print(format_hook_strategies_default_diff(strategies))
        return
    if not a.project:
        ap.error("the following arguments are required: --project")
    proj = os.path.abspath(a.project)
    profile = load_json(os.path.join(proj, "profile.json"))
    timeline = load_json(os.path.join(proj, "timeline.json"))
    if not profile or not timeline:
        raise SystemExit("项目缺少 profile.json 或 timeline.json: " + proj)
    caps = load_json(os.path.join(proj, "captions.json"))
    brief = load_json(a.brief) if a.brief else (load_json(os.path.join(proj, "brief.json"), {}) or {})
    teardown = None
    if a.teardown:
        teardown = load_json(os.path.abspath(a.teardown))
    elif brief.get("reference_teardown"):
        rt = brief["reference_teardown"]
        teardown = rt if isinstance(rt, dict) else load_json(os.path.abspath(str(rt)))
    strategies = load_hook_strategies(a.hook_strategies) if a.hook_strategies else None
    brand_kit, brand_warn = resolve_brand_kit(brief.get("brand_kit"))
    if brand_warn:
        print("  brand warn:", brand_warn, file=sys.stderr)
    if brand_kit and os.path.isfile(os.path.join(proj, "index.html")):
        apply_brand_css(proj, brand_kit)  # 重复运行幂等；不传 brand_kit 时不触碰项目
    d = plan(timeline, profile, caps, brief, teardown, a.category or "", strategies=strategies)
    out = os.path.abspath(a.out) if a.out else os.path.join(proj, "direction.json")
    md = os.path.abspath(a.md) if a.md else os.path.join(proj, "direction.md")
    json.dump(d, open(out, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    write_js(d, os.path.join(os.path.dirname(out), "direction.js"), "DIRECTION")
    open(md, "w", encoding="utf-8").write(to_md(d, strategies=strategies))
    if not a.quiet:
        h = d["hook"]; st = d["sfx_stats"]
        print("DIRECTION | 类目 %s(%s) | 节拍 %d | 黄金三秒 %d分(%s) | 运镜 %s | 转场 %s | 音效 %d 个(%.2f/10s)" % (
            d["category"], d["category_label"], len(d["beats"]), h["score"], h["type"],
            ",".join(b["camera"]["preset"] for b in d["beats"]), ",".join(b["transition_in"] for b in d["beats"]), st["count"], st["density_per_10s"]))
        if d.get("alignment"):
            print("  alignment:", "PASS" if d["alignment"]["pass"] else "CHECK", "|", "; ".join("%s %s vs %s %s" % (c["item"], c["ours"], c["ref"], "OK" if c["ok"] else "FAIL") for c in d["alignment"]["checks"]))
        if h["tips"]:
            print("  hook tips:", "；".join(h["tips"]))
        if h.get("rewrite_best"):
            rb = h["rewrite_best"]
            print("  hook rewrite: 「%s」 -> 规则预估 %d 分（%+d）" % (rb["text"], rb["score"], rb["delta"]))
        print("  ->", out)
        print("  ->", md)


if __name__ == "__main__":
    main()