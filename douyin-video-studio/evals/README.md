# 触发评测（evals）

验证 `SKILL.md` 的 `description` 是否让本 Skill **该触发时触发、不该触发时不触发**。触发准确率是 Agent Skill 质量的核心指标，只能靠 eval 验证，不能靠静态检查。

## 文件

- `trigger_cases.jsonl`：评测集。每行 `{"id","should_trigger","category","query"}`。正例覆盖核心能力与可选链路，负例覆盖易混淆的相邻需求（脚本、转码、配音、海报、文章、硬件）。
- `trigger_eval_20261226.jsonl`：真实宿主模型抽测留档（模型 `claude-fable-5`，2026-12-26），每行含 `judged`/`expect`/`match`/`reason`。
- `prompts/`（可选生成）：`--mode prompt` 为每条用例生成的判定提示词。

## 运行

```powershell
$py = "python"; $S = "$PWD\scripts"

# 规则代理基线（确定性、CI 可跑；词表来自 SKILL.md 能力与「不负责」清单）
& $py "$S\run_trigger_eval.py" [--json]

# 生成真实宿主判定提示词（金标准由人工或宿主模型跑）
& $py "$S\run_trigger_eval.py" --mode prompt --out evals\prompts
```

退出码：正例触发率 100% 且负例误触发率 0% → 0，否则 1。

## 口径

- **规则代理是基线，不是金标准**。它可复现、无依赖，用于快速回归；词表与评测集独立编写，不互相拟合。
- **金标准是真实宿主模型判定**：把 `--mode prompt` 生成的提示词交给宿主模型（Claude / Codex / 豆包等）判定，结果留档为 `trigger_eval_<日期>.jsonl`。
- 评测集扩充时，正例 / 负例需同步覆盖新增能力与新增边界，避免只加正例造成虚高。
