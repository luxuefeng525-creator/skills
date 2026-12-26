# -*- coding: utf-8 -*-
"""Skill 规范只读校验器：frontmatter、SKILL.md 体量、路径、脚本语法、自测清单、触发评测集。

用法:
  python check_skill.py [--json]
退出码：0 全部通过（允许告警）；1 存在错误。
"""
import argparse
import json
import os
import re
import subprocess
import sys
import warnings

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SKILL_MD = os.path.join(ROOT, "SKILL.md")
NAME_RE = re.compile(r"^[a-z0-9-]+$")
DATE_RE = re.compile(r"^\d{4}-\d{2}-\d{2}$")
VER_RE = re.compile(r"(?<![A-Za-z0-9])v\d+\.\d+")
HARD_PATH_RE = re.compile(r"[A-Za-z]:\\Users\\[^\\\s\"']+")
REF_RE = re.compile(r"references/[A-Za-z0-9_./-]+\.md")
EXPECTED_GROUPS = {"captions": 62, "hooks": 16, "build": 15, "safe": 2}
MAX_SKILL_BYTES = 32768
MAX_SKILL_LINES = 500


def unquote(value):
    if len(value) >= 2 and value[0] == value[-1] == '"':
        try:
            return json.loads(value)
        except ValueError:
            return value[1:-1]
    if len(value) >= 2 and value[0] == value[-1] == "'":
        return value[1:-1]
    return value


def parse_frontmatter(text):
    """解析 SKILL.md 顶部简单 YAML（支持一层嵌套与引号字符串），返回 (dict, error)。"""
    if not text.startswith("---\n"):
        return None, "SKILL.md 未以 --- 开头"
    end = text.find("\n---\n", 4)
    if end < 0:
        return None, "frontmatter 缺少结束 ---"
    data, current = {}, None
    for raw in text[4:end].splitlines():
        if not raw.strip() or raw.lstrip().startswith("#"):
            continue
        if raw[:1] in " \t":
            if current and isinstance(data.get(current), dict) and ":" in raw:
                k, _, v = raw.strip().partition(":")
                data[current][k.strip()] = unquote(v.strip())
            continue
        if ":" not in raw:
            return None, "无法解析 frontmatter 行: %r" % raw
        key, _, val = raw.partition(":")
        key, val = key.strip(), val.strip()
        current = key
        data[key] = {} if val == "" else unquote(val)
    return data, None


def add(checks, name, ok, detail=""):
    checks.append({"name": name, "ok": bool(ok), "detail": detail})


def run_trigger_check(root, timeout=60):
    """运行触发评测规则基线，返回 (ok, detail)。"""
    script = os.path.join(root, "scripts", "run_trigger_eval.py")
    if not os.path.isfile(script):
        return False, "缺少 scripts/run_trigger_eval.py"
    try:
        env = dict(os.environ)
        env["PYTHONIOENCODING"] = "utf-8"
        r = subprocess.run([sys.executable, script, "--json"], cwd=root, env=env,
                           capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=timeout)
    except Exception as e:
        return False, "%s: %s" % (type(e).__name__, e)
    if r.returncode != 0:
        return False, "exit=%s %s" % (r.returncode, (r.stderr or r.stdout)[-300:].strip())
    data = json.loads(r.stdout)
    s = data.get("summary", {})
    return bool(data.get("ok")), "TP=%s FN=%s TN=%s FP=%s" % (s.get("tp"), s.get("fn"), s.get("tn"), s.get("fp"))


def check_sample_file(path):
    """校验真实抽测留档 jsonl 的行格式，返回 (ok, detail)。"""
    if not os.path.isfile(path):
        return False, "缺少真实抽测留档"
    bad = 0
    for line in open(path, encoding="utf-8").read().splitlines():
        if not line.strip():
            continue
        try:
            it = json.loads(line)
            keys_ok = all(isinstance(it.get(k), t) for k, t in
                          (("id", str), ("judged", bool), ("expect", bool), ("match", bool)))
            if not keys_ok:
                bad += 1
        except ValueError:
            bad += 1
    return bad == 0, "格式 %s" % ("OK" if bad == 0 else "坏 %d 行" % bad)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--json", action="store_true")
    a = ap.parse_args()
    checks, warnings_list, metrics = [], [], {}

    def check(name, ok, detail=""):
        add(checks, name, ok, detail)

    if not os.path.isfile(SKILL_MD):
        check("SKILL.md 存在", False, SKILL_MD)
        text = ""
    else:
        text = open(SKILL_MD, encoding="utf-8").read()
        check("SKILL.md 存在", True, SKILL_MD)

    fm, err = parse_frontmatter(text) if text else (None, "SKILL.md 为空")
    check("frontmatter 可解析", fm is not None, err or "")
    fm = fm or {}
    name = fm.get("name", "")
    desc = fm.get("description", "")
    meta = fm.get("metadata") if isinstance(fm.get("metadata"), dict) else {}
    check("name 为小写短横线且等于目录名", bool(NAME_RE.match(name)) and name == os.path.basename(ROOT),
          "name=%r dir=%r" % (name, os.path.basename(ROOT)))
    check("description 非空且 <= 1024 字符", 0 < len(desc) <= 1024, "chars=%d" % len(desc))
    for key, val in (("license", fm.get("license")), ("compatibility", fm.get("compatibility")),
                     ("metadata.version", meta.get("version")), ("metadata.updated", meta.get("updated"))):
        check("frontmatter 含 %s" % key, bool(val), "value=%r" % val)
    check("metadata.updated 为 YYYY-MM-DD", bool(DATE_RE.match(str(meta.get("updated", "")))),
          "value=%r" % meta.get("updated"))
    lic = str(fm.get("license", ""))
    if lic == "UNLICENSED":
        warnings_list.append("license 当前为 UNLICENSED，对外发布前请确认许可口径")
    lic_path = os.path.join(ROOT, "LICENSE")
    lic_ok, lic_detail = False, "缺少 LICENSE 文件"
    if os.path.isfile(lic_path):
        lic_text = open(lic_path, encoding="utf-8", errors="replace").read()
        if lic == "Apache-2.0":
            lic_ok = "Apache License" in lic_text and "Version 2.0" in lic_text
            lic_detail = "Apache-2.0 / LICENSE %d bytes" % len(lic_text.encode("utf-8"))
        elif lic and lic != "UNLICENSED":
            lic_ok = bool(lic_text.strip())
            lic_detail = "%s / LICENSE %d bytes" % (lic, len(lic_text.encode("utf-8")))
        else:
            lic_ok = True
            lic_detail = "UNLICENSED（无 LICENSE 文件）"
    check("license 与 LICENSE 文件一致", lic_ok, lic_detail)

    size = len(text.encode("utf-8"))
    line_count = len(text.splitlines())
    metrics["skill_bytes"] = size
    metrics["skill_lines"] = line_count
    check("SKILL.md 体量 <= %d bytes / %d 行" % (MAX_SKILL_BYTES, MAX_SKILL_LINES),
          size <= MAX_SKILL_BYTES and line_count <= MAX_SKILL_LINES, "%d bytes / %d lines" % (size, line_count))
    ver_hits = sorted(set(VER_RE.findall(text)))
    check("SKILL.md 无版本日志噪音", not ver_hits, "发现: %r" % ver_hits if ver_hits else "0 处")

    refs = sorted(set(REF_RE.findall(text)))
    missing_refs = [r for r in refs if not os.path.isfile(os.path.join(ROOT, r))]
    check("SKILL.md 引用的 references 文件均存在", not missing_refs,
          "引用 %d 个；缺失 %r" % (len(refs), missing_refs))
    metrics["reference_links"] = len(refs)

    # 全项目扫描硬编码用户目录与脚本语法
    hard_hits, compile_errors, py_count = [], [], 0
    skip_dirs = {"__pycache__", ".git"}
    for dp, dn, fn in os.walk(ROOT):
        dn[:] = [d for d in dn if d not in skip_dirs]
        for f in sorted(fn):
            if f.endswith((".pyc", ".pyo")):
                continue
            fp = os.path.join(dp, f)
            rel = os.path.relpath(fp, ROOT).replace("\\", "/")
            if f.endswith((".py", ".md", ".json", ".jsonl", ".js", ".css", ".html", ".txt")):
                try:
                    body = open(fp, encoding="utf-8", errors="replace").read()
                except OSError:
                    body = ""
                if HARD_PATH_RE.search(body):
                    hard_hits.append(rel)
                if f.endswith(".py"):
                    py_count += 1
                    try:
                        with warnings.catch_warnings():
                            warnings.simplefilter("error", SyntaxWarning)
                            compile(body, rel, "exec")
                    except Exception as e:
                        compile_errors.append("%s: %s: %s" % (rel, type(e).__name__, e))
    check("无硬编码用户目录路径", not hard_hits, "命中: %r" % hard_hits)
    check("全部 Python 脚本语法通过", not compile_errors, "编译 %d 个；错误 %r" % (py_count, compile_errors))
    metrics["python_files"] = py_count

    # selftest --list 清单一致性
    selftest = os.path.join(ROOT, "scripts", "selftest.py")
    list_data = None
    try:
        env = dict(os.environ)
        env["PYTHONIOENCODING"] = "utf-8"
        r = subprocess.run([sys.executable, selftest, "--list", "--json"], cwd=ROOT, env=env,
                           capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=60)
        if r.returncode == 0:
            list_data = json.loads(r.stdout)
        list_err = "exit=%s %s" % (r.returncode, (r.stderr or r.stdout)[-300:].strip())
    except Exception as e:
        list_err = "%s: %s" % (type(e).__name__, e)
    if list_data:
        items = list_data.get("checks", [])
        groups = {g: sum(1 for it in items if it.get("group") == g) for g in EXPECTED_GROUPS}
        names = [it.get("name") for it in items]
        ok = (list_data.get("total") == len(items) and list_data.get("skill") == "douyin-video-studio"
              and groups == EXPECTED_GROUPS and len(names) == len(set(names)))
        check("selftest --list 清单完整且无重名", ok,
              "version=%s total=%s groups=%s unique=%d" % (list_data.get("version"), list_data.get("total"), groups, len(set(names))))
        metrics["selftest_items"] = len(items)
    else:
        check("selftest --list 清单完整且无重名", False, list_err)

    # 触发评测集
    evals_path = os.path.join(ROOT, "evals", "trigger_cases.jsonl")
    eval_errors, pos, neg, ids = [], 0, 0, []
    if not os.path.isfile(evals_path):
        eval_errors.append("缺少 evals/trigger_cases.jsonl")
    else:
        for no, line in enumerate(open(evals_path, encoding="utf-8").read().splitlines(), 1):
            if not line.strip():
                continue
            try:
                item = json.loads(line)
            except ValueError as e:
                eval_errors.append("第 %d 行 JSON 错误: %s" % (no, e))
                continue
            cid, q, trig = item.get("id"), item.get("query"), item.get("should_trigger")
            if not isinstance(cid, str) or not cid or not isinstance(q, str) or not q.strip() or not isinstance(trig, bool):
                eval_errors.append("第 %d 行缺少 id/query/should_trigger" % no)
                continue
            if cid in ids:
                eval_errors.append("重复 id: %s" % cid)
            ids.append(cid)
            pos += int(trig)
            neg += int(not trig)
    if pos < 8 or neg < 6:
        eval_errors.append("正例/负例不足: pos=%d neg=%d（要求 >=8 / >=6）" % (pos, neg))
    check("evals/trigger_cases.jsonl 格式与样本量", not eval_errors, "正例 %d / 负例 %d；%s" % (pos, neg, "; ".join(eval_errors) or "OK"))
    metrics["eval_positive"] = pos
    metrics["eval_negative"] = neg

    te_ok, te_detail = run_trigger_check(ROOT)
    check("触发评测规则判定通过", te_ok, te_detail)
    sm_ok, sm_detail = check_sample_file(os.path.join(ROOT, "evals", "trigger_eval_20261226.jsonl"))
    check("真实抽测留档格式", sm_ok, sm_detail)

    for f in ("README.md", "CHANGELOG.md", "CONTRIBUTING.md", "NOTICE",
              os.path.join("scripts", "make_draft.py"),
              os.path.join("scripts", "autotime.py"),
              os.path.join("scripts", "finalize.py"),
              os.path.join("scripts", "teardown_fast.py"),
              os.path.join("references", "pipeline.md"),
              os.path.join("references", "viral-teardown.md")):
        check("必需文件 %s" % f.replace("\\", "/"), os.path.isfile(os.path.join(ROOT, f)), "")

    errors = [c["name"] + ("：" + c["detail"] if c["detail"] else "") for c in checks if not c["ok"]]
    ok = not errors
    result = {"ok": ok, "skill": name, "version": meta.get("version", ""), "metrics": metrics,
              "checks": checks, "warnings": warnings_list}
    if a.json:
        print(json.dumps(result, ensure_ascii=False, indent=1))
    else:
        print("CHECK_SKILL %s | checks=%d errors=%d warnings=%d" % ("PASS" if ok else "FAIL", len(checks), len(errors), len(warnings_list)))
        for c in checks:
            print("  [%s] %s%s" % ("PASS" if c["ok"] else "FAIL", c["name"], (" -> " + c["detail"]) if c["detail"] else ""))
        for w in warnings_list:
            print("  [WARN] " + w)
    sys.exit(0 if ok else 1)


if __name__ == "__main__":
    main()
