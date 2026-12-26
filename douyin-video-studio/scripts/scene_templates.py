# -*- coding: utf-8 -*-
"""v2.18 场景模板：8 套可复用版式（数据卡/前后对比/步骤清单/图表/引用金句/警告提醒/对比表格/收尾总结）。

只影响主动选择 --scene-template 或 brief.scene_template 的项目；默认 init_project 不加载本模块，
starter 的 index.html / style.css / app.js 逐字节保持不变。
"""
import copy
import html
import json
import os
import re
import shutil

SKILL = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
ASSETS = os.path.join(SKILL, "assets")
TEMPLATES_FILE = os.path.join(ASSETS, "scene-templates.json")
TEMPLATES_CSS = os.path.join(ASSETS, "scene-templates.css")
RUNTIME_JS = os.path.join(ASSETS, "scene-runtime.js")
DEMO_START = '        <div class="demo">'
DEMO_END = '\n        </div>\n      </div>\n    </div>\n    <div id="sheen">'
HIDDEN_DEMO_IDS = ('<span id="demo-kpi" hidden>0</span><i id="bar1" hidden></i>'
                   '<i id="bar2" hidden></i><i id="bar3" hidden></i>')


def _e(v):
    return html.escape(str(v), quote=True)


def load_templates():
    data = json.load(open(TEMPLATES_FILE, encoding="utf-8"))
    return data.get("templates") or []


def template_map():
    return {t["id"]: t for t in load_templates()}


# v2.19：brief.scene_template_values 文案槽位（可选）。缺省不传时 render_template 走原路径，输出与 v2.18 逐字节一致。
# 每套模板允许覆盖的直接字段及类型；列表项最多覆盖默认条数，避免撑破版式。
TEMPLATE_FIELDS = {
    "data-card": {"kicker": "str", "label": "str", "big": "num", "unit": "str", "pill": "str", "metrics": "metrics", "foot": "str"},
    "before-after": {"kicker": "str", "before": "ba", "after": "ba", "delta": "str", "foot": "str"},
    "steps": {"kicker": "str", "items": "items", "foot": "str"},
    "chart": {"kicker": "str", "title": "str", "badge": "str", "bars": "bars", "foot": "str"},
    "quote": {"text": "str", "by": "str"},
    "alert": {"kicker": "str", "title": "str", "sub": "str", "items": "items"},
    "compare-table": {"kicker": "str", "headers": "headers", "rows": "rows", "foot": "str"},
    "summary": {"kicker": "str", "items": "items", "tagline": "str"},
}
MAX_LIST_ITEMS = {"metrics": 3, "bars": 7, "rows": 4, "steps": 4, "alert": 3, "summary": 3}
KNOWN_VALUE_KEYS = set(TEMPLATE_FIELDS) | {
    "title", "kicker", "foot", "sub", "tagline", "text", "by", "badge", "delta", "pill",
    "main_metric", "metric", "metrics", "breakdown", "before", "after", "bars", "steps", "items",
    "table", "headers", "rows", "quote", "alert", "summary", "chart",
}


def _as_text(v, warns, label):
    """槽位文本：接受字符串/数字，转文本；None/bool/容器告警忽略。"""
    if v is None or isinstance(v, bool) or isinstance(v, (dict, list, tuple, set)):
        warns.append("槽位 %s 需为文本（已忽略）" % label)
        return None
    s = str(v).strip()
    return s


def _as_num(v, warns, label):
    """槽位数字：接受 int/float/数字字符串；bool/非法文本告警忽略。整数结果还原为 int。"""
    if isinstance(v, bool) or v is None:
        warns.append("槽位 %s 需为数字（已忽略）" % label)
        return None
    num = None
    if isinstance(v, (int, float)):
        num = v
    elif isinstance(v, str):
        s = v.strip()
        if re.fullmatch(r"[+-]?\d+", s):
            num = int(s)
        else:
            try:
                num = float(s)
            except ValueError:
                num = None
    if num is None:
        warns.append("槽位 %s 需为数字（已忽略）" % label)
        return None
    if isinstance(num, float):
        if num != num or num in (float("inf"), float("-inf")):
            warns.append("槽位 %s 数字无效（已忽略）" % label)
            return None
        if num.is_integer():
            num = int(num)
    return num


def _as_unit(v, warns, label):
    """0~1 的条形读数；越界自动收口并告警，非法值忽略。"""
    num = _as_num(v, warns, label)
    if num is None:
        return None
    f = float(num)
    if f < 0.0 or f > 1.0:
        warns.append("槽位 %s=%s 超出 0~1，已收口" % (label, num))
        f = min(1.0, max(0.0, f))
    return f


def _merge_metrics(base_list, v, warns, label):
    if not isinstance(v, list) or not v:
        warns.append("槽位 %s 需为非空数组（已忽略）" % label)
        return None
    maxn = MAX_LIST_ITEMS["metrics"]
    if len(v) > maxn:
        warns.append("槽位 %s 超出最大 %d 项，已截断" % (label, maxn))
    out = []
    for i, item in enumerate(v[:maxn]):
        b = dict(base_list[i]) if i < len(base_list) else {"label": "", "value": "", "val": 0.5}
        if not isinstance(item, dict):
            warns.append("槽位 %s[%d] 需为对象（已忽略）" % (label, i))
            continue
        for k in ("label", "name", "value", "text", "val"):
            if k not in item:
                continue
            if k in ("label", "name"):
                t = _as_text(item[k], warns, "%s[%d].label" % (label, i))
                if t is not None:
                    b["label"] = t
            elif k in ("value", "text"):
                t = _as_text(item[k], warns, "%s[%d].value" % (label, i))
                if t is not None:
                    b["value"] = t
            else:
                u = _as_unit(item[k], warns, "%s[%d].val" % (label, i))
                if u is not None:
                    b["val"] = u
        for k in item:
            if k not in ("label", "name", "value", "text", "val"):
                warns.append("未知场景模板槽位: %s[%d].%s（已忽略）" % (label, i, k))
        out.append({"label": str(b.get("label", "")), "value": str(b.get("value", "")), "val": b.get("val", 0.5)})
    return out or None


def _merge_items(base_list, v, warns, label, tid):
    if not isinstance(v, list) or not v:
        warns.append("槽位 %s 需为非空数组（已忽略）" % label)
        return None
    maxn = MAX_LIST_ITEMS.get(tid, len(base_list) or 3)
    if len(v) > maxn:
        warns.append("槽位 %s 超出最大 %d 项，已截断" % (label, maxn))
    out = []
    for i, item in enumerate(v[:maxn]):
        b = dict(base_list[i]) if i < len(base_list) else {"title": "", "note": ""}
        if isinstance(item, str):
            out.append({"num": "%02d" % (i + 1), "title": item.strip(), "note": ""})
            continue
        if not isinstance(item, dict):
            warns.append("槽位 %s[%d] 需为对象或文本（已忽略）" % (label, i))
            continue
        for k, val in item.items():
            if k in ("title", "text", "label"):
                t = _as_text(val, warns, "%s[%d].title" % (label, i))
                if t is not None:
                    b["title"] = t
            elif k in ("note", "desc", "sub"):
                t = _as_text(val, warns, "%s[%d].note" % (label, i))
                if t is not None:
                    b["note"] = t
            elif k == "num" and tid != "summary":
                t = _as_text(val, warns, "%s[%d].num" % (label, i))
                if t is not None:
                    b["num"] = t
            elif k == "num" and tid == "summary":
                pass  # 收尾总结序号自动生成，忽略 num 不算未知槽位
            else:
                warns.append("未知场景模板槽位: %s[%d].%s（已忽略）" % (label, i, k))
        if tid in ("steps", "alert") and not b.get("num"):
            b["num"] = "%02d" % (i + 1)
        out.append({"num": str(b.get("num", "%02d" % (i + 1))), "title": str(b.get("title", "")), "note": str(b.get("note", ""))})
    return out or None


def _merge_bars(base_list, v, warns, label):
    if not isinstance(v, list) or not v:
        warns.append("槽位 %s 需为非空数组（已忽略）" % label)
        return None
    maxn = MAX_LIST_ITEMS["bars"]
    if len(v) > maxn:
        warns.append("槽位 %s 超出最大 %d 项，已截断" % (label, maxn))
    out = []
    for i, item in enumerate(v[:maxn]):
        b = dict(base_list[i]) if i < len(base_list) else {"label": "", "val": 0.5}
        if not isinstance(item, dict):
            warns.append("槽位 %s[%d] 需为对象（已忽略）" % (label, i))
            continue
        for k, val in item.items():
            if k == "label":
                t = _as_text(val, warns, "%s[%d].label" % (label, i))
                if t is not None:
                    b["label"] = t
            elif k == "val":
                u = _as_unit(val, warns, "%s[%d].val" % (label, i))
                if u is not None:
                    b["val"] = u
            else:
                warns.append("未知场景模板槽位: %s[%d].%s（已忽略）" % (label, i, k))
        out.append({"label": str(b.get("label", "")), "val": b.get("val", 0.5)})
    return out or None


def _merge_rows(base_list, v, warns, label):
    if not isinstance(v, list) or not v:
        warns.append("槽位 %s 需为非空数组（已忽略）" % label)
        return None
    maxn = MAX_LIST_ITEMS["rows"]
    if len(v) > maxn:
        warns.append("槽位 %s 超出最大 %d 项，已截断" % (label, maxn))
    out = []
    for i, item in enumerate(v[:maxn]):
        b = dict(base_list[i]) if i < len(base_list) else {"label": "", "other": "", "ours": ""}
        if isinstance(item, (list, tuple)):
            if len(item) != 3:
                warns.append("槽位 %s[%d] 需为 3 列数组或对象（已忽略）" % (label, i))
                continue
            item = {"label": item[0], "other": item[1], "ours": item[2]}
        if not isinstance(item, dict):
            warns.append("槽位 %s[%d] 需为对象或 3 列数组（已忽略）" % (label, i))
            continue
        for k, val in item.items():
            if k in ("label", "other", "ours"):
                t = _as_text(val, warns, "%s[%d].%s" % (label, i, k))
                if t is not None:
                    b[k] = t
            else:
                warns.append("未知场景模板槽位: %s[%d].%s（已忽略）" % (label, i, k))
        out.append({"label": str(b.get("label", "")), "other": str(b.get("other", "")), "ours": str(b.get("ours", ""))})
    return out or None


def _merge_ba(base_ba, v, warns, label):
    if not isinstance(v, dict):
        warns.append("槽位 %s 需为对象（已忽略）" % label)
        return None
    b = dict(base_ba or {})
    for k, val in v.items():
        if k in ("tag", "unit", "note"):
            t = _as_text(val, warns, "%s.%s" % (label, k))
            if t is not None:
                b[k] = t
        elif k in ("big", "value"):
            num = _as_num(val, warns, "%s.big" % label)
            if num is not None:
                b["big"] = num
        else:
            warns.append("未知场景模板槽位: %s.%s（已忽略）" % (label, k))
    return {"tag": str(b.get("tag", "")), "big": b.get("big", 0), "unit": str(b.get("unit", "")), "note": str(b.get("note", ""))}


def _apply_direct_fields(tid, out, values, warns, ctx=""):
    """把字段级覆盖合并进模板副本 out（仅接受该模板白名单字段）。"""
    prefix = (ctx + ".") if ctx else ""
    fields = TEMPLATE_FIELDS[tid]
    for key, val in values.items():
        if key not in fields:
            warns.append("未知场景模板槽位: %s%s（已忽略）" % (prefix, key))
            continue
        kind = fields[key]
        label = prefix + key
        if kind == "str":
            t = _as_text(val, warns, label)
            if t is not None:
                out[key] = t
        elif kind == "num":
            num = _as_num(val, warns, label)
            if num is not None:
                out[key] = num
        elif kind == "metrics":
            m = _merge_metrics(out.get("metrics") or [], val, warns, label)
            if m is not None:
                out[key] = m
        elif kind == "items":
            m = _merge_items(out.get("items") or [], val, warns, label, tid)
            if m is not None:
                out[key] = m
        elif kind == "bars":
            m = _merge_bars(out.get("bars") or [], val, warns, label)
            if m is not None:
                out[key] = m
        elif kind == "rows":
            m = _merge_rows(out.get("rows") or [], val, warns, label)
            if m is not None:
                out[key] = m
        elif kind == "headers":
            if not isinstance(val, list) or len(val) != 3:
                warns.append("槽位 %s 需为 3 个文本的数组（已忽略）" % label)
                continue
            hs = []
            ok = True
            for i, h in enumerate(val):
                t = _as_text(h, warns, "%s[%d]" % (label, i))
                if t is None:
                    ok = False
                else:
                    hs.append(t)
            if ok:
                out[key] = hs
        elif kind == "ba":
            m = _merge_ba(out.get(key) or {}, val, warns, label)
            if m is not None:
                out[key] = m
    return out


def resolve_template_values(tpl, values):
    """v2.19：合并 brief.scene_template_values 文案槽位，返回 (模板副本, 告警列表)。

    支持两种写法（可混用，模板 id 直写字段优先级最高）：
    1) 语义槽位：kicker/foot/title/sub/tagline/text/by/badge/delta/pill、
       main_metric（或 metric）、metrics（或 breakdown）、before/after、items（或 steps）、
       table（headers/rows 或顶层 headers/rows）、quote、alert、summary、chart。
    2) 模板 id 直写：{"<模板id>": {该模板字段...}}，字段名与 assets/scene-templates.json 一致。
    values 为空/None 时原样返回模板副本，render_template 输出与 v2.18 逐字节一致。
    """
    base = copy.deepcopy(tpl)
    warns = []
    if values is None:
        return base, warns
    if not isinstance(values, dict):
        warns.append("scene_template_values 需为对象（已忽略）")
        return base, warns
    if not values:
        return base, warns
    tid = base["id"]
    if tid not in TEMPLATE_FIELDS:
        warns.append("未知场景模板: %s（scene_template_values 已忽略）" % tid)
        return base, warns
    out = copy.deepcopy(base)
    fields = TEMPLATE_FIELDS[tid]

    def has_field(k):
        return k in fields

    def semantic_text(key, target=None):
        tgt = target or key
        if not has_field(tgt):
            if key == "quote" and tid != "quote":
                return
            warns.append("槽位 %s 不适用于 %s 模板（已忽略）" % (key, tid))
            return
        if key not in values:
            return
        t = _as_text(values[key], warns, key)
        if t is not None:
            out[tgt] = t

    # —— 通用标量语义槽位 ——
    if "title" in values:
        if tid in ("chart", "alert"):
            semantic_text("title", "title")
        elif tid == "quote":
            semantic_text("title", "text")
        elif has_field("kicker"):
            semantic_text("title", "kicker")
        else:
            warns.append("槽位 title 不适用于 %s 模板（已忽略）" % tid)
    if "kicker" in values:
        if has_field("kicker"):
            semantic_text("kicker", "kicker")
        else:
            warns.append("槽位 kicker 不适用于 %s 模板（已忽略）" % tid)
    for key in ("foot", "sub", "tagline", "text", "by", "badge", "delta", "pill"):
        if key in values:
            if has_field(key):
                semantic_text(key, key)
            else:
                warns.append("槽位 %s 不适用于 %s 模板（已忽略）" % (key, tid))

    # —— 主指标 / 分项（数据卡） ——
    for key in ("main_metric", "metric"):
        if key not in values:
            continue
        if tid != "data-card":
            warns.append("槽位 %s 不适用于 %s 模板（已忽略）" % (key, tid))
            continue
        mm = values[key]
        if not isinstance(mm, dict):
            warns.append("槽位 %s 需为对象（已忽略）" % key)
            continue
        for k, val in mm.items():
            if k in ("label", "name"):
                t = _as_text(val, warns, "%s.label" % key)
                if t is not None:
                    out["label"] = t
            elif k in ("value", "big"):
                num = _as_num(val, warns, "%s.big" % key)
                if num is not None:
                    out["big"] = num
            elif k == "unit":
                t = _as_text(val, warns, "%s.unit" % key)
                if t is not None:
                    out["unit"] = t
            elif k == "pill":
                t = _as_text(val, warns, "%s.pill" % key)
                if t is not None:
                    out["pill"] = t
            else:
                warns.append("未知场景模板槽位: %s.%s（已忽略）" % (key, k))
    for key in ("metrics", "breakdown"):
        if key not in values:
            continue
        if tid != "data-card":
            warns.append("槽位 %s 不适用于 %s 模板（已忽略）" % (key, tid))
        else:
            m = _merge_metrics(out.get("metrics") or [], values[key], warns, key)
            if m is not None:
                out["metrics"] = m

    # —— 前后对比 ——
    for key in ("before", "after"):
        if key not in values:
            continue
        if tid != "before-after":
            warns.append("槽位 %s 不适用于 %s 模板（已忽略）" % (key, tid))
        else:
            m = _merge_ba(out.get(key) or {}, values[key], warns, key)
            if m is not None:
                out[key] = m

    # —— 图表柱状读数 ——
    if "bars" in values:
        if tid != "chart":
            warns.append("槽位 bars 不适用于 %s 模板（已忽略）" % tid)
        else:
            m = _merge_bars(out.get("bars") or [], values["bars"], warns, "bars")
            if m is not None:
                out["bars"] = m

    # —— 分项/步骤/警示/总结 items ——
    for key in ("steps", "items"):
        if key not in values:
            continue
        # steps 模板的 id 直写对象（{"steps": {"items": [...]}}）留给最后 direct 处理，避免与 steps 列表别名冲突
        if key == "steps" and tid == "steps" and isinstance(values[key], dict):
            continue
        if tid not in ("steps", "alert", "summary"):
            warns.append("槽位 %s 不适用于 %s 模板（已忽略）" % (key, tid))
        else:
            m = _merge_items(out.get("items") or [], values[key], warns, key, tid)
            if m is not None:
                out["items"] = m

    # —— 表格 ——
    if "table" in values:
        if tid != "compare-table":
            warns.append("槽位 table 不适用于 %s 模板（已忽略）" % tid)
        else:
            tb = values["table"]
            if not isinstance(tb, dict):
                warns.append("槽位 table 需为对象（已忽略）")
            else:
                for k, val in tb.items():
                    if k == "headers":
                        _apply_direct_fields(tid, out, {"headers": val}, warns, "table")
                    elif k == "rows":
                        m = _merge_rows(out.get("rows") or [], val, warns, "table.rows")
                        if m is not None:
                            out["rows"] = m
                    else:
                        warns.append("未知场景模板槽位: table.%s（已忽略）" % k)
    for key in ("headers", "rows"):
        if key not in values:
            continue
        if tid != "compare-table":
            warns.append("槽位 %s 不适用于 %s 模板（已忽略）" % (key, tid))
        else:
            _apply_direct_fields(tid, out, {key: values[key]}, warns)

    # —— 金句 / 警示 / 总结 / 图表 子对象 ——
    nested = {
        "quote": {"text": "str", "by": "str"},
        "alert": {"kicker": "str", "title": "str", "sub": "str", "items": "items"},
        "summary": {"kicker": "str", "items": "items", "tagline": "str"},
        "chart": {"kicker": "str", "title": "str", "badge": "str", "bars": "bars", "foot": "str"},
    }
    for obj_key, allowed in nested.items():
        if obj_key not in values or obj_key == tid:
            continue  # 当前模板 id 直写放在最后统一处理
        if tid != obj_key:
            warns.append("槽位 %s 不适用于 %s 模板（已忽略）" % (obj_key, tid))
            continue
        sub = values[obj_key]
        if not isinstance(sub, dict):
            warns.append("槽位 %s 需为对象（已忽略）" % obj_key)
            continue
        for k in sub:
            if k not in allowed:
                warns.append("未知场景模板槽位: %s.%s（已忽略）" % (obj_key, k))

    for key in values:
        if key not in KNOWN_VALUE_KEYS:
            warns.append("未知场景模板槽位: %s（已忽略）" % key)

    # 当前模板 id 直写字段（最高优先级）；steps 模板若传的是数组，上面已按 steps 语义槽位处理
    if tid in values and not (tid == "steps" and isinstance(values[tid], list)):
        sub = values[tid]
        if not isinstance(sub, dict):
            warns.append("槽位 %s 需为对象（已忽略）" % tid)
        else:
            _apply_direct_fields(tid, out, sub, warns)

    return out, warns


def render_template(tpl, values=None, warnings_out=None):
    """把 templates JSON 里的一条场景配置渲染为 .demo 内部 HTML（确定性，无外部依赖）。

    v2.19：可选 values（brief.scene_template_values）；不传时与原路径完全一致。
    """
    if values is not None:
        tpl, warns = resolve_template_values(tpl, values)
        if warnings_out is not None:
            warnings_out.extend(warns)
    tid = tpl["id"]
    kicker = '<div class="tpl-kicker"><i></i>%s</div>' % _e(tpl.get("kicker", ""))
    foot = '<div class="tpl-foot tpl-fade" data-delay="0.42">%s</div>' % _e(tpl.get("foot", ""))
    if tid == "data-card":
        metrics = []
        for i, m in enumerate(tpl.get("metrics") or []):
            delay = 0.12 + i * 0.08
            metrics.append(
                '<div class="tpl-metric tpl-fade" data-delay="%.2f"><div class="tpl-metric-top"><b>%s</b><span>%s</span></div>'
                '<div class="tpl-bar" data-val="%s" data-delay="%.2f"><i></i></div></div>' % (
                    delay, _e(m.get("label", "")), _e(m.get("value", "")), _e(m.get("val", 0.5)), delay + 0.05))
        body = (
            '<div class="tpl tpl-data-card" data-template="data-card">%s'
            '<div class="tpl-data-grid">'
            '<div class="tpl-data-main tpl-fade" data-delay="0.0">'
            '<span class="tpl-label">%s</span><div class="tpl-big"><b class="tpl-count" data-val="%s" data-delay="0.05">0</b><em>%s</em></div>'
            '<span class="tpl-pill">%s</span></div>'
            '<div class="tpl-data-side">%s</div>'
            '</div>%s</div>' % (
                kicker, _e(tpl.get("label", "")), _e(tpl.get("big", 0)), _e(tpl.get("unit", "")),
                _e(tpl.get("pill", "")), "".join(metrics), foot))
    elif tid == "before-after":
        b, a = tpl.get("before") or {}, tpl.get("after") or {}
        body = (
            '<div class="tpl tpl-before-after" data-template="before-after">%s'
            '<div class="tpl-ba-row">'
            '<div class="tpl-ba-panel before tpl-fade" data-delay="0.0"><span class="tpl-tag">%s</span>'
            '<div class="tpl-ba-num"><b class="tpl-count" data-val="%s" data-delay="0.08">0</b><em>%s</em></div>'
            '<span class="tpl-ba-note">%s</span></div>'
            '<div class="tpl-ba-arrow tpl-fade" data-delay="0.22">→<span>%s</span></div>'
            '<div class="tpl-ba-panel after tpl-fade" data-delay="0.28"><span class="tpl-tag">%s</span>'
            '<div class="tpl-ba-num"><b class="tpl-count" data-val="%s" data-delay="0.36">0</b><em>%s</em></div>'
            '<span class="tpl-ba-note">%s</span></div>'
            '</div>%s</div>' % (
                kicker, _e(b.get("tag", "")), _e(b.get("big", 0)), _e(b.get("unit", "")), _e(b.get("note", "")),
                _e(tpl.get("delta", "")), _e(a.get("tag", "")), _e(a.get("big", 0)), _e(a.get("unit", "")),
                _e(a.get("note", "")), foot))
    elif tid == "steps":
        items = []
        for i, it in enumerate(tpl.get("items") or []):
            items.append(
                '<div class="tpl-step tpl-fade" data-delay="%.2f"><i>%s</i><div><b>%s</b><span>%s</span></div></div>' % (
                    i * 0.11, _e(it.get("num", "%02d" % (i + 1))), _e(it.get("title", "")), _e(it.get("note", ""))))
        body = ('<div class="tpl tpl-steps" data-template="steps">%s<div class="tpl-steps-grid">%s</div>%s</div>' % (
            kicker, "".join(items), foot))
    elif tid == "chart":
        cols = []
        for i, b in enumerate(tpl.get("bars") or []):
            cols.append(
                '<div class="tpl-col"><div class="tpl-vbar" data-val="%s" data-delay="%.2f"><i></i></div><span>%s</span></div>' % (
                    _e(b.get("val", 0.5)), 0.08 + i * 0.07, _e(b.get("label", ""))))
        body = (
            '<div class="tpl tpl-chart" data-template="chart">%s'
            '<div class="tpl-chart-head"><b>%s</b><span class="tpl-badge">%s</span></div>'
            '<div class="tpl-bars">%s</div>%s</div>' % (
                kicker, _e(tpl.get("title", "")), _e(tpl.get("badge", "")), "".join(cols), foot))
    elif tid == "quote":
        lines = _e(tpl.get("text", "")).replace("\n", "<br>")
        body = (
            '<div class="tpl tpl-quote" data-template="quote">'
            '<div class="tpl-qmark">“</div>'
            '<div class="tpl-quote-text tpl-fade" data-delay="0.02">%s</div>'
            '<div class="tpl-quote-by tpl-fade" data-delay="0.20">%s</div></div>' % (
                lines, _e(tpl.get("by", ""))))
    elif tid == "alert":
        items = []
        for i, it in enumerate(tpl.get("items") or []):
            items.append(
                '<div class="tpl-alert-item tpl-fade" data-delay="%.2f"><em>%s</em><div><b>%s</b><span>%s</span></div></div>' % (
                    0.10 + i * 0.10, _e(it.get("num", "%02d" % (i + 1))), _e(it.get("title", "")), _e(it.get("note", ""))))
        body = (
            '<div class="tpl tpl-alert" data-template="alert">%s'
            '<div class="tpl-alert-head tpl-fade" data-delay="0.0"><i>!</i><div><b>%s</b><span>%s</span></div></div>'
            '<div class="tpl-alert-list">%s</div></div>' % (
                kicker, _e(tpl.get("title", "")), _e(tpl.get("sub", "")), "".join(items)))
    elif tid == "compare-table":
        headers = "".join("<span>%s</span>" % _e(h) for h in (tpl.get("headers") or ["项目", "其他", "本技能"]))
        rows = []
        for i, r in enumerate(tpl.get("rows") or []):
            rows.append(
                '<div class="tpl-tr tpl-fade" data-delay="%.2f"><span>%s</span><span>%s</span>'
                '<span class="ours"><i class="dot"></i>%s</span></div>' % (
                    i * 0.07, _e(r.get("label", "")), _e(r.get("other", "")), _e(r.get("ours", ""))))
        body = (
            '<div class="tpl tpl-compare-table" data-template="compare-table">%s'
            '<div class="tpl-table"><div class="tpl-tr head">%s</div>%s</div>%s</div>' % (
                kicker, headers, "".join(rows), foot))
    elif tid == "summary":
        items = []
        for i, it in enumerate(tpl.get("items") or []):
            items.append(
                '<div class="tpl-sum-item tpl-fade" data-delay="%.2f"><i>%d</i><div><b>%s</b><span>%s</span></div></div>' % (
                    i * 0.10, i + 1, _e(it.get("title", "")), _e(it.get("note", ""))))
        body = (
            '<div class="tpl tpl-summary" data-template="summary">%s<div class="tpl-sum-grid">%s</div>'
            '<div class="tpl-sum-tag tpl-fade" data-delay="0.34">%s</div></div>' % (
                kicker, "".join(items), _e(tpl.get("tagline", ""))))
    else:
        raise ValueError("未知场景模板: %s（可选: %s）" % (tid, ", ".join(sorted(template_map()))))
    return '<div class="tpl-root">%s%s</div>' % (HIDDEN_DEMO_IDS, body)


def apply_scene_template(project_dir, template_id, tpl=None, values=None, warnings_out=None):
    """把场景模板应用到项目副本：替换 .demo 内部 + 写 scene.css / scene.js + 注入引用。

    v2.19：可选 values（brief.scene_template_values）；不传时与 v2.18 逐字节一致。
    """
    tpl = tpl or template_map().get(template_id)
    if not tpl:
        raise ValueError("未知场景模板: %s（可选: %s）" % (template_id, ", ".join(sorted(template_map()))))
    if values is not None:
        tpl, warns = resolve_template_values(tpl, values)
        if warnings_out is not None:
            warnings_out.extend(warns)
    index_path = os.path.join(project_dir, "index.html")
    text = open(index_path, encoding="utf-8").read()
    if DEMO_START not in text or DEMO_END not in text:
        raise ValueError("index.html 未找到 starter .demo 区块，无法应用场景模板")
    i = text.index(DEMO_START) + len(DEMO_START)
    j = text.index(DEMO_END, i)
    inner = render_template(tpl)
    text = text[:i] + "\n" + inner + text[j:]
    style_link = '<link rel="stylesheet" href="style.css">'
    scene_link = '<link rel="stylesheet" href="scene.css">'
    if scene_link not in text:
        if style_link not in text:
            raise ValueError("index.html 缺少 style.css 引用")
        text = text.replace(style_link, style_link + "\n" + scene_link, 1)
    app_script = '<script src="app.js"></script>'
    scene_script = '<script src="scene.js"></script>'
    if scene_script not in text:
        if app_script not in text:
            raise ValueError("index.html 缺少 app.js 引用")
        text = text.replace(app_script, app_script + "\n" + scene_script, 1)
    open(index_path, "w", encoding="utf-8", newline="\n").write(text)
    shutil.copyfile(TEMPLATES_CSS, os.path.join(project_dir, "scene.css"))
    shutil.copyfile(RUNTIME_JS, os.path.join(project_dir, "scene.js"))
    return tpl