# -*- coding: utf-8 -*-
"""字幕与字幕边界检查。"""
from .common import *  # noqa: F401,F403

def check_caption_layout(cue_text, profile_id, expected_pages=None, expected_lines=None, duration=4.0):
    cap = PROFILES[profile_id]["caption"]
    max_u = float(cap["max_chars_per_line"])
    max_lines = max(1, int(cap["max_lines"]))
    cue = {"id": "C1", "start": 0.0, "end": float(duration), "text": cue_text}
    pages = bc.paginate_cue(cue, cap)
    assert pages, "no pages generated"
    assert "".join(p["plain"] for p in pages) == clean_plain(cue_text), "caption text lost or marker broken"
    for i, p in enumerate(pages):
        assert 1 <= len(p["lines"]) <= max_lines, "too many lines: %r" % p["lines"]
        assert p["start"] <= p["end"] + 1e-6, "bad page timing"
        if i:
            assert p["start"] >= pages[i - 1]["end"] - 1e-6, "page timing overlaps"
        for ln in p["lines"]:
            toks = bc.parse_marked(ln)
            assert toks, "empty caption line"
            assert toks[0][0] not in bc.NO_LINE_START, "punctuation at line start: %s" % ln
            assert bc.line_fits(toks, max_u, strict=False), "line too wide: %s (fit=%.2f, max=%.1f)" % (
                ln, bc.fit_width(toks), max_u)
    if expected_pages is not None:
        assert len(pages) == expected_pages, "pages=%d expected=%d -> %r" % (len(pages), expected_pages, [p["lines"] for p in pages])
    if expected_lines is not None:
        got = [NO_MARK(x) for x in [ln for p in pages for ln in p["lines"]]]
        assert got == expected_lines, "lines=%r expected=%r" % (got, expected_lines)
    assert bc.paginate_cue(cue, cap) == pages, "non-deterministic pagination"
    return pages


def test_captions(filter_text=""):
    results = []

    def run(name, fn):
        if not name_matches_filter(name, filter_text):
            return
        fn()
        results.append({"name": name, "status": "PASS"})

    def short_tail_merge():
        # 旧行为会把「不会删除任何文件。」甩成独立短尾页；v2.2 应合并成单页 2 行
        pages = check_caption_layout("注意这一行小字：只读扫描，不会删除任何文件。", "douyin-vertical", expected_pages=1)
        assert len(pages[0]["lines"]) == 2

    def tail_page_no_single_line():
        pages = check_caption_layout(
            "哪些建议清，哪些不建议清，每一行都标得清清楚楚。清不清，你说了算。",
            "douyin-vertical", expected_pages=2,
            expected_lines=["哪些建议清，", "哪些不建议清，", "每一行都标得清清楚楚。", "清不清，你说了算。"])
        assert all(len(p["lines"]) == 2 for p in pages)

    def smart_break_horizontal():
        check_caption_layout(
            "哪些建议清，哪些不建议清，每一行都标得清清楚楚。清不清，你说了算。",
            "douyin-landscape", expected_pages=1,
            expected_lines=["哪些建议清，哪些不建议清，", "每一行都标得清清楚楚。清不清，你说了算。"])

    def keep_clause_ending_punct():
        check_caption_layout(
            "它不会替你自动关程序，也不写“一键提速”这种话。",
            "douyin-vertical", expected_pages=1,
            expected_lines=["它不会替你自动关程序，", "也不写“一键提速”这种话。"])

    def no_punct_line_start_and_highlight():
        text = "前面短，后面这一段比较长需要智能断行不能把标点放到下一行开头，知道了吗？"
        check_caption_layout(text, "douyin-vertical")
        pages = check_caption_layout("C 盘红了，弹窗多了，开会前还要[[卡一下]]，真的烦。", "douyin-vertical")
        joined = "\n".join(ln for p in pages for ln in p["lines"])
        assert "[[" in joined and "]]" in joined, "highlight markers lost"

    run("字幕短尾页合并", short_tail_merge)
    run("字幕尾页无单行短页", tail_page_no_single_line)
    run("横屏智能断行", smart_break_horizontal)
    run("句末标点不硬拆", keep_clause_ending_punct)
    run("标点不放行首与高亮保真", no_punct_line_start_and_highlight)

    def boundary_ascii_number_both():
        text = "C 盘只剩 3.2GB，清理后能省 10 秒，真的不骗你。"
        for pid in ("douyin-vertical", "douyin-landscape"):
            pages = check_caption_layout(text, pid)
            lines = [NO_MARK(ln) for p in pages for ln in p["lines"]]
            assert any("3.2GB" in ln for ln in lines), "%s split ASCII/number token: %r" % (pid, lines)
            assert any("10 秒" in ln for ln in lines), "%s split number+unit: %r" % (pid, lines)

    def boundary_quote_ellipsis_both():
        text = "“清不清，你说了算……”"
        for pid in ("douyin-vertical", "douyin-landscape"):
            pages = check_caption_layout(text, pid)
            lines = [NO_MARK(ln) for p in pages for ln in p["lines"]]
            assert any("……”" in ln for ln in lines), "%s split closing quote/ellipsis: %r" % (pid, lines)

    def boundary_highlight_intact_both():
        text = "先看 [[3 步搞定]] 的演示，再决定要不要清，别急着点。"
        for pid in ("douyin-vertical", "douyin-landscape"):
            pages = check_caption_layout(text, pid)
            for p in pages:
                for ln in p["lines"]:
                    assert ln.count("[[") == ln.count("]]"), "%s highlight marker split across line: %s" % (pid, ln)
            assert any("[[3 步搞定]]" in ln for p in pages for ln in p["lines"]), "%s highlight keyword split" % pid

    def boundary_long_multipage_both():
        text = "打开设置，找到存储，点开临时文件，勾选建议清理的项目，确认后释放空间，最后再看一眼结果。"
        for pid, expected_pages in (("douyin-vertical", 2), ("douyin-landscape", 1)):
            pages = check_caption_layout(text, pid, expected_pages=expected_pages)
            assert len(pages[-1]["lines"]) == 2, "%s tail page should keep 2 lines: %r" % (pid, [p["lines"] for p in pages])

    def boundary_mixed_latin_number_both():
        text = "用 SSD 把 C 盘迁移到 D 盘，再打开 Windows 设置检查更新，全程不到 5 分钟。"
        for pid, expected in (("douyin-vertical", 2), ("douyin-landscape", 1)):
            pages = check_caption_layout(text, pid, expected_pages=expected)
            lines = [NO_MARK(ln) for p in pages for ln in p["lines"]]
            for token in ("SSD", "Windows", "5 分钟"):
                assert any(token in ln for ln in lines), "%s split token %s: %r" % (pid, token, lines)

    def boundary_price_percent_both():
        text = "原价 199 元，现在 6.5 折，算下来省了 35%，还送 2 年质保。"
        for pid, expected in (("douyin-vertical", 2), ("douyin-landscape", 1)):
            pages = check_caption_layout(text, pid, expected_pages=expected)
            lines = [NO_MARK(ln) for p in pages for ln in p["lines"]]
            for token in ("199 元", "6.5 折", "35%", "2 年"):
                assert any(token in ln for ln in lines), "%s split price/percent %s: %r" % (pid, token, lines)
            assert all(not ln.lstrip().startswith(("5 折", "%", "折")) for ln in lines), "%s price token at line start: %r" % (pid, lines)

    def boundary_long_quote_both():
        text = "“只读扫描，不删文件；清不清，你说了算。”这句话先记住。"
        for pid, expected in (("douyin-vertical", 2), ("douyin-landscape", 1)):
            pages = check_caption_layout(text, pid, expected_pages=expected)
            lines = [NO_MARK(ln) for p in pages for ln in p["lines"]]
            assert any("你说了算。”" in ln for ln in lines), "%s closing quote not attached: %r" % (pid, lines)
            assert pages[0]["lines"][-1].endswith("”") or pid == "douyin-landscape", "%s quote split across page: %r" % (pid, pages[0]["lines"])

    def boundary_tail_merge_both():
        text = "注意这一行小字：只读扫描，不会删除任何文件，也不会上传任何内容，清不清你说了算。"
        for pid, expected in (("douyin-vertical", 2), ("douyin-landscape", 1)):
            pages = check_caption_layout(text, pid, expected_pages=expected)
            lines = [NO_MARK(ln) for p in pages for ln in p["lines"]]
            if pid == "douyin-vertical":
                assert all(len(p["lines"]) == 2 for p in pages), "vertical tail page has single line: %r" % [p["lines"] for p in pages]
                assert lines[-2:] == ["也不会上传任何内容，", "清不清你说了算。"], "unexpected merged tail: %r" % lines
            else:
                assert len(pages[0]["lines"]) == 2, "landscape tail lines: %r" % pages[0]["lines"]

    def boundary_multi_speed_both():
        fast = "卡了就点一下，三步搞定。"
        slow = "先打开设置，把临时文件看一遍，再确认要不要清理，最后检查更新是否完成。"
        for pid in ("douyin-vertical", "douyin-landscape"):
            fp = check_caption_layout(fast, pid, expected_pages=1, duration=1.2)
            assert abs(fp[0]["start"] - 0.0) < 1e-6 and abs(fp[0]["end"] - 1.2) < 1e-6, "%s fast cue timing" % pid
            sp = check_caption_layout(slow, pid, expected_pages=(2 if pid == "douyin-vertical" else 1), duration=6.0)
            assert abs(sp[0]["start"] - 0.0) < 1e-6 and abs(sp[-1]["end"] - 6.0) < 1e-6, "%s slow cue timing" % pid
            if pid == "douyin-vertical":
                assert all(len(p["lines"]) == 2 for p in sp), "vertical slow sentence lines: %r" % [p["lines"] for p in sp]
            else:
                assert len(sp[0]["lines"]) == 2, "landscape slow sentence lines: %r" % sp[0]["lines"]

    def boundary_long_numbers_both():
        text = "一共 1,299,876 个文件，省下 12,345.67 元，内存降到 71.1%，约 12:30 完成。"
        for pid, expected in (("douyin-vertical", 2), ("douyin-landscape", 1)):
            pages = check_caption_layout(text, pid, expected_pages=expected)
            lines = [NO_MARK(ln) for p in pages for ln in p["lines"]]
            for token in ("1,299,876", "12,345.67", "71.1%", "12:30"):
                assert any(token in ln for ln in lines), "%s split long number %s: %r" % (pid, token, lines)
            assert all(len(p["lines"]) == 2 for p in pages), "%s long-number page shape: %r" % (pid, [p["lines"] for p in pages])

    def boundary_abbrev_both():
        text = "用 AI PC 打开 SSD 的 BIOS 设置，再查 PDF 里的 Wi-Fi 配置，全程 3 步。"
        for pid, expected in (("douyin-vertical", 2), ("douyin-landscape", 1)):
            pages = check_caption_layout(text, pid, expected_pages=expected)
            lines = [NO_MARK(ln) for p in pages for ln in p["lines"]]
            for token in ("AI PC", "SSD", "BIOS", "PDF", "Wi-Fi", "3 步"):
                assert any(token in ln for ln in lines), "%s split abbreviation %s: %r" % (pid, token, lines)

    def boundary_mixed_quotes_both():
        text = "他说：“先看‘只读扫描’再决定。”然后点“关闭”，别急着点“一键提速”。"
        for pid, expected in (("douyin-vertical", 2), ("douyin-landscape", 1)):
            pages = check_caption_layout(text, pid, expected_pages=expected)
            lines = [NO_MARK(ln) for p in pages for ln in p["lines"]]
            assert any("决定。”" in ln for ln in lines), "%s closing double quote not attached: %r" % (pid, lines)
            assert any("关闭”" in ln for ln in lines) and any("一键提速”。" in ln for ln in lines), "%s quote pair broken: %r" % (pid, lines)
            assert all(not ln.rstrip().endswith(("“", "‘", "（", "《", "【", "「", "『")) for ln in lines), "%s opening quote at line end: %r" % (pid, lines)

    def boundary_tail_merge_v25_both():
        text = "先看提示，再点确认，整个过程只读扫描，不会删除任何文件，清不清你说了算。"
        for pid, expected in (("douyin-vertical", 2), ("douyin-landscape", 1)):
            pages = check_caption_layout(text, pid, expected_pages=expected)
            lines = [NO_MARK(ln) for p in pages for ln in p["lines"]]
            if pid == "douyin-vertical":
                assert all(len(p["lines"]) == 2 for p in pages), "vertical tail page has single line: %r" % [p["lines"] for p in pages]
                assert lines[-2:] == ["不会删除任何文件，", "清不清你说了算。"], "unexpected v2.5 merged tail: %r" % lines
            else:
                assert len(pages[0]["lines"]) == 2, "landscape v2.5 tail lines: %r" % pages[0]["lines"]

    def boundary_mixed_long_punct_both():
        text = "打开 Windows 的“存储感知”，先看 C 盘和 D 盘的占用，再点“一键清理”？别急！先确认哪些文件不会删，再决定要不要清。"
        for pid, expected in (("douyin-vertical", 3), ("douyin-landscape", 2)):
            pages = check_caption_layout(text, pid, expected_pages=expected)
            lines = [NO_MARK(ln) for p in pages for ln in p["lines"]]
            for token in ("Windows", "“存储感知”", "C 盘", "D 盘", "“一键清理”？", "别急！", "不会删"):
                assert any(token in ln for ln in lines), "%s split mixed long token %s: %r" % (pid, token, lines)
            if pid == "douyin-vertical":
                assert all(len(p["lines"]) == 2 for p in pages), "%s mixed long page shape: %r" % (pid, [p["lines"] for p in pages])
            else:
                assert len(pages[0]["lines"]) == 2 and len(pages[1]["lines"]) == 1, "%s mixed long landscape shape: %r" % (pid, [p["lines"] for p in pages])

    def boundary_brackets_both():
        text = "先看（只读扫描）结果，再点“确认”（可选），最后检查 (C 盘) 和（D 盘）的占用。"
        for pid, expected in (("douyin-vertical", 2), ("douyin-landscape", 1)):
            pages = check_caption_layout(text, pid, expected_pages=expected)
            lines = [NO_MARK(ln) for p in pages for ln in p["lines"]]
            for token in ("（只读扫描）", "（可选）", "(C 盘)", "（D 盘）"):
                assert any(token in ln for ln in lines), "%s split bracket token %s: %r" % (pid, token, lines)
            assert all(not ln.rstrip().endswith(("（", "(")) for ln in lines), "%s opening bracket at line end: %r" % (pid, lines)

    def boundary_units_both():
        text = "实测 3 步省下 12.5GB，连续 7 天稳定，温度降 8℃，速度提升 120%，大约 2 分 30 秒完成。"
        for pid, expected in (("douyin-vertical", 2), ("douyin-landscape", 1)):
            pages = check_caption_layout(text, pid, expected_pages=expected)
            lines = [NO_MARK(ln) for p in pages for ln in p["lines"]]
            for token in ("3 步", "12.5GB", "7 天", "8℃", "120%", "2 分 30 秒"):
                assert any(token in ln for ln in lines), "%s split number+unit %s: %r" % (pid, token, lines)

    def boundary_tail_merge_v26_both():
        text = "先打开设置，找到存储，点开临时文件看清楚，确认后释放空间，最后清不清你说了算。"
        for pid, expected in (("douyin-vertical", 2), ("douyin-landscape", 1)):
            pages = check_caption_layout(text, pid, expected_pages=expected)
            lines = [NO_MARK(ln) for p in pages for ln in p["lines"]]
            assert all(len(p["lines"]) == 2 for p in pages), "%s v2.6 short-tail page has single line: %r" % (pid, [p["lines"] for p in pages])
            if pid == "douyin-vertical":
                assert lines[-2:] == ["确认后释放空间，", "最后清不清你说了算。"], "%s v2.6 short tail moved: %r" % (pid, lines)
            else:
                assert lines[-1].endswith("最后清不清你说了算。"), "%s v2.6 short tail moved: %r" % (pid, lines)

    def boundary_short_tail_safe_v27_both():
        text = "先打开设置，找到存储，点开临时文件看清楚，确认后释放空间，最后点完成。"
        for pid, expected in (("douyin-vertical", 2), ("douyin-landscape", 1)):
            pages = check_caption_layout(text, pid, expected_pages=expected)
            lines = [NO_MARK(ln) for p in pages for ln in p["lines"]]
            assert all(len(p["lines"]) == 2 for p in pages), "%s v2.7 super-short tail page has single line: %r" % (pid, [p["lines"] for p in pages])
            assert lines[-1].endswith("最后点完成。"), "%s v2.7 super-short tail moved: %r" % (pid, lines)

    def boundary_numbers_fullwidth_punct_v27_both():
        text = "一共 3 步：先看 12.5GB，再点确认（省下 35%），最后 30 秒完成！"
        for pid, expected in (("douyin-vertical", 2), ("douyin-landscape", 1)):
            pages = check_caption_layout(text, pid, expected_pages=expected)
            lines = [NO_MARK(ln) for p in pages for ln in p["lines"]]
            for token in ("3 步", "12.5GB", "35%", "30 秒", "：", "（省下 35%）", "！"):
                assert any(token in ln for ln in lines), "%s fullwidth punct/num token %s split: %r" % (pid, token, lines)
            assert all(not ln.lstrip().startswith(("：", "，", "（", "）", "！", "？")) for ln in lines), "%s fullwidth punct at line start: %r" % (pid, lines)

    def boundary_english_proper_v27_both():
        text = "打开 Windows 的 Task Manager，找到 Microsoft Edge 和 Google Chrome；随后检查 Windows Update 是否完成，最后重启。"
        for pid, expected in (("douyin-vertical", 3), ("douyin-landscape", 2)):
            pages = check_caption_layout(text, pid, expected_pages=expected)
            lines = [NO_MARK(ln) for p in pages for ln in p["lines"]]
            for token in ("Windows", "Task Manager", "Microsoft Edge", "Google Chrome", "Windows Update"):
                assert any(token in ln for ln in lines), "%s split proper noun %s: %r" % (pid, token, lines)

    def boundary_repeat_punct_v27_both():
        text = "真的吗？？？别急着点！！！先看清提示，再决定要不要清？？？你说了算！！！"
        for pid, expected in (("douyin-vertical", 2), ("douyin-landscape", 1)):
            pages = check_caption_layout(text, pid, expected_pages=expected)
            lines = [NO_MARK(ln) for p in pages for ln in p["lines"]]
            for token in ("真的吗？？？", "点！！！", "清？？？", "算！！！"):
                assert any(token in ln for ln in lines), "%s split repeated punctuation %s: %r" % (pid, token, lines)
            assert all(len(p["lines"]) == 2 for p in pages), "%s repeat punctuation page shape: %r" % (pid, [p["lines"] for p in pages])

    def boundary_acronym_chain_v28_both():
        text = "先检查 CPU、GPU、SSD 和 Wi-Fi，再对照 API、SDK 与 URL，最后看 PDF 和 PNG 有没有问题。"
        for pid, expected in (("douyin-vertical", 2), ("douyin-landscape", 1)):
            pages = check_caption_layout(text, pid, expected_pages=expected)
            lines = [NO_MARK(ln) for p in pages for ln in p["lines"]]
            for token in ("CPU", "GPU", "SSD", "Wi-Fi", "API", "SDK", "URL", "PDF", "PNG"):
                assert any(token in ln for ln in lines), "%s split acronym token %s: %r" % (pid, token, lines)
            assert all(len(p["lines"]) == 2 for p in pages), "%s v2.8 acronym page shape: %r" % (pid, [p["lines"] for p in pages])

    def boundary_currency_range_v28_both():
        text = "原价 ¥1,299，活动价 ¥899–¥1,099，省下 ¥200–¥400，今天再减 ¥50。"
        for pid, expected in (("douyin-vertical", 2), ("douyin-landscape", 1)):
            pages = check_caption_layout(text, pid, expected_pages=expected)
            lines = [NO_MARK(ln) for p in pages for ln in p["lines"]]
            for token in ("¥1,299", "¥899–¥1,099", "¥200–¥400", "¥50"):
                assert any(token in ln for ln in lines), "%s split currency token %s: %r" % (pid, token, lines)
            assert all(len(p["lines"]) == 2 for p in pages), "%s v2.8 currency page shape: %r" % (pid, [p["lines"] for p in pages])
            assert all(not ln.lstrip().startswith("¥") and not ln.rstrip().endswith("¥") for ln in lines), "%s dangling currency symbol: %r" % (pid, lines)

    def boundary_nested_quote_v28_both():
        text = "他说“看‘只读体检’”，我问“那‘一键清理’呢？”他说“别急，先看‘确认’按钮”。"
        for pid, expected in (("douyin-vertical", 2), ("douyin-landscape", 1)):
            pages = check_caption_layout(text, pid, expected_pages=expected)
            lines = [NO_MARK(ln) for p in pages for ln in p["lines"]]
            for token in ("“看‘只读体检’”", "“那‘一键清理’呢？”", "先看‘确认’按钮"):
                assert any(token in ln for ln in lines), "%s split nested quote token %s: %r" % (pid, token, lines)
            assert all(len(p["lines"]) == 2 for p in pages), "%s v2.8 nested quote page shape: %r" % (pid, [p["lines"] for p in pages])
            assert all(not ln.lstrip().startswith(("，", "。", "！", "？", "”", "’")) for ln in lines), "%s closing quote at line start: %r" % (pid, lines)

    def boundary_ui_bottom_tail_v28_both():
        text = "先打开设置，找到存储，点开临时文件看清楚，确认后释放空间，最后再点一下清理。"
        for pid, expected in (("douyin-vertical", 2), ("douyin-landscape", 1)):
            pages = check_caption_layout(text, pid, expected_pages=expected)
            lines = [NO_MARK(ln) for p in pages for ln in p["lines"]]
            assert all(len(p["lines"]) == 2 for p in pages), "%s v2.8 UI-bottom short tail page has single line: %r" % (pid, [p["lines"] for p in pages])
            assert lines[-1].endswith("最后再点一下清理。"), "%s v2.8 UI-bottom short tail moved: %r" % (pid, lines)

    def boundary_mixed_currency_v29_both():
        text = "折后 ¥1,299–¥1,599，省下 ¥200，搭配 Pro 版一起买更划算，今天下单再减 ¥50。"
        for pid, expected in (("douyin-vertical", 2), ("douyin-landscape", 1)):
            pages = check_caption_layout(text, pid, expected_pages=expected)
            lines = [NO_MARK(ln) for p in pages for ln in p["lines"]]
            for token in ("¥1,299–¥1,599", "¥200", "Pro", "¥50"):
                assert any(token in ln for ln in lines), "%s v2.9 mixed currency token %s split: %r" % (pid, token, lines)
            assert all(len(p["lines"]) == 2 for p in pages), "%s v2.9 mixed currency page shape: %r" % (pid, [p["lines"] for p in pages])
            assert all(not ln.lstrip().startswith("¥") and not ln.rstrip().endswith("¥") for ln in lines), "%s v2.9 dangling currency symbol: %r" % (pid, lines)

    def boundary_no_space_chain_v29_both():
        text = "先检查WindowsDefenderFirewallController，再重启MicrosoftEdgeUpdateService，最后看结果。"
        for pid, expected in (("douyin-vertical", 2), ("douyin-landscape", 1)):
            pages = check_caption_layout(text, pid, expected_pages=expected)
            lines = [NO_MARK(ln) for p in pages for ln in p["lines"]]
            assert "".join(lines) == text, "%s v2.9 no-space chain text lost: %r" % (pid, lines)
            assert all(len(p["lines"]) == 2 for p in pages), "%s v2.9 no-space chain page shape: %r" % (pid, [p["lines"] for p in pages])

    def boundary_nested_brackets_quote_v29_both():
        text = "他说“先看（只读体检）”，再点“确认（不删文件）”，遇到（“一键清理”）先别急，看清楚再决定。"
        for pid, expected in (("douyin-vertical", 2), ("douyin-landscape", 1)):
            pages = check_caption_layout(text, pid, expected_pages=expected)
            lines = [NO_MARK(ln) for p in pages for ln in p["lines"]]
            for token in ("“先看（只读体检）”", "“确认（不删文件）”", "（“一键清理”）"):
                assert any(token in ln for ln in lines), "%s v2.9 nested bracket/quote token %s split: %r" % (pid, token, lines)
            assert all(len(p["lines"]) == 2 for p in pages), "%s v2.9 nested bracket page shape: %r" % (pid, [p["lines"] for p in pages])
            assert all(not ln.lstrip().startswith(("，", "。", "！", "？", "）", "”", "’")) for ln in lines), "%s v2.9 closing punctuation at line start: %r" % (pid, lines)

    def boundary_single_char_tail_v29_both():
        text = "先打开设置，找到存储，点开临时文件看清楚，确认后释放空间，成。"
        for pid, expected in (("douyin-vertical", 2), ("douyin-landscape", 1)):
            pages = check_caption_layout(text, pid, expected_pages=expected)
            lines = [NO_MARK(ln) for p in pages for ln in p["lines"]]
            assert lines[-1].endswith("释放空间，成。"), "%s v2.9 single-char tail moved: %r" % (pid, lines)
            assert not any(ln.strip() in ("成。", "成", "。") for ln in lines), "%s v2.9 single-char tail orphaned: %r" % (pid, lines)
            assert all(len(p["plain"]) >= 4 for p in pages), "%s v2.9 short tail page remains: %r" % (pid, [p["lines"] for p in pages])

    def boundary_decimal_units_mix_v210_both():
        text = "实测 6.5GB 内存占用降到 2.3GB，CPU 温度降 8.5℃，延迟省 12.5ms。"
        for pid, expected in (("douyin-vertical", 2), ("douyin-landscape", 1)):
            pages = check_caption_layout(text, pid, expected_pages=expected)
            lines = [NO_MARK(ln) for p in pages for ln in p["lines"]]
            for token in ("6.5GB", "2.3GB", "CPU", "8.5℃", "12.5ms"):
                assert any(token in ln for ln in lines), "%s v2.10 decimal/unit token %s split: %r" % (pid, token, lines)
            assert all(len(p["lines"]) == 2 for p in pages), "%s v2.10 decimal/unit page shape: %r" % (pid, [p["lines"] for p in pages])

    def boundary_repeat_fullwidth_punct_v210_both():
        text = "先打开设置、、找到存储，，点开临时文件、、确认后释放空间，，最后完成。"
        for pid, expected in (("douyin-vertical", 2), ("douyin-landscape", 1)):
            pages = check_caption_layout(text, pid, expected_pages=expected)
            lines = [NO_MARK(ln) for p in pages for ln in p["lines"]]
            for token in ("设置、、", "存储，，", "文件、、", "空间，，"):
                assert any(token in ln for ln in lines), "%s v2.10 repeated punct token %s split: %r" % (pid, token, lines)
            assert all(len(p["lines"]) == 2 for p in pages), "%s v2.10 repeated punct page shape: %r" % (pid, [p["lines"] for p in pages])
            assert all(not ln.lstrip().startswith(("，", "、", "。", "！", "？")) for ln in lines), "%s v2.10 punctuation at line start: %r" % (pid, lines)

    def boundary_thousands_currency_v210_both():
        text = "预算 ¥12,345,678，现价 ¥9,876,543，省下 ¥2,469,135，折合每天 ¥8,219。"
        for pid, expected in (("douyin-vertical", 2), ("douyin-landscape", 1)):
            pages = check_caption_layout(text, pid, expected_pages=expected)
            lines = [NO_MARK(ln) for p in pages for ln in p["lines"]]
            for token in ("¥12,345,678", "¥9,876,543", "¥2,469,135", "¥8,219"):
                assert any(token in ln for ln in lines), "%s v2.10 thousands/currency token %s split: %r" % (pid, token, lines)
            assert all(len(p["lines"]) == 2 for p in pages), "%s v2.10 thousands/currency page shape: %r" % (pid, [p["lines"] for p in pages])
            assert all(not ln.lstrip().startswith("¥") and not ln.rstrip().endswith("¥") for ln in lines), "%s v2.10 dangling currency symbol: %r" % (pid, lines)

    def boundary_two_char_tail_v210_both():
        text = "先打开设置，找到存储，点开临时文件看清楚，确认后释放空间，完成。"
        for pid, expected in (("douyin-vertical", 2), ("douyin-landscape", 1)):
            pages = check_caption_layout(text, pid, expected_pages=expected)
            lines = [NO_MARK(ln) for p in pages for ln in p["lines"]]
            assert lines[-1].endswith("释放空间，完成。"), "%s v2.10 two-char tail moved: %r" % (pid, lines)
            assert not any(ln.strip() in ("完成。", "完成", "成。") for ln in lines), "%s v2.10 two-char tail orphaned: %r" % (pid, lines)
            assert all(len(p["plain"]) >= 4 for p in pages), "%s v2.10 short tail page remains: %r" % (pid, [p["lines"] for p in pages])

    def boundary_mixed_punct_repeat_v211_both():
        text = "电脑又卡了？？真的假的！！先别急？！三秒看懂怎么清理！！！"
        for pid, expected in (("douyin-vertical", 2), ("douyin-landscape", 1)):
            pages = check_caption_layout(text, pid, expected_pages=expected)
            lines = [NO_MARK(ln) for p in pages for ln in p["lines"]]
            for token in ("？？", "！！", "？！", "！！！"):
                assert any(token in ln for ln in lines), "%s v2.11 mixed repeated punct %s split: %r" % (pid, token, lines)
            assert all(not ln.lstrip().startswith(("？", "！", "，", "。")) for ln in lines), "%s v2.11 punctuation at line start: %r" % (pid, lines)
            assert all(len(p["plain"]) >= 4 for p in pages), "%s v2.11 short page remains: %r" % (pid, [p["lines"] for p in pages])

    def boundary_percent_range_mix_v211_both():
        text = "清理后 C 盘占用从 92.5% 降到 61.8%，速度提升 30%–45%，实测 3.5 倍。"
        for pid, expected in (("douyin-vertical", 2), ("douyin-landscape", 1)):
            pages = check_caption_layout(text, pid, expected_pages=expected)
            lines = [NO_MARK(ln) for p in pages for ln in p["lines"]]
            for token in ("92.5%", "61.8%", "30%–45%", "3.5"):
                assert any(token in ln for ln in lines), "%s v2.11 percent range token %s split: %r" % (pid, token, lines)
            assert all(len(p["lines"]) == 2 for p in pages), "%s v2.11 percent range page shape: %r" % (pid, [p["lines"] for p in pages])
            assert all(not ln.lstrip().startswith(("%", "–")) and not ln.rstrip().endswith(("%", "–")) for ln in lines), "%s v2.11 dangling percent/range sign: %r" % (pid, lines)

    def boundary_decimal_price_range_v211_both():
        text = "原价 ¥9.90，活动价 ¥5.90–¥8.90，每天只要 ¥0.27。"
        for pid, expected in (("douyin-vertical", 2), ("douyin-landscape", 1)):
            pages = check_caption_layout(text, pid, expected_pages=expected)
            lines = [NO_MARK(ln) for p in pages for ln in p["lines"]]
            for token in ("¥9.90", "¥5.90–¥8.90", "¥0.27"):
                assert any(token in ln for ln in lines), "%s v2.11 decimal price token %s split: %r" % (pid, token, lines)
            assert all(not ln.lstrip().startswith(("¥", "–")) and not ln.rstrip().endswith(("¥", "–")) for ln in lines), "%s v2.11 dangling price/range sign: %r" % (pid, lines)
            assert all(len(p["plain"]) >= 4 for p in pages), "%s v2.11 short price page remains: %r" % (pid, [p["lines"] for p in pages])

    def boundary_three_char_tail_v211_both():
        text = "先打开设置，找到存储，点开临时文件看清楚，确认后释放空间，省事了。"
        for pid, expected in (("douyin-vertical", 2), ("douyin-landscape", 1)):
            pages = check_caption_layout(text, pid, expected_pages=expected)
            lines = [NO_MARK(ln) for p in pages for ln in p["lines"]]
            assert lines[-1].endswith("释放空间，省事了。"), "%s v2.11 three-char tail moved: %r" % (pid, lines)
            assert not any(ln.strip() in ("省事了。", "省事了", "事了。") for ln in lines), "%s v2.11 three-char tail orphaned: %r" % (pid, lines)
            assert all(len(p["plain"]) >= 4 for p in pages), "%s v2.11 short tail page remains: %r" % (pid, [p["lines"] for p in pages])

    def boundary_nested_half_paren_v212_both():
        text = "先看提示(只读体检(不删文件))再确认(继续清理)。"
        for pid, expected in (("douyin-vertical", 1), ("douyin-landscape", 1)):
            pages = check_caption_layout(text, pid, expected_pages=expected)
            lines = [NO_MARK(ln) for p in pages for ln in p["lines"]]
            assert lines[0].startswith("先看提示(只读体检"), "%s v2.12 half-paren head moved: %r" % (pid, lines)
            assert lines[-1].endswith("(继续清理)。"), "%s v2.12 half-paren tail moved: %r" % (pid, lines)
            joined = "".join(lines)
            assert joined.count("(") == joined.count(")") == text.count("("), "%s v2.12 half-paren unbalanced: %r" % (pid, lines)
            assert all(not ln.lstrip().startswith((")", "，", "。")) for ln in lines), "%s v2.12 closing paren at line start: %r" % (pid, lines)
            assert any("(只读体检" in ln for ln in lines), "%s v2.12 nested half-paren token split: %r" % (pid, lines)

    def boundary_time_units_mix_v212_both():
        text = "上午 9:30 前完成，耗时 1.5min，省下 2.4GB，延迟降 18ms。"
        for pid, expected in (("douyin-vertical", 2), ("douyin-landscape", 1)):
            pages = check_caption_layout(text, pid, expected_pages=expected)
            lines = [NO_MARK(ln) for p in pages for ln in p["lines"]]
            for token in ("9:30", "1.5min", "2.4GB", "18ms"):
                assert any(token in ln for ln in lines), "%s v2.12 time/unit token %s split: %r" % (pid, token, lines)
            if pid == "douyin-vertical":
                assert all(len(p["lines"]) == 2 for p in pages), "%s v2.12 time/unit page shape: %r" % (pid, [p["lines"] for p in pages])
            else:
                assert pages[0]["lines"] == [text], "%s v2.12 landscape time/unit line split: %r" % (pid, pages[0]["lines"])
            assert all(not ln.lstrip().startswith((":", "，", "。")) for ln in lines), "%s v2.12 time/unit punctuation at line start: %r" % (pid, lines)

    def boundary_quoted_currency_range_v212_both():
        text = "标价“¥899–¥1,299”，实付“¥99.90”，别被“限时优惠”带跑。"
        for pid, expected in (("douyin-vertical", 2), ("douyin-landscape", 1)):
            pages = check_caption_layout(text, pid, expected_pages=expected)
            lines = [NO_MARK(ln) for p in pages for ln in p["lines"]]
            for token in ("“¥899–¥1,299”", "“¥99.90”", "“限时优惠”"):
                assert any(token in ln for ln in lines), "%s v2.12 quoted currency token %s split: %r" % (pid, token, lines)
            assert all(not ln.lstrip().startswith(("“", "”", "¥", "–")) and not ln.rstrip().endswith(("“", "”", "¥", "–")) for ln in lines), "%s v2.12 dangling quote/currency/range sign: %r" % (pid, lines)
            assert all(len(p["plain"]) >= 4 for p in pages), "%s v2.12 short quoted currency page remains: %r" % (pid, [p["lines"] for p in pages])

    def boundary_four_char_tail_v212_both():
        text = "先打开设置，找到存储，点开临时文件看清楚，确认后释放空间，直接搞定。"
        for pid, expected in (("douyin-vertical", 2), ("douyin-landscape", 1)):
            pages = check_caption_layout(text, pid, expected_pages=expected)
            lines = [NO_MARK(ln) for p in pages for ln in p["lines"]]
            assert lines[-1].endswith("释放空间，直接搞定。"), "%s v2.12 four-char tail moved: %r" % (pid, lines)
            assert not any(ln.strip() in ("直接搞定。", "直接搞定", "接搞定。") for ln in lines), "%s v2.12 four-char tail orphaned: %r" % (pid, lines)
            assert all(len(p["plain"]) >= 4 for p in pages), "%s v2.12 short tail page remains: %r" % (pid, [p["lines"] for p in pages])

    def boundary_book_title_quote_v213_both():
        text = "他翻着《“限时清理”指南》说“先看提示”，别急着点。"
        for pid, expected in (("douyin-vertical", 1), ("douyin-landscape", 1)):
            pages = check_caption_layout(text, pid, expected_pages=expected)
            lines = [NO_MARK(ln) for p in pages for ln in p["lines"]]
            for token in ("《“限时清理”指南》", "“先看提示”"):
                assert any(token in ln for ln in lines), "%s v2.13 book-title/quote token %s split: %r" % (pid, token, lines)
            assert lines[-1].endswith("别急着点。"), "%s v2.13 book-title tail moved: %r" % (pid, lines)
            if pid == "douyin-vertical":
                assert all(len(p["lines"]) == 2 for p in pages), "%s v2.13 book-title page shape: %r" % (pid, [p["lines"] for p in pages])
                assert lines[0].endswith("指南》"), "%s v2.13 book-title head moved: %r" % (pid, lines)
            else:
                assert pages[0]["lines"] == [text], "%s v2.13 landscape book-title line split: %r" % (pid, pages[0]["lines"])
            assert all(not ln.lstrip().startswith(("》", "”", "，", "。")) for ln in lines), "%s v2.13 closing mark at line start: %r" % (pid, lines)

    def boundary_negative_temp_range_v213_both():
        text = "外面 -6.5℃，屋里 21.5℃，温差 28℃。"
        for pid, expected in (("douyin-vertical", 1), ("douyin-landscape", 1)):
            pages = check_caption_layout(text, pid, expected_pages=expected)
            lines = [NO_MARK(ln) for p in pages for ln in p["lines"]]
            for token in ("-6.5℃", "21.5℃", "28℃"):
                assert any(token in ln for ln in lines), "%s v2.13 temperature token %s split: %r" % (pid, token, lines)
            if pid == "douyin-vertical":
                assert all(len(p["lines"]) == 2 for p in pages), "%s v2.13 temperature page shape: %r" % (pid, [p["lines"] for p in pages])
            else:
                assert pages[0]["lines"] == [text], "%s v2.13 landscape temperature line split: %r" % (pid, pages[0]["lines"])
            assert all(not ln.lstrip().startswith(("-", "℃", "，", "。")) and not ln.rstrip().endswith(("-", "℃")) for ln in lines), "%s v2.13 dangling temperature sign/unit: %r" % (pid, lines)

    def boundary_nested_half_paren_quote_v213_both():
        text = "先点“设置(存储(清理(临时)))”返回确认。"
        for pid, expected in (("douyin-vertical", 1), ("douyin-landscape", 1)):
            pages = check_caption_layout(text, pid, expected_pages=expected)
            lines = [NO_MARK(ln) for p in pages for ln in p["lines"]]
            assert "".join(lines) == text, "%s v2.13 nested paren/quote text changed: %r" % (pid, lines)
            joined = "".join(lines)
            assert joined.count("(") == joined.count(")") == 3, "%s v2.13 nested paren unbalanced: %r" % (pid, lines)
            assert all(not ln.lstrip().startswith((")", "”", "，", "。")) for ln in lines), "%s v2.13 closing paren/quote at line start: %r" % (pid, lines)
            if pid == "douyin-vertical":
                assert all(len(p["lines"]) == 2 for p in pages), "%s v2.13 nested paren page shape: %r" % (pid, [p["lines"] for p in pages])
                assert lines[0].endswith("清理") and lines[-1].startswith("(临时)))”返回确认。"), "%s v2.13 nested paren split point: %r" % (pid, lines)
                for token in ("设置", "存储", "清理", "临时", "返回", "确认"):
                    assert any(token in ln for ln in lines), "%s v2.13 nested paren word %s split: %r" % (pid, token, lines)
            else:
                assert pages[0]["lines"] == [text], "%s v2.13 landscape nested paren line split: %r" % (pid, pages[0]["lines"])

    def boundary_five_char_tail_v213_both():
        text = "先打开设置，找到存储，点开临时文件看清楚，确认后释放空间，这下真安心。"
        for pid, expected in (("douyin-vertical", 2), ("douyin-landscape", 1)):
            pages = check_caption_layout(text, pid, expected_pages=expected)
            lines = [NO_MARK(ln) for p in pages for ln in p["lines"]]
            assert not any(len(p["lines"]) == 1 and p["plain"].strip() in ("这下真安心。", "这下真安心", "下真安心。") for p in pages), "%s v2.13 five-char tail single-line page: %r" % (pid, [p["lines"] for p in pages])
            assert all(len(p["plain"]) >= 4 for p in pages), "%s v2.13 short tail page remains: %r" % (pid, [p["lines"] for p in pages])
            if pid == "douyin-vertical":
                assert len(pages) == 2 and len(pages[-1]["lines"]) == 2, "%s v2.13 five-char tail merge shape: %r" % (pid, [p["lines"] for p in pages])
                assert pages[-1]["lines"][0].endswith("释放空间，") and pages[-1]["lines"][1] == "这下真安心。", "%s v2.13 five-char tail placement: %r" % (pid, pages[-1]["lines"])
            else:
                assert lines[-1].endswith("释放空间，这下真安心。"), "%s v2.13 landscape five-char tail moved: %r" % (pid, lines)

    def boundary_six_char_tail_v214_both():
        text = "先打开设置，找到存储，点开临时文件看清楚，确认后释放空间，这下彻底放心。"
        for pid, expected in (("douyin-vertical", 2), ("douyin-landscape", 1)):
            pages = check_caption_layout(text, pid, expected_pages=expected)
            lines = [NO_MARK(ln) for p in pages for ln in p["lines"]]
            assert not any(len(p["lines"]) == 1 and p["plain"].strip() in ("这下彻底放心。", "这下彻底放心", "下彻底放心。") for p in pages), "%s v2.14 six-char tail single-line page: %r" % (pid, [p["lines"] for p in pages])
            assert all(len(p["plain"]) >= 4 for p in pages), "%s v2.14 short tail page remains: %r" % (pid, [p["lines"] for p in pages])
            if pid == "douyin-vertical":
                assert len(pages) == 2 and len(pages[-1]["lines"]) == 2, "%s v2.14 six-char tail merge shape: %r" % (pid, [p["lines"] for p in pages])
                assert pages[-1]["lines"][0].endswith("释放空间，") and pages[-1]["lines"][1] == "这下彻底放心。", "%s v2.14 six-char tail placement: %r" % (pid, pages[-1]["lines"])
            else:
                assert lines[-1].endswith("释放空间，这下彻底放心。"), "%s v2.14 landscape six-char tail moved: %r" % (pid, lines)

    def boundary_book_title_ellipsis_v214_both():
        text = "他翻着《清理指南……》说“先看提示……”，别急着点。"
        for pid, expected in (("douyin-vertical", 2), ("douyin-landscape", 1)):
            pages = check_caption_layout(text, pid, expected_pages=expected)
            lines = [NO_MARK(ln) for p in pages for ln in p["lines"]]
            assert "".join(lines) == text, "%s v2.14 book-title ellipsis text changed: %r" % (pid, lines)
            for token in ("《清理指南……》", "“先看提示……”"):
                assert any(token in ln for ln in lines), "%s v2.14 ellipsis token %s split: %r" % (pid, token, lines)
            assert lines[-1].endswith("别急着点。"), "%s v2.14 book-title ellipsis tail moved: %r" % (pid, lines)
            assert all(len(p["plain"]) >= 4 for p in pages), "%s v2.14 ellipsis short tail page: %r" % (pid, [p["lines"] for p in pages])
            if pid == "douyin-vertical":
                assert pages[0]["lines"] == ["他翻着《清理指南……》", "说“先看提示……”，"] and pages[1]["lines"] == ["别急着点。"], "%s v2.14 ellipsis vertical shape: %r" % (pid, [p["lines"] for p in pages])
            else:
                assert pages[0]["lines"] == [text], "%s v2.14 landscape ellipsis line split: %r" % (pid, pages[0]["lines"])
            assert all(not ln.lstrip().startswith(("……", "》", "”", "，", "。")) and not ln.rstrip().endswith("…") for ln in lines), "%s v2.14 dangling ellipsis/mark: %r" % (pid, lines)

    def boundary_negative_percent_range_v214_both():
        text = "收益 -3.5% 到 2.5%，区间 6.0%。"
        for pid, expected in (("douyin-vertical", 1), ("douyin-landscape", 1)):
            pages = check_caption_layout(text, pid, expected_pages=expected)
            lines = [NO_MARK(ln) for p in pages for ln in p["lines"]]
            assert "".join(lines) == text, "%s v2.14 negative percent text changed: %r" % (pid, lines)
            for token in ("-3.5%", "2.5%", "6.0%"):
                assert any(token in ln for ln in lines), "%s v2.14 negative percent token %s split: %r" % (pid, token, lines)
            if pid == "douyin-vertical":
                assert pages[0]["lines"] == ["收益 -3.5% 到 2.5%，", "区间 6.0%。"], "%s v2.14 negative percent vertical shape: %r" % (pid, pages[0]["lines"])
            else:
                assert pages[0]["lines"] == [text], "%s v2.14 landscape negative percent line split: %r" % (pid, pages[0]["lines"])
            assert all(not ln.lstrip().startswith(("-", "%", "，", "。")) and not ln.rstrip().endswith(("-", "%")) for ln in lines), "%s v2.14 dangling sign/percent: %r" % (pid, lines)

    def boundary_fullwidth_paren_abbrev_v214_both():
        text = "先开 CPU(处理器)面板，再查 GPU（显卡）占用。"
        for pid, expected in (("douyin-vertical", 1), ("douyin-landscape", 1)):
            pages = check_caption_layout(text, pid, expected_pages=expected)
            lines = [NO_MARK(ln) for p in pages for ln in p["lines"]]
            assert "".join(lines) == text, "%s v2.14 paren/abbrev text changed: %r" % (pid, lines)
            for token in ("CPU(处理器)", "GPU（显卡）"):
                assert any(token in ln for ln in lines), "%s v2.14 paren/abbrev token %s split: %r" % (pid, token, lines)
            if pid == "douyin-vertical":
                assert pages[0]["lines"] == ["先开 CPU(处理器)面板，", "再查 GPU（显卡）占用。"], "%s v2.14 paren/abbrev vertical shape: %r" % (pid, pages[0]["lines"])
            else:
                assert pages[0]["lines"] == [text], "%s v2.14 landscape paren/abbrev line split: %r" % (pid, pages[0]["lines"])
            assert all(not ln.lstrip().startswith((")", "）", "，", "。")) and not ln.rstrip().endswith(("(", "（")) for ln in lines), "%s v2.14 dangling paren: %r" % (pid, lines)

    def boundary_book_title_q_excl_v215_both():
        text = "他点开《清理指南？别急！》问道：“真能不删文件？”"
        for pid, expected in (("douyin-vertical", 1), ("douyin-landscape", 1)):
            pages = check_caption_layout(text, pid, expected_pages=expected)
            lines = [NO_MARK(ln) for p in pages for ln in p["lines"]]
            assert "".join(lines) == text, "%s v2.15 book-title q/excl text changed: %r" % (pid, lines)
            for token in ("《清理指南？别急！》", "“真能不删文件？”"):
                assert any(token in ln for ln in lines), "%s v2.15 book-title q/excl token %s split: %r" % (pid, token, lines)
            assert lines[-1].endswith("真能不删文件？”"), "%s v2.15 book-title q/excl tail moved: %r" % (pid, lines)
            if pid == "douyin-vertical":
                assert pages[0]["lines"] == ["他点开《清理指南？别急！》", "问道：“真能不删文件？”"], "%s v2.15 book-title q/excl vertical shape: %r" % (pid, pages[0]["lines"])
            else:
                assert pages[0]["lines"] == [text], "%s v2.15 landscape book-title q/excl line split: %r" % (pid, pages[0]["lines"])
            assert all(not ln.lstrip().startswith(("？", "！", "》", "”", "，", "。")) for ln in lines), "%s v2.15 q/excl mark at line start: %r" % (pid, lines)

    def boundary_negative_thousands_range_v215_both():
        text = "余额 -¥1,299.50 到 ¥2,499.00，变动 ¥3,798.50。"
        for pid, expected in (("douyin-vertical", 2), ("douyin-landscape", 1)):
            pages = check_caption_layout(text, pid, expected_pages=expected)
            lines = [NO_MARK(ln) for p in pages for ln in p["lines"]]
            assert "".join(lines) == text, "%s v2.15 negative thousands text changed: %r" % (pid, lines)
            for token in ("-¥1,299.50", "¥2,499.00", "¥3,798.50"):
                assert any(token in ln for ln in lines), "%s v2.15 negative thousands token %s split: %r" % (pid, token, lines)
            assert all(len(p["plain"]) >= 4 for p in pages), "%s v2.15 short tail page remains: %r" % (pid, [p["lines"] for p in pages])
            if pid == "douyin-vertical":
                assert len(pages) == 2 and pages[0]["lines"] == ["余额 -¥1,299.50 ", "到 ¥2,499.00，"], "%s v2.15 negative thousands vertical page1 shape: %r" % (pid, [p["lines"] for p in pages])
                assert pages[1]["lines"] == ["变动 ¥3,798.50。"], "%s v2.15 negative thousands vertical tail placement: %r" % (pid, pages[1]["lines"])
            else:
                assert pages[0]["lines"] == [text], "%s v2.15 landscape negative thousands line split: %r" % (pid, pages[0]["lines"])
            assert all(not ln.lstrip().startswith(("-", "¥", ",", ".", "，", "。")) and not ln.rstrip().endswith(("-", "¥", ",", ".")) for ln in lines), "%s v2.15 dangling sign/currency/decimal: %r" % (pid, lines)

    def boundary_percent_mix_half_paren_v215_both():
        text = "CPU(占用 18.5%)降了，GPU（显存 72.0%）也稳了。"
        for pid, expected in (("douyin-vertical", 1), ("douyin-landscape", 1)):
            pages = check_caption_layout(text, pid, expected_pages=expected)
            lines = [NO_MARK(ln) for p in pages for ln in p["lines"]]
            assert "".join(lines) == text, "%s v2.15 percent/paren text changed: %r" % (pid, lines)
            for token in ("CPU(占用 18.5%)", "GPU（显存 72.0%）", "18.5%", "72.0%"):
                assert any(token in ln for ln in lines), "%s v2.15 percent/paren token %s split: %r" % (pid, token, lines)
            if pid == "douyin-vertical":
                assert pages[0]["lines"] == ["CPU(占用 18.5%)降了，", "GPU（显存 72.0%）也稳了。"], "%s v2.15 percent/paren vertical shape: %r" % (pid, pages[0]["lines"])
            else:
                assert pages[0]["lines"] == [text], "%s v2.15 landscape percent/paren line split: %r" % (pid, pages[0]["lines"])
            assert all(not ln.lstrip().startswith((")", "）", "%", "，", "。")) and not ln.rstrip().endswith(("(", "（")) for ln in lines), "%s v2.15 dangling paren/percent: %r" % (pid, lines)

    def boundary_seven_char_tail_v215_both():
        text = "先打开设置，找到存储，点开临时文件看清楚，确认后释放空间，这下才算真放心。"
        for pid, expected in (("douyin-vertical", 2), ("douyin-landscape", 1)):
            pages = check_caption_layout(text, pid, expected_pages=expected)
            lines = [NO_MARK(ln) for p in pages for ln in p["lines"]]
            assert not any(len(p["lines"]) == 1 and p["plain"].strip() in ("这下才算真放心。", "这下才算真放心", "下才算真放心。") for p in pages), "%s v2.15 seven-char tail single-line page: %r" % (pid, [p["lines"] for p in pages])
            assert all(len(p["plain"]) >= 4 for p in pages), "%s v2.15 short tail page remains: %r" % (pid, [p["lines"] for p in pages])
            if pid == "douyin-vertical":
                assert len(pages) == 2 and len(pages[-1]["lines"]) == 2, "%s v2.15 seven-char tail merge shape: %r" % (pid, [p["lines"] for p in pages])
                assert pages[-1]["lines"][0].endswith("释放空间，") and pages[-1]["lines"][1] == "这下才算真放心。", "%s v2.15 seven-char tail placement: %r" % (pid, pages[-1]["lines"])
            else:
                assert lines[-1].endswith("释放空间，这下才算真放心。"), "%s v2.15 landscape seven-char tail moved: %r" % (pid, lines)

    def boundary_english_book_title_v216_both():
        text = "动手前先读《Cleanup Guide》。"
        for pid, expected in (("douyin-vertical", 1), ("douyin-landscape", 1)):
            pages = check_caption_layout(text, pid, expected_pages=expected)
            lines = [NO_MARK(ln) for p in pages for ln in p["lines"]]
            assert "".join(lines) == text, "%s v2.16 english book-title text changed: %r" % (pid, lines)
            assert any("《Cleanup Guide》" in ln for ln in lines), "%s v2.16 english book-title split: %r" % (pid, lines)
            for token in ("Cleanup", "Guide"):
                assert any(token in ln for ln in lines), "%s v2.16 english word %s split: %r" % (pid, token, lines)
            assert lines[-1].endswith("《Cleanup Guide》。"), "%s v2.16 english book-title tail moved: %r" % (pid, lines)
            if pid == "douyin-vertical":
                assert pages[0]["lines"] == ["动手前先读", "《Cleanup Guide》。"], "%s v2.16 english book-title vertical shape: %r" % (pid, pages[0]["lines"])
            else:
                assert pages[0]["lines"] == [text], "%s v2.16 english book-title landscape line split: %r" % (pid, pages[0]["lines"])
            assert all(not ln.lstrip().startswith(("》", "”", "，", "。")) and not ln.rstrip().endswith("《") for ln in lines), "%s v2.16 dangling book-title mark: %r" % (pid, lines)

    def boundary_consecutive_fullwidth_paren_v216_both():
        text = "先查（内存）（磁盘）两项，再点一键体检（确认）。"
        for pid, expected in (("douyin-vertical", 1), ("douyin-landscape", 1)):
            pages = check_caption_layout(text, pid, expected_pages=expected)
            lines = [NO_MARK(ln) for p in pages for ln in p["lines"]]
            assert "".join(lines) == text, "%s v2.16 fullwidth paren text changed: %r" % (pid, lines)
            for token in ("（内存）（磁盘）", "（内存）", "（磁盘）", "（确认）"):
                assert any(token in ln for ln in lines), "%s v2.16 fullwidth paren token %s split: %r" % (pid, token, lines)
            assert lines[-1].endswith("（确认）。"), "%s v2.16 fullwidth paren tail moved: %r" % (pid, lines)
            if pid == "douyin-vertical":
                assert pages[0]["lines"] == ["先查（内存）（磁盘）两项，", "再点一键体检（确认）。"], "%s v2.16 fullwidth paren vertical shape: %r" % (pid, pages[0]["lines"])
            else:
                assert pages[0]["lines"] == [text], "%s v2.16 fullwidth paren landscape line split: %r" % (pid, pages[0]["lines"])
            assert all(not ln.lstrip().startswith(("）", "，", "。")) and not ln.rstrip().endswith("（") for ln in lines), "%s v2.16 dangling fullwidth paren: %r" % (pid, lines)

    def boundary_negative_percent_range_v216_both():
        text = "回撤 -12.5% 到 -3.25%，收窄 9.25%。"
        for pid, expected in (("douyin-vertical", 1), ("douyin-landscape", 1)):
            pages = check_caption_layout(text, pid, expected_pages=expected)
            lines = [NO_MARK(ln) for p in pages for ln in p["lines"]]
            assert "".join(lines) == text, "%s v2.16 negative percent text changed: %r" % (pid, lines)
            for token in ("-12.5%", "-3.25%", "9.25%"):
                assert any(token in ln for ln in lines), "%s v2.16 negative percent token %s split: %r" % (pid, token, lines)
            if pid == "douyin-vertical":
                assert pages[0]["lines"] == ["回撤 -12.5% 到 -3.25%，", "收窄 9.25%。"], "%s v2.16 negative percent vertical shape: %r" % (pid, pages[0]["lines"])
            else:
                assert pages[0]["lines"] == [text], "%s v2.16 negative percent landscape line split: %r" % (pid, pages[0]["lines"])
            assert all(not ln.lstrip().startswith(("-", "%", "，", "。")) and not ln.rstrip().endswith(("-", "%")) for ln in lines), "%s v2.16 dangling sign/percent: %r" % (pid, lines)

    def boundary_eight_char_tail_v216_both():
        text = "先打开设置，找到存储，点开临时文件看清楚，确认后释放空间，这下总算真放心了。"
        for pid, expected in (("douyin-vertical", 2), ("douyin-landscape", 1)):
            pages = check_caption_layout(text, pid, expected_pages=expected)
            lines = [NO_MARK(ln) for p in pages for ln in p["lines"]]
            assert not any(len(p["lines"]) == 1 and p["plain"].strip() in ("这下总算真放心了。", "这下总算真放心了", "下总算真放心了。") for p in pages), "%s v2.16 eight-char tail single-line page: %r" % (pid, [p["lines"] for p in pages])
            assert all(len(p["plain"]) >= 4 for p in pages), "%s v2.16 short tail page remains: %r" % (pid, [p["lines"] for p in pages])
            if pid == "douyin-vertical":
                assert len(pages) == 2 and len(pages[-1]["lines"]) == 2, "%s v2.16 eight-char tail merge shape: %r" % (pid, [p["lines"] for p in pages])
                assert pages[-1]["lines"][0].endswith("释放空间，") and pages[-1]["lines"][1] == "这下总算真放心了。", "%s v2.16 eight-char tail placement: %r" % (pid, pages[-1]["lines"])
            else:
                assert lines[-1].endswith("释放空间，这下总算真放心了。"), "%s v2.16 landscape eight-char tail moved: %r" % (pid, lines)

    run("字幕边界：横竖屏数字与英文", boundary_ascii_number_both)
    run("字幕边界：横竖屏引号与省略号", boundary_quote_ellipsis_both)
    run("字幕边界：横竖屏高亮不拆", boundary_highlight_intact_both)
    run("字幕边界：横竖屏长句多页尾页", boundary_long_multipage_both)
    run("字幕边界：横竖屏中英混排", boundary_mixed_latin_number_both)
    run("字幕边界：横竖屏价格与百分比", boundary_price_percent_both)
    run("字幕边界：横竖屏长引号", boundary_long_quote_both)
    run("字幕边界：横竖屏尾页合并", boundary_tail_merge_both)
    run("字幕边界：横竖屏多语速", boundary_multi_speed_both)
    run("字幕边界：横竖屏长数字", boundary_long_numbers_both)
    run("字幕边界：横竖屏英文缩写", boundary_abbrev_both)
    run("字幕边界：横竖屏混合引号", boundary_mixed_quotes_both)
    run("字幕边界：横竖屏尾页合并（v2.5）", boundary_tail_merge_v25_both)
    run("字幕边界：横竖屏中英混排长句多标点（v2.6）", boundary_mixed_long_punct_both)
    run("字幕边界：横竖屏全角半角括号（v2.6）", boundary_brackets_both)
    run("字幕边界：横竖屏连续数字与单位（v2.6）", boundary_units_both)
    run("字幕边界：横竖屏超短尾页合并（v2.6）", boundary_tail_merge_v26_both)
    run("字幕边界：横竖屏安全区上下留白超短尾页（v2.7）", boundary_short_tail_safe_v27_both)
    run("字幕边界：横竖屏数字配全角标点（v2.7）", boundary_numbers_fullwidth_punct_v27_both)
    run("字幕边界：横竖屏英文专有名词长句（v2.7）", boundary_english_proper_v27_both)
    run("字幕边界：横竖屏连续问号感叹号（v2.7）", boundary_repeat_punct_v27_both)
    run("字幕边界：横竖屏超长英文缩写链（v2.8）", boundary_acronym_chain_v28_both)
    run("字幕边界：横竖屏货币符号与价格区间（v2.8）", boundary_currency_range_v28_both)
    run("字幕边界：横竖屏引号套引号长句（v2.8）", boundary_nested_quote_v28_both)
    run("字幕边界：横竖屏平台底部 UI 遮挡边缘超短尾页合并（v2.8）", boundary_ui_bottom_tail_v28_both)
    run("字幕边界：横竖屏中英混排货币区间（v2.9）", boundary_mixed_currency_v29_both)
    run("字幕边界：横竖屏无空格超长英文链（v2.9）", boundary_no_space_chain_v29_both)
    run("字幕边界：横竖屏嵌套括号与引号（v2.9）", boundary_nested_brackets_quote_v29_both)
    run("字幕边界：横竖屏尾部单字超短尾页合并（v2.9）", boundary_single_char_tail_v29_both)
    run("字幕边界：横竖屏中英混排小数与单位（v2.10）", boundary_decimal_units_mix_v210_both)
    run("字幕边界：横竖屏连续全角逗号顿号（v2.10）", boundary_repeat_fullwidth_punct_v210_both)
    run("字幕边界：横竖屏超长千分位数字配货币符号（v2.10）", boundary_thousands_currency_v210_both)
    run("字幕边界：横竖屏尾部两字超短尾页合并（v2.10）", boundary_two_char_tail_v210_both)
    run("字幕边界：横竖屏连续问号感叹号混合（v2.11）", boundary_mixed_punct_repeat_v211_both)
    run("字幕边界：横竖屏中英混排百分号区间（v2.11）", boundary_percent_range_mix_v211_both)
    run("字幕边界：横竖屏带小数的货币价格区间（v2.11）", boundary_decimal_price_range_v211_both)
    run("字幕边界：横竖屏尾部三字超短尾页合并（v2.11）", boundary_three_char_tail_v211_both)
    run("字幕边界：横竖屏连续半角括号嵌套（v2.12）", boundary_nested_half_paren_v212_both)
    run("字幕边界：横竖屏中英混排时间与单位（v2.12）", boundary_time_units_mix_v212_both)
    run("字幕边界：横竖屏带引号的货币区间（v2.12）", boundary_quoted_currency_range_v212_both)
    run("字幕边界：横竖屏尾部四字超短尾页合并（v2.12）", boundary_four_char_tail_v212_both)
    run("字幕边界：横竖屏中文书名号与引号嵌套（v2.13）", boundary_book_title_quote_v213_both)
    run("字幕边界：横竖屏负温度与温差单位（v2.13）", boundary_negative_temp_range_v213_both)
    run("字幕边界：横竖屏半角括号嵌套混排（v2.13）", boundary_nested_half_paren_quote_v213_both)
    run("字幕边界：横竖屏尾部五字超短尾页合并（v2.13）", boundary_five_char_tail_v213_both)
    run("字幕边界：横竖屏书名号与省略号收尾（v2.14）", boundary_book_title_ellipsis_v214_both)
    run("字幕边界：横竖屏负百分号区间（v2.14）", boundary_negative_percent_range_v214_both)
    run("字幕边界：横竖屏全角括号与英文缩写混排（v2.14）", boundary_fullwidth_paren_abbrev_v214_both)
    run("字幕边界：横竖屏尾部六字超短尾页合并（v2.14）", boundary_six_char_tail_v214_both)
    run("字幕边界：横竖屏书名号与问号感叹号收尾（v2.15）", boundary_book_title_q_excl_v215_both)
    run("字幕边界：横竖屏负千分位金额区间（v2.15）", boundary_negative_thousands_range_v215_both)
    run("字幕边界：横竖屏中英混排百分号与半角括号（v2.15）", boundary_percent_mix_half_paren_v215_both)
    run("字幕边界：横竖屏尾部七字超短尾页合并（v2.15）", boundary_seven_char_tail_v215_both)
    run("字幕边界：横竖屏长英文书名号收尾（v2.16）", boundary_english_book_title_v216_both)
    run("字幕边界：横竖屏连续全角括号混排（v2.16）", boundary_consecutive_fullwidth_paren_v216_both)
    run("字幕边界：横竖屏带负号百分比区间（v2.16）", boundary_negative_percent_range_v216_both)
    run("字幕边界：横竖屏尾部八字超短尾页合并（v2.16）", boundary_eight_char_tail_v216_both)
    return results
