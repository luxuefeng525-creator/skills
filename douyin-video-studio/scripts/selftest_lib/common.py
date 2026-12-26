# -*- coding: utf-8 -*-
"""selftest 公共路径、依赖导入与工具函数。"""
import argparse, array, contextlib, copy, io, json, math, os, re, shutil, struct, subprocess, sys, tempfile, wave

# 本文件位于 scripts/selftest_lib/，SKILL 需向上三级
SKILL = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
SCRIPTS = os.path.join(SKILL, "scripts")
ASSETS = os.path.join(SKILL, "assets")
sys.path.insert(0, SCRIPTS)

import build_captions as bc
import plan_direction as pd
import viral_teardown as vt
import scene_templates as st
import brand_kits as bk
import bgm_lib as bl
import build_mix as bmix
import qa_layout as ql
import qa_final as qf
import voice_emotion as ve

PROFILES = json.load(open(os.path.join(ASSETS, "platform-profiles.json"), encoding="utf-8"))["profiles"]
HOOK_KEYS = {"t0", "t1", "type", "type_label", "text", "score", "score_detail", "tips", "tip_details", "rewrite_best"}
SCORE_DETAIL_KEYS = {"hook_sec", "payoff", "text_power", "visual", "missing", "tips", "rewrites", "rewrite_best"}
REWRITE_BEST_KEYS = {"text", "score", "delta", "fixes"}
NO_MARK = lambda s: s.replace("[[", "").replace("]]", "")

def name_matches_filter(name, needle):
    """v2.14：检查项名称子串筛选（大小写不敏感；空关键词匹配全部）。"""
    return (not needle) or (needle.casefold() in name.casefold())


def clean_plain(text):
    return text.replace("[[", "").replace("]]", "")


def strip_direction_json(d):
    return d



def _run(cmd, cwd=None):
    r = subprocess.run(cmd, cwd=cwd, capture_output=True, text=True, encoding="utf-8", errors="replace")
    return r
