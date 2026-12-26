# -*- coding: utf-8 -*-
"""selftest 命令行入口（--list/--group/--filter/--json/--skip-browser/--keep-temp）。"""
from .common import *  # noqa: F401,F403
from .manifest import CHECK_GROUPS, CHECK_MANIFEST_ITEMS
from .captions import test_captions
from .hooks import test_hook
from .build_core import (test_build_and_safe_zone, test_selftest_cli_options_v212,
                         test_selftest_filter_v214, test_selftest_filter_v215,
                         test_selftest_filter_v216)
from .quality import (test_scene_templates_v218, test_brand_kits_v218, test_bgm_mix_v218,
                      test_scene_template_values_v219, test_brand_readability_v219,
                      test_qa_final_mix_report_v219)
from .voice import (test_voice_emotion_spec_v222, test_build_voice_v222,
                    test_voice_acoustic_v222)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--json", action="store_true")
    ap.add_argument("--skip-browser", action="store_true")
    ap.add_argument("--keep-temp", action="store_true")
    ap.add_argument("--group", choices=CHECK_GROUPS, default="")
    ap.add_argument("--filter", default="", metavar="KEYWORD")
    ap.add_argument("--list", action="store_true", dest="list_checks")
    a = ap.parse_args()
    needle = (a.filter or "").strip()

    def selected_items():
        return [it for it in CHECK_MANIFEST_ITEMS
                if (not a.group or it["group"] == a.group) and name_matches_filter(it["name"], needle)]

    if a.list_checks:
        items = selected_items()
        if a.json:
            print(json.dumps({"skill": "douyin-video-studio", "version": "2.23", "total": len(items), "checks": items}, ensure_ascii=False, indent=1))
        else:
            for it in items:
                print("%s\t%s" % (it["group"], it["name"]))
        return
    checks = []

    def run_checks(items):
        for item in items:
            checks.append(item)

    temp_root = tempfile.mkdtemp(prefix="douyin_video_selftest_")
    try:
        selected = selected_items()
        if not selected:
            raise AssertionError("filter matched 0 checks: %r" % needle)
        sel_names = [it["name"] for it in selected]
        sel_groups = {it["group"] for it in selected}
        if "captions" in sel_groups:
            run_checks(test_captions(filter_text=needle))
        if "hooks" in sel_groups:
            run_checks(test_hook(filter_text=needle))
        if "build" in sel_groups or "safe" in sel_groups:
            project_build_names = ("基础构建 douyin-vertical", "基础构建 douyin-landscape")
            project_safe_names = ("安全区门禁 douyin-vertical", "安全区门禁 douyin-landscape")
            inc_build = any(n in sel_names for n in project_build_names)
            inc_safe = any(n in sel_names for n in project_safe_names)
            if inc_build or inc_safe:
                run_checks(test_build_and_safe_zone(temp_root, run_browser=not a.skip_browser,
                                                    include_build=inc_build, include_safe=inc_safe,
                                                    filter_text=needle))
        if "build" in sel_groups:
            if "自测筛选参数 --list/--group（v2.12）" in sel_names:
                checks.append(test_selftest_cli_options_v212())
            if "自测关键词筛选 --filter（v2.14）" in sel_names:
                checks.append(test_selftest_filter_v214())
            if "自测筛选边界 --filter（v2.15）" in sel_names:
                checks.append(test_selftest_filter_v215())
            if "自测筛选组合与错误口径 --filter（v2.16）" in sel_names:
                checks.append(test_selftest_filter_v216())
            if "场景模板 8 套与默认 starter 兼容（v2.18）" in sel_names:
                checks.append(test_scene_templates_v218(temp_root, run_browser=not a.skip_browser))
            if "品牌套件 5 套与 brief 可选生效（v2.18）" in sel_names:
                checks.append(test_brand_kits_v218(temp_root))
            if "可选 BGM 混音与响度/true-peak（v2.18）" in sel_names:
                checks.append(test_bgm_mix_v218(temp_root))
            if "场景模板文案槽位 scene_template_values（v2.19）" in sel_names:
                checks.append(test_scene_template_values_v219(temp_root, run_browser=not a.skip_browser))
            if "品牌套件对比度与可读性静态检查（v2.19）" in sel_names:
                checks.append(test_brand_readability_v219(temp_root))
            if "qa_final 可选混音报告校验 --mix-report（v2.19）" in sel_names:
                checks.append(test_qa_final_mix_report_v219(temp_root))
            if "情绪预设与旁白规格生成（v2.22）" in sel_names:
                checks.append(test_voice_emotion_spec_v222(temp_root))
            if "旁白装配与时间轴同步（v2.22）" in sel_names:
                checks.append(test_build_voice_v222(temp_root))
            if "声学自检与对照摘要（v2.22）" in sel_names:
                checks.append(test_voice_acoustic_v222(temp_root))
        expected_names = sel_names
        got_names = [c["name"] for c in checks]
        assert got_names == expected_names, "check manifest mismatch: missing=%r extra=%r" % (
            [n for n in expected_names if n not in got_names], [n for n in got_names if n not in expected_names])
    except AssertionError as e:
        checks.append({"name": "selftest", "status": "FAIL", "detail": str(e)})
    except Exception as e:
        checks.append({"name": "selftest", "status": "FAIL", "detail": "%s: %s" % (type(e).__name__, e)})
    finally:
        if a.keep_temp:
            print("TEMP KEPT:", temp_root)
        else:
            shutil.rmtree(temp_root, ignore_errors=True)

    passed = sum(1 for c in checks if c["status"] == "PASS")
    failed = sum(1 for c in checks if c["status"] == "FAIL")
    skipped = sum(1 for c in checks if c["status"] == "SKIP")
    ok = failed == 0 and (passed > 0 or skipped > 0)
    if a.json:
        print(json.dumps({"ok": ok, "skill": "douyin-video-studio", "passed": passed, "failed": failed,
                          "skipped": skipped, "checks": checks}, ensure_ascii=False, indent=1))
    else:
        print("SELFTEST %s | passed=%d failed=%d skipped=%d" % ("PASS" if ok else "FAIL", passed, failed, skipped))
        for c in checks:
            line = "  [%s] %s" % (c["status"], c["name"])
            if c.get("detail"):
                line += " -> " + c["detail"]
            print(line)
    sys.exit(0 if ok else 1)
