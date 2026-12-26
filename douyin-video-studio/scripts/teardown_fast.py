# -*- coding: utf-8 -*-
"""拆解快路径：真实输入优先，失败 / 超时 / 离线降级到内置示例。

说明：`viral_teardown.py` 只做分析、不联网。真实采集由 Agent 用宿主浏览器完成，通过
`--in`（已填好的 teardown_input.json）或 `--provider`（采集命令 + `--provider-out`）传入。
本脚本负责编排：优先真实、超时降级、失败降级，保证 make_draft 无网络也能跑。

采集器契约（--provider）：输入 `--topic/--keywords` 与 `--out`，输出符合
`assets/templates/teardown.template.json` 的 JSON；只填**可确认**事实，拿不到就删 metrics；
**至少 3 个 shots**（否则视为不合规并自动降级示例）；失败返回非 0。骨架见
`scripts/collect_teardown.example.py`（默认 dry-run 出模板，`--engine bing` 演示只读采集）。

用法:
  python teardown_fast.py --out teardown.json                          # 默认：无真实输入 → 示例
  python teardown_fast.py --out teardown.json --in real.json           # 用 Agent 采集的真实输入
  python teardown_fast.py --out teardown.json --provider "python collect.py" --provider-out real.json --timeout 60
  python teardown_fast.py --out teardown.json --offline                # 强制示例
"""
import argparse
import json
import os
import shlex
import subprocess
import sys

SCRIPTS = os.path.dirname(os.path.abspath(__file__))
TEARDOWN = os.path.join(SCRIPTS, "viral_teardown.py")
EXAMPLE = os.path.join(os.path.dirname(SCRIPTS), "assets", "templates", "teardown.example.json")


def valid_input(path):
    """基础校验：JSON 可解析且 shots ≥ 3（viral_teardown 的硬要求）。"""
    try:
        d = json.load(open(path, encoding="utf-8"))
        return isinstance(d.get("shots"), list) and len(d["shots"]) >= 3
    except Exception:
        return False


def pick_input(a):
    """按 离线 > 显式 --in > provider > 示例 决定输入，返回 (path, source)。"""
    if a.offline:
        return EXAMPLE, "example(offline)"
    if a.inp and os.path.isfile(a.inp):
        return os.path.abspath(a.inp), "real(--in)"
    if a.provider:
        out = os.path.abspath(a.provider_out or os.path.join(os.path.dirname(a.out), "teardown_input.json"))
        cmd = shlex.split(a.provider)
        try:
            r = subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=a.timeout)
            ok = r.returncode == 0 and os.path.isfile(out) and os.path.getsize(out) > 0
        except subprocess.TimeoutExpired:
            print("  [warn] provider 超时 %ss，降级示例" % a.timeout, flush=True)
            ok = False
        except Exception as e:
            print("  [warn] provider 失败 %s: %s，降级示例" % (type(e).__name__, e), flush=True)
            ok = False
        if ok and valid_input(out):
            return out, "real(provider)"
        print("  [warn] provider 未产出合规输入（需 JSON 且 shots>=3），降级示例", flush=True)
    return EXAMPLE, "example(fallback)"


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--project", default="")
    ap.add_argument("--in", dest="inp", default="")
    ap.add_argument("--out", required=True)
    ap.add_argument("--md", default="")
    ap.add_argument("--provider", default="", help="采集命令（产出 --provider-out 指向的 JSON）")
    ap.add_argument("--provider-out", default="")
    ap.add_argument("--timeout", type=float, default=5.0, help="provider 超时秒数（真实采集建议 60+）")
    ap.add_argument("--offline", action="store_true")
    ap.add_argument("--quiet", action="store_true")
    a = ap.parse_args()
    out = os.path.abspath(a.out)
    os.makedirs(os.path.dirname(out), exist_ok=True)
    md = os.path.abspath(a.md) if a.md else os.path.splitext(out)[0] + ".md"
    inp, source = pick_input(a)
    cmd = [sys.executable, TEARDOWN, "--in", inp, "--out", out, "--md", md]
    if a.quiet:
        cmd.append("--quiet")
    r = subprocess.run(cmd, env=dict(os.environ, PYTHONIOENCODING="utf-8"),
                       capture_output=True, text=True, encoding="utf-8", errors="replace")
    sys.stdout.write(r.stdout or "")
    if r.returncode != 0:
        sys.stderr.write(r.stderr or "")
        return r.returncode
    print("TEARDOWN_FAST source=%s -> %s" % (source, out), flush=True)
    return 0


if __name__ == "__main__":
    sys.exit(main())
