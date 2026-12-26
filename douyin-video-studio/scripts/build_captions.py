# -*- coding: utf-8 -*-
"""把 timeline 里的整句旁白切成「字幕页」：每页 ≤ max_lines 行、每行 ≤ max_chars_per_line 个汉字当量。
保留 [[高亮词]] 标记；多页按字符权重分配起止时间；输出 captions.json / captions.js / SRT。

用法:
  python build_captions.py --timeline timeline.json --profile profile.json --out captions.json --srt captions.srt
"""
import argparse, json, os, re, sys

PUNCT_BREAK = "，。；：！？、,.;:!?"
PUNCT_ALL = PUNCT_BREAK + "“”‘’（）()《》【】—…·\"'"
NO_LINE_START = "，。；：！？、,.;:!?）)】》”’…—·"
NO_LINE_END = "“‘（(《【「『"
ASCII_JOIN = "._-+%"


def char_width(ch):
    if ch == " ":
        return 0.35
    o = ord(ch)
    if o < 128:
        return 0.56
    return 1.0


def parse_marked(text):
    """'a[[b]]c' -> [(char, highlighted)]"""
    out = []
    kw = False
    i = 0
    while i < len(text):
        if text.startswith("[[", i):
            kw = True; i += 2; continue
        if text.startswith("]]", i):
            kw = False; i += 2; continue
        out.append((text[i], kw)); i += 1
    return out


def render_line(tokens):
    """tokens: [(ch, kw)] -> 'a[[b]]c'"""
    s = []
    cur = None
    for ch, kw in tokens:
        if kw != cur:
            if cur is True:
                s.append("]]")
            if kw is True:
                s.append("[[")
            cur = kw
        s.append(ch)
    if cur is True:
        s.append("]]")
    return "".join(s)


def _numeric_sep(tokens, i):
    """数字内部的 . , : 不算子句断点（如 6.5 / 1,299 / 12:30）。"""
    return (0 < i < len(tokens) - 1 and tokens[i][0] in ".,:"
            and tokens[i - 1][0].isdigit() and tokens[i + 1][0].isdigit())


def split_clauses(tokens):
    """按子句切分；句末标点后的闭合引号/括号/省略号黏在同一子句，数字内部 . , : 不切。"""
    clauses, cur = [], []
    i = 0
    while i < len(tokens):
        cur.append(tokens[i])
        if tokens[i][0] in PUNCT_BREAK and not _numeric_sep(tokens, i):
            while i + 1 < len(tokens) and tokens[i + 1][0] in NO_LINE_START:
                i += 1
                cur.append(tokens[i])
            clauses.append(cur); cur = []
        i += 1
    if cur:
        clauses.append(cur)
    return clauses


def tokens_width(tokens):
    return sum(char_width(c) for c, _ in tokens)


def fit_width(tokens):
    """折行宽度：句尾收尾标点允许悬挂，不把标点挤到下一行，也不因句末 1 个标点硬拆句子。"""
    end = len(tokens)
    while end > 0 and tokens[end - 1][0] in NO_LINE_START:
        end -= 1
    return tokens_width(tokens[:end])


def line_fits(tokens, max_u, strict=False):
    """一行可行条件：非标点核心 ≤ 上限；悬挂标点最多多占 1 字宽，防多标点溢出字幕带。"""
    cw = fit_width(tokens)
    if cw > max_u + 1e-6:
        return False
    if strict:
        return tokens_width(tokens) <= max_u + 1e-6
    return tokens_width(tokens) <= max_u + 1.0 + 1e-6


def _boundary_penalty(tokens, i):
    """在 tokens[i-1] 与 tokens[i] 之间换行的代价；硬禁则给高惩罚（极端长串仍可兜底断开）。"""
    if i <= 0 or i >= len(tokens):
        return 0.0
    prev_ch, curr_ch = tokens[i - 1][0], tokens[i][0]
    if curr_ch == " ":
        return 5000.0
    if curr_ch in NO_LINE_START or prev_ch in NO_LINE_END:
        return 5000.0
    if (prev_ch.isascii() and curr_ch.isascii()
            and (prev_ch.isalnum() or prev_ch in ASCII_JOIN)
            and (curr_ch.isalnum() or curr_ch in ASCII_JOIN)):
        return 5000.0
    if (prev_ch in ".,:" and i >= 2 and tokens[i - 2][0].isdigit() and curr_ch.isdigit()) or (
            curr_ch in ".,:" and i + 1 < len(tokens) and prev_ch.isdigit() and tokens[i + 1][0].isdigit()):
        return 5000.0
    if tokens[i - 1][1] and tokens[i][1]:
        return 800.0
    if prev_ch in PUNCT_BREAK:
        return 0.0
    return 2.0


def _line_penalty(width, max_u, is_last, has_prev):
    """行成本：优先均衡行宽；避免 1–3 字孤行与短尾行；保留短行惩罚防止尾页只剩一两个词。"""
    pen = 0.0
    if width <= 1.5:
        pen += 45.0
    elif width <= 2.5:
        pen += 25.0
    if is_last and has_prev:
        tiny = min(4.0, max_u * 0.34)
        if width < tiny:
            pen += 60.0
        elif width < max_u * 0.42:
            pen += 12.0
    return pen


def _dp_wrap_units(units, max_u, boundary_penalty=None):
    """动态规划折行：units 为不可再拆的 token 组；在行宽 ≤ max_u 下最小化行成本。"""
    n = len(units)
    if not n:
        return []
    inf = 1e18
    dp = [inf] * (n + 1)
    prev = [-1] * (n + 1)
    dp[0] = 0.0
    for j in range(1, n + 1):
        for i in range(j - 1, -1, -1):
            line_tokens = [tk for unit in units[i:j] for tk in unit]
            if not line_fits(line_tokens, max_u, strict=False):
                break
            w = fit_width(line_tokens)
            is_last = (j == n)
            cost = dp[i] + (max_u - w) ** 2 + _line_penalty(w, max_u, is_last, i > 0)
            if i > 0 and boundary_penalty:
                cost += boundary_penalty(units, i)
            if cost < dp[j] - 1e-9:
                dp[j] = cost
                prev[j] = i
    if dp[n] >= inf / 2 or prev[n] < 0:
        # 极长不可断串兜底：按单字硬切
        return [[tk for unit in units[i:i + 1] for tk in unit] for i in range(n)]
    out = []
    j = n
    while j > 0:
        i = prev[j]
        if i < 0:
            i = 0
        out.append(units[i:j])
        j = i
    out.reverse()
    return [[tk for unit in line for tk in unit] for line in out]


def _wrap_chars(tokens, max_u):
    units = [[tk] for tk in tokens]
    return _dp_wrap_units(units, max_u, lambda _units, i: _boundary_penalty(tokens, i))


def _clause_units(tokens, max_u):
    units, long_clause = [], False
    for clause in split_clauses(tokens):
        if line_fits(clause, max_u, strict=False):
            units.append(clause)
        else:
            long_clause = True
            units.extend(_wrap_chars(clause, max_u))
    return units, long_clause


def _dp_clause_units(units, max_u, strict_merge):
    """按子句单元折行；strict_merge=True 时合并多个子句要按完整字宽算（尾标点不悬挂），
    单个子句仍允许末尾标点悬挂，避免把「也不写…这种话。」硬拆成两行。"""
    n = len(units)
    if not n:
        return []
    inf = 1e18
    dp = [inf] * (n + 1)
    prev = [-1] * (n + 1)
    dp[0] = 0.0
    for j in range(1, n + 1):
        for i in range(j - 1, -1, -1):
            line_tokens = [tk for unit in units[i:j] for tk in unit]
            if strict_merge and j - i > 1:
                ok = line_fits(line_tokens, max_u, strict=True)
                w = tokens_width(line_tokens)
            else:
                ok = line_fits(line_tokens, max_u, strict=False)
                w = fit_width(line_tokens)
            if not ok:
                if strict_merge and j - i > 1:
                    continue
                break
            is_last = (j == n)
            cost = dp[i] + (max_u - w) ** 2 + _line_penalty(w, max_u, is_last, i > 0)
            if cost < dp[j] - 1e-9:
                dp[j] = cost
                prev[j] = i
    if dp[n] >= inf / 2 or prev[n] < 0:
        return None
    out = []
    j = n
    while j > 0:
        i = prev[j] if prev[j] >= 0 else 0
        out.append([tk for unit in units[i:j] for tk in unit])
        j = i
    out.reverse()
    return out


def _wrap_candidates(tokens, max_u):
    """生成候选折行方案：(是否按子句边界, lines)。优先按子句边界，子句内断行仅用于减少页数。"""
    units, _ = _clause_units(tokens, max_u)
    cands = []
    for strict in (False, True):
        lines = _dp_clause_units(units, max_u, strict)
        if lines:
            cands.append((True, lines))
    chars = _wrap_chars(tokens, max_u)
    if chars:
        cands.append((False, chars))
    return cands


def wrap_clauses(tokens, max_u):
    """兼容旧调用：返回按子句边界生成的最均衡折行。"""
    cands = [lines for is_clause, lines in _wrap_candidates(list(tokens), max_u) if is_clause]
    if not cands:
        return []
    def line_balance(lines):
        ws = [fit_width(ln) for ln in lines] or [1.0]
        return (min(ws) / max(ws), -len(lines))
    return max(cands, key=line_balance)


def wrap_clause(clause, max_u):
    """兼容旧调用：单个子句内智能折行。"""
    return _wrap_chars(clause, max_u)


def _page_width(pg):
    return max((fit_width(ln) for ln in pg), default=0.0)


def _display_weight(pg):
    return sum(char_width(c) for ln in pg for c, _ in ln if c not in PUNCT_ALL)


def _group_pages(lines, max_u, max_lines):
    pages_tokens = [lines[i:i + max_lines] for i in range(0, len(lines), max_lines)]
    if len(pages_tokens) > 1:
        last, prev = pages_tokens[-1], pages_tokens[-2]
        tiny = min(4.0, max_u * 0.34)
        # 尾页只剩一条极短行且上一页可挪一行：改为 [上一页剩 1 行, 尾页 2 行]，避免短尾页
        if len(last) == 1 and len(prev) >= 2 and _page_width(last) < tiny:
            last.insert(0, prev.pop())
        # 极少数 max_lines>2 场景：尾页很短且放得进上一页时直接合并
        elif len(prev) + len(last) <= max_lines and _page_width(last) < tiny:
            prev.extend(pages_tokens.pop())
    return pages_tokens


def _layout_score(pages_tokens):
    """先看页数（少者优先），再看页间/行间均衡（避免短尾页与孤行）。"""
    pws = [max(_display_weight(pg), 0.5) for pg in pages_tokens] or [1.0]
    lws = [max(fit_width(ln), 0.5) for pg in pages_tokens for ln in pg] or [1.0]
    pbal = min(pws) / max(pws)
    lbal = min(lws) / max(lws)
    nlines = sum(len(pg) for pg in pages_tokens)
    return (len(pages_tokens), -round(pbal, 4), -round(lbal, 4), nlines)


def paginate_cue(cue, cap):
    tokens = parse_marked(cue["text"])
    if not tokens:
        return []
    max_u = float(cap["max_chars_per_line"])
    max_lines = max(1, int(cap["max_lines"]))
    clause_cands, char_cands = [], []
    for is_clause, lines in _wrap_candidates(tokens, max_u):
        pages_tokens = _group_pages(lines, max_u, max_lines)
        item = (_layout_score(pages_tokens), pages_tokens)
        (clause_cands if is_clause else char_cands).append(item)
    # 默认选子句边界方案；仅当子句内断行能减少页数时才采用，避免把「可 / 用九 G」这类词硬拆开
    chosen = min(clause_cands, key=lambda x: x[0]) if clause_cands else None
    if char_cands:
        best_char = min(char_cands, key=lambda x: x[0])
        if chosen is None or best_char[0][0] < chosen[0][0]:
            chosen = best_char
    pages_tokens = chosen[1] if chosen else [[]]
    weights = []
    for pg in pages_tokens:
        w = sum(char_width(c) for ln in pg for c, _ in ln if c not in PUNCT_ALL)
        weights.append(max(w, 1.5))
    dur = cue["end"] - cue["start"]
    tot = sum(weights)
    out = []
    t = cue["start"]
    for i, (pg, w) in enumerate(zip(pages_tokens, weights)):
        end = cue["end"] if i == len(pages_tokens) - 1 else t + dur * w / tot
        out.append({
            "id": "%s-%d" % (cue["id"], i + 1), "cue": cue["id"],
            "start": round(t, 3), "end": round(end, 3),
            "lines": [render_line(ln) for ln in pg],
            "plain": "".join(c for ln in pg for c, _ in ln),
        })
        t = end
    return out


def build(timeline, profile):
    cues = timeline["cues"]
    items = list(cues.values()) if isinstance(cues, dict) else list(cues)
    items.sort(key=lambda c: c["start"])
    pages = []
    for c in items:
        pages.extend(paginate_cue(c, profile["caption"]))
    return {"version": 1, "profile": profile["id"], "pages": pages}


def srt_time(sec):
    h = int(sec // 3600); m = int(sec % 3600 // 60); s = sec % 60
    return "%02d:%02d:%02d,%03d" % (h, m, int(s), int(round((s - int(s)) * 1000)))


def write_srt(pages, path):
    blocks = []
    for i, p in enumerate(pages, 1):
        txt = "\n".join(l.replace("[[", "").replace("]]", "") for l in p["lines"])
        blocks.append("%d\n%s --> %s\n%s\n" % (i, srt_time(p["start"]), srt_time(p["end"]), txt))
    with open(path, "w", encoding="utf-8-sig") as f:
        f.write("\n".join(blocks))


def write_js(obj, path, var):
    with open(path, "w", encoding="utf-8") as f:
        f.write("window.%s = %s;\n" % (var, json.dumps(obj, ensure_ascii=False)))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--timeline", required=True)
    ap.add_argument("--profile", required=True)
    ap.add_argument("--out", default="")
    ap.add_argument("--srt", default="")
    a = ap.parse_args()
    tl = json.load(open(a.timeline, encoding="utf-8"))
    pf = json.load(open(a.profile, encoding="utf-8"))
    res = build(tl, pf)
    out = a.out or os.path.join(os.path.dirname(os.path.abspath(a.timeline)), "captions.json")
    json.dump(res, open(out, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    write_js(res, os.path.splitext(out)[0] + ".js", "CAPTIONS")
    if a.srt:
        write_srt(res["pages"], a.srt)
    print("CAPTIONS pages=%d -> %s" % (len(res["pages"]), out))
    for p in res["pages"]:
        print("  %-8s %6.2f-%6.2f  %s" % (p["id"], p["start"], p["end"], " / ".join(l.replace("[[", "").replace("]]", "") for l in p["lines"])))


if __name__ == "__main__":
    main()