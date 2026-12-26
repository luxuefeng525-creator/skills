# -*- coding: utf-8 -*-
"""Skill 触发评测：对 evals/trigger_cases.jsonl 做规则代理判定，并可生成真实宿主判定提示词。

规则代理是「确定性基线」，用于 CI 快速回归；金标准是真实宿主模型判定（--mode prompt 生成提示词）。
规则词表来自 SKILL.md 的能力清单与「不负责」声明，评测集独立编写，二者不互相拟合。

用法:
  python run_trigger_eval.py                 # 规则判定，文本报告
  python run_trigger_eval.py --json          # 机器可读结果
  python run_trigger_eval.py --mode prompt --out <dir>   # 为每个用例生成真实模型判定提示词
退出码：0 正例触发率 100% 且负例误触发率 0%；否则 1。
"""
import argparse
import json
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SKILL_MD = os.path.join(ROOT, "SKILL.md")
CASES = os.path.join(ROOT, "evals", "trigger_cases.jsonl")

# 触发词：SKILL.md 核心能力（抖音口播/演示片制作链路）
TRIGGER_TERMS = [
    "抖音", "口播", "演示片", "竖屏", "横屏", "9:16", "16:9", "短视频",
    "字幕", "安全区", "遮挡", "黄金三秒", "钩子", "运镜", "转场", "音效",
    "封面", "srt", "录屏", "真机", "对标", "爆款", "拆解", "拆条", "渲染",
    "逐帧", "h.264", "成片", "视频制作", "做视频", "视频短片", "分镜",
    "口播稿", "视频剪辑", "剪成", "视频", "qa_layout",
]
# 排除词：SKILL.md 明确不负责的场景
EXCLUDE_TERMS = [
    "海报", "公众号", "文章", "vlog", "英文语音", "语音文件", "python 脚本",
    "脚本", "ffmpeg", "元数据", "硬件", "风扇", "转码", "命令参数", "设计一张",
    "写一段", "只写",
]
# 否定词：明确表示不需要该能力
NEGATION_TERMS = ["不用", "不需要", "不涉及", "不想", "无需", "只写", "只想", "仅仅是"]


def load_frontmatter(path):
    """读取 SKILL.md 顶层 frontmatter 键值（足够触发判定用）。"""
    text = open(path, encoding="utf-8").read()
    if not text.startswith("---\n"):
        return {}
    end = text.find("\n---\n", 4)
    if end < 0:
        return {}
    data = {}
    for raw in text[4:end].splitlines():
        if raw.strip() and ":" in raw and not raw[:1] in " \t":
            k, _, v = raw.partition(":")
            data[k.strip()] = v.strip().strip('"').strip("'")
    return data


def load_cases(path):
    out = []
    for line in open(path, encoding="utf-8").read().splitlines():
        if line.strip():
            out.append(json.loads(line))
    return out


def rule_decide(query):
    """规则代理：否定/排除优先，再匹配触发词。返回 (是否触发, 依据)。"""
    low = query.lower()
    neg = [t for t in NEGATION_TERMS if t in query]
    if neg:
        return False, "否定词 %s" % neg
    exc = [t for t in EXCLUDE_TERMS if t.lower() in low]
    if exc:
        return False, "排除词 %s" % exc
    trig = [t for t in TRIGGER_TERMS if t.lower() in low]
    if trig:
        return True, "触发词 %s" % trig
    return False, "未命中触发词"


def evaluate(cases):
    rows = []
    for c in cases:
        got, why = rule_decide(c["query"])
        expect = bool(c["should_trigger"])
        rows.append({"id": c["id"], "category": c.get("category", ""), "query": c["query"],
                     "expect": expect, "got": bool(got), "match": bool(got) == expect, "why": why})
    return rows


def summary(rows):
    tp = sum(1 for r in rows if r["expect"] and r["got"])
    fn = sum(1 for r in rows if r["expect"] and not r["got"])
    tn = sum(1 for r in rows if not r["expect"] and not r["got"])
    fp = sum(1 for r in rows if not r["expect"] and r["got"])
    pos_rate = tp / (tp + fn) if tp + fn else 0.0
    fp_rate = fp / (fp + tn) if fp + tn else 0.0
    return {"total": len(rows), "tp": tp, "fn": fn, "tn": tn, "fp": fp,
            "positive_trigger_rate": round(pos_rate, 4), "negative_false_trigger_rate": round(fp_rate, 4)}


def write_prompts(cases, fm, out_dir):
    """为每个用例生成真实宿主判定提示词，供人工或宿主模型跑金标准。"""
    os.makedirs(out_dir, exist_ok=True)
    desc = fm.get("description", "")
    for c in cases:
        body = ("你是一个 Agent 宿主。请判断：面对下面这条用户消息，是否应该激活技能 "
                "`%s`？只回答 true 或 false，并给一句理由。\n\n【技能 description】\n%s\n\n"
                "【用户消息】\n%s\n" % (fm.get("name", ""), desc, c["query"]))
        with open(os.path.join(out_dir, c["id"] + ".md"), "w", encoding="utf-8") as f:
            f.write(body)
    return len(cases)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--json", action="store_true")
    ap.add_argument("--mode", choices=["rules", "prompt"], default="rules")
    ap.add_argument("--out", default=os.path.join(ROOT, "evals", "prompts"))
    a = ap.parse_args()
    if not os.path.isfile(CASES):
        print("缺少评测集: %s" % CASES)
        return 1
    cases = load_cases(CASES)
    fm = load_frontmatter(SKILL_MD) if os.path.isfile(SKILL_MD) else {}
    if a.mode == "prompt":
        n = write_prompts(cases, fm, a.out)
        if a.json:
            print(json.dumps({"mode": "prompt", "written": n, "out": a.out}, ensure_ascii=False))
        else:
            print("已生成 %d 份判定提示词 -> %s" % (n, a.out))
        return 0
    rows = evaluate(cases)
    stat = summary(rows)
    ok = stat["fn"] == 0 and stat["fp"] == 0
    result = {"ok": ok, "mode": "rules", "skill": fm.get("name", ""),
              "summary": stat, "rows": rows}
    if a.json:
        print(json.dumps(result, ensure_ascii=False, indent=1))
    else:
        print("TRIGGER_EVAL | %s | 正例触发率=%s 负例误触发率=%s (TP=%d FN=%d TN=%d FP=%d)"
              % ("PASS" if ok else "FAIL", stat["positive_trigger_rate"],
                 stat["negative_false_trigger_rate"], stat["tp"], stat["fn"], stat["tn"], stat["fp"]))
        for r in rows:
            print("  [%s] %-8s expect=%-5s got=%-5s %s" %
                  ("OK" if r["match"] else "BAD", r["id"], r["expect"], r["got"], r["why"]))
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
