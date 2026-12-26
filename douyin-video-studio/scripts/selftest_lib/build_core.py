# -*- coding: utf-8 -*-
"""基础构建、安全区与 selftest CLI 检查。"""
from .common import *  # noqa: F401,F403
from .common import _run
from .manifest import CHECK_MANIFEST, CHECK_MANIFEST_ITEMS

def test_build_and_safe_zone(temp_root, run_browser=True, include_build=True, include_safe=True, filter_text=""):
    results = []
    pids = ("douyin-vertical", "douyin-landscape")
    bnames = {pid: "基础构建 %s" % pid for pid in pids}
    snames = {pid: "安全区门禁 %s" % pid for pid in pids}
    want_b = {pid: include_build and name_matches_filter(bnames[pid], filter_text) for pid in pids}
    want_s = {pid: include_safe and name_matches_filter(snames[pid], filter_text) for pid in pids}
    if not any(want_b.values()) and not any(want_s.values()):
        return results
    if not any(want_b.values()) and not run_browser:
        return [{"name": snames[pid], "status": "SKIP"} for pid in pids if want_s[pid]]
    for pid in pids:
        wb, ws = want_b[pid], want_s[pid]
        if not wb and not ws:
            continue
        if ws and not run_browser and not wb:
            results.append({"name": snames[pid], "status": "SKIP"})
            continue
        proj = os.path.join(temp_root, pid)
        r = _run([sys.executable, os.path.join(SCRIPTS, "init_project.py"), "--path", proj, "--profile", pid,
                  "--timeline", os.path.join(ASSETS, "starter", "timeline.json")])
        assert r.returncode == 0, "init_project failed for %s: %s" % (pid, (r.stderr or r.stdout)[-500:])
        if wb:
            must = ["index.html", "style.css", "app.js", "profile.json", "timeline.json", "captions.json",
                    "captions.srt", "direction.json", "direction.js", "direction.md"]
            for fn in must:
                assert os.path.isfile(os.path.join(proj, fn)), "missing build output: %s" % fn
            profile = json.load(open(os.path.join(proj, "profile.json"), encoding="utf-8"))
            cap = profile["caption"]
            max_u, max_lines = float(cap["max_chars_per_line"]), max(1, int(cap["max_lines"]))
            captions = json.load(open(os.path.join(proj, "captions.json"), encoding="utf-8"))
            assert captions.get("pages"), "captions.json has no pages"
            for pg in captions["pages"]:
                assert 1 <= len(pg["lines"]) <= max_lines, "SRT/captions line count overflow: %r" % pg["lines"]
                for ln in pg["lines"]:
                    toks = bc.parse_marked(ln)
                    assert toks and toks[0][0] not in bc.NO_LINE_START, "punctuation line start: %s" % ln
                    assert bc.line_fits(toks, max_u, strict=False), "line too wide: %s" % ln
            srt = open(os.path.join(proj, "captions.srt"), encoding="utf-8-sig").read().strip()
            blocks = [b for b in re.split(r"\n\s*\n", srt) if b.strip()]
            assert len(blocks) == len(captions["pages"]), "SRT block count mismatch"
            for b in blocks:
                lines = b.splitlines()
                assert len(lines) >= 3 and " --> " in lines[1], "bad SRT block: %r" % b
                assert 1 <= len(lines) - 2 <= max_lines, "SRT block too many lines"
            direction = json.load(open(os.path.join(proj, "direction.json"), encoding="utf-8"))
            h = direction["hook"]
            assert set(h.keys()) == HOOK_KEYS, "hook keys changed in direction.json"
            md = open(os.path.join(proj, "direction.md"), encoding="utf-8").read()
            assert "钩子体检" in md, "direction.md missing hook checklist"
            results.append({"name": bnames[pid], "status": "PASS"})
        if ws:
            if run_browser:
                r = _run([sys.executable, os.path.join(SCRIPTS, "qa_layout.py"), "--project", proj, "--max-samples", "14"])
                assert r.returncode == 0, "qa_layout failed for %s: %s" % (pid, (r.stdout + r.stderr)[-600:])
                qa = json.load(open(os.path.join(proj, "qa_layout.json"), encoding="utf-8"))
                assert qa["violations_count"] == 0 and not qa["page_errors"], "qa_layout not clean: %r" % qa
                assert qa["caption_stats"]["max_lines_seen"] <= max_lines
                results.append({"name": snames[pid], "status": "PASS"})
            else:
                results.append({"name": snames[pid], "status": "SKIP"})
    return results


def test_selftest_cli_options_v212():
    """v2.12：--list 只读不执行；--group 只跑对应分组；非法分组拒绝；输出确定。"""
    script = os.path.join(SCRIPTS, "selftest.py")
    cap_names = [n for g, n in CHECK_MANIFEST if g == "captions"]
    hook_names = [n for g, n in CHECK_MANIFEST if g == "hooks"]
    safe_names = [n for g, n in CHECK_MANIFEST if g == "safe"]
    with tempfile.TemporaryDirectory(prefix="dv_selftest_cliopt_") as td:
        cwd = os.path.join(td, "empty_cwd")
        os.makedirs(cwd)
        # 1) --list 纯文本：95 项按分组顺序打印，不执行、不写 cwd
        r = _run([sys.executable, script, "--list"], cwd=cwd)
        assert r.returncode == 0, "v2.12 --list failed: %s" % (r.stderr or r.stdout)[-400:]
        lines = [ln for ln in r.stdout.strip().splitlines() if ln.strip()]
        assert len(lines) == len(CHECK_MANIFEST) == 95, "v2.22 --list count: %r" % len(lines)
        parsed = [{"group": ln.split("\t", 1)[0], "name": ln.split("\t", 1)[1]} for ln in lines if "\t" in ln]
        assert parsed == CHECK_MANIFEST_ITEMS, "v2.12 --list order/content mismatch"
        assert os.listdir(cwd) == [], "v2.12 --list wrote cwd: %r" % os.listdir(cwd)
        # 2) --list --json：结构稳定，仍不执行、不写 cwd
        rj = _run([sys.executable, script, "--list", "--json"], cwd=cwd)
        assert rj.returncode == 0, "v2.12 --list --json failed"
        jl = json.loads(rj.stdout)
        assert jl == {"skill": "douyin-video-studio", "version": "2.23", "total": 95, "checks": CHECK_MANIFEST_ITEMS}, "v2.22 --list --json payload mismatch"
        rj2 = _run([sys.executable, script, "--list", "--json"], cwd=cwd)
        assert rj.stdout == rj2.stdout, "v2.12 --list --json not deterministic"
        rlj = _run([sys.executable, script, "--list", "--group", "hooks", "--json"], cwd=cwd)
        assert rlj.returncode == 0 and json.loads(rlj.stdout)["total"] == 16, "v2.12 --list --group hooks mismatch"
        assert os.listdir(cwd) == [], "v2.12 --list --json wrote cwd: %r" % os.listdir(cwd)
        # 3) --group captions：只跑 62 项字幕，不跑构建/钩子/安全区
        rc = _run([sys.executable, script, "--group", "captions", "--skip-browser", "--json"], cwd=cwd)
        assert rc.returncode == 0, "v2.12 --group captions failed: %s" % (rc.stderr or rc.stdout)[-400:]
        dc = json.loads(rc.stdout)
        assert dc["ok"] is True and dc["passed"] == 62 and dc["failed"] == 0 and dc["skipped"] == 0, "v2.12 captions counts: %r" % {k: dc[k] for k in ("ok", "passed", "failed", "skipped")}
        assert [c["name"] for c in dc["checks"]] == cap_names, "v2.12 captions check list mismatch"
        # 4) --group hooks：只跑 16 项钩子，确定性可复现
        rh = _run([sys.executable, script, "--group", "hooks", "--skip-browser", "--json"], cwd=cwd)
        assert rh.returncode == 0, "v2.12 --group hooks failed: %s" % (rh.stderr or rh.stdout)[-400:]
        dh = json.loads(rh.stdout)
        assert dh["ok"] is True and dh["passed"] == 16 and dh["failed"] == 0 and dh["skipped"] == 0, "v2.12 hooks counts: %r" % {k: dh[k] for k in ("ok", "passed", "failed", "skipped")}
        assert [c["name"] for c in dh["checks"]] == hook_names, "v2.12 hooks check list mismatch"
        rh2 = _run([sys.executable, script, "--group", "hooks", "--skip-browser", "--json"], cwd=cwd)
        assert rh.stdout == rh2.stdout, "v2.12 hooks group output not deterministic"
        # 5) --group safe --skip-browser：只显示 2 项安全区 SKIP，不初始化项目、不写 cwd
        rs = _run([sys.executable, script, "--group", "safe", "--skip-browser", "--json"], cwd=cwd)
        assert rs.returncode == 0, "v2.12 --group safe --skip-browser failed: %s" % (rs.stderr or rs.stdout)[-400:]
        ds = json.loads(rs.stdout)
        assert ds["ok"] is True and ds["passed"] == 0 and ds["failed"] == 0 and ds["skipped"] == 2, "v2.12 safe skip counts: %r" % {k: ds[k] for k in ("ok", "passed", "failed", "skipped")}
        assert [c["name"] for c in ds["checks"]] == safe_names and all(c["status"] == "SKIP" for c in ds["checks"]), "v2.12 safe skip list mismatch"
        # 6) 非法分组：argparse 拒绝，不执行任何检查、不写 cwd
        rb = _run([sys.executable, script, "--group", "bogus"], cwd=cwd)
        assert rb.returncode == 2, "v2.12 bogus group should exit 2, got %r" % rb.returncode
        assert "invalid choice" in (rb.stderr + rb.stdout), "v2.12 bogus group error message missing"
        assert os.listdir(cwd) == [], "v2.12 group runs wrote cwd: %r" % os.listdir(cwd)
    return {"name": "自测筛选参数 --list/--group（v2.12）", "status": "PASS"}


def test_selftest_filter_v214():
    """v2.14：--filter 名称子串筛选（大小写不敏感），与 --list/--group 组合；0 匹配执行退出 1、--list 退出 0。v2.15 更新清单计数。"""
    script = os.path.join(SCRIPTS, "selftest.py")
    all_names = [n for g, n in CHECK_MANIFEST]
    expected_sub = [n for n in all_names if "字幕" in n]
    expected_paren = [n for n in all_names if "括号" in n]
    expected_weak = [n for n in all_names if "弱钩子" in n]
    expected_cli = [n for n in all_names if "cli" in n.casefold()]
    # 口径锁定：名称子串匹配（不是分组计数）——v2.16 清单下字幕 59（57 边界 + 2 基础含“字幕”），括号 7（含 v2.16 新增连续全角括号样例），弱钩子 2，CLI 大小写不敏感 2
    assert len(expected_sub) == 59, "v2.16 filter 字幕 count: %d" % len(expected_sub)
    assert len(expected_paren) == 7, "v2.16 filter 括号 count: %d" % len(expected_paren)
    assert len(expected_weak) == 2, "v2.14 filter 弱钩子 count: %d" % len(expected_weak)
    assert len(expected_cli) == 2, "v2.14 filter cli count: %d" % len(expected_cli)
    with tempfile.TemporaryDirectory(prefix="dv_selftest_filter_") as td:
        cwd = os.path.join(td, "empty_cwd")
        os.makedirs(cwd)
        # 1) --list --filter：纯文本只列匹配项，不执行、不写 cwd
        r = _run([sys.executable, script, "--list", "--filter", "字幕"], cwd=cwd)
        assert r.returncode == 0, "v2.14 --list --filter failed: %s" % (r.stderr or r.stdout)[-400:]
        lines = [ln for ln in r.stdout.strip().splitlines() if ln.strip()]
        assert len(lines) == 59, "v2.16 --list --filter 字幕 count: %d" % len(lines)
        listed = [ln.split("\t", 1)[1] for ln in lines if "\t" in ln]
        assert listed == expected_sub, "v2.14 --list --filter 字幕 names/order mismatch"
        assert os.listdir(cwd) == [], "v2.14 --list --filter wrote cwd: %r" % os.listdir(cwd)
        rj = _run([sys.executable, script, "--list", "--filter", "字幕", "--json"], cwd=cwd)
        assert rj.returncode == 0, "v2.14 --list --filter --json failed"
        jj = json.loads(rj.stdout)
        assert jj["skill"] == "douyin-video-studio" and jj["version"] == "2.23" and jj["total"] == 59, "v2.22 filter json header mismatch"
        assert [c["name"] for c in jj["checks"]] == expected_sub, "v2.14 filter json names mismatch"
        # 2) --group 与 --filter 取交集；大小写不敏感
        rp = _run([sys.executable, script, "--list", "--group", "captions", "--filter", "括号", "--json"], cwd=cwd)
        assert rp.returncode == 0, "v2.14 --list --group captions --filter 括号 failed"
        jp = json.loads(rp.stdout)
        assert jp["total"] == 7 and [c["name"] for c in jp["checks"]] == expected_paren, "v2.16 captions filter 括号 mismatch: %r" % jp
        rw = _run([sys.executable, script, "--list", "--group", "hooks", "--filter", "弱钩子", "--json"], cwd=cwd)
        assert rw.returncode == 0, "v2.14 --list --group hooks --filter 弱钩子 failed"
        jw = json.loads(rw.stdout)
        assert jw["total"] == 2 and [c["name"] for c in jw["checks"]] == expected_weak, "v2.14 hooks filter 弱钩子 mismatch: %r" % jw
        rc = _run([sys.executable, script, "--list", "--filter", "cli", "--json"], cwd=cwd)
        assert rc.returncode == 0, "v2.14 --list --filter cli failed"
        jc = json.loads(rc.stdout)
        assert jc["total"] == 2 and [c["name"] for c in jc["checks"]] == expected_cli, "v2.14 filter cli case-insensitive mismatch: %r" % jc
        assert os.listdir(cwd) == [], "v2.14 list/filter combos wrote cwd: %r" % os.listdir(cwd)
        # 3) 执行模式：--group hooks --filter 弱钩子 只跑 2 项，结果确定可复现
        rx = _run([sys.executable, script, "--group", "hooks", "--filter", "弱钩子", "--skip-browser", "--json"], cwd=cwd)
        assert rx.returncode == 0, "v2.14 hooks filter 弱钩子 run failed: %s" % (rx.stderr or rx.stdout)[-400:]
        jx = json.loads(rx.stdout)
        assert jx["ok"] is True and jx["passed"] == 2 and jx["failed"] == 0 and jx["skipped"] == 0, "v2.14 hooks filter counts: %r" % {k: jx[k] for k in ("ok", "passed", "failed", "skipped")}
        assert [c["name"] for c in jx["checks"]] == expected_weak, "v2.14 hooks filter check list mismatch"
        rx2 = _run([sys.executable, script, "--group", "hooks", "--filter", "弱钩子", "--skip-browser", "--json"], cwd=cwd)
        assert rx.stdout == rx2.stdout, "v2.14 hooks filter run not deterministic"
        # 4) 执行模式：--group captions --filter 括号 只跑 7 项
        rq = _run([sys.executable, script, "--group", "captions", "--filter", "括号", "--skip-browser", "--json"], cwd=cwd)
        assert rq.returncode == 0, "v2.14 captions filter 括号 run failed: %s" % (rq.stderr or rq.stdout)[-400:]
        jq = json.loads(rq.stdout)
        assert jq["ok"] is True and jq["passed"] == 7 and jq["failed"] == 0 and jq["skipped"] == 0, "v2.16 captions filter counts: %r" % {k: jq[k] for k in ("ok", "passed", "failed", "skipped")}
        assert [c["name"] for c in jq["checks"]] == expected_paren, "v2.14 captions filter check list mismatch"
        # 5) 0 匹配：--list 退出 0 零输出；执行模式退出 1 且给出明确 detail；空 cwd 不落文件
        rn = _run([sys.executable, script, "--list", "--filter", "不存在的关键词xyz"], cwd=cwd)
        assert rn.returncode == 0 and rn.stdout.strip() == "", "v2.14 zero-match --list should exit 0 silent: rc=%r out=%r" % (rn.returncode, rn.stdout)
        rn_json = _run([sys.executable, script, "--list", "--filter", "不存在的关键词xyz", "--json"], cwd=cwd)
        assert rn_json.returncode == 0, "v2.14 zero-match --list --json exit code"
        jn = json.loads(rn_json.stdout)
        assert jn["total"] == 0 and jn["checks"] == [], "v2.14 zero-match --list --json payload: %r" % jn
        rnf = _run([sys.executable, script, "--filter", "不存在的关键词xyz", "--json"], cwd=cwd)
        assert rnf.returncode == 1, "v2.14 zero-match execution should exit 1, got %r" % rnf.returncode
        jf = json.loads(rnf.stdout)
        assert jf["ok"] is False and jf["failed"] == 1 and jf["passed"] == 0 and jf["skipped"] == 0, "v2.14 zero-match run payload: %r" % jf
        assert len(jf["checks"]) == 1 and jf["checks"][0]["name"] == "selftest" and jf["checks"][0]["status"] == "FAIL", "v2.14 zero-match run check: %r" % jf["checks"]
        assert "filter matched 0 checks" in jf["checks"][0].get("detail", ""), "v2.14 zero-match detail missing: %r" % jf["checks"][0].get("detail")
        assert os.listdir(cwd) == [], "v2.14 filter runs wrote cwd: %r" % os.listdir(cwd)
        # 6) 无 --filter 默认清单仍 95 项不变（v2.22：v2.19 的 92 项零回归 + 3 项新增）
        rd = _run([sys.executable, script, "--list", "--json"], cwd=cwd)
        assert rd.returncode == 0 and json.loads(rd.stdout)["total"] == 95, "v2.22 default manifest changed"
        assert os.listdir(cwd) == [], "v2.14 default list wrote cwd: %r" % os.listdir(cwd)
    return {"name": "自测关键词筛选 --filter（v2.14）", "status": "PASS"}


def test_selftest_filter_v215():
    """v2.15：--filter 空/空白等同不传、大小写混合不敏感、与 --group build/safe 取交集；空 cwd 不落文件，避免执行自引用递归。"""
    script = os.path.join(SCRIPTS, "selftest.py")
    build_names = [n for g, n in CHECK_MANIFEST if g == "build"]
    safe_names = [n for g, n in CHECK_MANIFEST if g == "safe"]
    expected_base_build = [n for n in build_names if "基础构建" in n]
    expected_gate_safe = [n for n in safe_names if "门禁" in n]
    expected_cli = [n for g, n in CHECK_MANIFEST if "cli" in n.casefold()]
    assert len(build_names) == 15, "v2.22 build group count: %d" % len(build_names)
    assert len(expected_base_build) == 2, "v2.15 基础构建 count: %d" % len(expected_base_build)
    assert len(expected_gate_safe) == 2, "v2.15 门禁 count: %d" % len(expected_gate_safe)
    assert len(expected_cli) == 2, "v2.15 cli count: %d" % len(expected_cli)
    with tempfile.TemporaryDirectory(prefix="dv_selftest_filter_edge_") as td:
        cwd = os.path.join(td, "empty_cwd")
        os.makedirs(cwd)
        # 1) 空关键词 / 纯空白等同不传：--list 文本与 JSON 都和默认全量 95 项一致
        r_plain = _run([sys.executable, script, "--list"], cwd=cwd)
        r_empty = _run([sys.executable, script, "--list", "--filter", ""], cwd=cwd)
        r_blank = _run([sys.executable, script, "--list", "--filter", "   "], cwd=cwd)
        assert r_plain.returncode == 0, "v2.15 --list failed: %s" % (r_plain.stderr or r_plain.stdout)[-400:]
        assert r_empty.returncode == 0 and r_blank.returncode == 0, "v2.15 empty/blank --list failed"
        assert r_empty.stdout == r_plain.stdout and r_blank.stdout == r_plain.stdout, "v2.15 empty/blank --list output differs from default"
        assert len([ln for ln in r_blank.stdout.strip().splitlines() if ln.strip()]) == 95, "v2.22 blank --list count mismatch"
        r_json = _run([sys.executable, script, "--list", "--json"], cwd=cwd)
        r_empty_json = _run([sys.executable, script, "--list", "--filter", "", "--json"], cwd=cwd)
        r_blank_json = _run([sys.executable, script, "--list", "--filter", "   ", "--json"], cwd=cwd)
        assert r_json.returncode == 0 and r_empty_json.returncode == 0 and r_blank_json.returncode == 0, "v2.15 default/empty/blank list json failed"
        j_default = json.loads(r_json.stdout)
        assert j_default == {"skill": "douyin-video-studio", "version": "2.23", "total": 95, "checks": CHECK_MANIFEST_ITEMS}, "v2.22 default list json payload mismatch"
        assert json.loads(r_empty_json.stdout) == j_default and json.loads(r_blank_json.stdout) == j_default, "v2.15 empty/blank list json differs from default"
        r_be = _run([sys.executable, script, "--list", "--group", "build", "--filter", "   ", "--json"], cwd=cwd)
        assert r_be.returncode == 0, "v2.15 build blank list failed"
        jbe = json.loads(r_be.stdout)
        assert jbe["total"] == 15 and [c["name"] for c in jbe["checks"]] == build_names, "v2.22 build blank list mismatch"
        r_se = _run([sys.executable, script, "--list", "--group", "safe", "--filter", "   ", "--json"], cwd=cwd)
        assert r_se.returncode == 0, "v2.15 safe blank list failed"
        jse = json.loads(r_se.stdout)
        assert jse["total"] == 2 and [c["name"] for c in jse["checks"]] == safe_names, "v2.15 safe blank list mismatch"
        # 2) 大小写混合不敏感：cLi 命中 2 条含 CLI 的钩子检查
        r_cli = _run([sys.executable, script, "--list", "--filter", "cLi", "--json"], cwd=cwd)
        assert r_cli.returncode == 0, "v2.15 --list --filter cLi failed"
        jcli = json.loads(r_cli.stdout)
        assert jcli["total"] == 2 and [c["name"] for c in jcli["checks"]] == expected_cli, "v2.15 cLi filter mismatch: %r" % jcli
        # 3) 执行模式：--group build --filter 基础构建 只跑 2 项基础构建
        rb = _run([sys.executable, script, "--group", "build", "--filter", "基础构建", "--skip-browser", "--json"], cwd=cwd)
        assert rb.returncode == 0, "v2.15 build filter 基础构建 run failed: %s" % (rb.stderr or rb.stdout)[-400:]
        jb = json.loads(rb.stdout)
        assert jb["ok"] is True and jb["passed"] == 2 and jb["failed"] == 0 and jb["skipped"] == 0, "v2.15 build filter counts: %r" % {k: jb[k] for k in ("ok", "passed", "failed", "skipped")}
        assert [c["name"] for c in jb["checks"]] == expected_base_build, "v2.15 build filter check list mismatch"
        # 4) 执行模式：--group safe --filter 门禁 只输出 2 项 SKIP；纯空白配 safe 等同不传（2 项 SKIP）
        rs = _run([sys.executable, script, "--group", "safe", "--filter", "门禁", "--skip-browser", "--json"], cwd=cwd)
        assert rs.returncode == 0, "v2.15 safe filter 门禁 run failed: %s" % (rs.stderr or rs.stdout)[-400:]
        js = json.loads(rs.stdout)
        assert js["ok"] is True and js["passed"] == 0 and js["failed"] == 0 and js["skipped"] == 2, "v2.15 safe filter counts: %r" % {k: js[k] for k in ("ok", "passed", "failed", "skipped")}
        assert [c["name"] for c in js["checks"]] == expected_gate_safe and all(c["status"] == "SKIP" for c in js["checks"]), "v2.15 safe filter check list mismatch"
        rs2 = _run([sys.executable, script, "--group", "safe", "--filter", "   ", "--skip-browser", "--json"], cwd=cwd)
        assert rs2.returncode == 0, "v2.15 safe blank filter run failed"
        js2 = json.loads(rs2.stdout)
        assert js2["ok"] is True and js2["passed"] == 0 and js2["failed"] == 0 and js2["skipped"] == 2, "v2.15 safe blank filter counts: %r" % {k: js2[k] for k in ("ok", "passed", "failed", "skipped")}
        assert [c["name"] for c in js2["checks"]] == safe_names and all(c["status"] == "SKIP" for c in js2["checks"]), "v2.15 safe blank filter check list mismatch"
        assert os.listdir(cwd) == [], "v2.15 filter edge runs wrote cwd: %r" % os.listdir(cwd)
    return {"name": "自测筛选边界 --filter（v2.15）", "status": "PASS"}


def test_selftest_filter_v216():
    """v2.16：--filter 组合与错误口径回归（captions∩括号执行、0 匹配 list/执行、非法分组退出 2、空 cwd 不落文件；避免自引用递归）。"""
    script = os.path.join(SCRIPTS, "selftest.py")
    expected_paren = [n for g, n in CHECK_MANIFEST if g == "captions" and "括号" in n]
    assert len(expected_paren) == 7, "v2.16 captions 括号 count: %d" % len(expected_paren)
    with tempfile.TemporaryDirectory(prefix="dv_selftest_filter_combo_") as td:
        cwd = os.path.join(td, "empty_cwd")
        os.makedirs(cwd)
        # 1) --list --group captions --filter 括号 --json 只列交集 7 项
        rl = _run([sys.executable, script, "--list", "--group", "captions", "--filter", "括号", "--json"], cwd=cwd)
        assert rl.returncode == 0, "v2.16 list captions filter 括号 failed: %s" % (rl.stderr or rl.stdout)[-400:]
        jl = json.loads(rl.stdout)
        assert jl["version"] == "2.23" and jl["total"] == 7 and [c["name"] for c in jl["checks"]] == expected_paren, "v2.22 list captions filter payload mismatch: %r" % jl
        # 2) 执行模式只跑交集 7 项且全部 PASS
        rx = _run([sys.executable, script, "--group", "captions", "--filter", "括号", "--skip-browser", "--json"], cwd=cwd)
        assert rx.returncode == 0, "v2.16 captions filter 括号 run failed: %s" % (rx.stderr or rx.stdout)[-400:]
        jx = json.loads(rx.stdout)
        assert jx["ok"] is True and jx["passed"] == 7 and jx["failed"] == 0 and jx["skipped"] == 0, "v2.16 captions filter counts: %r" % {k: jx[k] for k in ("ok", "passed", "failed", "skipped")}
        assert [c["name"] for c in jx["checks"]] == expected_paren and all(c["status"] == "PASS" for c in jx["checks"]), "v2.16 captions filter check list mismatch: %r" % jx["checks"]
        # 3) 0 匹配：--list 纯文本退出 0 零输出；--list --json 退出 0 且 total=0/checks=[]
        rn = _run([sys.executable, script, "--list", "--filter", "不存在的词"], cwd=cwd)
        assert rn.returncode == 0 and rn.stdout == "", "v2.16 zero-match --list should exit 0 with empty stdout: rc=%r out=%r" % (rn.returncode, rn.stdout)
        rnj = _run([sys.executable, script, "--list", "--filter", "不存在的词", "--json"], cwd=cwd)
        assert rnj.returncode == 0, "v2.16 zero-match --list --json exit code: %r" % rnj.returncode
        jn = json.loads(rnj.stdout)
        assert jn == {"skill": "douyin-video-studio", "version": "2.23", "total": 0, "checks": []}, "v2.22 zero-match --list --json payload: %r" % jn
        # 4) 执行模式 0 匹配：退出 1，ok=false failed=1，detail 明确
        rf = _run([sys.executable, script, "--filter", "不存在的词", "--json"], cwd=cwd)
        assert rf.returncode == 1, "v2.16 zero-match execution should exit 1, got %r" % rf.returncode
        jf = json.loads(rf.stdout)
        assert jf["ok"] is False and jf["failed"] == 1 and jf["passed"] == 0 and jf["skipped"] == 0, "v2.16 zero-match run payload: %r" % jf
        assert len(jf["checks"]) == 1 and jf["checks"][0]["name"] == "selftest" and jf["checks"][0]["status"] == "FAIL", "v2.16 zero-match run check: %r" % jf["checks"]
        assert jf["checks"][0].get("detail") == "filter matched 0 checks: '不存在的词'", "v2.16 zero-match detail: %r" % jf["checks"][0].get("detail")
        # 5) 非法分组：argparse 退出 2，不执行、不写 cwd
        rb = _run([sys.executable, script, "--group", "bogus"], cwd=cwd)
        assert rb.returncode == 2, "v2.16 bogus group should exit 2, got %r" % rb.returncode
        assert "invalid choice" in (rb.stderr + rb.stdout), "v2.16 bogus group error message missing"
        assert os.listdir(cwd) == [], "v2.16 filter combo runs wrote cwd: %r" % os.listdir(cwd)
    return {"name": "自测筛选组合与错误口径 --filter（v2.16）", "status": "PASS"}
