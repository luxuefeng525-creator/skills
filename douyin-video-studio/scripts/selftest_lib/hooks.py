# -*- coding: utf-8 -*-
"""钩子评估检查。"""
from .common import *  # noqa: F401,F403
from .common import _run

def test_hook(filter_text=""):
    results = []

    def run(name, fn):
        if not name_matches_filter(name, filter_text):
            return
        fn()
        results.append({"name": name, "status": "PASS"})

    def structure_unchanged():
        # 强钩子（v6.1 首句）评分口径不变：90 分
        text = "电脑一卡？3步搞定，清不清你说了算"
        score, detail = vt.analyze_hook({"text": text, "end": 3.0, "payoff_at": 2.6, "visual": "首帧大字或核心画面直接可见"}, [])
        assert score == 90, "hook scoring semantics changed: %d" % score
        h = pd.plan_hook({"hook": {"text": text}}, [{"text": text, "t0": 0, "t1": 3.0, "role": "hook"}], 3.0)
        assert set(h.keys()) == HOOK_KEYS, "hook keys changed: %r" % sorted(h.keys())
        assert set(detail.keys()) == SCORE_DETAIL_KEYS, "score_detail keys changed: %r" % sorted(detail.keys())
        assert h["score"] == 90 and h["rewrite_best"] is None and h["tips"] == []

    def enriched_tips():
        text = "今天给大家分享一下我的电脑使用经验真的很重要"
        score, detail = vt.analyze_hook({"text": text, "end": 3.4, "payoff_at": 2.6, "visual": "首帧大字或核心画面直接可见"}, [])
        h = pd.plan_hook({"hook": {"text": text}}, [{"text": text, "t0": 0, "t1": 3.4, "role": "hook"}], 3.4)
        assert set(h.keys()) == HOOK_KEYS, "hook keys changed"
        joined = "；".join(h["tips"])
        assert "超过 3.0s" in joined, "missing timing tip: %r" % h["tips"]
        assert "删掉开场背景铺垫" in joined, "missing background-opening tip: %r" % h["tips"]
        assert "18 字以内" in joined, "missing length tip: %r" % h["tips"]
        assert h["rewrite_best"] is not None and h["rewrite_best"]["score"] >= score
        assert h["tip_details"], "rewrite tip_details missing"

    def md_checklist():
        text = "今天给大家分享一下我的电脑使用经验"
        h = pd.plan_hook({"hook": {"text": text}}, [{"text": text, "t0": 0, "t1": 3.4, "role": "hook"}], 3.4)
        d = {"category_label": "通用", "category": "general", "category_why": "test", "total": 8.0, "intensity": 0.8,
             "formula": {"name": "test", "id": "F1"}, "brief": {}, "hook": h, "beats": [], "sfx_stats": {
                 "count": 0, "density_per_10s": 0.0, "cap": 0}, "sfx": [], "alignment": None}
        md = pd.to_md(d)
        assert "钩子体检" in md and "首句收口 ≤3.0s" in md and "点名受众「你」" in md, "hook checklist missing in direction.md"
        assert "候选改写" in md and "当前选用" in md, "multi-candidate rewrite section missing in direction.md"

    def multi_candidate_best():
        text = "今天给大家分享一下我的电脑使用经验真的很重要"
        end, payoff, visual = 3.4, 2.6, pd.HOOK_VISUAL
        h = pd.plan_hook({"hook": {"text": text}}, [{"text": text, "t0": 0, "t1": end, "role": "hook"}], end)
        assert set(h.keys()) == HOOK_KEYS, "hook keys changed"
        assert set(h["score_detail"].keys()) == SCORE_DETAIL_KEYS, "score_detail keys changed"
        cands = pd.hook_rewrite_candidates(text, end, payoff, visual)
        assert len(cands) >= 4, "expected multiple rewrite candidates, got %d" % len(cands)
        assert cands == pd.hook_rewrite_candidates(text, end, payoff, visual), "candidate generation not deterministic"
        scores = [c["score"] for c in cands]
        assert scores == sorted(scores, reverse=True), "candidates not sorted by score: %r" % scores
        assert all(not vt._hook_gaps(c["text"]) for c in cands), "candidate still has hook gaps"
        best = pd.pick_rewrite_best(cands)
        assert set(best.keys()) == REWRITE_BEST_KEYS, "rewrite_best structure changed: %r" % sorted(best.keys())
        assert best["score"] == max(scores), "rewrite_best is not the highest-scoring candidate"
        base_score = int(round(vt._score_hook_text(text, end, payoff, visual)[0]))
        assert best["delta"] == best["score"] - base_score, "rewrite_best delta mismatch"
        assert h["rewrite_best"] == best and h["score_detail"]["rewrite_best"] == best, "rewrite_best not propagated consistently"
        for tmpl in h["tip_details"]:
            assert tmpl["example"] == best["text"] and tmpl["example_score"] == best["score"], "tip template out of sync"
        # 仅缺数字 / 仅缺回报两类缺口也能各自生成并选最优
        for one_text, must in (("电脑总卡，直接解决", r"\d"), ("电脑卡了，10秒", r"解决|搞定|一眼|直接|省")):
            one = pd.hook_rewrite_candidates(one_text, 2.8, 2.6, visual)
            assert one, "no candidates for single-gap hook: %s" % one_text
            chosen = pd.pick_rewrite_best(one)
            assert re.search(must, chosen["text"]), "candidate does not fix gap for %s: %s" % (one_text, chosen["text"])

    def category_type_candidates():
        text = "今天给大家分享一下我的电脑使用经验真的很重要"
        end, payoff, visual = 3.4, 2.6, pd.HOOK_VISUAL
        h_general = pd.plan_hook({"hook": {"text": text}}, [{"text": text, "t0": 0, "t1": end, "role": "hook"}], end, category="general")
        h_tech = pd.plan_hook({"hook": {"text": text}}, [{"text": text, "t0": 0, "t1": end, "role": "hook"}], end, category="tech")
        for h in (h_general, h_tech):
            assert set(h.keys()) == HOOK_KEYS, "hook keys changed"
            assert set(h["score_detail"].keys()) == SCORE_DETAIL_KEYS, "score_detail keys changed"
            assert set(h["rewrite_best"].keys()) == REWRITE_BEST_KEYS, "rewrite_best keys changed"
            assert h["rewrite_best"]["score"] == max(c["score"] for c in pd.hook_rewrite_candidates(
                text, end, payoff, visual, category=("tech" if h is h_tech else "general"), hook_type=h["type"]))
        assert "科技类钩子" in "；".join(h_tech["tips"]), "category tip missing for tech: %r" % h_tech["tips"]
        assert "通用类钩子" in "；".join(h_general["tips"]), "category tip missing for general: %r" % h_general["tips"]
        ttip = pd.HOOK_TYPE_TIPS.get(h_tech["type"])
        assert ttip and ttip in h_tech["tips"], "hook-type tip missing: %r" % h_tech["tips"]
        assert h_tech["rewrite_best"]["score"] >= h_general["rewrite_best"]["score"], "category candidates not competitive"
        assert h_tech == pd.plan_hook({"hook": {"text": text}}, [{"text": text, "t0": 0, "t1": end, "role": "hook"}], end, category="tech"), "category plan not deterministic"
        # 钩子类型候选基底：提问 / 反常识补全可用且不漏结构
        q = pd.hook_rewrite_candidates("电脑总卡，直接解决", 2.8, 2.6, visual, hook_type="question")
        c = pd.hook_rewrite_candidates("电脑总卡，直接解决", 2.8, 2.6, visual, hook_type="contrarian")
        assert any(x["text"].startswith("为什么") for x in q), "question hook-type variant missing: %r" % [x["text"] for x in q[:5]]
        assert any(x["text"].startswith("其实") for x in c), "contrarian hook-type variant missing: %r" % [x["text"] for x in c[:5]]
        assert all(not vt._hook_gaps(x["text"]) for x in q + c), "hook-type candidate still has gaps"
        # 强钩子在类目下仍保持 90 分、tips=[]、无改写示例（不改既有语义）
        strong = "电脑一卡？3步搞定，清不清你说了算"
        hs = pd.plan_hook({"hook": {"text": strong}}, [{"text": strong, "t0": 0, "t1": 3.0, "role": "hook"}], 3.0, category="tech")
        assert hs["score"] == 90 and hs["tips"] == [] and hs["rewrite_best"] is None, "strong hook changed under category: %r" % hs

    def strategy_config_default_and_fallback():
        cfg_path = os.path.join(ASSETS, "hook-strategies.json")
        assert os.path.isfile(cfg_path), "assets/hook-strategies.json missing"
        raw = json.load(open(cfg_path, encoding="utf-8"))
        for key in ("category_tails", "type_tails", "category_tips", "type_tips"):
            assert isinstance(raw.get(key), dict) and raw[key], "config section missing: %s" % key
        loaded = pd.load_hook_strategies(cfg_path)
        assert loaded == pd.DEFAULT_HOOK_STRATEGIES == pd.HOOK_STRATEGIES, "default config drifted from built-in defaults"
        assert pd.load_hook_strategies(os.path.join(ASSETS, "__missing_hook_strategies__.json"), emit_warnings=False) == pd.DEFAULT_HOOK_STRATEGIES, "missing config did not fall back"
        text = "今天给大家分享一下我的电脑使用经验真的很重要"
        end, visual = 3.4, pd.HOOK_VISUAL
        beats = [{"text": text, "t0": 0, "t1": end, "role": "hook"}]
        h_default = pd.plan_hook({"hook": {"text": text}}, beats, end, category="tech")
        h_explicit = pd.plan_hook({"hook": {"text": text}}, beats, end, category="tech", strategies=pd.DEFAULT_HOOK_STRATEGIES)
        assert h_default == h_explicit, "default strategies behavior differs from explicit built-in fallback"
        assert set(h_default.keys()) == HOOK_KEYS and set(h_default["score_detail"].keys()) == SCORE_DETAIL_KEYS
        assert h_default["rewrite_best"] == {"text": "我的电脑使用经验，3步直接搞定卡顿", "score": 79, "delta": 29, "fixes": ["number", "payoff"]}, "v2.4 default tech rewrite changed: %r" % h_default["rewrite_best"]
        assert "科技类钩子" in "；".join(h_default["tips"])
        with tempfile.TemporaryDirectory(prefix="dv_strategy_fallback_") as td:
            bad = os.path.join(td, "bad.json")
            open(bad, "w", encoding="utf-8").write("{not valid json")
            assert pd.load_hook_strategies(bad, emit_warnings=False) == pd.DEFAULT_HOOK_STRATEGIES, "invalid JSON did not fall back to defaults"
            partial = os.path.join(td, "partial.json")
            json.dump({"category_tips": {"tech": "部分覆写提示"},
                       "category_tails": {"tech": "not-a-list"},
                       "type_tips": 123},
                      open(partial, "w", encoding="utf-8"), ensure_ascii=False)
            got = pd.load_hook_strategies(partial, emit_warnings=False)
            assert got["category_tips"]["tech"] == "部分覆写提示", "partial tip override not applied"
            assert got["category_tips"]["knowledge"] == pd.DEFAULT_HOOK_STRATEGIES["category_tips"]["knowledge"], "partial config lost untouched tip"
            assert got["category_tails"] == pd.DEFAULT_HOOK_STRATEGIES["category_tails"], "invalid tail override polluted defaults"
            assert got["type_tips"] == pd.DEFAULT_HOOK_STRATEGIES["type_tips"], "invalid type_tips polluted defaults"
            env_key = "DOUYIN_HOOK_STRATEGIES_PATH"
            old = os.environ.get(env_key)
            try:
                os.environ[env_key] = partial
                assert pd.load_hook_strategies(emit_warnings=False)["category_tips"]["tech"] == "部分覆写提示", "env config path not prioritized"
            finally:
                if old is None:
                    os.environ.pop(env_key, None)
                else:
                    os.environ[env_key] = old

    def strategy_config_override_deterministic():
        with tempfile.TemporaryDirectory(prefix="dv_strategy_override_") as td:
            p = os.path.join(td, "custom.json")
            cfg = {
                "category_tails": {"tech": ["3步搞定你的踩坑"]},
                "category_tips": {"tech": "自定义科技钩子提示"},
                "type_tails": {"question": ["10秒搞定你的踩坑"]},
                "type_tips": {"question": "自定义提问钩子提示"},
            }
            json.dump(cfg, open(p, "w", encoding="utf-8"), ensure_ascii=False)
            custom = pd.load_hook_strategies(p)
            assert custom["category_tails"]["tech"] == ["3步搞定你的踩坑"]
            assert custom["category_tails"]["knowledge"] == pd.DEFAULT_HOOK_STRATEGIES["category_tails"]["knowledge"], "override clobbered other categories"
            assert custom["category_tips"]["tech"] == "自定义科技钩子提示"
            assert custom["type_tips"]["question"] == "自定义提问钩子提示"
            text, end, payoff, visual = "今天给大家分享一下我的电脑使用经验真的很重要", 3.4, 2.6, pd.HOOK_VISUAL
            beats = [{"text": text, "t0": 0, "t1": end, "role": "hook"}]
            h_def = pd.plan_hook({"hook": {"text": text}}, beats, end, category="tech")
            h_c1 = pd.plan_hook({"hook": {"text": text}}, beats, end, category="tech", strategies=custom)
            h_c2 = pd.plan_hook({"hook": {"text": text}}, beats, end, category="tech", strategies=custom)
            assert h_c1 == h_c2, "custom strategy plan not deterministic"
            assert set(h_c1.keys()) == HOOK_KEYS and set(h_c1["score_detail"].keys()) == SCORE_DETAIL_KEYS
            assert set(h_c1["rewrite_best"].keys()) == REWRITE_BEST_KEYS
            assert "踩坑" in h_c1["rewrite_best"]["text"], "custom tail not used: %r" % h_c1["rewrite_best"]
            assert h_c1["rewrite_best"]["score"] > h_def["rewrite_best"]["score"], "custom tail did not improve deterministic best"
            tips_joined = "；".join(h_c1["tips"])
            assert "自定义科技钩子提示" in tips_joined and "自定义提问钩子提示" in tips_joined, "custom tips missing: %r" % h_c1["tips"]
            assert "科技类钩子" not in tips_joined, "default tip leaked after override: %r" % h_c1["tips"]
            cands = pd.hook_rewrite_candidates(text, end, payoff, visual, category="tech", hook_type=h_c1["type"], strategies=custom)
            assert cands == pd.hook_rewrite_candidates(text, end, payoff, visual, category="tech", hook_type=h_c1["type"], strategies=custom), "custom candidates not deterministic"
            assert all(not vt._hook_gaps(c["text"]) for c in cands), "custom candidate still has gaps"
            assert pd.pick_rewrite_best(cands) == h_c1["rewrite_best"], "custom candidate best mismatch"
            d = {"category_label": "科技", "category": "tech", "category_why": "test", "total": 8.0, "intensity": 0.8,
                 "formula": {"name": "test", "id": "F1"}, "brief": {}, "hook": h_c1, "beats": [], "sfx_stats": {
                     "count": 0, "density_per_10s": 0.0, "cap": 0}, "sfx": [], "alignment": None}
            md = pd.to_md(d, strategies=custom)
            assert "候选改写" in md and "当前选用" in md, "custom direction.md candidate section missing"

    def strategy_diagnostic_and_sources():
        cfg_path = os.path.join(ASSETS, "hook-strategies.json")
        cfg_before = open(cfg_path, "rb").read()
        _, report = pd.load_hook_strategies_with_report(emit_warnings=False)
        assert report["source"] == "default" and report["loaded"] is True
        assert report["warnings"] == [] and report["override_keys"] == [] and report["overrides"] == {}
        assert report["counts"]["category_tails"] == {"keys": 10, "tails": 28}, "category tail counts changed: %r" % report["counts"]
        assert report["counts"]["type_tails"] == {"keys": 8, "tails": 16}, "type tail counts changed: %r" % report["counts"]
        assert report["counts"]["category_tips"] == {"keys": 10, "tips": 10}
        assert report["counts"]["type_tips"] == {"keys": 8, "tips": 8}
        assert report["category_counts"]["tech"] == {"tails": 4, "tips": 1}
        assert report["category_counts"]["general"] == {"tails": 0, "tips": 1}
        assert report["type_counts"]["question"] == {"tails": 2, "tips": 1}
        diag1 = pd.format_hook_strategies_diagnostic(report)
        diag2 = pd.format_hook_strategies_diagnostic(pd.load_hook_strategies_with_report(emit_warnings=False)[1])
        assert diag1 == diag2, "default diagnostic not deterministic"
        assert "source=default" in diag1 and "overrides: none" in diag1 and "category_tails: keys=10 tails=28" in diag1
        r = _run([sys.executable, os.path.join(SCRIPTS, "plan_direction.py"), "--print-hook-strategies"])
        assert r.returncode == 0 and r.stdout.strip() == diag1.strip(), "CLI default diagnostic mismatch: %r" % (r.stdout + r.stderr)[:400]
        with tempfile.TemporaryDirectory(prefix="dv_strategy_diag_") as td:
            custom = os.path.join(td, "custom.json")
            cfg = {"category_tails": {"tech": ["3步搞定你的踩坑"]}, "category_tips": {"tech": "自定义科技钩子提示"}}
            json.dump(cfg, open(custom, "w", encoding="utf-8"), ensure_ascii=False)
            _, rep_x = pd.load_hook_strategies_with_report(custom, emit_warnings=False)
            assert rep_x["source"] == "explicit" and rep_x["loaded"] is True and rep_x["warnings"] == []
            assert rep_x["override_keys"] == ["category_tails.tech", "category_tips.tech"], "override keys mismatch: %r" % rep_x["override_keys"]
            assert rep_x["overrides"]["category_tails"]["tech"] == ["3步搞定你的踩坑"]
            diag_x = pd.format_hook_strategies_diagnostic(rep_x)
            assert diag_x == pd.format_hook_strategies_diagnostic(pd.load_hook_strategies_with_report(custom, emit_warnings=False)[1]), "explicit diagnostic not deterministic"
            assert "source=explicit" in diag_x and "指定路径" in diag_x and "category_tails.tech" in diag_x and "自定义科技钩子提示" in diag_x
            r2 = _run([sys.executable, os.path.join(SCRIPTS, "plan_direction.py"), "--print-hook-strategies", "--hook-strategies", custom])
            assert r2.returncode == 0 and r2.stdout.strip() == diag_x.strip(), "CLI explicit diagnostic mismatch: %r" % (r2.stdout + r2.stderr)[:400]
            env_key = "DOUYIN_HOOK_STRATEGIES_PATH"
            old = os.environ.get(env_key)
            try:
                os.environ[env_key] = custom
                _, rep_env = pd.load_hook_strategies_with_report(emit_warnings=False)
                assert rep_env["source"] == "env" and rep_env["path"] == os.path.abspath(custom)
                assert rep_env["override_keys"] == rep_x["override_keys"]
                diag_env = pd.format_hook_strategies_diagnostic(rep_env)
                assert "source=env" in diag_env and "DOUYIN_HOOK_STRATEGIES_PATH" in diag_env
                env = dict(os.environ); env[env_key] = custom
                r3 = subprocess.run([sys.executable, os.path.join(SCRIPTS, "plan_direction.py"), "--print-hook-strategies"],
                                    capture_output=True, text=True, encoding="utf-8", errors="replace", env=env)
                assert r3.returncode == 0 and r3.stdout.strip() == diag_env.strip(), "CLI env diagnostic mismatch: %r" % (r3.stdout + r3.stderr)[:400]
                _, rep_ex_over_env = pd.load_hook_strategies_with_report(custom, emit_warnings=False)
                assert rep_ex_over_env["source"] == "explicit", "explicit path did not beat env"
            finally:
                if old is None:
                    os.environ.pop(env_key, None)
                else:
                    os.environ[env_key] = old
            missing = os.path.join(td, "missing.json")
            _, rep_fb = pd.load_hook_strategies_with_report(missing, emit_warnings=False)
            assert rep_fb["source"] == "fallback_builtin" and rep_fb["loaded"] is False and rep_fb["fallback_reason"] == "配置文件不存在"
            assert rep_fb["override_keys"] == [] and any("已回退内置默认" in w for w in rep_fb["warnings"])
            diag_fb = pd.format_hook_strategies_diagnostic(rep_fb)
            assert "source=fallback_builtin" in diag_fb and "内置回退" in diag_fb
            clean_cwd = os.path.join(td, "empty_cwd"); os.makedirs(clean_cwd)
            env_clean = {k: v for k, v in os.environ.items() if k != env_key}
            r4 = subprocess.run([sys.executable, os.path.join(SCRIPTS, "plan_direction.py"), "--print-hook-strategies"],
                                cwd=clean_cwd, capture_output=True, text=True, encoding="utf-8", errors="replace", env=env_clean)
            assert r4.returncode == 0 and os.listdir(clean_cwd) == [], "diagnostic wrote files or required project: %r / %r" % (os.listdir(clean_cwd), r4.stderr[:200])
        assert open(cfg_path, "rb").read() == cfg_before, "diagnostic modified default strategy config"

    def strategy_validation_and_default_zero_change():
        with tempfile.TemporaryDirectory(prefix="dv_strategy_validate_") as td:
            bad = os.path.join(td, "invalid_mixed.json")
            cfg = {
                "category_tails": {"tech": ["自定义尾词", 123, "  "], "unknown_cat": ["x"], "food": "not-a-list"},
                "category_tips": {"tech": "自定义提示", "unknown_cat": "x", "food": 123},
                "type_tails": {"question": ["自定义提问尾"], "unknown_type": ["x"]},
                "type_tips": {"question": "自定义提问提示", "unknown_type": 42},
                "mystery_section": {"a": 1},
            }
            json.dump(cfg, open(bad, "w", encoding="utf-8"), ensure_ascii=False)
            warns = []
            strategies, rep = pd.load_hook_strategies_with_report(bad, warnings_out=warns, emit_warnings=False)
            assert strategies["category_tails"]["tech"] == ["自定义尾词"], "valid tail kept after filtering: %r" % strategies["category_tails"]["tech"]
            assert strategies["category_tails"]["food"] == pd.DEFAULT_HOOK_STRATEGIES["category_tails"]["food"], "invalid list override not ignored"
            assert "unknown_cat" not in strategies["category_tails"] and "unknown_cat" not in strategies["category_tips"]
            assert "unknown_type" not in strategies["type_tails"] and "unknown_type" not in strategies["type_tips"]
            assert strategies["category_tips"]["food"] == pd.DEFAULT_HOOK_STRATEGIES["category_tips"]["food"], "invalid tip override not ignored"
            assert strategies["type_tails"]["question"] == ["自定义提问尾"] and strategies["type_tips"]["question"] == "自定义提问提示"
            assert warns == rep["warnings"] and len(warns) >= 6, "warnings missing: %r" % warns
            joined = "\n".join(warns)
            for needle in ("未知类目键 'unknown_cat'", "未知钩子类型键 'unknown_type'", "category_tails.food 必须是字符串数组",
                           "category_tips.food 必须是字符串", "未知配置节 'mystery_section'", "非字符串或空项"):
                assert needle in joined, "warning missing %s: %r" % (needle, warns)
            diag = pd.format_hook_strategies_diagnostic(rep)
            assert "warnings:" in diag and "未知类目键 'unknown_cat'" in diag
            buf = io.StringIO()
            with contextlib.redirect_stderr(buf):
                pd.load_hook_strategies(bad, emit_warnings=True)
            err = buf.getvalue()
            assert "[hook-strategies] 告警" in err and "未知类目键 'unknown_cat'" in err, "stderr warning missing: %r" % err
            bad_json = os.path.join(td, "bad.json")
            open(bad_json, "w", encoding="utf-8").write("{not valid json")
            w2 = []
            got_bad, rep_bad = pd.load_hook_strategies_with_report(bad_json, warnings_out=w2, emit_warnings=False)
            assert got_bad == pd.DEFAULT_HOOK_STRATEGIES and rep_bad["source"] == "fallback_builtin"
            assert rep_bad["fallback_reason"] == "JSON 解析失败" and any("JSON 解析失败" in w for w in w2)
            text = "今天给大家分享一下我的电脑使用经验真的很重要"
            end = 3.4
            beats = [{"text": text, "t0": 0, "t1": end, "role": "hook"}]
            h_none = pd.plan_hook({"hook": {"text": text}}, beats, end, category="tech")
            h_def = pd.plan_hook({"hook": {"text": text}}, beats, end, category="tech", strategies=pd.HOOK_STRATEGIES)
            assert h_none == h_def and set(h_none.keys()) == HOOK_KEYS and set(h_none["score_detail"].keys()) == SCORE_DETAIL_KEYS
            d = {"category_label": "科技", "category": "tech", "category_why": "test", "total": 8.0, "intensity": 0.8,
                 "formula": {"name": "test", "id": "F1"}, "brief": {}, "hook": h_none, "beats": [], "sfx_stats": {
                     "count": 0, "density_per_10s": 0.0, "cap": 0}, "sfx": [], "alignment": None}
            assert pd.to_md(d) == pd.to_md(d, strategies=pd.DEFAULT_HOOK_STRATEGIES), "diagnostic/default strategies changed direction.md"
            assert pd.HOOK_STRATEGIES == pd.DEFAULT_HOOK_STRATEGIES
            strong = "电脑一卡？3步搞定，清不清你说了算"
            hs = pd.plan_hook({"hook": {"text": strong}}, [{"text": strong, "t0": 0, "t1": 3.0, "role": "hook"}], 3.0, category="tech")
            assert hs["score"] == 90 and hs["tips"] == [] and hs["rewrite_best"] is None, "default strong hook changed: %r" % hs

    def strategy_diagnostic_json_schema_and_readonly():
        cfg_path = os.path.join(ASSETS, "hook-strategies.json")
        cfg_before = open(cfg_path, "rb").read()
        strategies, report = pd.load_hook_strategies_with_report(emit_warnings=False)
        payload = pd.hook_strategies_diagnostic_payload(report, strategies)
        expected_keys = {"version", "skill", "source", "source_label", "origin", "path", "loaded",
                         "fallback_reason", "overrides", "override_keys", "warnings", "counts",
                         "category_counts", "type_counts", "strategies"}
        assert set(payload.keys()) == expected_keys, "diagnostic payload keys changed: %r" % sorted(payload.keys())
        assert payload["version"] == 1 and payload["skill"] == "douyin-video-studio"
        assert payload["source"] == "default" and payload["loaded"] is True and payload["fallback_reason"] == ""
        assert payload["overrides"] == {} and payload["override_keys"] == [] and payload["warnings"] == []
        assert payload["counts"] == report["counts"] and payload["category_counts"] == report["category_counts"]
        assert payload["type_counts"] == report["type_counts"]
        assert set(payload["strategies"].keys()) == set(pd.HOOK_STRATEGY_SECTIONS)
        assert payload["strategies"] == pd.DEFAULT_HOOK_STRATEGIES == pd.HOOK_STRATEGIES, "JSON strategies differ from effective defaults"
        js1 = pd.format_hook_strategies_json(report, strategies)
        st2, rep2 = pd.load_hook_strategies_with_report(emit_warnings=False)
        js2 = pd.format_hook_strategies_json(rep2, st2)
        assert js1 == js2, "JSON diagnostic not deterministic"
        assert json.loads(js1) == payload, "JSON text does not round-trip payload"
        r = _run([sys.executable, os.path.join(SCRIPTS, "plan_direction.py"), "--print-hook-strategies", "--json"])
        assert r.returncode == 0 and r.stdout.strip() == js1.strip(), "CLI JSON diagnostic mismatch: %r" % (r.stdout + r.stderr)[:500]
        parsed = json.loads(r.stdout)
        assert parsed["strategies"]["category_tails"]["tech"] == pd.DEFAULT_HOOK_STRATEGIES["category_tails"]["tech"]
        with tempfile.TemporaryDirectory(prefix="dv_diag_json_") as td:
            clean_cwd = os.path.join(td, "empty_cwd"); os.makedirs(clean_cwd)
            env_clean = {k: v for k, v in os.environ.items() if k != "DOUYIN_HOOK_STRATEGIES_PATH"}
            r2 = subprocess.run([sys.executable, os.path.join(SCRIPTS, "plan_direction.py"), "--print-hook-strategies", "--json"],
                                cwd=clean_cwd, capture_output=True, text=True, encoding="utf-8", errors="replace", env=env_clean)
            assert r2.returncode == 0 and os.listdir(clean_cwd) == [], "JSON diagnostic wrote files or required project: %r / %r" % (os.listdir(clean_cwd), r2.stderr[:200])
            assert json.loads(r2.stdout) == parsed, "JSON diagnostic varies by cwd"
        assert open(cfg_path, "rb").read() == cfg_before, "JSON diagnostic modified default config"
        assert pd.HOOK_STRATEGIES == pd.DEFAULT_HOOK_STRATEGIES, "JSON diagnostic leaked custom strategies"

    def strategy_diagnostic_json_text_parity():
        def check_parity(strategies, report, expected_source, expected_override_keys=None, expect_warn=False):
            txt = pd.format_hook_strategies_diagnostic(report)
            js = pd.format_hook_strategies_json(report, strategies)
            data = json.loads(js)
            assert data["source"] == report["source"] == expected_source
            assert data["source_label"] == report["source_label"]
            assert data["origin"] == report["origin"] and data["path"] == report["path"]
            assert data["loaded"] == report["loaded"] and data["fallback_reason"] == report["fallback_reason"]
            assert data["overrides"] == report["overrides"] and data["override_keys"] == report["override_keys"]
            assert data["warnings"] == report["warnings"] and data["counts"] == report["counts"]
            assert data["category_counts"] == report["category_counts"] and data["type_counts"] == report["type_counts"]
            assert data["strategies"] == strategies, "JSON strategies table differs from effective strategies"
            header = "HOOK_STRATEGIES | source=%s | label=%s | warnings=%d" % (
                report["source"], report["source_label"], len(report["warnings"]))
            assert txt.startswith(header), "text header out of sync: %r" % txt.splitlines()[0]
            assert txt.splitlines()[1] == "path: %s" % report["path"]
            assert txt.splitlines()[2] == "loaded: %s | fallback: %s" % (
                "true" if report["loaded"] else "false", report["fallback_reason"] or "-")
            assert ("warnings: none" if not report["warnings"] else "warnings:") in txt
            if expected_override_keys is not None:
                assert data["override_keys"] == expected_override_keys, "override keys mismatch: %r" % data["override_keys"]
            if expect_warn:
                assert any(w in txt for w in data["warnings"]), "text diagnostic omitted warnings: %r" % txt[-200:]
            assert js == pd.format_hook_strategies_json(report, strategies) and txt == pd.format_hook_strategies_diagnostic(report), "diagnostic output not deterministic"
            return data, txt
        strategies, report = pd.load_hook_strategies_with_report(emit_warnings=False)
        check_parity(strategies, report, "default")
        with tempfile.TemporaryDirectory(prefix="dv_diag_parity_") as td:
            custom = os.path.join(td, "custom.json")
            json.dump({"category_tails": {"tech": ["3步搞定你的踩坑"], "unknown_cat": ["x"]},
                       "category_tips": {"tech": "自定义科技钩子提示"},
                       "type_tips": {"question": 123}},
                      open(custom, "w", encoding="utf-8"), ensure_ascii=False)
            strategies, report = pd.load_hook_strategies_with_report(custom, emit_warnings=False)
            data_x, txt_x = check_parity(strategies, report, "explicit", ["category_tails.tech", "category_tips.tech"], expect_warn=True)
            assert data_x["strategies"]["category_tails"]["tech"] == ["3步搞定你的踩坑"]
            assert data_x["strategies"]["category_tips"]["tech"] == "自定义科技钩子提示"
            rj = _run([sys.executable, os.path.join(SCRIPTS, "plan_direction.py"), "--print-hook-strategies", "--hook-strategies", custom, "--json"])
            assert rj.returncode == 0 and json.loads(rj.stdout) == data_x, "CLI explicit JSON mismatch"
            rt = _run([sys.executable, os.path.join(SCRIPTS, "plan_direction.py"), "--print-hook-strategies", "--hook-strategies", custom])
            assert rt.returncode == 0 and rt.stdout.strip() == txt_x.strip(), "CLI explicit text mismatch"
            env_key = "DOUYIN_HOOK_STRATEGIES_PATH"; old = os.environ.get(env_key)
            try:
                os.environ[env_key] = custom
                strategies, report = pd.load_hook_strategies_with_report(emit_warnings=False)
                check_parity(strategies, report, "env", ["category_tails.tech", "category_tips.tech"], expect_warn=True)
            finally:
                if old is None:
                    os.environ.pop(env_key, None)
                else:
                    os.environ[env_key] = old
            missing = os.path.join(td, "missing.json")
            strategies, report = pd.load_hook_strategies_with_report(missing, emit_warnings=False)
            data_fb, _ = check_parity(strategies, report, "fallback_builtin", [], expect_warn=True)
            assert "内置回退" in data_fb["source_label"]
        text = "今天给大家分享一下我的电脑使用经验真的很重要"; end = 3.4
        beats = [{"text": text, "t0": 0, "t1": end, "role": "hook"}]
        h = pd.plan_hook({"hook": {"text": text}}, beats, end, category="tech")
        d = {"category_label": "科技", "category": "tech", "category_why": "test", "total": 8.0, "intensity": 0.8,
             "formula": {"name": "test", "id": "F1"}, "brief": {}, "hook": h, "beats": [], "sfx_stats": {
                 "count": 0, "density_per_10s": 0.0, "cap": 0}, "sfx": [], "alignment": None}
        assert h == pd.plan_hook({"hook": {"text": text}}, beats, end, category="tech", strategies=pd.DEFAULT_HOOK_STRATEGIES)
        assert pd.to_md(d) == pd.to_md(d, strategies=pd.DEFAULT_HOOK_STRATEGIES)
        assert set(h.keys()) == HOOK_KEYS and set(h["score_detail"].keys()) == SCORE_DETAIL_KEYS
        strong = "电脑一卡？3步搞定，清不清你说了算"
        hs = pd.plan_hook({"hook": {"text": strong}}, [{"text": strong, "t0": 0, "t1": 3.0, "role": "hook"}], 3.0, category="tech")
        assert hs["score"] == 90 and hs["tips"] == [] and hs["rewrite_best"] is None
        rbad = _run([sys.executable, os.path.join(SCRIPTS, "plan_direction.py"), "--project", "x", "--json"])
        assert rbad.returncode != 0, "--json without --print-hook-strategies should error"

    def strategy_compare_default_accuracy_and_cli():
        base_keys = {"version", "skill", "source", "source_label", "origin", "path", "loaded",
                     "fallback_reason", "overrides", "override_keys", "warnings", "counts",
                     "category_counts", "type_counts", "strategies"}
        diff_keys = {"identical", "total_diff_keys", "added_keys", "changed_keys", "missing_keys", "sections"}
        sec_keys = {"identical", "diff_count", "added", "changed", "missing"}
        strategies, report = pd.load_hook_strategies_with_report(emit_warnings=False)
        d0 = pd.hook_strategies_default_diff(strategies)
        assert set(d0.keys()) == diff_keys and d0["identical"] is True and d0["total_diff_keys"] == 0
        assert d0["added_keys"] == [] and d0["changed_keys"] == [] and d0["missing_keys"] == []
        assert set(d0["sections"].keys()) == set(pd.HOOK_STRATEGY_SECTIONS)
        for sec_name in pd.HOOK_STRATEGY_SECTIONS:
            s = d0["sections"][sec_name]
            assert set(s.keys()) == sec_keys and s["identical"] is True and s["diff_count"] == 0
            assert s["added"] == [] and s["changed"] == [] and s["missing"] == []
        t0 = pd.format_hook_strategies_default_diff(strategies)
        assert t0.startswith("diff_vs_default: identical（与内置默认一致）")
        for sec_name in pd.HOOK_STRATEGY_SECTIONS:
            assert "- %s: diff=0 (added=0 changed=0 missing=0)" % sec_name in t0
        # 直接构造新增/改动/缺失三类差异，校验摘要准确性
        eff = copy.deepcopy(pd.DEFAULT_HOOK_STRATEGIES)
        eff["category_tails"]["tech"] = ["测试尾词"]
        eff["category_tails"]["extra_cat"] = ["新增尾词"]
        del eff["category_tails"]["food"]
        eff["type_tips"]["question"] = "测试提问提示"
        d2 = pd.hook_strategies_default_diff(eff)
        assert d2["identical"] is False and d2["total_diff_keys"] == 4
        assert d2["added_keys"] == ["category_tails.extra_cat"]
        assert d2["changed_keys"] == ["category_tails.tech", "type_tips.question"]
        assert d2["missing_keys"] == ["category_tails.food"]
        st_sec = d2["sections"]["category_tails"]
        assert st_sec["identical"] is False and st_sec["diff_count"] == 3
        assert st_sec["added"] == ["extra_cat"] and st_sec["missing"] == ["food"]
        assert st_sec["changed"] == [{"key": "tech", "default": pd.DEFAULT_HOOK_STRATEGIES["category_tails"]["tech"], "effective": ["测试尾词"]}]
        assert d2["sections"]["type_tips"]["diff_count"] == 1
        assert d2["sections"]["type_tips"]["changed"] == [{"key": "question", "default": pd.DEFAULT_HOOK_STRATEGIES["type_tips"]["question"], "effective": "测试提问提示"}]
        assert d2["sections"]["type_tails"]["diff_count"] == 0 and d2["sections"]["category_tips"]["diff_count"] == 0
        t2 = pd.format_hook_strategies_default_diff(eff)
        for needle in ("diff_vs_default: 2 changed, 1 added, 1 missing",
                       "category_tails: diff=3 (added=1 changed=1 missing=1)",
                       '+ extra_cat = ["新增尾词"]', "~ tech:", "- food (default = ",
                       'type_tips: diff=1 (added=0 changed=1 missing=0)', "~ question:"):
            assert needle in t2, "default diff text missing %r: %r" % (needle, t2)
        assert pd.hook_strategies_default_diff(eff) == d2 and pd.format_hook_strategies_default_diff(eff) == t2
        with tempfile.TemporaryDirectory(prefix="dv_cmp_default_") as td:
            custom = os.path.join(td, "custom.json")
            json.dump({"category_tails": {"tech": ["3步搞定你的踩坑"]},
                       "type_tails": {"question": ["自定义提问尾"]},
                       "category_tips": {"tech": "自定义科技钩子提示"}},
                      open(custom, "w", encoding="utf-8"), ensure_ascii=False)
            before = open(custom, "rb").read()
            sx, rx = pd.load_hook_strategies_with_report(custom, emit_warnings=False)
            dx = pd.hook_strategies_default_diff(sx)
            assert dx["total_diff_keys"] == 3 and dx["identical"] is False
            assert dx["changed_keys"] == ["category_tails.tech", "type_tails.question", "category_tips.tech"]
            assert dx["added_keys"] == [] and dx["missing_keys"] == []
            assert {k: v["diff_count"] for k, v in dx["sections"].items()} == {
                "category_tails": 1, "type_tails": 1, "category_tips": 1, "type_tips": 0}
            assert dx["sections"]["category_tails"]["changed"][0]["effective"] == ["3步搞定你的踩坑"]
            assert dx["sections"]["type_tails"]["changed"][0]["effective"] == ["自定义提问尾"]
            assert dx["sections"]["category_tips"]["changed"][0]["effective"] == "自定义科技钩子提示"
            payload = pd.hook_strategies_diagnostic_payload(rx, sx, compare_default=True)
            assert set(payload.keys()) == base_keys | {"diff_vs_default"}
            assert payload["diff_vs_default"] == dx
            js = pd.format_hook_strategies_json(rx, sx, compare_default=True)
            assert json.loads(js) == payload
            rj = _run([sys.executable, os.path.join(SCRIPTS, "plan_direction.py"), "--print-hook-strategies",
                       "--hook-strategies", custom, "--compare-default", "--json"])
            assert rj.returncode == 0 and rj.stdout.strip() == js.strip(), "CLI --compare-default --json mismatch: %r" % (rj.stdout + rj.stderr)[:400]
            assert json.loads(rj.stdout)["diff_vs_default"] == dx
            expected_text = pd.format_hook_strategies_diagnostic(rx) + "\n\n" + pd.format_hook_strategies_default_diff(sx) + "\n"
            rt = _run([sys.executable, os.path.join(SCRIPTS, "plan_direction.py"), "--print-hook-strategies",
                       "--hook-strategies", custom, "--compare-default"])
            assert rt.returncode == 0 and rt.stdout == expected_text, "CLI --compare-default text mismatch: %r" % (rt.stdout + rt.stderr)[-400:]
            assert rt.stdout.endswith(pd.format_hook_strategies_default_diff(sx) + "\n"), "text diff block changed after warnings"
            assert open(custom, "rb").read() == before, "compare-default modified custom config"
        rbad1 = _run([sys.executable, os.path.join(SCRIPTS, "plan_direction.py"), "--compare-default"])
        rbad2 = _run([sys.executable, os.path.join(SCRIPTS, "plan_direction.py"), "--project", "x", "--compare-default"])
        for rb in (rbad1, rbad2):
            assert rb.returncode != 0 and "--compare-default 仅用于 --print-hook-strategies" in rb.stderr, "bad compare-default flag not rejected: %r" % (rb.stdout + rb.stderr)[:200]

    def strategy_compare_default_readonly_and_zero_change():
        cfg_path = os.path.join(ASSETS, "hook-strategies.json")
        cfg_before = open(cfg_path, "rb").read()
        expected_keys = {"version", "skill", "source", "source_label", "origin", "path", "loaded",
                         "fallback_reason", "overrides", "override_keys", "warnings", "counts",
                         "category_counts", "type_counts", "strategies"}
        strategies, report = pd.load_hook_strategies_with_report(emit_warnings=False)
        default_text = pd.format_hook_strategies_diagnostic(report)
        default_json = pd.format_hook_strategies_json(report, strategies)
        payload_default = pd.hook_strategies_diagnostic_payload(report, strategies)
        assert set(payload_default.keys()) == expected_keys and "diff_vs_default" not in payload_default, "default payload keys changed"
        assert pd.hook_strategies_diagnostic_payload(report, strategies, compare_default=False) == payload_default
        assert pd.format_hook_strategies_json(report, strategies, compare_default=False) == default_json
        rt_def = _run([sys.executable, os.path.join(SCRIPTS, "plan_direction.py"), "--print-hook-strategies"])
        rj_def = _run([sys.executable, os.path.join(SCRIPTS, "plan_direction.py"), "--print-hook-strategies", "--json"])
        assert rt_def.returncode == 0 and rt_def.stdout == default_text + "\n", "default text diagnostic changed"
        assert rj_def.returncode == 0 and rj_def.stdout == default_json + "\n", "default JSON diagnostic changed"
        assert "diff_vs_default" not in rt_def.stdout and "diff_vs_default" not in rj_def.stdout
        assert len(json.loads(rj_def.stdout)) == 15
        payload_true = pd.hook_strategies_diagnostic_payload(report, strategies, compare_default=True)
        assert set(payload_true.keys()) == expected_keys | {"diff_vs_default"}
        assert payload_true["diff_vs_default"]["identical"] is True and payload_true["diff_vs_default"]["total_diff_keys"] == 0
        js_true = pd.format_hook_strategies_json(report, strategies, compare_default=True)
        rj_true = _run([sys.executable, os.path.join(SCRIPTS, "plan_direction.py"), "--print-hook-strategies", "--json", "--compare-default"])
        rt_true = _run([sys.executable, os.path.join(SCRIPTS, "plan_direction.py"), "--print-hook-strategies", "--compare-default"])
        assert rj_true.returncode == 0 and rj_true.stdout.strip() == js_true.strip() and json.loads(rj_true.stdout) == payload_true
        assert rt_true.returncode == 0 and rt_true.stdout == default_text + "\n\n" + pd.format_hook_strategies_default_diff(strategies) + "\n", "compare-default text mismatch"
        rj_true2 = _run([sys.executable, os.path.join(SCRIPTS, "plan_direction.py"), "--print-hook-strategies", "--json", "--compare-default"])
        rt_true2 = _run([sys.executable, os.path.join(SCRIPTS, "plan_direction.py"), "--print-hook-strategies", "--compare-default"])
        assert rj_true2.stdout == rj_true.stdout and rt_true2.stdout == rt_true.stdout, "compare-default output not deterministic"
        with tempfile.TemporaryDirectory(prefix="dv_cmp_readonly_") as td:
            clean = os.path.join(td, "empty_cwd"); os.makedirs(clean)
            env_clean = {k: v for k, v in os.environ.items() if k != "DOUYIN_HOOK_STRATEGIES_PATH"}
            for extra, expected in ((["--json"], rj_true.stdout), ([], rt_true.stdout)):
                rr = subprocess.run([sys.executable, os.path.join(SCRIPTS, "plan_direction.py"), "--print-hook-strategies", "--compare-default"] + extra,
                                    cwd=clean, capture_output=True, text=True, encoding="utf-8", errors="replace", env=env_clean)
                assert rr.returncode == 0 and os.listdir(clean) == [], "compare-default wrote files or required project: %r / %r" % (os.listdir(clean), rr.stderr[:200])
                assert rr.stdout == expected, "compare-default output varies by cwd"
        assert open(cfg_path, "rb").read() == cfg_before, "compare-default modified default config"
        assert pd.HOOK_STRATEGIES == pd.DEFAULT_HOOK_STRATEGIES, "compare-default leaked custom strategies"
        strong = "电脑一卡？3步搞定，清不清你说了算"
        hs = pd.plan_hook({"hook": {"text": strong}}, [{"text": strong, "t0": 0, "t1": 3.0, "role": "hook"}], 3.0, category="tech")
        assert hs["score"] == 90 and hs["tips"] == [] and hs["rewrite_best"] is None
        weak = "今天给大家分享一下我的电脑使用经验真的很重要"; end = 3.4
        beats = [{"text": weak, "t0": 0, "t1": end, "role": "hook"}]
        assert pd.plan_hook({"hook": {"text": weak}}, beats, end, category="tech") == pd.plan_hook({"hook": {"text": weak}}, beats, end, category="tech", strategies=pd.DEFAULT_HOOK_STRATEGIES)

    def strategy_custom_example_config_v29():
        default_cfg = os.path.join(ASSETS, "hook-strategies.json")
        example_path = os.path.join(ASSETS, "hook-strategies.custom.example.json")
        default_before = open(default_cfg, "rb").read()
        example_before = open(example_path, "rb").read()
        assert os.path.isfile(example_path), "example config missing"
        warns = []
        strategies, report = pd.load_hook_strategies_with_report(example_path, warnings_out=warns, emit_warnings=False)
        assert warns == [] and report["warnings"] == [], "example config produced warnings: %r" % warns
        assert report["source"] == "explicit" and report["loaded"] is True and report["fallback_reason"] == ""
        assert report["origin"] == "explicit"
        assert strategies["category_tails"]["tech"] == ["3步搞定你的踩坑", "10秒直接省事"]
        assert strategies["category_tips"]["tech"] == "科技类示例钩子：先点具体卡顿/弹窗痛点，再补数字步骤与结果"
        assert strategies["type_tips"]["question"] == "提问类示例钩子：问句后 2–3 秒内必须接数字或结果词"
        # 未覆写项沿用内置默认
        for section in pd.HOOK_STRATEGY_SECTIONS:
            for k, v in pd.DEFAULT_HOOK_STRATEGIES[section].items():
                if (section, k) in (("category_tails", "tech"), ("category_tips", "tech"), ("type_tips", "question")):
                    continue
                assert strategies[section][k] == v, "example config changed untouched key %s.%s" % (section, k)
        diff = pd.hook_strategies_default_diff(strategies)
        assert diff["identical"] is False and diff["total_diff_keys"] == 3
        assert diff["added_keys"] == [] and diff["missing_keys"] == []
        assert diff["changed_keys"] == ["category_tails.tech", "category_tips.tech", "type_tips.question"]
        assert {k: v["diff_count"] for k, v in diff["sections"].items()} == {
            "category_tails": 1, "type_tails": 0, "category_tips": 1, "type_tips": 1}
        assert diff["sections"]["category_tails"]["changed"] == [{
            "key": "tech", "default": pd.DEFAULT_HOOK_STRATEGIES["category_tails"]["tech"], "effective": ["3步搞定你的踩坑", "10秒直接省事"]}]
        assert diff["sections"]["category_tips"]["changed"][0]["effective"] == "科技类示例钩子：先点具体卡顿/弹窗痛点，再补数字步骤与结果"
        assert diff["sections"]["type_tips"]["changed"][0]["effective"] == "提问类示例钩子：问句后 2–3 秒内必须接数字或结果词"
        assert report["override_keys"] == diff["changed_keys"]
        payload = pd.hook_strategies_diagnostic_payload(report, strategies, compare_default=True)
        assert payload["diff_vs_default"] == diff
        assert payload["source"] == "explicit" and payload["warnings"] == [] and payload["loaded"] is True
        js = pd.format_hook_strategies_json(report, strategies, compare_default=True)
        assert json.loads(js) == payload
        cmd = [sys.executable, os.path.join(SCRIPTS, "plan_direction.py"), "--print-hook-strategies", "--hook-strategies", example_path, "--compare-default"]
        rj = _run(cmd + ["--json"])
        assert rj.returncode == 0 and rj.stdout.strip() == js.strip(), "example --compare-default --json mismatch: %r" % (rj.stdout + rj.stderr)[:400]
        assert json.loads(rj.stdout)["diff_vs_default"] == diff
        expected_text = pd.format_hook_strategies_diagnostic(report) + "\n\n" + pd.format_hook_strategies_default_diff(strategies) + "\n"
        rt = _run(cmd)
        assert rt.returncode == 0 and rt.stdout == expected_text, "example --compare-default text mismatch: %r" % (rt.stdout + rt.stderr)[-400:]
        for needle in ("warnings: none", "diff_vs_default: 3 changed, 0 added, 0 missing",
                       "category_tails: diff=1 (added=0 changed=1 missing=0)",
                       "category_tips: diff=1 (added=0 changed=1 missing=0)",
                       "type_tips: diff=1 (added=0 changed=1 missing=0)", "~ tech:", "~ question:"):
            assert needle in rt.stdout, "example compare text missing %r" % needle
        rj2 = _run(cmd + ["--json"])
        rt2 = _run(cmd)
        assert rj2.stdout == rj.stdout and rt2.stdout == rt.stdout, "example compare output not deterministic"
        with tempfile.TemporaryDirectory(prefix="dv_v29_example_") as td:
            clean = os.path.join(td, "empty_cwd"); os.makedirs(clean)
            env_clean = {k: v for k, v in os.environ.items() if k != "DOUYIN_HOOK_STRATEGIES_PATH"}
            for extra, expected in ((["--json"], rj.stdout), ([], rt.stdout)):
                rr = subprocess.run(cmd + extra, cwd=clean, capture_output=True, text=True, encoding="utf-8", errors="replace", env=env_clean)
                assert rr.returncode == 0 and os.listdir(clean) == [], "example compare wrote files or required project: %r / %r" % (os.listdir(clean), rr.stderr[:200])
                assert rr.stdout == expected, "example compare output varies by cwd"
        # 默认资产配置与默认输出零变化
        d_strategies, d_report = pd.load_hook_strategies_with_report(emit_warnings=False)
        d_payload = pd.hook_strategies_diagnostic_payload(d_report, d_strategies)
        assert set(d_payload.keys()) == {"version", "skill", "source", "source_label", "origin", "path", "loaded",
                                         "fallback_reason", "overrides", "override_keys", "warnings", "counts",
                                         "category_counts", "type_counts", "strategies"}
        assert "diff_vs_default" not in d_payload and d_report["source"] == "default"
        d_text = _run([sys.executable, os.path.join(SCRIPTS, "plan_direction.py"), "--print-hook-strategies"])
        d_json = _run([sys.executable, os.path.join(SCRIPTS, "plan_direction.py"), "--print-hook-strategies", "--json"])
        assert d_text.returncode == 0 and d_text.stdout == pd.format_hook_strategies_diagnostic(d_report) + "\n"
        assert d_json.returncode == 0 and d_json.stdout == pd.format_hook_strategies_json(d_report, d_strategies) + "\n"
        assert "diff_vs_default" not in d_text.stdout and "diff_vs_default" not in d_json.stdout
        assert pd.hook_strategies_default_diff(d_strategies)["identical"] is True
        assert open(default_cfg, "rb").read() == default_before, "example regression modified default config"
        assert open(example_path, "rb").read() == example_before, "example regression modified example config"
        assert pd.HOOK_STRATEGIES == pd.DEFAULT_HOOK_STRATEGIES
        strong = "电脑一卡？3步搞定，清不清你说了算"
        hs = pd.plan_hook({"hook": {"text": strong}}, [{"text": strong, "t0": 0, "t1": 3.0, "role": "hook"}], 3.0, category="tech")
        assert hs["score"] == 90 and hs["tips"] == [] and hs["rewrite_best"] is None

    def strategy_weak_hook_compare_example_v210():
        default_cfg = os.path.join(ASSETS, "hook-strategies.json")
        example_path = os.path.join(ASSETS, "hook-strategies.custom.example.json")
        default_before = open(default_cfg, "rb").read()
        example_before = open(example_path, "rb").read()
        s_def, rep_def = pd.load_hook_strategies_with_report(emit_warnings=False)
        warns = []
        s_ex, rep_ex = pd.load_hook_strategies_with_report(example_path, warnings_out=warns, emit_warnings=False)
        assert warns == [] and rep_ex["warnings"] == [], "example config produced warnings: %r" % warns
        assert rep_def["source"] == "default" and rep_ex["source"] == "explicit"
        assert s_ex["category_tails"]["tech"] == ["3步搞定你的踩坑", "10秒直接省事"]
        assert s_ex["category_tips"]["tech"] == "科技类示例钩子：先点具体卡顿/弹窗痛点，再补数字步骤与结果"
        assert s_ex["type_tips"]["question"] == "提问类示例钩子：问句后 2–3 秒内必须接数字或结果词"

        text, end, payoff, visual = "今天给大家分享一下我的电脑使用经验真的很重要", 3.4, 2.6, pd.HOOK_VISUAL
        beats = [{"text": text, "t0": 0, "t1": end, "role": "hook"}]
        h_def = pd.plan_hook({"hook": {"text": text}}, beats, end, category="tech", strategies=s_def)
        h_implicit = pd.plan_hook({"hook": {"text": text}}, beats, end, category="tech")
        assert h_def == h_implicit, "v2.10 weak hook default path diverged from implicit strategies"
        h_ex = pd.plan_hook({"hook": {"text": text}}, beats, end, category="tech", strategies=s_ex)
        h_ex2 = pd.plan_hook({"hook": {"text": text}}, beats, end, category="tech", strategies=s_ex)
        assert h_ex == h_ex2, "v2.10 example hook plan not deterministic"

        for h in (h_def, h_ex):
            assert set(h.keys()) == HOOK_KEYS, "v2.10 hook keys changed: %r" % sorted(h.keys())
            assert set(h["score_detail"].keys()) == SCORE_DETAIL_KEYS, "v2.10 score_detail keys changed"
            assert set(h["rewrite_best"].keys()) == REWRITE_BEST_KEYS, "v2.10 rewrite_best keys changed"
        # 实际相同字段如实断言相同
        assert h_def["type"] == h_ex["type"] == "question"
        assert h_def["type_label"] == h_ex["type_label"]
        assert h_def["text"] == h_ex["text"] == text
        assert h_def["score"] == h_ex["score"] == 50
        for k in ("hook_sec", "payoff", "text_power", "visual", "missing", "tips"):
            assert h_def["score_detail"][k] == h_ex["score_detail"][k], "v2.10 common score_detail field changed: %s" % k

        # 提示列表前 8 条通用提示相同，末尾类目/类型提示按对应配置生效
        assert len(h_def["tips"]) == len(h_ex["tips"]) == 10
        assert h_def["tips"][:-2] == h_ex["tips"][:-2], "v2.10 common tips drifted"
        assert h_def["tips"][-2:] == [
            "科技类钩子：先点具体痛点（卡顿/占空间/弹窗），再补数字步骤与结果，首句别塞参数",
            "提问类钩子：问句后 2–3 秒内必须接数字或结果词，别只问不给答案",
        ]
        assert h_ex["tips"][-2:] == [
            "科技类示例钩子：先点具体卡顿/弹窗痛点，再补数字步骤与结果",
            "提问类示例钩子：问句后 2–3 秒内必须接数字或结果词",
        ]
        assert h_def["tips"] != h_ex["tips"]

        # 默认重写最优 79（+29），示例覆写最优 80（+30）；这是实际输出，不是伪造差异
        best_def = {"text": "我的电脑使用经验，3步直接搞定卡顿", "score": 79, "delta": 29, "fixes": ["number", "payoff"]}
        best_ex = {"text": "我的电脑使用经验，3步搞定你的踩坑", "score": 80, "delta": 30, "fixes": ["number", "payoff"]}
        assert h_def["rewrite_best"] == best_def, "v2.10 default rewrite_best changed: %r" % h_def["rewrite_best"]
        assert h_ex["rewrite_best"] == best_ex, "v2.10 example rewrite_best changed: %r" % h_ex["rewrite_best"]
        assert h_ex["rewrite_best"]["score"] > h_def["rewrite_best"]["score"]
        assert h_def["score_detail"]["rewrites"] != h_ex["score_detail"]["rewrites"]
        assert h_def["score_detail"]["rewrite_best"] == best_def and h_ex["score_detail"]["rewrite_best"] == best_ex
        td_def, td_ex = h_def["tip_details"], h_ex["tip_details"]
        assert len(td_def) == len(td_ex) == 1
        assert td_def[0]["example"] == best_def["text"] and td_def[0]["example_score"] == 79 and td_def[0]["example_delta"] == 29
        assert td_ex[0]["example"] == best_ex["text"] and td_ex[0]["example_score"] == 80 and td_ex[0]["example_delta"] == 30
        assert td_def[0]["template"] != td_ex[0]["template"]

        # 覆写尾词进入候选池并参与择优；未覆写默认尾词不再出现在示例候选里
        cd = pd.hook_rewrite_candidates(text, end, payoff, visual, category="tech", hook_type=h_def["type"], strategies=s_def)
        cx = pd.hook_rewrite_candidates(text, end, payoff, visual, category="tech", hook_type=h_ex["type"], strategies=s_ex)
        assert cd == pd.hook_rewrite_candidates(text, end, payoff, visual, category="tech", hook_type=h_def["type"], strategies=s_def)
        assert cx == pd.hook_rewrite_candidates(text, end, payoff, visual, category="tech", hook_type=h_ex["type"], strategies=s_ex)
        assert cd != cx and cd and cx
        assert any("3步搞定你的踩坑" in c["text"] for c in cx), "v2.10 example tail missing from candidates"
        assert not any("3步搞定你的踩坑" in c["text"] for c in cd), "v2.10 default candidate unexpectedly used example tail"
        assert all(not vt._hook_gaps(c["text"]) for c in cd + cx), "v2.10 candidate still has gaps"
        assert pd.pick_rewrite_best(cd) == best_def and pd.pick_rewrite_best(cx) == best_ex

        # to_md 输出同步反映示例配置的提示、模板、示例和候选改写
        d_def = {"category_label": "科技", "category": "tech", "category_why": "test", "total": 8.0, "intensity": 0.8,
                 "formula": {"name": "test", "id": "F1"}, "brief": {}, "hook": h_def, "beats": [], "sfx_stats": {
                     "count": 0, "density_per_10s": 0.0, "cap": 0}, "sfx": [], "alignment": None}
        d_ex = dict(d_def); d_ex["hook"] = h_ex
        md_def = pd.to_md(d_def, strategies=s_def)
        md_ex = pd.to_md(d_ex, strategies=s_ex)
        assert md_def == pd.to_md(d_def, strategies=s_def) and md_ex == pd.to_md(d_ex, strategies=s_ex), "v2.10 to_md not deterministic"
        assert md_def != md_ex
        for md in (md_def, md_ex):
            assert "## 一、黄金三秒" in md and "钩子体检" in md and "候选改写" in md and "类目 `tech` / 类型 `question`" in md
        for needle in ("科技类钩子：先点具体痛点", "提问类钩子：问句后 2–3 秒内必须接数字或结果词，别只问不给答案",
                       "`我的电脑使用经验，3步直接搞定卡顿`", "规则预估 **79 分**（+29）", "（当前选用）"):
            assert needle in md_def, "v2.10 default to_md missing %r" % needle
        for needle in ("科技类示例钩子：先点具体卡顿/弹窗痛点，再补数字步骤与结果",
                       "提问类示例钩子：问句后 2–3 秒内必须接数字或结果词",
                       "`我的电脑使用经验，3步搞定你的踩坑`", "规则预估 **80 分**（+30）", "（当前选用）"):
            assert needle in md_ex, "v2.10 example to_md missing %r" % needle
        assert "我的电脑使用经验，3步直接搞定卡顿" not in md_ex.split("## 二、逐拍分镜")[0]

        # 强钩子在默认与示例覆写策略下均保持 90 分、无提示、无改写
        strong = "电脑一卡？3步搞定，清不清你说了算"
        sb = [{"text": strong, "t0": 0, "t1": 3.0, "role": "hook"}]
        for strat in (s_def, s_ex):
            hs = pd.plan_hook({"hook": {"text": strong}}, sb, 3.0, category="tech", strategies=strat)
            assert set(hs.keys()) == HOOK_KEYS and hs["score"] == 90 and hs["tips"] == [] and hs["rewrite_best"] is None

        assert open(default_cfg, "rb").read() == default_before, "v2.10 weak hook comparison modified default config"
        assert open(example_path, "rb").read() == example_before, "v2.10 weak hook comparison modified example config"
        assert pd.HOOK_STRATEGIES == pd.DEFAULT_HOOK_STRATEGIES

    def strategy_cli_project_weak_hook_compare_v211():
        default_cfg = os.path.join(ASSETS, "hook-strategies.json")
        example_path = os.path.join(ASSETS, "hook-strategies.custom.example.json")
        default_before = open(default_cfg, "rb").read()
        example_before = open(example_path, "rb").read()
        text = "今天给大家分享一下我的电脑使用经验真的很重要"
        profile = copy.deepcopy(PROFILES["douyin-vertical"])
        timeline = {
            "version": 1, "total": 8.0,
            "meta": {"chapter": "01", "chapterName": "清理电脑", "title": "弱钩子对照",
                     "sub": "点开设置，3步完成清理，你也能一眼看懂。",
                     "scenes": [
                         {"id": "S1", "t0": 0.0, "t1": 3.4, "text": text, "role": "hook", "title": "弱钩子"},
                         {"id": "S2", "t0": 3.4, "t1": 8.0, "text": "点开设置，3步完成清理，你也能一眼看懂。", "role": "demo", "title": "清理演示"},
                     ]},
            "rail": [],
            "cues": {
                "N01": {"id": "N01", "start": 0.0, "end": 3.4, "text": text},
                "N02": {"id": "N02", "start": 3.4, "end": 8.0, "text": "点开设置，3步完成清理，你也能一眼看懂。"},
            },
        }
        brief = {"topic": "电脑卡顿清理", "category": "tech", "goal": "清理 C 盘空间",
                 "audience": "电脑用户", "hook": {"text": text}}
        caps = bc.build(timeline, profile)
        with tempfile.TemporaryDirectory(prefix="dv_v211_cli_") as td:
            cwd = os.path.join(td, "empty_cwd"); os.makedirs(cwd)
            brief_path = os.path.join(td, "brief.json")
            json.dump(brief, open(brief_path, "w", encoding="utf-8"), ensure_ascii=False)
            outputs = {}
            for tag, extra in (("default", []), ("example", ["--hook-strategies", example_path])):
                proj = os.path.join(td, tag); os.makedirs(proj)
                json.dump(profile, open(os.path.join(proj, "profile.json"), "w", encoding="utf-8"), ensure_ascii=False, indent=1)
                json.dump(timeline, open(os.path.join(proj, "timeline.json"), "w", encoding="utf-8"), ensure_ascii=False, indent=1)
                json.dump(caps, open(os.path.join(proj, "captions.json"), "w", encoding="utf-8"), ensure_ascii=False, indent=1)
                cmd = [sys.executable, os.path.join(SCRIPTS, "plan_direction.py"), "--project", proj,
                       "--brief", brief_path, "--quiet"] + extra
                r = _run(cmd, cwd=cwd)
                assert r.returncode == 0, "v2.11 CLI %s failed: %s" % (tag, (r.stderr or r.stdout)[-400:])
                assert os.listdir(cwd) == [], "v2.11 CLI %s wrote outside project: %r" % (tag, os.listdir(cwd))
                assert sorted(os.listdir(proj)) == ["captions.json", "direction.js", "direction.json",
                                                   "direction.md", "profile.json", "timeline.json"], "v2.11 CLI %s unexpected files: %r" % (tag, sorted(os.listdir(proj)))
                d1 = json.load(open(os.path.join(proj, "direction.json"), encoding="utf-8"))
                md1 = open(os.path.join(proj, "direction.md"), encoding="utf-8").read()
                r2 = _run(cmd, cwd=cwd)
                assert r2.returncode == 0, "v2.11 CLI %s rerun failed: %s" % (tag, (r2.stderr or r2.stdout)[-400:])
                d2 = json.load(open(os.path.join(proj, "direction.json"), encoding="utf-8"))
                md2 = open(os.path.join(proj, "direction.md"), encoding="utf-8").read()
                assert d1 == d2 and md1 == md2, "v2.11 CLI %s output not deterministic" % tag
                outputs[tag] = (d1, md1)

        s_def, rep_def = pd.load_hook_strategies_with_report(emit_warnings=False)
        s_ex, rep_ex = pd.load_hook_strategies_with_report(example_path, emit_warnings=False)
        assert rep_def["source"] == "default" and rep_ex["source"] == "explicit" and rep_ex["warnings"] == []
        beats = pd.build_beats(timeline)
        api_def = pd.plan_hook(brief, beats, 3.4, category="tech", strategies=s_def)
        api_ex = pd.plan_hook(brief, beats, 3.4, category="tech", strategies=s_ex)
        d_def, md_def = outputs["default"]
        d_ex, md_ex = outputs["example"]
        assert d_def["category"] == d_ex["category"] == "tech", "v2.11 fixture category changed"
        assert d_def["hook"]["t1"] == d_ex["hook"]["t1"] == 3.4, "v2.11 hook end changed"
        assert d_def["hook"] == api_def, "v2.11 CLI default hook differs from plan_hook API"
        assert d_ex["hook"] == api_ex, "v2.11 CLI example hook differs from plan_hook API"
        assert {k: v for k, v in d_def.items() if k != "hook"} == {k: v for k, v in d_ex.items() if k != "hook"}, "v2.11 CLI example changed non-hook fields"
        assert md_def == pd.to_md(d_def, strategies=s_def), "v2.11 CLI default direction.md differs from to_md API"
        assert md_ex == pd.to_md(d_ex, strategies=s_ex), "v2.11 CLI example direction.md differs from to_md API"
        for h in (d_def["hook"], d_ex["hook"]):
            assert set(h.keys()) == HOOK_KEYS
            assert set(h["score_detail"].keys()) == SCORE_DETAIL_KEYS
            assert set(h["rewrite_best"].keys()) == REWRITE_BEST_KEYS
            assert h["type"] == "question" and h["score"] == 50 and h["text"] == text
        best_def = {"text": "我的电脑使用经验，3步直接搞定卡顿", "score": 79, "delta": 29, "fixes": ["number", "payoff"]}
        best_ex = {"text": "我的电脑使用经验，3步搞定你的踩坑", "score": 80, "delta": 30, "fixes": ["number", "payoff"]}
        assert d_def["hook"]["rewrite_best"] == best_def and d_ex["hook"]["rewrite_best"] == best_ex
        assert d_def["hook"]["tips"][-2:] == ["科技类钩子：先点具体痛点（卡顿/占空间/弹窗），再补数字步骤与结果，首句别塞参数",
                                              "提问类钩子：问句后 2–3 秒内必须接数字或结果词，别只问不给答案"]
        assert d_ex["hook"]["tips"][-2:] == ["科技类示例钩子：先点具体卡顿/弹窗痛点，再补数字步骤与结果",
                                              "提问类示例钩子：问句后 2–3 秒内必须接数字或结果词"]
        for needle in ("`我的电脑使用经验，3步直接搞定卡顿`", "规则预估 **79 分**（+29）", "（当前选用）"):
            assert needle in md_def, "v2.11 CLI default md missing %r" % needle
        for needle in ("科技类示例钩子：先点具体卡顿/弹窗痛点，再补数字步骤与结果",
                       "提问类示例钩子：问句后 2–3 秒内必须接数字或结果词",
                       "`我的电脑使用经验，3步搞定你的踩坑`", "规则预估 **80 分**（+30）", "（当前选用）"):
            assert needle in md_ex, "v2.11 CLI example md missing %r" % needle
        assert "我的电脑使用经验，3步直接搞定卡顿" not in md_ex.split("## 二、逐拍分镜")[0]
        assert open(default_cfg, "rb").read() == default_before, "v2.11 CLI test modified default config"
        assert open(example_path, "rb").read() == example_before, "v2.11 CLI test modified example config"
        assert pd.HOOK_STRATEGIES == pd.DEFAULT_HOOK_STRATEGIES

    run("钩子输出结构与评分口径不变", structure_unchanged)
    run("钩子提示增强（时长/铺垫/字数）", enriched_tips)
    run("导演阐述钩子体检表与候选改写", md_checklist)
    run("钩子多候选改写择优与确定性", multi_candidate_best)
    run("钩子类目与类型候选策略", category_type_candidates)
    run("钩子策略配置默认与缺省回退", strategy_config_default_and_fallback)
    run("钩子策略配置覆写与确定性", strategy_config_override_deterministic)
    run("钩子策略只读诊断与来源识别（v2.6）", strategy_diagnostic_and_sources)
    run("钩子策略校验告警与默认零变化（v2.6）", strategy_validation_and_default_zero_change)
    run("钩子策略诊断 JSON 字段与只读（v2.7）", strategy_diagnostic_json_schema_and_readonly)
    run("钩子策略诊断 JSON 与文本同源（v2.7）", strategy_diagnostic_json_text_parity)
    run("钩子策略默认差异对比准确性与 CLI（v2.8）", strategy_compare_default_accuracy_and_cli)
    run("钩子策略默认差异对比只读与默认零变化（v2.8）", strategy_compare_default_readonly_and_zero_change)
    run("钩子策略覆写示例配置零告警与差异准确（v2.9）", strategy_custom_example_config_v29)
    run("钩子弱钩子默认与示例覆写策略对照（v2.10）", strategy_weak_hook_compare_example_v210)
    run("钩子弱钩子 CLI --project 端到端对照（v2.11）", strategy_cli_project_weak_hook_compare_v211)
    return results
