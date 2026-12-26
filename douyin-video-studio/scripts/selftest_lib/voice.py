# -*- coding: utf-8 -*-
"""情感旁白与声学自检检查。"""
from .common import *  # noqa: F401,F403
from .common import _run

V222_PRESET_IDS = ["question-hook", "pain-low", "data-steady", "turn-bright", "warm-close"]
V222_PRESET_NAMES = ["疑问钩子", "痛点压低", "数据笃定", "转折轻快", "温暖收尾"]


def _v222_timeline():
    return {
        "meta": {"title": "v2.22 voice test", "keep": "unchanged"},
        "total": 20.0,
        "cues": {
            "N01": {"id": "N01", "start": 0.4, "end": 3.6, "text": "一开机就卡？先别急。", "highlight": "卡"},
            "N02": {"id": "N02", "start": 4.0, "end": 7.0, "text": "C 盘又红了，真的烦。", "highlight": "红"},
            "N03": {"id": "N03", "start": 7.4, "end": 10.6, "text": "清理后多出 12GB 空间。", "highlight": "12GB"},
            "N04": {"id": "N04", "start": 11.0, "end": 14.0, "text": "不过打开软件反而更快了。", "highlight": "反而"},
            "N05": {"id": "N05", "start": 14.4, "end": 17.8, "text": "照这三步做，少走弯路。", "highlight": "少走弯路"},
        },
    }


def _v222_make_voice_clip(path, dur=0.6, f0a=200.0, f0b=320.0, lead=0.12, tail=0.12, gap_s=0.0, amp=0.35):
    """合成 44.1k 立体声 16-bit 探测片段（前后带静音 + 可选句内静音），口径与 v2.21 试听素材无关。"""
    sr = 44100
    os.makedirs(os.path.dirname(path), exist_ok=True)
    lead_f = int(round(lead * sr))
    dur_f = int(round(dur * sr))
    tail_f = int(round(tail * sr))
    total_f = lead_f + dur_f + tail_f
    vals = array.array("h", [0]) * (total_f * 2)
    g0 = int(round(dur * 0.42 * sr))
    g1 = g0 + int(round(gap_s * sr))
    for i in range(dur_f):
        if gap_s > 0 and g0 <= i < g1:
            continue
        t = i / float(sr)
        phase = 2.0 * math.pi * (f0a * t + (f0b - f0a) * t * t / (2.0 * dur))
        val = amp * math.sin(phase) + 0.25 * amp * math.sin(2.0 * phase)
        v = int(round(max(-1.0, min(1.0, val)) * 32767))
        idx = (lead_f + i) * 2
        vals[idx] = v
        vals[idx + 1] = v
    with wave.open(path, "wb") as w:
        w.setnchannels(2)
        w.setsampwidth(2)
        w.setframerate(sr)
        w.writeframes(vals.tobytes())


def _v222_prepare_build_project(temp_root, name):
    proj = os.path.join(temp_root, name)
    os.makedirs(os.path.join(proj, "audio", "voice_clips"))
    tl = _v222_timeline()
    tl_path = os.path.join(proj, "timeline.json")
    json.dump(tl, open(tl_path, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    spec_path = os.path.join(proj, "narration_spec.json")
    spec = ve.generate_spec(tl, clips_dir="audio/voice_clips")
    json.dump(spec, open(spec_path, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    for idx, c in enumerate(spec["cues"]):
        _v222_make_voice_clip(os.path.join(proj, "audio", "voice_clips", c["clip"]),
                              f0a=190.0 + 15.0 * idx, f0b=300.0 + 15.0 * idx,
                              gap_s=0.18 if c["id"] == "N02" else 0.0)
    r = _run([sys.executable, os.path.join(SCRIPTS, "build_voice.py"),
              "--project", proj, "--emotion-spec", spec_path])
    assert r.returncode == 0, "v2.22 build_voice failed: %s" % (r.stderr or r.stdout)[-500:]
    return proj, tl_path, spec_path


def test_voice_emotion_spec_v222(temp_root):
    """v2.22：5 类情感预设齐全、自动选预设/显式覆盖/确定性、CLI 规格输出与 Markdown 无绝对路径。"""
    presets = ve.load_presets()
    assert len(presets) == 5 and [p["id"] for p in presets] == V222_PRESET_IDS, "v2.22 presets ids: %r" % [p["id"] for p in presets]
    assert [p["name"] for p in presets] == V222_PRESET_NAMES
    need = {"id", "name", "role", "desc", "emotion", "rate", "pitch_st", "volume_db",
            "pause_after_ms", "intra_pause_ms", "pause_note", "keywords"}
    for p in presets:
        assert need <= set(p), "v2.22 preset missing fields: %r" % (p.get("id"))
        assert isinstance(p["rate"], (int, float)) and 0.5 <= p["rate"] <= 1.5, p
        assert isinstance(p["pitch_st"], (int, float)) and -1.0 <= p["pitch_st"] <= 1.0, p
        assert isinstance(p["volume_db"], (int, float)) and -6.0 <= p["volume_db"] <= 6.0, p
        assert isinstance(p["pause_after_ms"], int) and 100 <= p["pause_after_ms"] <= 2000, p
        assert isinstance(p["intra_pause_ms"], int) and 0 <= p["intra_pause_ms"] <= 1000, p
        assert isinstance(p["keywords"], list) and p["keywords"], p
    for pid, name in zip(V222_PRESET_IDS, V222_PRESET_NAMES):
        assert ve.resolve_preset_id(pid) == pid and ve.resolve_preset_id(name) == pid, "v2.22 resolve failed: %s" % pid
    assert ve.resolve_preset_id("auto") is None and ve.resolve_preset_id("") is None and ve.resolve_preset_id("不存在") is None
    assert ve.format_pitch(0.1) == "+0.10st" and ve.format_pitch(-0.15) == "-0.15st"

    tl = _v222_timeline()
    snap = json.dumps(tl, ensure_ascii=False, sort_keys=True)
    spec = ve.generate_spec(tl, clips_dir="audio/voice_clips")
    assert json.dumps(tl, ensure_ascii=False, sort_keys=True) == snap, "v2.22 generate_spec mutated timeline"
    assert ve.generate_spec(tl, clips_dir="audio/voice_clips") == spec, "v2.22 generate_spec not deterministic"
    assert spec["version"] == "2.22" and spec["timeline"] == "timeline.json" and spec["clips_dir"] == "audio/voice_clips"
    assert spec["gap_policy"] == "per_cue_pause_after_ms" and spec["lead_in_ms"] == 250 and spec["tail_ms"] == 550
    assert [c["id"] for c in spec["cues"]] == ["N01", "N02", "N03", "N04", "N05"]
    assert [c["preset"] for c in spec["cues"]] == V222_PRESET_IDS, "v2.22 auto presets: %r" % [c["preset"] for c in spec["cues"]]
    assert all(c["rate"] > 0 and c["pitch"].endswith("st") and c["pause_after_ms"] > 0 and c["clip"] == c["id"] + ".wav" for c in spec["cues"])
    assert spec["cues"][0]["rate"] < 1.0 and spec["cues"][1]["pitch_st"] < 0 and spec["cues"][3]["rate"] > 1.0 and spec["cues"][4]["rate"] < 1.0
    txt = json.dumps(spec, ensure_ascii=False)
    assert re.search(r"[A-Za-z]:[\\/]", txt) is None and temp_root not in txt

    # 显式 cue 预设 > CLI --preset > 自动启发；未知显式预设告警并回退，未知 CLI 预设报错
    tl2 = copy.deepcopy(tl)
    tl2["cues"]["N03"]["emotion_preset"] = "turn-bright"
    tl2["cues"]["N04"]["voice_preset"] = "疑问钩子"
    sp2 = ve.generate_spec(tl2, preset_override="pain-low")
    pm = {c["id"]: c["preset"] for c in sp2["cues"]}
    assert pm["N03"] == "turn-bright" and pm["N04"] == "question-hook", pm
    assert pm["N01"] == "pain-low" and pm["N02"] == "pain-low" and pm["N05"] == "pain-low", pm
    tl3 = copy.deepcopy(tl)
    tl3["cues"]["N01"]["emotion_preset"] = "bogus"
    warns = []
    sp3 = ve.generate_spec(tl3, warnings_out=warns)
    assert warns and "未知情感预设" in warns[0] and sp3["cues"][0]["preset"] == "question-hook" and "warnings" in sp3, (warns, sp3.get("warnings"))
    try:
        ve.generate_spec(tl, preset_override="bogus")
        raise AssertionError("v2.22 unknown override should fail")
    except ValueError as e:
        assert "未知情感预设" in str(e)

    script = os.path.join(SCRIPTS, "voice_emotion.py")
    cwd = os.path.join(temp_root, "v222_spec_cwd")
    os.makedirs(cwd)
    rl = _run([sys.executable, script, "--list-presets", "--json"], cwd=cwd)
    assert rl.returncode == 0, rl.stderr
    jl = json.loads(rl.stdout)
    assert jl == {"version": "2.22", "total": 5, "presets": presets}, "v2.22 presets CLI JSON mismatch"
    assert os.listdir(cwd) == [], "v2.22 --list-presets wrote cwd"

    tl_path = os.path.join(temp_root, "v222_spec", "timeline.json")
    os.makedirs(os.path.dirname(tl_path))
    json.dump(tl, open(tl_path, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    spec_path = os.path.join(temp_root, "v222_spec", "narration_spec.json")
    md_path = os.path.join(temp_root, "v222_spec", "narration_spec.md")
    rs = _run([sys.executable, script, "--timeline", tl_path, "--out", spec_path, "--md", md_path], cwd=cwd)
    assert rs.returncode == 0 and "VOICE SPEC cues=5" in rs.stdout, rs.stdout + rs.stderr
    assert os.listdir(cwd) == [], "v2.22 spec CLI wrote cwd"
    cli_spec = json.load(open(spec_path, encoding="utf-8"))
    assert cli_spec == spec, "v2.22 CLI spec differs from API"
    assert json.load(open(tl_path, encoding="utf-8")) == tl, "v2.22 spec CLI mutated timeline"
    md_txt = open(md_path, encoding="utf-8").read()
    assert all(n in md_txt for n in V222_PRESET_NAMES) and "rate" in md_txt and "volume" in md_txt and "句后 pause" in md_txt
    for blob in (json.dumps(cli_spec, ensure_ascii=False), md_txt):
        assert temp_root not in blob and re.search(r"[A-Za-z]:[\\/]", blob) is None, "v2.22 absolute path leaked"
    spec_path2 = os.path.join(temp_root, "v222_spec", "forced.json")
    md_path2 = os.path.join(temp_root, "v222_spec", "forced.md")
    rf = _run([sys.executable, script, "--timeline", tl_path, "--out", spec_path2, "--md", md_path2,
               "--preset", "痛点压低", "--gap-ms", "400", "--lead-in-ms", "120", "--tail-ms", "300"], cwd=cwd)
    assert rf.returncode == 0, rf.stderr
    forced = json.load(open(spec_path2, encoding="utf-8"))
    assert all(c["preset"] == "pain-low" and c["preset_name"] == "痛点压低" and c["pause_after_ms"] == 400 for c in forced["cues"])
    assert forced["gap_policy"] == "fixed_gap_ms" and forced["gap_ms"] == 400 and forced["lead_in_ms"] == 120 and forced["tail_ms"] == 300
    assert "fixed_gap_ms" in open(md_path2, encoding="utf-8").read()
    rb = _run([sys.executable, script, "--timeline", tl_path, "--preset", "bogus"], cwd=cwd)
    assert rb.returncode == 1 and "未知情感预设" in rb.stderr, rb.stderr
    return {"name": "情绪预设与旁白规格生成（v2.22）", "status": "PASS"}


def test_build_voice_v222(temp_root):
    """v2.22：显式 --emotion-spec 装配才启用；裁静音/增益/时间轴回写/timeline.js 同步/确定性/固定留白/缺片段原子失败。"""
    proj, tl_path, spec_path = _v222_prepare_build_project(temp_root, "v222_build_proj")
    report_path = os.path.join(proj, "audio", "voice_report.json")
    wav_path = os.path.join(proj, "audio", "narration.wav")
    js_path = os.path.join(proj, "timeline.js")
    rep = json.load(open(report_path, encoding="utf-8"))
    tlb = json.load(open(tl_path, encoding="utf-8"))
    assert rep["version"] == "2.22" and rep["sample_rate"] == 44100 and rep["channels"] == 2
    assert rep["gap_policy"] == "per_cue_pause_after_ms" and rep["lead_in_ms"] == 250 and rep["tail_ms"] == 550
    assert rep["timeline"] == "timeline.json" and rep["narration"] == "audio/narration.wav"
    assert len(rep["cues"]) == 5 and [r["id"] for r in rep["cues"]] == ["N01", "N02", "N03", "N04", "N05"]
    assert tlb["meta"] == _v222_timeline()["meta"], "v2.22 timeline meta changed"
    for cid, src in _v222_timeline()["cues"].items():
        assert tlb["cues"][cid]["text"] == src["text"] and tlb["cues"][cid]["highlight"] == src["highlight"], "v2.22 cue fields lost: %s" % cid
    pauses = {"N01": 480, "N02": 500, "N03": 480, "N04": 460, "N05": 540}
    prev_end = None
    prev_gap = 0
    for row in rep["cues"]:
        cue = tlb["cues"][row["id"]]
        assert cue["start"] == row["start"] and cue["end"] == row["end"], "v2.22 timeline/report mismatch: %r" % row["id"]
        assert abs((cue["end"] - cue["start"]) - row["out_duration_s"]) <= 0.011, "v2.22 cue duration drift: %r" % row
        assert 0 < row["out_duration_s"] < row["raw_duration_s"], "v2.22 trim failed: %r" % row
        assert row["trim_lead_s"] > 0 and row["trim_tail_s"] > 0 and row["peak_after"] <= 0.971, row
        assert row["pause_after_ms"] == pauses[row["id"]] and row["clip"] == row["id"] + ".wav", row
        if prev_end is not None:
            actual_gap = cue["start"] - prev_end
            assert abs(actual_gap - prev_gap / 1000.0) <= 0.011, "v2.22 gap mismatch: %s %.3f vs %.3f" % (row["id"], actual_gap, prev_gap / 1000.0)
        prev_end = cue["end"]
        prev_gap = row["pause_after_ms"]
    assert rep["cues"][0]["start"] == 0.25, "v2.22 lead-in mismatch: %r" % rep["cues"][0]
    assert tlb["total"] == round(round(rep["cues"][-1]["end"] + 0.55, 2), 2) == rep["total_s"]
    assert open(js_path, encoding="utf-8").read() == "window.TIMELINE = %s;\n" % json.dumps(tlb, ensure_ascii=False), "v2.22 timeline.js not synced"
    with wave.open(wav_path, "rb") as w:
        assert (w.getnchannels(), w.getsampwidth(), w.getframerate()) == (2, 2, 44100)
        assert w.getnframes() == int(round(rep["total_s"] * 44100)), "v2.22 wav length mismatch"
    assert 0.1 < rep["peak"] <= 0.99, rep["peak"]
    report_txt = open(report_path, encoding="utf-8").read()
    assert temp_root not in report_txt and re.search(r"[A-Za-z]:[\\/]", report_txt) is None, "v2.22 report leaked absolute path"

    # 同项目再跑一次：timeline / timeline.js / narration.wav / report 全部逐字节一致
    snap = {p: open(p, "rb").read() for p in (tl_path, js_path, wav_path, report_path)}
    r2 = _run([sys.executable, os.path.join(SCRIPTS, "build_voice.py"), "--project", proj, "--emotion-spec", spec_path])
    assert r2.returncode == 0, r2.stderr
    for p, blob in snap.items():
        assert open(p, "rb").read() == blob, "v2.22 build_voice non-deterministic: %s" % os.path.basename(p)

    # 固定留白 + 自定义起止：覆盖逐句 pause_after_ms 并同步回写
    proj2 = os.path.join(temp_root, "v222_build_fixed")
    shutil.copytree(proj, proj2)
    spec2 = os.path.join(proj2, "narration_spec.json")
    r3 = _run([sys.executable, os.path.join(SCRIPTS, "build_voice.py"), "--project", proj2,
               "--emotion-spec", spec2, "--gap-ms", "400", "--lead-in-ms", "100", "--tail-ms", "200"])
    assert r3.returncode == 0 and "gap_policy=fixed_gap_ms" in r3.stdout, r3.stdout + r3.stderr
    rep_f = json.load(open(os.path.join(proj2, "audio", "voice_report.json"), encoding="utf-8"))
    tlf = json.load(open(os.path.join(proj2, "timeline.json"), encoding="utf-8"))
    assert rep_f["gap_policy"] == "fixed_gap_ms" and rep_f["lead_in_ms"] == 100 and rep_f["tail_ms"] == 200
    assert all(row["pause_after_ms"] == 400 for row in rep_f["cues"])
    assert rep_f["cues"][0]["start"] == 0.1 and abs(tlf["total"] - round(rep_f["cues"][-1]["end"] + 0.2, 2)) < 0.011
    assert open(os.path.join(proj2, "timeline.js"), encoding="utf-8").read() == "window.TIMELINE = %s;\n" % json.dumps(tlf, ensure_ascii=False)

    # 缺片段：先校验后落盘，不破坏既有 timeline / 音频 / 报告
    proj3 = os.path.join(temp_root, "v222_build_missing")
    shutil.copytree(proj, proj3)
    os.remove(os.path.join(proj3, "audio", "voice_clips", "N03.wav"))
    keep = {p: open(os.path.join(proj3, p), "rb").read() for p in ("timeline.json", "timeline.js", "audio/narration.wav", "audio/voice_report.json")}
    r4 = _run([sys.executable, os.path.join(SCRIPTS, "build_voice.py"), "--project", proj3,
               "--emotion-spec", os.path.join(proj3, "narration_spec.json"),
               "--out", os.path.join(proj3, "audio", "new_narration.wav"),
               "--report", os.path.join(proj3, "audio", "new_report.json")])
    assert r4.returncode == 1 and "缺少旁白片段" in r4.stderr, r4.stdout + r4.stderr
    for p, blob in keep.items():
        assert open(os.path.join(proj3, p), "rb").read() == blob, "v2.22 failed build overwrote %s" % p
    assert not os.path.exists(os.path.join(proj3, "audio", "new_narration.wav"))
    assert not os.path.exists(os.path.join(proj3, "audio", "new_report.json"))
    # 显式开关：不传 --emotion-spec 时 argparse 拒绝；默认链路无需调用本脚本
    r5 = _run([sys.executable, os.path.join(SCRIPTS, "build_voice.py"), "--project", proj])
    assert r5.returncode == 2 and "--emotion-spec" in (r5.stderr + r5.stdout), r5.stderr
    return {"name": "旁白装配与时间轴同步（v2.22）", "status": "PASS"}


def test_voice_acoustic_v222(temp_root):
    """v2.22：声学自检逐句 F0/语速/停顿/RMS、对照摘要与门禁、JSON/MD 同源、无绝对路径、只读不改输入。"""
    proj, tl_path, spec_path = _v222_prepare_build_project(temp_root, "v222_acoustic_proj")
    script = os.path.join(SCRIPTS, "voice_emotion.py")
    wav_path = os.path.join(proj, "audio", "narration.wav")
    out_json = os.path.join(proj, "audio", "acoustic_report.json")
    out_md = os.path.join(proj, "audio", "acoustic_report.md")
    before = {p: open(p, "rb").read() for p in (tl_path, spec_path, wav_path)}
    r = _run([sys.executable, script, "--check", "--audio", wav_path, "--timeline", tl_path,
              "--spec", spec_path, "--out", out_json, "--md", out_md, "--json"])
    assert r.returncode == 0, r.stderr
    rep = json.loads(r.stdout)
    assert rep == json.load(open(out_json, encoding="utf-8")), "v2.22 acoustic stdout/JSON differ"
    for p, blob in before.items():
        assert open(p, "rb").read() == blob, "v2.22 acoustic check mutated %s" % os.path.basename(p)
    assert rep["version"] == "2.22" and rep["audio"] == "narration.wav"
    assert {"version", "method", "audio", "duration_s", "cues", "inter_cue_pauses", "summary"} <= set(rep)
    assert rep["method"]["f0"] and {"f0", "pause", "rms", "rate"} <= set(rep["method"])
    assert len(rep["cues"]) == 5 and rep["inter_cue_pauses"]["count"] == 4
    spec = json.load(open(spec_path, encoding="utf-8"))
    for row, sc in zip(rep["cues"], spec["cues"]):
        assert row["id"] == sc["id"] and row["plan"]["preset"] == sc["preset"] and row["plan"]["pause_after_ms"] == sc["pause_after_ms"]
        assert row["f0_frames"] > 10 and row["f0_std_hz"] > 0 and row["f0_median_hz"] > 75 and row["chars_per_s"] > 0, row
        assert "rate" in row["plan"] and "pitch" in row["plan"] and "volume_db" in row["plan"]
    n02 = [c for c in rep["cues"] if c["id"] == "N02"][0]
    assert n02["internal_pause_count"] >= 1 and any(p >= 0.14 for p in n02["internal_pauses_s"]), "v2.22 internal pause missed: %r" % n02
    s = rep["summary"]
    assert s["f0_std_hz_mean"] > 0 and s["rms_db_std_mean"] > 0 and s["chars_per_s_mean"] > 0
    actual_gaps = [round(rep["cues"][i + 1]["start"] - rep["cues"][i]["end"], 2) for i in range(4)]
    assert rep["inter_cue_pauses"]["list_s"] == actual_gaps, (rep["inter_cue_pauses"], actual_gaps)
    assert abs(s["inter_cue_pause_s_mean"] - round(sum(actual_gaps) / 4.0, 2)) <= 0.01 and s["inter_cue_pause_s_mean"] > 0.4
    jtxt = open(out_json, encoding="utf-8").read()
    mtxt = open(out_md, encoding="utf-8").read()
    assert "对照摘要" not in mtxt and "逐句指标" in mtxt and "情绪起伏门禁" not in mtxt
    for blob in (jtxt, mtxt, r.stdout):
        assert temp_root not in blob and re.search(r"[A-Za-z]:[\\/]", blob) is None, "v2.22 acoustic output leaked absolute path"

    # 正例对照：参考摘要 F0 标准差低、句间停顿短 → 两项均提高，情绪门禁 PASS
    base = {"version": "2.21", "summary": {
        "duration_s": 10.0, "f0_std_hz_mean": 20.0, "f0_median_hz_mean": 220.0, "f0_std_st_mean": 1.5,
        "f0_range_st_mean": 4.0, "chars_per_s_mean": 5.0, "rms_db_std_mean": 0.5, "rms_db_range_mean": 0.2,
        "intra_pause_total_s_mean": 0.0, "intra_pause_count_mean": 0.0, "inter_cue_pause_s_mean": 0.15}}
    base_path = os.path.join(proj, "audio", "baseline_summary.json")
    json.dump(base, open(base_path, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    out2 = os.path.join(proj, "audio", "acoustic_compare.json")
    md2 = os.path.join(proj, "audio", "acoustic_compare.md")
    r2 = _run([sys.executable, script, "--check", "--audio", wav_path, "--timeline", tl_path,
               "--spec", spec_path, "--compare", base_path, "--out", out2, "--md", md2, "--json"])
    assert r2.returncode == 0, r2.stderr
    rep2 = json.loads(r2.stdout)
    comp = rep2["comparison"]
    assert comp["baseline_source"] == "baseline_summary.json" and len(comp["metrics"]) == 7
    keys = [m["metric"] for m in comp["metrics"]]
    assert keys == ["f0_std_hz_mean", "f0_std_st_mean", "f0_range_st_mean", "chars_per_s_mean",
                    "rms_db_std_mean", "intra_pause_total_s_mean", "inter_cue_pause_s_mean"], keys
    m0 = comp["metrics"][0]
    assert m0["baseline"] == 20.0 and m0["current"] == s["f0_std_hz_mean"] and m0["improved"] is True
    assert m0["delta"] == round(m0["current"] - 20.0, 2)
    assert m0["delta_pct"] == round((m0["current"] - 20.0) / 20.0 * 100.0, 1) and m0["delta_pct"] > 0
    mg = comp["metrics"][6]
    assert mg["metric"] == "inter_cue_pause_s_mean" and mg["improved"] is True and mg["delta_pct"] > 0
    assert comp["emotion_gate"] == {"f0_std_hz_higher": True, "inter_cue_pause_higher": True, "pass": True}, comp["emotion_gate"]
    mtxt2 = open(md2, encoding="utf-8").read()
    assert "对照摘要" in mtxt2 and "**PASS**" in mtxt2 and "变化%" in mtxt2 and "F0 标准差（Hz）" in mtxt2
    assert temp_root not in mtxt2 and temp_root not in open(out2, encoding="utf-8").read()

    # 负例对照：参考摘要 F0 波动与停顿更高 → 门禁 FAIL
    bad = json.loads(json.dumps(base, ensure_ascii=False))
    bad["summary"]["f0_std_hz_mean"] = 9999.0
    bad["summary"]["inter_cue_pause_s_mean"] = 9.0
    bad_path = os.path.join(proj, "audio", "baseline_flat.json")
    json.dump(bad, open(bad_path, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    md3 = os.path.join(proj, "audio", "acoustic_compare_fail.md")
    r3 = _run([sys.executable, script, "--check", "--audio", wav_path, "--timeline", tl_path,
               "--compare", bad_path, "--md", md3, "--json"])
    assert r3.returncode == 0, r3.stderr
    rep3 = json.loads(r3.stdout)
    gate3 = rep3["comparison"]["emotion_gate"]
    assert gate3["f0_std_hz_higher"] is False and gate3["inter_cue_pause_higher"] is False and gate3["pass"] is False, gate3
    assert "**FAIL**" in open(md3, encoding="utf-8").read()

    # 文本模式一行摘要 + 缺文件报错
    r4 = _run([sys.executable, script, "--check", "--audio", wav_path, "--timeline", tl_path])
    assert r4.returncode == 0 and "ACOUSTIC CHECK cues=5" in r4.stdout and "F0std=" in r4.stdout and "interPause=" in r4.stdout, r4.stdout + r4.stderr
    r5 = _run([sys.executable, script, "--check", "--audio", os.path.join(proj, "audio", "missing.wav"), "--timeline", tl_path])
    assert r5.returncode == 1 and "音频文件不存在" in r5.stderr, r5.stderr
    return {"name": "声学自检与对照摘要（v2.22）", "status": "PASS"}
