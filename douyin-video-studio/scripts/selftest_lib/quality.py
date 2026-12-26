# -*- coding: utf-8 -*-
"""成片质感增强检查：场景模板、品牌套件、BGM 混音、文案槽位与可读性。"""
from .common import *  # noqa: F401,F403
from .common import _run

def _write_mix_test_wav(path, kind="voice", duration=3.0, sr=44100):
    n = int(round(sr * duration))
    os.makedirs(os.path.dirname(os.path.abspath(path)), exist_ok=True)
    with wave.open(path, "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(sr)
        buf = bytearray()
        for i in range(n):
            t = i / float(sr)
            if kind == "voice":
                env = 0.55 + 0.45 * math.sin(2 * math.pi * 1.3 * t)
                if 1.2 < t < 1.8:
                    env *= 0.05
                v = 0.10 * env * math.sin(2 * math.pi * 210 * t) + 0.04 * env * math.sin(2 * math.pi * 420 * t)
            else:
                v = 0.0
                for ct in (0.5, 1.5, 2.5):
                    if t >= ct:
                        dt = t - ct
                        v += 0.18 * math.exp(-12.0 * dt) * math.sin(2 * math.pi * 880 * dt)
            s = int(max(-1.0, min(1.0, v)) * 32767.0)
            buf += struct.pack("<h", s)
        w.writeframes(buf)


def test_scene_templates_v218(temp_root, run_browser=True):
    """v2.18：8 套场景模板齐全、默认 starter 输出逐字节不变、横竖屏无溢出/无报错/审计 0 违规。"""
    expected = [("data-card", "数据卡"), ("before-after", "前后对比"), ("steps", "步骤清单"), ("chart", "图表"),
                ("quote", "引用金句"), ("alert", "警告提醒"), ("compare-table", "对比表格"), ("summary", "收尾总结")]
    assert os.path.isfile(st.TEMPLATES_FILE) and os.path.isfile(st.TEMPLATES_CSS) and os.path.isfile(st.RUNTIME_JS)
    tpls = st.load_templates()
    assert [(t["id"], t["name"]) for t in tpls] == expected, "v2.18 scene templates list mismatch: %r" % [t.get("id") for t in tpls]
    assert len({t["id"] for t in tpls}) == 8
    for t in tpls:
        assert t.get("desc") and t.get("kicker"), "v2.18 template metadata incomplete: %s" % t.get("id")
        body = st.render_template(t)
        assert 'data-template="%s"' % t["id"] in body and "demo-kpi" in body and "bar1" in body
        assert body.count("<div") == body.count("</div>"), "v2.18 template markup unbalanced: %s" % t["id"]
    # 默认路径：不写 scene/brand，starter 三文件逐字节一致
    dproj = os.path.join(temp_root, "v218_default_starter")
    r = _run([sys.executable, os.path.join(SCRIPTS, "init_project.py"), "--path", dproj,
              "--profile", "douyin-vertical", "--no-direction"])
    assert r.returncode == 0, "v2.18 default init failed: %s" % (r.stderr or r.stdout)[-500:]
    for fn in ("index.html", "style.css", "app.js"):
        a = open(os.path.join(ASSETS, "starter", fn), "rb").read()
        b = open(os.path.join(dproj, fn), "rb").read()
        assert a == b, "v2.18 default starter changed: %s" % fn
    for fn in ("scene.css", "scene.js", "brand.css"):
        assert not os.path.exists(os.path.join(dproj, fn)), "v2.18 default project created %s" % fn
    idx_def = open(os.path.join(dproj, "index.html"), encoding="utf-8").read()
    assert "scene.css" not in idx_def and "scene.js" not in idx_def and "brand.css" not in idx_def
    # 8 套模板：逐套 init_project，校验注入与确定性
    tpl_dirs = {}
    for tid, _ in expected:
        p1 = os.path.join(temp_root, "v218_tpl_%s_a" % tid)
        p2 = os.path.join(temp_root, "v218_tpl_%s_b" % tid)
        for p in (p1, p2):
            rr = _run([sys.executable, os.path.join(SCRIPTS, "init_project.py"), "--path", p,
                       "--profile", "douyin-vertical", "--scene-template", tid, "--no-direction"])
            assert rr.returncode == 0, "v2.18 template init failed %s: %s" % (tid, (rr.stderr or rr.stdout)[-500:])
        assert open(os.path.join(p1, "scene.css"), "rb").read() == open(os.path.join(ASSETS, "scene-templates.css"), "rb").read()
        assert open(os.path.join(p1, "scene.js"), "rb").read() == open(os.path.join(ASSETS, "scene-runtime.js"), "rb").read()
        idx = open(os.path.join(p1, "index.html"), encoding="utf-8").read()
        assert 'data-template="%s"' % tid in idx and 'href="scene.css"' in idx and 'src="scene.js"' in idx
        assert idx.index("app.js") < idx.index("scene.js"), "v2.18 scene.js must load after app.js (%s)" % tid
        assert "demo-top" not in idx and "id=\"demo-kpi\"" in idx and "id=\"bar3\"" in idx
        for fn in ("index.html", "scene.css", "scene.js"):
            assert open(os.path.join(p1, fn), "rb").read() == open(os.path.join(p2, fn), "rb").read(), "v2.18 template output not deterministic: %s/%s" % (tid, fn)
        tpl_dirs[(tid, "douyin-vertical")] = p1
        if run_browser:
            pl = os.path.join(temp_root, "v218_tpl_%s_land" % tid)
            rr = _run([sys.executable, os.path.join(SCRIPTS, "init_project.py"), "--path", pl,
                       "--profile", "douyin-landscape", "--scene-template", tid, "--no-direction"])
            assert rr.returncode == 0, "v2.18 landscape template init failed %s: %s" % (tid, (rr.stderr or rr.stdout)[-500:])
            tpl_dirs[(tid, "douyin-landscape")] = pl
    # brief.scene_template 可选字段也可选择；非法 id 明确报错
    brief_p = os.path.join(temp_root, "v218_brief_tpl.json")
    json.dump({"scene_template": "quote"}, open(brief_p, "w", encoding="utf-8"), ensure_ascii=False)
    pb = os.path.join(temp_root, "v218_tpl_from_brief")
    rb = _run([sys.executable, os.path.join(SCRIPTS, "init_project.py"), "--path", pb,
               "--profile", "douyin-vertical", "--brief", brief_p, "--no-direction"])
    assert rb.returncode == 0 and 'data-template="quote"' in open(os.path.join(pb, "index.html"), encoding="utf-8").read(), "v2.18 brief.scene_template not applied"
    rbad = _run([sys.executable, os.path.join(SCRIPTS, "init_project.py"), "--path", os.path.join(temp_root, "v218_tpl_bad"),
                 "--profile", "douyin-vertical", "--scene-template", "nope", "--no-direction"])
    assert rbad.returncode != 0 and "未知场景模板" in (rbad.stderr + rbad.stdout), "v2.18 invalid scene template not rejected"
    # 浏览器检查：8 套 × 横竖屏，无页面报错、无内容溢出、auditLayout 0 违规
    if run_browser:
        from playwright.sync_api import sync_playwright
        with sync_playwright() as pw:
            br = ql.launch(pw)
            try:
                for (tid, pid), p in tpl_dirs.items():
                    prof = json.load(open(os.path.join(p, "profile.json"), encoding="utf-8"))
                    pg = br.new_page(viewport={"width": prof["width"], "height": prof["height"]}, device_scale_factor=1)
                    errs = []
                    pg.on("pageerror", lambda e: errs.append(str(e)))
                    pg.goto("file:///" + os.path.join(p, "index.html").replace("\\", "/"), wait_until="load")
                    pg.wait_for_function("window.TL_READY === true", timeout=20000)
                    assert pg.evaluate("()=>window.__TPL_RUNTIME__ === true"), "v2.18 scene runtime not loaded: %s/%s" % (tid, pid)
                    info = pg.evaluate("""()=>{
                      window.setTime(2.6);
                      const demo=document.querySelector('.demo'), tpl=document.querySelector('.tpl');
                      const r=demo.getBoundingClientRect(), tr=tpl.getBoundingClientRect();
                      const over=[...tpl.querySelectorAll('*')].filter(el=>{
                        const b=el.getBoundingClientRect(); if(!b.width&&!b.height) return false;
                        return b.left<r.left-1.5 || b.right>r.right+1.5 || b.top<r.top-1.5 || b.bottom>r.bottom+1.5;
                      }).length;
                      const a=window.auditLayout?window.auditLayout().violations.length:-1;
                      return {over, audit:a, sw:tpl.scrollWidth, sh:tpl.scrollHeight, tw:Math.round(tr.width), th:Math.round(tr.height)};
                    }""")
                    assert not errs, "v2.18 template page error %s/%s: %r" % (tid, pid, errs)
                    assert info["over"] == 0 and info["sw"] <= info["tw"] + 2 and info["sh"] <= info["th"] + 2, "v2.18 template overflow %s/%s: %r" % (tid, pid, info)
                    assert info["audit"] == 0, "v2.18 template audit violations %s/%s: %r" % (tid, pid, info)
                    pg.close()
            finally:
                br.close()
    return {"name": "场景模板 8 套与默认 starter 兼容（v2.18）", "status": "PASS"}


def test_brand_kits_v218(temp_root):
    """v2.18：5 套品牌套件齐全；brief.brand_kit 可选生效（CLI/plan 同步、幂等、可回退默认）。"""
    expected = [("amber", "暖阳琥珀"), ("ocean", "科技青蓝"), ("berry", "莓果暮光"), ("forest", "森林护眼"), ("mono", "极简黑白")]
    kits = bk.load_brand_kits()
    assert [(k["id"], k["name"]) for k in kits] == expected, "v2.18 brand kits list mismatch: %r" % [k.get("id") for k in kits]
    for k in kits:
        body = bk.render_brand_css(k)
        for needle in ("--brand-accent", "--brand-radius", "#caption .kw", "#win", k["palette"]["accent"], k["caption"]["color"]):
            assert needle in body, "v2.18 brand css missing %r for %s" % (needle, k["id"])
        payload = bk.brand_payload(k)
        assert payload["id"] == k["id"] and payload["palette"] and payload["caption"] and payload["radius"] and payload["glow"]
    tl = json.load(open(os.path.join(ASSETS, "starter", "timeline.json"), encoding="utf-8"))
    prof = PROFILES["douyin-vertical"]
    caps = bc.build(tl, prof)
    d_def = pd.plan(tl, prof, caps, {})
    assert "brand" not in d_def and "品牌套件" not in pd.to_md(d_def), "v2.18 default plan must not contain brand"
    d_warn, warn = bk.resolve_brand_kit("nope")
    assert d_warn is None and "未知品牌套件" in warn
    assert "brand" not in pd.plan(tl, prof, caps, {"brand_kit": "nope"})
    # brief.template.json 可选字段
    bt = json.load(open(os.path.join(ASSETS, "templates", "brief.template.json"), encoding="utf-8"))
    for key in ("scene_template", "brand_kit", "bgm"):
        assert key in bt, "v2.18 brief template missing optional field %s" % key
    # 5 套品牌套件逐一 init_project（含 direction）：brand.css / index 注入 / brand 字段 / 确定性
    for kid, kname in expected:
        brief_p = os.path.join(temp_root, "v218_brief_brand_%s.json" % kid)
        json.dump({"brand_kit": kid, "topic": "品牌套件回归"}, open(brief_p, "w", encoding="utf-8"), ensure_ascii=False)
        p1 = os.path.join(temp_root, "v218_brand_%s_a" % kid)
        p2 = os.path.join(temp_root, "v218_brand_%s_b" % kid)
        for p in (p1, p2):
            rr = _run([sys.executable, os.path.join(SCRIPTS, "init_project.py"), "--path", p,
                       "--profile", "douyin-vertical", "--brief", brief_p])
            assert rr.returncode == 0, "v2.18 brand init failed %s: %s" % (kid, (rr.stderr or rr.stdout)[-500:])
        css = open(os.path.join(p1, "brand.css"), encoding="utf-8").read()
        assert css == bk.render_brand_css(bk.brand_kit_map()[kid]) and "--brand-bg:%s" % bk.brand_kit_map()[kid]["palette"]["bg"] in css
        idx = open(os.path.join(p1, "index.html"), encoding="utf-8").read()
        assert 'href="brand.css"' in idx and idx.count('href="brand.css"') == 1
        assert idx.index("style.css") < idx.index("brand.css")
        dj = json.load(open(os.path.join(p1, "direction.json"), encoding="utf-8"))
        assert dj.get("brand", {}).get("id") == kid and dj["brand"]["name"] == kname
        md = open(os.path.join(p1, "direction.md"), encoding="utf-8").read()
        assert "**品牌套件**：%s（%s）" % (kname, kid) in md
        for fn in ("brand.css", "index.html", "direction.json", "direction.md"):
            assert open(os.path.join(p1, fn), "rb").read() == open(os.path.join(p2, fn), "rb").read(), "v2.18 brand init not deterministic: %s/%s" % (kid, fn)
    # plan_direction --project --brief 同步品牌套件（幂等，不重复注入 link）
    pcli = os.path.join(temp_root, "v218_brand_cli")
    r0 = _run([sys.executable, os.path.join(SCRIPTS, "init_project.py"), "--path", pcli, "--profile", "douyin-vertical", "--no-direction"])
    assert r0.returncode == 0 and not os.path.exists(os.path.join(pcli, "brand.css"))
    bcli = os.path.join(temp_root, "v218_brand_cli_brief.json")
    json.dump({"brand_kit": "forest", "topic": "品牌套件 CLI 回归"}, open(bcli, "w", encoding="utf-8"), ensure_ascii=False)
    for _ in range(2):
        rc = _run([sys.executable, os.path.join(SCRIPTS, "plan_direction.py"), "--project", pcli, "--brief", bcli, "--quiet"])
        assert rc.returncode == 0, "v2.18 plan_direction brand sync failed: %s" % (rc.stderr or rc.stdout)[-500:]
    idx = open(os.path.join(pcli, "index.html"), encoding="utf-8").read()
    assert idx.count('href="brand.css"') == 1 and os.path.isfile(os.path.join(pcli, "brand.css"))
    assert json.load(open(os.path.join(pcli, "direction.json"), encoding="utf-8"))["brand"]["id"] == "forest"
    # 未知品牌套件：告警并回退默认，不写 brand.css / 不注入 link
    pbad = os.path.join(temp_root, "v218_brand_bad")
    bbad = os.path.join(temp_root, "v218_brand_bad.json")
    json.dump({"brand_kit": "nope"}, open(bbad, "w", encoding="utf-8"), ensure_ascii=False)
    rbad = _run([sys.executable, os.path.join(SCRIPTS, "init_project.py"), "--path", pbad, "--profile", "douyin-vertical", "--brief", bbad, "--no-direction"])
    assert rbad.returncode == 0 and "未知品牌套件" in rbad.stderr, "v2.18 invalid brand kit warning missing: %r" % (rbad.stderr[:200])
    assert not os.path.exists(os.path.join(pbad, "brand.css")) and "brand.css" not in open(os.path.join(pbad, "index.html"), encoding="utf-8").read()
    return {"name": "品牌套件 5 套与 brief 可选生效（v2.18）", "status": "PASS"}


def test_bgm_mix_v218(temp_root):
    """v2.18：5 首 BGM 库、build_mix 可选混音、旁白 ducking、-14/-16 LUFS 自动归一与 true-peak 限制。"""
    expected = ["warm-lofi", "clean-tech", "soft-piano", "bright-pop", "calm-ambient"]
    tracks = bl.load_tracks()
    assert [t["id"] for t in tracks] == expected, "v2.18 bgm library list mismatch: %r" % [t.get("id") for t in tracks]
    for t in tracks:
        assert t.get("name") and t.get("mood") and float(t.get("bpm", 0)) > 0 and t.get("progression")
        for k in ("pad_gain", "bass_gain", "pulse_gain", "hat_gain", "kick_gain"):
            assert isinstance(t.get(k), (int, float)), "v2.18 bgm gain missing %s/%s" % (t.get("id"), k)
    txt = bl.track_list_text()
    for tid in expected:
        assert tid in txt
    script = os.path.join(SCRIPTS, "build_mix.py")
    # --list-bgm 只读，不写 cwd
    cwd = os.path.join(temp_root, "v218_bgm_cwd")
    os.makedirs(cwd)
    rl = _run([sys.executable, script, "--list-bgm"], cwd=cwd)
    assert rl.returncode == 0 and all(tid in rl.stdout for tid in expected) and os.listdir(cwd) == []
    # 3 秒临时项目 + 合成旁白/音效
    proj = os.path.join(temp_root, "v218_mixproj")
    r0 = _run([sys.executable, os.path.join(SCRIPTS, "init_project.py"), "--path", proj, "--profile", "douyin-vertical", "--no-direction"])
    assert r0.returncode == 0, "v2.18 mix fixture init failed: %s" % (r0.stderr or r0.stdout)[-400:]
    narr = os.path.join(proj, "audio", "narration.wav")
    sfx = os.path.join(proj, "audio", "sfx_test.wav")
    _write_mix_test_wav(narr, "voice", 3.0)
    _write_mix_test_wav(sfx, "sfx", 3.0)
    base = [sys.executable, script, "--project", proj, "--duration", "3.0"]
    # 1) BGM + 音效 + ducking + -16 LUFS
    out16 = os.path.join(proj, "audio", "mix16.wav")
    rep16 = os.path.join(proj, "audio", "mix16.json")
    r = _run(base + ["--audio", narr, "--sfx", sfx, "--bgm", "warm-lofi", "--lufs", "-16", "--out", out16, "--report", rep16])
    assert r.returncode == 0, "v2.18 mix16 failed: %s" % (r.stderr or r.stdout)[-800:]
    j = json.load(open(rep16, encoding="utf-8"))
    assert j["duration"] == 3.0 and abs(j["out_duration"] - 3.0) <= 0.03 and j["sample_rate"] == 44100 and j["channels"] == 2
    assert j["inputs"] == {"narration": "narration.wav", "sfx": "sfx_test.wav"}
    assert j["bgm"]["track"] == "warm-lofi" and j["bgm"]["ducked"] is True and j["bgm"]["duck_db"] == -9.0
    lo = j["loudness"]
    assert lo["target_lufs"] == -16.0 and lo["true_peak_limit_db"] == -1.0 and lo["pass"] is True, "v2.18 mix16 loudness report: %r" % lo
    assert abs(lo["measured_lufs"] + 16.0) <= 1.0 and lo["measured_true_peak_db"] <= -1.0 + 1e-9, "v2.18 mix16 loudness out of range: %r" % lo
    assert j["out_sha256"] == bmix.sha256_file(out16), "v2.18 mix report sha mismatch"
    with wave.open(out16, "rb") as w:
        assert w.getnchannels() == 2 and w.getsampwidth() == 2 and w.getframerate() == 44100
        assert abs(w.getnframes() - 132300) <= 441, "v2.18 mix16 duration frames: %d" % w.getnframes()
    # 重复运行逐字节确定
    out16b = os.path.join(proj, "audio", "mix16b.wav")
    rep16b = os.path.join(proj, "audio", "mix16b.json")
    r = _run(base + ["--audio", narr, "--sfx", sfx, "--bgm", "warm-lofi", "--lufs", "-16", "--out", out16b, "--report", rep16b])
    assert r.returncode == 0, "v2.18 mix16 repeat failed"
    assert open(out16, "rb").read() == open(out16b, "rb").read(), "v2.18 mix output not deterministic"
    assert json.load(open(rep16, encoding="utf-8")) == json.load(open(rep16b, encoding="utf-8")), "v2.18 mix report not deterministic"
    # 2) -14 LUFS + 另一首 BGM + 关闭 ducking
    out14 = os.path.join(proj, "audio", "mix14.wav")
    rep14 = os.path.join(proj, "audio", "mix14.json")
    r = _run(base + ["--audio", narr, "--bgm", "clean-tech", "--lufs", "-14", "--no-duck", "--out", out14, "--report", rep14])
    assert r.returncode == 0, "v2.18 mix14 failed: %s" % (r.stderr or r.stdout)[-800:]
    j14 = json.load(open(rep14, encoding="utf-8"))
    assert j14["bgm"]["track"] == "clean-tech" and j14["bgm"]["ducked"] is False and j14["bgm"]["duck_db"] == 0.0
    lo14 = j14["loudness"]
    assert lo14["target_lufs"] == -14.0 and lo14["pass"] is True and abs(lo14["measured_lufs"] + 14.0) <= 1.0 and lo14["measured_true_peak_db"] <= -1.0 + 1e-9, "v2.18 mix14 loudness: %r" % lo14
    # 3) BGM 可关闭（默认无 BGM），仅旁白仍可归一
    outn = os.path.join(proj, "audio", "mix_nobgm.wav")
    repn = os.path.join(proj, "audio", "mix_nobgm.json")
    r = _run(base + ["--audio", narr, "--bgm", "none", "--lufs", "-16", "--out", outn, "--report", repn])
    assert r.returncode == 0, "v2.18 mix no-bgm failed: %s" % (r.stderr or r.stdout)[-800:]
    jn = json.load(open(repn, encoding="utf-8"))
    assert jn["bgm"]["track"] == "" and jn["bgm"]["name"] == "" and jn["bgm"]["gain_db"] is None and jn["bgm"]["ducked"] is False and jn["loudness"]["pass"] is True
    # 4) true-peak 限制生效：低平均响度 + 高尖峰素材，目标 -16 无法在 TP<=-1 下达成 → 报告 pass=false 且 TP 被压到 -1 附近
    spike = os.path.join(proj, "audio", "spike.wav")
    with wave.open(spike, "wb") as w:
        w.setnchannels(1); w.setsampwidth(2); w.setframerate(44100)
        buf = bytearray()
        for i in range(132300):
            t = i / 44100.0
            v = 0.01 * math.sin(2 * math.pi * 220 * t)
            if i % 11025 < 110:
                v = 0.99 * math.sin(2 * math.pi * 1000 * t)
            buf += struct.pack("<h", int(max(-1.0, min(1.0, v)) * 32767))
        w.writeframes(buf)
    outsp = os.path.join(proj, "audio", "mix_spike.wav")
    repsp = os.path.join(proj, "audio", "mix_spike.json")
    rs = _run(base + ["--audio", spike, "--bgm", "none", "--lufs", "-16", "--out", outsp, "--report", repsp])
    assert rs.returncode != 0 and "验收未通过" in (rs.stderr + rs.stdout), "v2.18 spike mix should fail loudness gate under TP limit"
    js = json.load(open(repsp, encoding="utf-8"))
    assert js["loudness"]["pass"] is False and js["loudness"]["true_peak_limit_db"] == -1.0
    assert js["loudness"]["measured_true_peak_db"] <= -1.0 + 1e-9, "v2.18 true-peak limiter did not hold: %r" % js["loudness"]
    assert os.path.isfile(outsp) and os.path.getsize(outsp) > 10000
    return {"name": "可选 BGM 混音与响度/true-peak（v2.18）", "status": "PASS"}


SCENE_DEFAULT_SHA_V218 = {
    "data-card": "f3469ff46ab6cdea3e22ff11285a5ff626e217d152abc83c77e49962c82811ef",
    "before-after": "12fe3a031a63a3a832b463c19b014b2890265088e7bc64be94308f4252a1b855",
    "steps": "573361d043da1ff88d4b8ed905f2492a389acbc588b0ec3b6606e194d6b33f34",
    "chart": "9a52916c74a91be5216315917027bf0ea860cda6096bd3cbe7e01d8449d89c46",
    "quote": "ce21645bdd64fb134bb4174866304476297de2da9b9d5d7549373ef5a931fe6b",
    "alert": "90672193977d85d4d60c793ded72d85b45003a67bd747d72899dd70f9c99c355",
    "compare-table": "033dee9f014a8db4bd30ab597feb17a60b1cb6398ae59e57fb168cd3a348a0b8",
    "summary": "454e51cca555c3c57546a167cc2e7e758f1819f11b85118d4b550a41bd910dd5",
}
V219_TPL_CASES = {
    "data-card": (
        {"title": "本周任务复盘", "main_metric": {"label": "按时完成率", "value": "97", "unit": "%", "pill": "比上周 +8%"},
         "metrics": [{"label": "需求交付", "value": "12/12", "val": 1.0}, {"label": "返工项", "value": "1 项", "val": 0.1},
                     {"label": "待办项", "value": "3 项", "val": 0.3}], "foot": "数据来自本周站会"},
        ["本周任务复盘", "按时完成率", 'data-val="97"', "比上周 +8%", "需求交付", "12/12", 'data-val="1.0"', "返工项", "数据来自本周站会"],
        ["体检完成度", "内存占用", "数据来自只读体检"],
    ),
    "before-after": (
        {"title": "清理前后", "before": {"tag": "整理前", "big": 88, "unit": "%", "note": "空间告急"},
         "after": {"tag": "整理后", "big": 32, "unit": "%", "note": "运行顺畅"}, "delta": "释放 56%", "foot": "同一台机器实测"},
        ["清理前后", "整理前", 'data-val="88"', "空间告急", "整理后", 'data-val="32"', "运行顺畅", "释放 56%", "同一台机器实测"],
        ["C 盘爆红", "清爽可用", "前后对比 · 释放空间"],
    ),
    "steps": (
        {"title": "上线四步", "steps": [{"title": "写脚本", "note": "一次跑通"}, {"title": "跑门禁", "note": "零违规"},
                                        {"title": "查哈希", "note": "逐文件核对"}, {"title": "做归档", "note": "留好证据"}], "foot": "每步都有记录"},
        ["上线四步", "写脚本", "一次跑通", "跑门禁", "零违规", "查哈希", "逐文件核对", "做归档", "留好证据", "每步都有记录"],
        ["先做只读体检", "一键清理收尾"],
    ),
    "chart": (
        {"kicker": "一周走势", "title": "周活跃率", "badge": "↑ 上升 10%",
         "bars": [{"label": "周一", "val": 0.50}, {"label": "周二", "val": 0.60}, {"label": "周三", "val": 0.70},
                  {"label": "周四", "val": 0.80}, {"label": "周五", "val": 0.90}], "foot": "数据来自周报"},
        ["一周走势", "周活跃率", "↑ 上升 10%", "周一", "周五", "数据来自周报"],
        ["磁盘占用率", "7月", "趋势图表 · 360 天占用变化"],
    ),
    "quote": (
        {"title": "别急着换工具，\n先把流程跑通。", "by": "—— 团队原则"},
        ["别急着换工具，<br>先把流程跑通。", "—— 团队原则"],
        ["别急着重装系统", "电脑守护管家"],
    ),
    "alert": (
        {"kicker": "上线前提醒", "title": "先别直接发布", "sub": "三个常见坑",
         "items": [{"title": "漏跑回归", "note": "先跑全量"}, {"title": "漏同步宿主", "note": "11 个都要同步"},
                   {"title": "漏记哈希", "note": "改动清单留档"}]},
        ["上线前提醒", "先别直接发布", "三个常见坑", "漏跑回归", "先跑全量", "漏同步宿主", "11 个都要同步", "漏记哈希", "改动清单留档"],
        ["一键加速", "误删个人文件"],
    ),
    "compare-table": (
        {"kicker": "方案对比", "table": {"headers": ["检查项", "手工方式", "本流程"],
                                         "rows": [{"label": "回归验证", "other": "靠记忆", "ours": "一键全量"},
                                                  {"label": "证据留档", "other": "容易丢", "ours": "哈希清单"}]}, "foot": "流程化更稳"},
        ["方案对比", "检查项", "手工方式", "本流程", "回归验证", "靠记忆", "一键全量", "证据留档", "容易丢", "哈希清单", "流程化更稳"],
        ["手工清理", "本技能", "对比表格 · 三种做法"],
    ),
    "summary": (
        {"title": "今日复盘", "summary": {"items": [{"title": "先跑通", "note": "小步验证"}, {"title": "再封板", "note": "证据齐全"},
                                                    {"title": "后同步", "note": "宿主一致"}], "tagline": "稳稳交付每一天"}},
        ["今日复盘", "先跑通", "小步验证", "再封板", "证据齐全", "后同步", "宿主一致", "稳稳交付每一天"],
        ["收尾总结 · 记住三句话", "电脑守护管家"],
    ),
}


def test_scene_template_values_v219(temp_root, run_browser=True):
    """v2.19：brief.scene_template_values 覆盖 8 套模板文案槽位；缺省与 v2.18 逐字节一致；HTML 转义与告警边界。"""
    import hashlib
    bt = json.load(open(os.path.join(ASSETS, "templates", "brief.template.json"), encoding="utf-8"))
    assert "scene_template_values" in bt and isinstance(bt["scene_template_values"], dict), "v2.19 brief template missing scene_template_values"
    tpls = st.template_map()
    projects = {}
    for tid, (vals, needles, absent) in V219_TPL_CASES.items():
        tpl = tpls[tid]
        # 缺省不传：与 v2.18 默认渲染逐字节一致（哈希锁定）
        default_html = st.render_template(tpl)
        assert hashlib.sha256(default_html.encode("utf-8")).hexdigest() == SCENE_DEFAULT_SHA_V218[tid], "v2.19 default render changed: %s" % tid
        assert st.render_template(tpl, values=None) == default_html and st.render_template(tpl, values={}) == default_html
        assert st.resolve_template_values(tpl, None)[0] == tpl and st.resolve_template_values(tpl, {})[0] == tpl
        # 语义槽位覆盖
        out1, warns1 = st.resolve_template_values(tpl, vals)
        out2, warns2 = st.resolve_template_values(tpl, vals)
        assert warns1 == [] and out1 == out2 and warns1 == warns2, "v2.19 slots warn/non-deterministic %s: %r" % (tid, warns1)
        html = st.render_template(tpl, values=vals)
        assert html.count("<div") == html.count("</div>"), "v2.19 slots markup unbalanced: %s" % tid
        for n in needles:
            assert n in html, "v2.19 slot override missing %r for %s" % (n, tid)
        for old in absent:
            assert old not in html, "v2.19 default copy not overridden %r for %s" % (old, tid)
        assert st.render_template(tpl, values=vals) == html, "v2.19 slot render non-deterministic: %s" % tid
        # brief.scene_template_values 端到端 init_project（两次结果逐字节一致）
        brief_p = os.path.join(temp_root, "v219_brief_%s.json" % tid)
        json.dump({"topic": "v2.19 槽位回归", "scene_template": tid, "scene_template_values": vals},
                  open(brief_p, "w", encoding="utf-8"), ensure_ascii=False)
        p1 = os.path.join(temp_root, "v219_slots_%s_a" % tid)
        p2 = os.path.join(temp_root, "v219_slots_%s_b" % tid)
        for p in (p1, p2):
            rr = _run([sys.executable, os.path.join(SCRIPTS, "init_project.py"), "--path", p,
                       "--profile", "douyin-vertical", "--brief", brief_p, "--no-direction"])
            assert rr.returncode == 0, "v2.19 slots init failed %s: %s" % (tid, (rr.stderr or rr.stdout)[-500:])
            assert "scene warn" not in rr.stderr, "v2.19 valid slots warned %s: %r" % (tid, rr.stderr[:300])
        idx1 = open(os.path.join(p1, "index.html"), encoding="utf-8").read()
        assert idx1 == open(os.path.join(p2, "index.html"), encoding="utf-8").read(), "v2.19 slots init not deterministic: %s" % tid
        for n in needles:
            assert n in idx1, "v2.19 init_project missing slot %r for %s" % (n, tid)
        assert 'data-template="%s"' % tid in idx1 and os.path.isfile(os.path.join(p1, "scene.css")) and os.path.isfile(os.path.join(p1, "scene.js"))
        projects[tid] = p1
    # 转义：自定义文案里的 HTML 标签不能注入
    q = st.render_template(tpls["quote"], values={"text": "<b>A&B</b>\n第二行", "by": "x<y"})
    assert "&lt;b&gt;A&amp;B&lt;/b&gt;<br>第二行" in q and "x&lt;y" in q and "<b>A&B</b>" not in q
    # 告警/边界：未知槽位、跨模板槽位、类型错误、截断、0~1 收口、非对象 values
    _, w = st.resolve_template_values(tpls["data-card"], {"main_metric": {"value": "abc"}, "metrics": "bad", "unknown": 1, "foot": 123})
    ws = " | ".join(w)
    assert "未知场景模板槽位: unknown" in ws and "槽位 main_metric.big 需为数字" in ws and "槽位 metrics 需为非空数组" in ws, w
    _, w = st.resolve_template_values(tpls["quote"], {"main_metric": {"value": 1}})
    assert any("槽位 main_metric 不适用于 quote 模板" in x for x in w), w
    _, w = st.resolve_template_values(tpls["chart"], {"bars": [{"label": "a", "val": 1.2}] * 8})
    assert any("超出最大 7 项" in x for x in w) and any("超出 0~1，已收口" in x for x in w), w
    _, w = st.resolve_template_values(tpls["steps"], {"steps": {"kicker": "K", "items": [{"title": "A", "note": "B"}]}})
    assert not w, w
    _, w = st.resolve_template_values(tpls["steps"], {"steps": [{"title": "A", "note": "B"}]})
    assert not w, w
    _, w = st.resolve_template_values(tpls["data-card"], "bad")
    assert any("scene_template_values 需为对象" in x for x in w), w
    # 有 values 但未选模板：告警并保持 starter 原样
    bf = os.path.join(temp_root, "v219_brief_notpl.json")
    json.dump({"scene_template_values": {"kicker": "x"}}, open(bf, "w", encoding="utf-8"), ensure_ascii=False)
    pn = os.path.join(temp_root, "v219_slots_notpl")
    rn = _run([sys.executable, os.path.join(SCRIPTS, "init_project.py"), "--path", pn,
               "--profile", "douyin-vertical", "--brief", bf, "--no-direction"])
    assert rn.returncode == 0 and "未选择场景模板" in rn.stderr, rn.stderr
    for fn in ("index.html", "style.css", "app.js"):
        assert open(os.path.join(pn, fn), "rb").read() == open(os.path.join(ASSETS, "starter", fn), "rb").read()
    # 浏览器：8 套自定义槽位（竖屏）无报错、无溢出、auditLayout 0 违规
    if run_browser:
        from playwright.sync_api import sync_playwright
        with sync_playwright() as pw:
            br = ql.launch(pw)
            try:
                for tid, p in projects.items():
                    prof = json.load(open(os.path.join(p, "profile.json"), encoding="utf-8"))
                    pg = br.new_page(viewport={"width": prof["width"], "height": prof["height"]}, device_scale_factor=1)
                    errs = []
                    pg.on("pageerror", lambda e: errs.append(str(e)))
                    pg.goto("file:///" + os.path.join(p, "index.html").replace("\\", "/"), wait_until="load")
                    pg.wait_for_function("window.TL_READY === true", timeout=20000)
                    assert pg.evaluate("()=>window.__TPL_RUNTIME__ === true"), "v2.19 slots runtime not loaded: %s" % tid
                    info = pg.evaluate("""()=>{
                      window.setTime(2.6);
                      const demo=document.querySelector('.demo'), tpl=document.querySelector('.tpl');
                      const r=demo.getBoundingClientRect(), tr=tpl.getBoundingClientRect();
                      const over=[...tpl.querySelectorAll('*')].filter(el=>{
                        const b=el.getBoundingClientRect(); if(!b.width&&!b.height) return false;
                        return b.left<r.left-1.5 || b.right>r.right+1.5 || b.top<r.top-1.5 || b.bottom>r.bottom+1.5;
                      }).length;
                      const a=window.auditLayout?window.auditLayout().violations.length:-1;
                      return {over, audit:a, sw:tpl.scrollWidth, sh:tpl.scrollHeight, tw:Math.round(tr.width), th:Math.round(tr.height)};
                    }""")
                    assert not errs, "v2.19 slots page error %s: %r" % (tid, errs)
                    assert info["over"] == 0 and info["sw"] <= info["tw"] + 2 and info["sh"] <= info["th"] + 2, "v2.19 slots overflow %s: %r" % (tid, info)
                    assert info["audit"] == 0, "v2.19 slots audit violations %s: %r" % (tid, info)
                    pg.close()
            finally:
                br.close()
    return {"name": "场景模板文案槽位 scene_template_values（v2.19）", "status": "PASS"}


BRAND_CSS_SHA_V218 = {
    "amber": "4dbe0a60b9ed66d2a3689b757b0ec67daac00552ee318e6f8106fe1412d0d5a1",
    "ocean": "f202cea548d8140b1d6311649bb57eeb9ec268f9096ed936acc7b0be93e019f4",
    "berry": "5424e826fac363b5b0a5c5f474da4c7a31fcdcc7a39f5957ee15d5b1f840801e",
    "forest": "5354ad95cb0b20f02f419486068587b462b61bb5edb263373607736c0c5ea895",
    "mono": "84fc9a2ebc9f00fae997e28484ea44eddadcd5968406cf90b852d6e71603cb2b",
}


def test_brand_readability_v219(temp_root):
    """v2.19：5 套品牌对比度/字幕可读性静态检查全 PASS；默认 brand.css 逐字节不变；负例可拦截。"""
    import hashlib
    res = bk.check_all_brand_kits()
    assert res["pass"] is True and res["total"] == 5 and res["passed"] == 5, "v2.19 brand readability summary: %r" % {k: res[k] for k in ("pass", "total", "passed")}
    assert res["thresholds"] == {name: th for name, _, _, th in bk.CONTRAST_RULES}
    assert res["caption_thresholds"] == {"min_weight": bk.CAPTION_MIN_WEIGHT, "min_shadow_alpha": bk.CAPTION_MIN_SHADOW_ALPHA}
    assert bk.CAPTION_MIN_WEIGHT == 600 and bk.CAPTION_MIN_SHADOW_ALPHA == 0.5
    kits = bk.brand_kit_map()
    assert len(bk.CONTRAST_RULES) == 8 and {r[3] for r in bk.CONTRAST_RULES} == {7.0, 4.5}
    for k in res["kits"]:
        assert k["pass"] is True and not k["issues"], "v2.19 brand kit failed: %r" % k["id"]
        assert len(k["contrasts"]) == 8 and all(c["pass"] and c["ratio"] >= c["threshold"] for c in k["contrasts"]), "v2.19 brand contrast: %r" % k
        cap = k["caption"]
        assert cap["weight_pass"] and float(cap["weight"]) >= 600, cap
        assert cap["shadow_pass"] and cap["shadow_alpha"] >= 0.5 and cap["css_text_shadow"] is True, cap
        # 默认 brand.css 输出与配色未改动（v2.18 哈希锁定）
        css = bk.render_brand_css(kits[k["id"]])
        assert hashlib.sha256(css.encode("utf-8")).hexdigest() == BRAND_CSS_SHA_V218[k["id"]], "v2.19 brand.css changed: %s" % k["id"]
        assert "#caption{color:%s;font-weight:%s;text-shadow:%s}" % (kits[k["id"]]["caption"]["color"], kits[k["id"]]["caption"]["weight"], kits[k["id"]]["caption"]["shadow"]) in css
    # CLI：文本与 JSON 均可运行、只读不落文件、5/5 PASS
    script = os.path.join(SCRIPTS, "brand_kits.py")
    cwd = os.path.join(temp_root, "v219_brand_cwd")
    os.makedirs(cwd)
    rt = _run([sys.executable, script, "--check"], cwd=cwd)
    assert rt.returncode == 0 and "BRAND READABILITY CHECK PASS | 5/5 PASS" in rt.stdout and os.listdir(cwd) == [], rt.stdout + rt.stderr
    rj = _run([sys.executable, script, "--check", "--json"], cwd=cwd)
    assert rj.returncode == 0, rj.stderr
    jr = json.loads(rj.stdout)
    assert jr == res, "v2.19 brand CLI json differs from API"
    # 负例：低对比度 / 无阴影 / 低字重必须 FAIL；检查只读不修改入参
    k0 = json.loads(json.dumps(kits["amber"]))
    snap = json.dumps(k0, ensure_ascii=False, sort_keys=True)
    bad = json.loads(json.dumps(k0)); bad["palette"]["ink"] = "#222222"
    r = bk.check_brand_kit(bad); assert not r["pass"] and any("对比度" in x for x in r["issues"]), r
    bad = json.loads(json.dumps(k0)); bad["caption"]["shadow"] = ""
    r = bk.check_brand_kit(bad); assert not r["pass"] and any("阴影" in x for x in r["issues"]), r
    bad = json.loads(json.dumps(k0)); bad["caption"]["weight"] = 400
    r = bk.check_brand_kit(bad); assert not r["pass"] and any("字重" in x for x in r["issues"]), r
    bad = json.loads(json.dumps(k0)); bad["palette"]["bg"] = "not-a-color"
    r = bk.check_brand_kit(bad); assert not r["pass"] and any("颜色非法" in x for x in r["issues"]), r
    assert json.dumps(k0, ensure_ascii=False, sort_keys=True) == snap, "v2.19 check_brand_kit mutated input"
    assert bk.check_brand_kit(k0)["pass"] is True
    return {"name": "品牌套件对比度与可读性静态检查（v2.19）", "status": "PASS"}


def test_qa_final_mix_report_v219(temp_root):
    """v2.19：qa_final 显式 --mix-report 校验 loudness.pass / true-peak 上限 / duration ±0.2s；不传时与 v2.18 一致。"""
    dur = 1.2
    good = {"duration": 1.2, "out_duration": 1.21,
            "loudness": {"target_lufs": -16.0, "true_peak_limit_db": -1.0, "measured_lufs": -15.95,
                         "measured_true_peak_db": -3.2, "measured_lra": 1.0, "pass": True}}
    # 1) 纯函数口径与边界
    s, v = qf.evaluate_mix_report(good, dur, "r.json")
    assert s["pass"] is True and not v and s["path"] == "r.json" and s["checks"]["loudness_pass"]["pass"] is True
    assert s["checks"]["true_peak"]["pass"] is True and s["checks"]["duration"]["pass"] is True
    assert set(["path", "pass", "violations", "checks"]) <= set(s) and set(["loudness_pass", "true_peak", "duration"]) <= set(s["checks"])
    cases = [
        ("loudness_false", lambda r: r["loudness"].__setitem__("pass", False), "mix_loudness_fail"),
        ("tp_exceed", lambda r: r["loudness"].__setitem__("measured_true_peak_db", -0.90), "mix_true_peak_exceeded"),
        ("tp_missing", lambda r: r["loudness"].pop("measured_true_peak_db"), "mix_true_peak_missing"),
        ("limit_missing", lambda r: r["loudness"].pop("true_peak_limit_db"), "mix_true_peak_limit_missing"),
        ("duration_mismatch", lambda r: r.__setitem__("duration", 1.41), "mix_duration_mismatch"),
        ("out_duration_mismatch", lambda r: r.__setitem__("out_duration", 0.95), "mix_duration_mismatch"),
        ("duration_missing", lambda r: r.pop("duration"), "mix_duration_missing"),
        ("duration_invalid", lambda r: r.__setitem__("duration", "1.2"), "mix_duration_missing"),
    ]
    for name, mutate, expect in cases:
        rep = json.loads(json.dumps(good)); mutate(rep)
        s, v = qf.evaluate_mix_report(rep, dur)
        assert s["pass"] is False and any(x["type"] == expect for x in v), "v2.19 mix unit %s: %r" % (name, v)
    for name, rep in [
        ("tp_at_limit", {**good, "loudness": {**good["loudness"], "measured_true_peak_db": -1.0}}),
        ("duration_upper_edge", {**good, "duration": 1.4, "out_duration": 1.4}),
        ("duration_lower_edge", {**good, "duration": 1.0, "out_duration": 1.0}),
    ]:
        s, v = qf.evaluate_mix_report(rep, dur)
        assert s["pass"] is True and not v, "v2.19 mix unit %s should pass: %r" % (name, v)
    s, v = qf.evaluate_mix_report("bad", dur)
    assert s["pass"] is False and v[0]["type"] == "mix_report_invalid"
    # 2) qa_final CLI 端到端：最小临时项目 + 1.2s 小视频
    ff = qf.find_bin("ffmpeg")
    assert ff, "v2.19 qa_final mix test requires ffmpeg"
    proj = os.path.join(temp_root, "v219_qa_proj")
    os.makedirs(proj)
    json.dump({"width": 320, "height": 180, "fps": 30, "label": "v2.19-qa-probe"}, open(os.path.join(proj, "profile.json"), "w", encoding="utf-8"))
    json.dump({"total": dur}, open(os.path.join(proj, "timeline.json"), "w", encoding="utf-8"))
    video = os.path.join(temp_root, "v219_qa_tiny.mp4")
    rr = _run([ff, "-y", "-hide_banner", "-loglevel", "error", "-f", "lavfi", "-i", "color=c=0x303030:s=320x180:r=30:d=1.2",
               "-f", "lavfi", "-i", "sine=frequency=440:sample_rate=44100:duration=1.2", "-c:v", "libx264", "-pix_fmt", "yuv420p",
               "-preset", "ultrafast", "-movflags", "+faststart", "-c:a", "aac", "-b:a", "64k", "-shortest", video])
    assert rr.returncode == 0, "v2.19 tiny video encode failed: %s" % rr.stderr[-400:]
    os.makedirs(os.path.join(proj, "audio"), exist_ok=True)
    mp = os.path.join(proj, "audio", "mix_report.json")
    json.dump(good, open(mp, "w", encoding="utf-8"))
    qa_out = os.path.join(proj, "qa_final.json")
    qf_script = os.path.join(SCRIPTS, "qa_final.py")

    def run_qa(extra):
        if os.path.exists(qa_out):
            os.remove(qa_out)
        p = _run([sys.executable, qf_script, "--video", video, "--project", proj, "--samples", "2"] + extra)
        rep = json.load(open(qa_out, encoding="utf-8")) if os.path.isfile(qa_out) else None
        return p.returncode, rep, p.stdout + p.stderr, p.stderr

    # 不传 --mix-report：即使项目存在混音报告也不读取，输出键与 v2.18 完全一致
    rc, rep, out, err = run_qa([])
    assert rc == 0 and rep["pass"] is True, out
    assert list(rep.keys()) == ["video", "pass", "violations", "warnings", "spec", "first_frame_mean_luma", "loudness", "contact_sheet"], list(rep.keys())
    assert "mix_report" not in rep and "mix_report" not in out
    # 显式 --mix-report（不带路径）：读 <project>/audio/mix_report.json，PASS
    rc, rep, out, err = run_qa(["--mix-report"])
    assert rc == 0 and rep["pass"] is True and rep["mix_report"]["pass"] is True, out
    assert os.path.normcase(rep["mix_report"]["path"]) == os.path.normcase(mp), rep["mix_report"]["path"]
    assert rep["mix_report"]["checks"]["loudness_pass"]["pass"] and rep["mix_report"]["checks"]["true_peak"]["pass"] and rep["mix_report"]["checks"]["duration"]["pass"]
    # 显式 --mix-report <路径>：读指定报告
    other = os.path.join(temp_root, "v219_other_mix.json")
    json.dump(good, open(other, "w", encoding="utf-8"))
    rc, rep, out, err = run_qa(["--mix-report", other])
    assert rc == 0 and rep["pass"] is True and os.path.normcase(rep["mix_report"]["path"]) == os.path.normcase(os.path.abspath(other)), out
    # 负例：任一校验失败 → qa_final 退出 1、pass=false、违规类型明确
    for name, mutate, expect in [
        ("loudness_fail", lambda r: r["loudness"].__setitem__("pass", False), "mix_loudness_fail"),
        ("tp_exceed", lambda r: r["loudness"].__setitem__("measured_true_peak_db", 0.5), "mix_true_peak_exceeded"),
        ("duration_mismatch", lambda r: r.__setitem__("out_duration", 0.95), "mix_duration_mismatch"),
    ]:
        bad = json.loads(json.dumps(good)); mutate(bad)
        json.dump(bad, open(mp, "w", encoding="utf-8"))
        rc, rep, out, err = run_qa(["--mix-report"])
        assert rc == 1 and rep["pass"] is False and rep["mix_report"]["pass"] is False, (name, out)
        assert any(x["type"] == expect for x in rep["violations"]), (name, rep["violations"])
    os.remove(mp)
    rc, rep, out, err = run_qa(["--mix-report"])
    assert rc == 1 and rep["pass"] is False and any(x["type"] == "mix_report_missing" for x in rep["violations"]), out
    # 无效 JSON 报告也拒绝
    open(mp, "w", encoding="utf-8").write("{bad json")
    rc, rep, out, err = run_qa(["--mix-report"])
    assert rc == 1 and rep["pass"] is False and any(x["type"] == "mix_report_invalid" for x in rep["violations"]), out
    return {"name": "qa_final 可选混音报告校验 --mix-report（v2.19）", "status": "PASS"}
