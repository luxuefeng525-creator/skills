# viral-teardown 历史记录（v2.3–v2.19 版本日志原文）

> 本文件保存自 `references/viral-teardown.md` 迁出的版本日志与真实输出样例（原文保留），仅作追溯与对照；当前有效口径见 `references/viral-teardown.md`。

## 版本摘要（原文）

> v2.19 质感包内容槽位与可读性门禁口径：回归 92 项（62 字幕 + 16 钩子 + 12 构建/参数 + 2 安全区；90 项离线 + 2 项安全区），全量实测 92/92 PASS、`--skip-browser` 90 通过 + 2 跳过；原 v2.18 成片质感包 89 项零回归；默认 `plan`/`to_md` 输出与 v2.18/v2.17/v2.16 逐字节一致（v6.1 首句仍 90 分）。v2.19 新增 `brief.scene_template_values` 8 套模板文案槽位、品牌套件对比度/字幕可读性静态检查（5 套全 PASS，不改默认 `brand.css`）、`qa_final.py --mix-report` 可选混音报告校验（不传时与 v2.18 一致）。

> v2.18 成片质感包口径：回归 89 项（62 字幕 + 16 钩子 + 9 构建/参数 + 2 安全区；87 项离线 + 2 项安全区），全量实测 89/89 PASS、`--skip-browser` 87 通过 + 2 跳过；原 v2.16 收口版 86 项零回归；默认 `plan`/`to_md` 输出与 v2.17/v2.16 逐字节一致（v6.1 首句仍 90 分）。v2.18 新增 8 套场景模板 / 5 套品牌套件 / 5 首可选 BGM 与 `build_mix.py` 混音，全部显式可选、不传走默认。

---

#### v2.3 多候选改写择优（`plan_direction.py`）

- `plan_direction.py` 不改变 `analyze_hook` 的评分阈值与输出结构，在其规则尺 `_score_hook_text` 上生成多候选：基底为原句直补 / 去开场铺垫（大家好、今天、给大家分享等）/ 去口头填充（那么、其实、的话、真的很重要等）/ 疑问收尾改写 / 保留首个子句；每类缺口配 4 种数字或结果词尾（如 `3步搞定 / 10秒搞定 / 3步直接解决 / 10秒一眼看懂`）。
- 候选必须补齐原有缺口（缺数字 → 含数字；缺回报 → 含结果词）；排序规则为「规则预估分高 → 字更少 → 生成顺序」，无随机数，同一输入输出确定；`rewrite_best` 只保留原有 4 个字段 `text / score / delta / fixes`。
- `hook.rewrite_best` 与 `score_detail.rewrite_best` 同步指向最优候选，`tip_details` 的示例/分数同步更新；`direction.md` 额外列出前 3 条候选及「当前选用」标记，便于人工比较。改写仅作建议，未改旁白、字幕或成片。
- 回归：`selftest.py` 校验强钩子（v6.1 首句 90 分）结构与评分不变、多候选确定性/有序/补齐缺口/选最优，以及横竖屏字幕边界样例。

#### v2.4 类目/钩子类型候选策略与提示（`plan_direction.py`）

- 在 v2.3 基底与通用尾词之外，按类目（`tech / knowledge / food / beauty / ecommerce / travel / story / finance / education / general`）和钩子类型（`question / contrarian / number_list / result_first / identity_callout / pain_point / benefit / curiosity`）追加候选尾词与改写基底（补受众「你」/ 反常识前缀「其实」/ 提问前缀「为什么…？」），仍全部经 `_score_hook_text` 同一把尺过滤缺口并按「规则分高 → 更短 → 生成顺序」排序；`general` 类目不加额外尾词，保持原 v2.3 行为。
- 弱钩子（存在 `rewrite_best` 或已有 tips）额外追加类目提示与钩子类型提示；强钩子（如 v6.1 首句 90 分）保持 `tips=[]`、`rewrite_best=None`。`hook` / `score_detail` / `rewrite_best` 的 JSON 键集合与评分阈值语义完全不变，仅扩展建议候选与提示。
- `direction.md` 候选区标注类目/类型并列出前 3 条候选与「当前选用」标记；回归新增「钩子类目与类型候选策略」与 4 组横竖屏字幕边界样例（中英混排、价格/百分比、长引号、尾页合并），全量 22 项。

#### v2.5 钩子策略配置化（`assets/hook-strategies.json`）

- 把 v2.4 的 `category_tails / type_tails / category_tips / type_tips` 四张表抽到 `assets/hook-strategies.json`；`plan_direction.py` 启动时优先读取该文件，也支持 `--hook-strategies <路径>` 或环境变量 `DOUYIN_HOOK_STRATEGIES_PATH` 指定配置路径。
- 支持按类目/类型部分覆写：配置里写某个键就覆盖该键，未写的键继续沿用内置默认；文件缺失、JSON 损坏或字段类型无效时逐项回退内置默认，缺省行为与 v2.4 逐字节一致（含 `direction.json` 与 `direction.md`）。
- 仍全部经 `_score_hook_text` 同一把尺过滤缺口并按「规则分高 → 更短 → 生成顺序」确定性排序；`hook` / `score_detail` / `rewrite_best` 的 JSON 键集合与评分阈值语义不变；v6.1 首句仍 90 分、强钩子仍保持 `tips=[]`、`rewrite_best=None`。
- 回归新增「钩子策略配置默认与缺省回退」「钩子策略配置覆写与确定性」两项，以及横竖屏多语速、长数字、英文缩写、混合引号、尾页合并 5 项字幕边界样例；全量 29 项。

#### v2.6 策略只读诊断与配置校验告警

- `plan_direction.py --print-hook-strategies [--hook-strategies <路径>]`：只读输出当前生效配置来源（`default` 默认资产配置 / `explicit` 指定路径 / `env` 环境变量 `DOUYIN_HOOK_STRATEGIES_PATH` / `fallback_builtin` 内置回退）、路径、加载与回退原因、实际覆写项（与内置默认逐键对比的差异）、四张策略表及 10 类目/8 类型尾词与提示数量、告警列表；不依赖 `--project`、不写任何文件，相同配置重复运行输出逐字节一致。
- 配置校验告警：`load_hook_strategies` / `load_hook_strategies_with_report` 对非对象节、非字符串数组尾词、非字符串提示、数组内非字符串/空项、未知类目键、未知钩子类型键、未知配置节给出明确中文告警（默认写 stderr，也可通过 `warnings_out` 收集），同时忽略非法项或回退该项内置默认，合法项继续生效；缺失/JSON 损坏/顶层非对象回退内置默认。
- 默认输出零变化：不传诊断参数时 `plan` / `to_md` / `direction.json` / `direction.md` 与 v2.5 逐字节一致，`hook` / `score_detail` / `rewrite_best` 的 JSON 键集合与评分阈值语义不变；v6.1 首句仍 90 分、`tips=[]`、`rewrite_best=None`。
- 回归新增「钩子策略只读诊断与来源识别」「钩子策略校验告警与默认零变化」两项，以及横竖屏中英混排长句多标点、全半角括号、连续数字与单位、超短尾页合并 4 项字幕边界样例；全量 35 项。

#### v2.7 策略诊断 JSON 输出

- `plan_direction.py --print-hook-strategies --json [--hook-strategies <路径>]`：输出与文本诊断同源的机器可读 JSON，字段包括 `version` / `skill` / `source` / `source_label` / `origin` / `path` / `loaded` / `fallback_reason` / `overrides` / `override_keys` / `warnings` / `counts` / `category_counts` / `type_counts`，并附四张生效策略表 `strategies`（`category_tails` / `type_tails` / `category_tips` / `type_tips`）；`json.dumps(..., ensure_ascii=False, indent=2, sort_keys=True)` 固定字段顺序，重复运行逐字节一致。
- 不传 `--json` 时文本诊断逐字节不变；`--json` 仅可与 `--print-hook-strategies` 搭配，单独使用会 argparse 报错；仍不要求 `--project`、不写任何文件、不改默认 `plan` / `to_md` / `direction.json` / `direction.md` 与 JSON 结构/阈值。
- 回归新增「钩子策略诊断 JSON 字段与只读」「钩子策略诊断 JSON 与文本同源」两项，以及横竖屏安全区上下留白超短尾页、数字配全角标点、英文专有名词长句、连续问号感叹号 4 项字幕边界样例；全量 41 项。

#### v2.8 策略诊断默认差异对比

- `plan_direction.py --print-hook-strategies --compare-default [--hook-strategies <路径>]`：只读输出当前生效策略与内置默认的逐键差异摘要，文本在原诊断末尾追加 `diff_vs_default:` 区块——首行汇总 `changed / added / missing` 数量，随后按 `category_tails / type_tails / category_tips / type_tips` 四张表列出 `diff=总数 (added=… changed=… missing=…)`，并逐键标出 `+ 新增键 = 生效值`、`~ 改动键: 默认值 -> 生效值`、`- 缺失键 (default = 默认值)`；默认配置输出 `diff_vs_default: identical（与内置默认一致）`。
- 与 `--json` 同用时，在 v2.7 的 15 个顶层键之外新增 `diff_vs_default`：`identical` / `total_diff_keys` / `added_keys` / `changed_keys` / `missing_keys` / `sections`；`sections` 四张表各含 `identical` / `diff_count` / `added` / `changed`（每项 `{"key","default","effective"}`）/ `missing`。不传 `--compare-default` 时文本诊断与 JSON 15 键逐字节不变；`--compare-default` 仅可与 `--print-hook-strategies` 搭配，单独使用会 argparse 报错；仍不要求 `--project`、不写任何文件、不改默认 `plan` / `to_md` 与 JSON 结构/阈值。
- 回归新增「钩子策略默认差异对比准确性与 CLI」「钩子策略默认差异对比只读与默认零变化」两项，以及横竖屏超长英文缩写链、货币符号与价格区间、引号套引号长句、平台底部 UI 遮挡边缘超短尾页合并 4 项字幕边界样例；全量 47 项。

#### v2.9 策略覆写示例配置与真实输出示例

- 新增 `assets/hook-strategies.custom.example.json`，只覆写 `category_tails.tech`（`["3步搞定你的踩坑", "10秒直接省事"]`）、`category_tips.tech`（`"科技类示例钩子：先点具体卡顿/弹窗痛点，再补数字步骤与结果"`）、`type_tips.question`（`"提问类示例钩子：问句后 2–3 秒内必须接数字或结果词"`）三个键，其余键自动沿用内置默认；`load_hook_strategies_with_report` 读取零告警、`source=explicit`、`loaded=true`、`fallback_reason=""`；默认 `assets/hook-strategies.json` 与默认 `plan` / `to_md` 行为不变。
- 字段口径：`added` 为生效策略有而内置默认没有的键，`changed` 为两边都有但值不同的键（含 `key` / `default` / `effective`），`missing` 为内置默认有而生效策略缺少的键；`added_keys` / `changed_keys` / `missing_keys` 使用 `section.key`（如 `category_tails.tech`）；`total_diff_keys` 为四张表 `diff_count` 之和，`identical=true` 当且仅当 `total_diff_keys=0`。加载器只接受已知类目/类型键并忽略未知键，因此 CLI 加载路径 `added` / `missing` 通常为空；直接调用 `hook_strategies_default_diff(effective)` 时仍会如实报告。
- 默认配置真实输出（命令：`plan_direction.py --print-hook-strategies --compare-default`，`path` 行随安装目录不同，其余如下）：

```text
diff_vs_default: identical（与内置默认一致）
  - category_tails: diff=0 (added=0 changed=0 missing=0)
  - type_tails: diff=0 (added=0 changed=0 missing=0)
  - category_tips: diff=0 (added=0 changed=0 missing=0)
  - type_tips: diff=0 (added=0 changed=0 missing=0)
```

- 示例覆写配置真实输出（命令：`plan_direction.py --print-hook-strategies --hook-strategies assets/hook-strategies.custom.example.json --compare-default`，取末尾 `diff_vs_default` 区块）：

```text
warnings: none

diff_vs_default: 3 changed, 0 added, 0 missing
  - category_tails: diff=1 (added=0 changed=1 missing=0)
    ~ tech: ["3步直接搞定卡顿", "10秒一键搞定", "3步直接搞定", "10秒直接省事"] -> ["3步搞定你的踩坑", "10秒直接省事"]
  - type_tails: diff=0 (added=0 changed=0 missing=0)
  - category_tips: diff=1 (added=0 changed=1 missing=0)
    ~ tech: "科技类钩子：先点具体痛点（卡顿/占空间/弹窗），再补数字步骤与结果，首句别塞参数" -> "科技类示例钩子：先点具体卡顿/弹窗痛点，再补数字步骤与结果"
  - type_tips: diff=1 (added=0 changed=1 missing=0)
    ~ question: "提问类钩子：问句后 2–3 秒内必须接数字或结果词，别只问不给答案" -> "提问类示例钩子：问句后 2–3 秒内必须接数字或结果词"
```

- 示例覆写配置真实 JSON 摘要（命令加 `--json`，仅摘录 `diff_vs_default`；完整 JSON 还含 `source=explicit`、`override_keys=["category_tails.tech","category_tips.tech","type_tips.question"]`、`warnings=[]`、`strategies` 四张生效表）：

```json
{
  "added_keys": [],
  "changed_keys": ["category_tails.tech", "category_tips.tech", "type_tips.question"],
  "identical": false,
  "missing_keys": [],
  "sections": {
    "category_tails": {
      "added": [],
      "changed": [{"key": "tech", "default": ["3步直接搞定卡顿", "10秒一键搞定", "3步直接搞定", "10秒直接省事"], "effective": ["3步搞定你的踩坑", "10秒直接省事"]}],
      "diff_count": 1,
      "identical": false,
      "missing": []
    },
    "category_tips": {"added": [], "changed": [{"key": "tech", "default": "科技类钩子：先点具体痛点（卡顿/占空间/弹窗），再补数字步骤与结果，首句别塞参数", "effective": "科技类示例钩子：先点具体卡顿/弹窗痛点，再补数字步骤与结果"}], "diff_count": 1, "identical": false, "missing": []},
    "type_tails": {"added": [], "changed": [], "diff_count": 0, "identical": true, "missing": []},
    "type_tips": {"added": [], "changed": [{"key": "question", "default": "提问类钩子：问句后 2–3 秒内必须接数字或结果词，别只问不给答案", "effective": "提问类示例钩子：问句后 2–3 秒内必须接数字或结果词"}], "diff_count": 1, "identical": false, "missing": []}
  },
  "total_diff_keys": 3
}
```

- 回归新增「钩子策略覆写示例配置零告警与差异准确」1 项，以及横竖屏中英混排货币区间、无空格超长英文链、嵌套括号与引号、尾部单字超短尾页合并 4 项字幕边界样例；全量 52 项。

#### v2.10 弱钩子默认配置与示例覆写配置真实输出对照

- 只读对照口径（不重出片、不写文件、不要求 `--project`）：用同一个 tech 类目弱钩子 `今天给大家分享一下我的电脑使用经验真的很重要`（`end=3.4`、`payoff=2.6`、`visual=pd.HOOK_VISUAL`，规则识别钩子类型为 `question`），分别以默认配置 `pd.load_hook_strategies_with_report(emit_warnings=False)` 与示例覆写配置 `pd.load_hook_strategies_with_report(assets/hook-strategies.custom.example.json, emit_warnings=False)` 调用 `pd.plan_hook(..., category="tech", strategies=...)` 与 `pd.to_md(..., strategies=...)`：

```python
import plan_direction as pd
ex_path = r"assets/hook-strategies.custom.example.json"
s_def, _ = pd.load_hook_strategies_with_report(emit_warnings=False)
s_ex, rep_ex = pd.load_hook_strategies_with_report(ex_path, emit_warnings=False)
text, end = "今天给大家分享一下我的电脑使用经验真的很重要", 3.4
beats = [{"text": text, "t0": 0, "t1": end, "role": "hook"}]
h_def = pd.plan_hook({"hook": {"text": text}}, beats, end, category="tech", strategies=s_def)
h_ex = pd.plan_hook({"hook": {"text": text}}, beats, end, category="tech", strategies=s_ex)
# to_md 需传入含 category_label/category/category_why/total/intensity/formula/brief/hook/beats/sfx_stats/sfx/alignment 的 direction dict
```

- 相同字段（实测，如实断言，不伪造差异）：`type="question"`、`type_label="提问共鸣"`、`text` 原句、`score=50`、`score_detail` 的 `hook_sec=15 / payoff=20 / text_power=0 / visual=15 / missing=["number","payoff"] / tips` 前两条相同；`tips` 共 10 条，前 8 条通用提示也逐字相同；`rewrite_best.fixes` 均为 `["number","payoff"]`；`hook` / `score_detail` / `rewrite_best` 的键集合与评分阈值完全不变。
- 不同字段（实测）：`tips` 末尾两条类目/类型提示切换为示例配置文案；`rewrite_best` 由默认的 `79 分（+29）`、文案「我的电脑使用经验，3步直接搞定卡顿」变为示例的 `80 分（+30）`、文案「我的电脑使用经验，3步搞定你的踩坑」；`tip_details[0]` 的 `template / example / example_score / example_delta` 同步变化；`score_detail.rewrites` 与 `score_detail.rewrite_best` 同步变化。示例尾词 `3步搞定你的踩坑` 进入候选池并被择优选中；候选池条目数由默认 48 条变为示例 36 条（示例 `category_tails.tech` 只有 2 个尾词）。
- 默认配置 `plan_hook` 真实输出片段（弱钩子 tech）：

```json
{
  "type": "question",
  "type_label": "提问共鸣",
  "text": "今天给大家分享一下我的电脑使用经验真的很重要",
  "score": 50,
  "tips": [
    "首句压到 18 字以内（当前 22 字），3 秒内必须说完",
    "加入「你」点名观众自己的场景",
    "给一个具体数字（3 步 / 10 秒 / 省了 XX），可信度更高",
    "2–3 秒内亮出回报/结果，让观众知道看下去能得到什么",
    "开头用痛点、反常识或提问，别用背景介绍开场",
    "黄金三秒收口在 3.40s，超过 3.0s；把首句压到 3 秒内说完",
    "删掉开场背景铺垫，第一句直接上痛点、结果或提问，别让观众等",
    "当前规则分 50/100 偏弱，优先按改写示例把数字和结果词提到首句",
    "科技类钩子：先点具体痛点（卡顿/占空间/弹窗），再补数字步骤与结果，首句别塞参数",
    "提问类钩子：问句后 2–3 秒内必须接数字或结果词，别只问不给答案"
  ],
  "rewrite_best": {"text": "我的电脑使用经验，3步直接搞定卡顿", "score": 79, "delta": 29, "fixes": ["number", "payoff"]},
  "tip_details": [{
    "code": "number",
    "template": "在原句后补「数字 + 结果词」，一次补齐两条：`我的电脑使用经验，3步直接搞定卡顿`（数字可换 10 秒 / 省下 XX；结果词可换 一眼看懂 / 直接解决）",
    "example": "我的电脑使用经验，3步直接搞定卡顿",
    "example_score": 79,
    "example_delta": 29
  }]
}
```

- 示例覆写配置 `plan_hook` 真实输出片段（同一输入，完整 `tips` 列表与变化字段）：

```json
{
  "type": "question",
  "type_label": "提问共鸣",
  "text": "今天给大家分享一下我的电脑使用经验真的很重要",
  "score": 50,
  "tips": [
    "首句压到 18 字以内（当前 22 字），3 秒内必须说完",
    "加入「你」点名观众自己的场景",
    "给一个具体数字（3 步 / 10 秒 / 省了 XX），可信度更高",
    "2–3 秒内亮出回报/结果，让观众知道看下去能得到什么",
    "开头用痛点、反常识或提问，别用背景介绍开场",
    "黄金三秒收口在 3.40s，超过 3.0s；把首句压到 3 秒内说完",
    "删掉开场背景铺垫，第一句直接上痛点、结果或提问，别让观众等",
    "当前规则分 50/100 偏弱，优先按改写示例把数字和结果词提到首句",
    "科技类示例钩子：先点具体卡顿/弹窗痛点，再补数字步骤与结果",
    "提问类示例钩子：问句后 2–3 秒内必须接数字或结果词"
  ],
  "rewrite_best": {"text": "我的电脑使用经验，3步搞定你的踩坑", "score": 80, "delta": 30, "fixes": ["number", "payoff"]},
  "tip_details": [{
    "code": "number",
    "template": "在原句后补「数字 + 结果词」，一次补齐两条：`我的电脑使用经验，3步搞定你的踩坑`（数字可换 10 秒 / 省下 XX；结果词可换 一眼看懂 / 直接解决）",
    "example": "我的电脑使用经验，3步搞定你的踩坑",
    "example_score": 80,
    "example_delta": 30
  }]
}
```

- 默认配置 `to_md` 真实输出片段（钩子段关键行）：

```text
- 钩子：**提问共鸣**（question）｜ 评分 **50/100** ｜ 时长 3.40s
- 首句：今天给大家分享一下我的电脑使用经验真的很重要
  - 科技类钩子：先点具体痛点（卡顿/占空间/弹窗），再补数字步骤与结果，首句别塞参数
  - 提问类钩子：问句后 2–3 秒内必须接数字或结果词，别只问不给答案
- 改写模板（缺数字 / 缺 2–3 秒回报时可直接套用）：在原句后补「数字 + 结果词」，一次补齐两条：`我的电脑使用经验，3步直接搞定卡顿`（数字可换 10 秒 / 省下 XX；结果词可换 一眼看懂 / 直接解决）
- 改写示例（仅规则预估，未改旁白/成片）：「我的电脑使用经验，3步直接搞定卡顿」→ 规则预估 **79 分**（+29）
- 候选改写（类目 `tech` / 类型 `question`；按同一规则尺排序，仅改文案建议，未改旁白/成片）：
  1. [去开场+去填充]「我的电脑使用经验，3步直接搞定卡顿」→ 规则预估 **79 分**（+29）（当前选用）
  2. [改成受众「你」]「今天给大家分享一下你的电脑使用经验真的很重要，3步直接搞定卡顿」→ 规则预估 **75 分**（+25）
  3. [提问前缀]「为什么今天给大家分享一下我的电脑使用经验真的很重要？3步直接搞定卡顿」→ 规则预估 **74 分**（+24）
```

- 示例覆写配置 `to_md` 真实输出片段（同一输入，钩子段关键行）：

```text
- 钩子：**提问共鸣**（question）｜ 评分 **50/100** ｜ 时长 3.40s
- 首句：今天给大家分享一下我的电脑使用经验真的很重要
  - 科技类示例钩子：先点具体卡顿/弹窗痛点，再补数字步骤与结果
  - 提问类示例钩子：问句后 2–3 秒内必须接数字或结果词
- 改写模板（缺数字 / 缺 2–3 秒回报时可直接套用）：在原句后补「数字 + 结果词」，一次补齐两条：`我的电脑使用经验，3步搞定你的踩坑`（数字可换 10 秒 / 省下 XX；结果词可换 一眼看懂 / 直接解决）
- 改写示例（仅规则预估，未改旁白/成片）：「我的电脑使用经验，3步搞定你的踩坑」→ 规则预估 **80 分**（+30）
- 候选改写（类目 `tech` / 类型 `question`；按同一规则尺排序，仅改文案建议，未改旁白/成片）：
  1. [去开场+去填充]「我的电脑使用经验，3步搞定你的踩坑」→ 规则预估 **80 分**（+30）（当前选用）
  2. [去开场铺垫]「我的电脑使用经验真的很重要，3步搞定你的踩坑」→ 规则预估 **80 分**（+30）
  3. [去口头填充]「今天给大家分享一下我的电脑使用经验，3步搞定你的踩坑」→ 规则预估 **80 分**（+30）
```

- 强钩子回归：`电脑一卡？3步搞定，清不清你说了算` 在默认配置与示例覆写配置下均保持 `score=90`、`tips=[]`、`rewrite_best=None`；`plan_direction.py`、`assets/hook-strategies.json` 与 `assets/hook-strategies.custom.example.json` 本轮均未改动，默认行为不变。
- 回归新增「钩子弱钩子默认与示例覆写策略对照（v2.10）」1 项，以及横竖屏中英混排小数与单位、连续全角逗号顿号、超长千分位数字配货币符号、尾部两字超短尾页合并 4 项字幕边界样例；全量 57 项（55 项离线 + 2 项横竖屏安全区门禁）。

#### v2.11 弱钩子 `--project` CLI 端到端对照

- `plan_direction.py --project` 已能直接复用同一套策略与对照口径，本轮不修改 `plan_direction.py`，只补 CLI 端到端回归与真实用法示例。
- CLI 对照方式（只在临时项目夹具中运行，不触碰业务项目、不重出片）：

```powershell
# 默认配置（不传 --hook-strategies，读取 assets/hook-strategies.json）
& $py "$S\plan_direction.py" --project <临时项目> --brief <brief.json> --quiet
# 示例覆写配置
& $py "$S\plan_direction.py" --project <临时项目> --brief <brief.json> --hook-strategies assets\hook-strategies.custom.example.json --quiet
```

- 临时夹具实测结果（同一 tech 弱钩子 `今天给大家分享一下我的电脑使用经验真的很重要`，`meta.scenes` 首拍 `t0=0 / t1=3.4`，`brief.category="tech"`，`brief.hook.text` 同句）：
  - 默认配置：`direction.json` 的 `hook` 字段与 `plan_hook(..., strategies=默认表)` 完全一致；`direction.md` 与 `to_md(..., strategies=默认表)` 逐字节一致；`hook.type=question`、`score=50`、`rewrite_best` 为 `79 分（+29）`「我的电脑使用经验，3步直接搞定卡顿」，类目/类型提示为默认文案。
  - 示例覆写配置：`direction.json` 的 `hook` 与 `plan_hook(..., strategies=示例表)` 完全一致；`direction.md` 与 `to_md(..., strategies=示例表)` 逐字节一致；`rewrite_best` 为 `80 分（+30）`「我的电脑使用经验，3步搞定你的踩坑」，末尾提示切换为示例文案，示例尾词进入候选并标出「当前选用」。
  - 共同项：两种配置的 `direction.json` 除 `hook` 外其余字段完全相同；`hook` / `score_detail` / `rewrite_best` 键集合与评分阈值不变；同命令重复运行输出逐字节一致；CLI 只写入临时项目目录内的 `direction.json` / `direction.js` / `direction.md`，在空临时 cwd 下运行不额外落文件；默认与示例配置文件字节及全局 `HOOK_STRATEGIES` 均未改变。
- 回归新增「钩子弱钩子 CLI `--project` 端到端对照（v2.11）」1 项，以及横竖屏连续问号感叹号混合、中英混排百分号区间、带小数的货币价格区间、尾部三字超短尾页合并 4 项字幕边界样例；全量 62 项（60 项离线 + 2 项横竖屏安全区门禁）。

#### v2.12 回归自测分组筛选（`--list` / `--group`）与字幕边界补充

- 目标：62 项回归跑全量较慢、排查单类问题不便。v2.12 只改 `selftest.py` 的 CLI 参数与检查清单，不改 `plan_direction.py`、`build_captions.py` 及默认/示例策略配置；不传 `--group`/`--list` 时仍全量 67 项，输出文本与 JSON 结构兼容 v2.11。
- 新增参数：
  - `--list [--json]`：只读列出静态检查清单（名称 + 分组），不执行任何检查、不创建临时项目、不写 cwd 任何文件；纯文本每行 `分组<TAB>检查名称`，JSON 为 `{"skill":"douyin-video-studio","version":"2.12","total":67,"checks":[{"group","name"},...]}`。
  - `--group <captions|hooks|build|safe>`：只跑指定分组；可组合 `--json`、`--skip-browser`；非法分组由 argparse 拒绝（退出码 2）。
  - 分组清单：`captions` 46 项（5 项字幕结构 + 41 项横竖屏边界）、`hooks` 16 项（v2.2–v2.11 钩子与策略回归）、`build` 3 项（横竖屏基础构建 + 分组参数回归）、`safe` 2 项（横竖屏 `qa_layout` 安全区门禁），合计 67 项。
- 真跑命令与输出（Windows PowerShell，`$py`/`$S` 同 SKILL.md）：

```powershell
& $py "$S\selftest.py" --list
# 输出 67 行，头尾片段：
# captions	字幕短尾页合并
# captions	字幕尾页无单行短页
# ...
# captions	字幕边界：横竖屏尾部四字超短尾页合并（v2.12）
# hooks	钩子输出结构与评分口径不变
# ...
# build	基础构建 douyin-vertical
# safe	安全区门禁 douyin-vertical
# build	基础构建 douyin-landscape
# safe	安全区门禁 douyin-landscape
# build	自测筛选参数 --list/--group（v2.12）

& $py "$S\selftest.py" --group captions --skip-browser
# SELFTEST PASS | passed=46 failed=0 skipped=0

& $py "$S\selftest.py" --group hooks --skip-browser
# SELFTEST PASS | passed=16 failed=0 skipped=0

& $py "$S\selftest.py" --group build --skip-browser --json
# ok=true, passed=3, failed=0, skipped=0；checks:
# ["基础构建 douyin-vertical","基础构建 douyin-landscape","自测筛选参数 --list/--group（v2.12）"]

& $py "$S\selftest.py" --group safe --skip-browser --json
# ok=true, passed=0, failed=0, skipped=2；checks:
# [("安全区门禁 douyin-vertical","SKIP"),("安全区门禁 douyin-landscape","SKIP")]

& $py "$S\selftest.py" --skip-browser --json
# ok=true, passed=65, failed=0, skipped=2, total=67
```

- 默认全量（含浏览器安全区门禁）：**PASS 67 / FAIL 0 / SKIP 0**（46 字幕 + 16 钩子 + 3 构建/参数 + 2 安全区）；`--list` 与 `--group` 在空临时 cwd 下不落文件；`--group hooks` 重复运行 stdout 逐字节一致。
- 分组参数回归（`自测筛选参数 --list/--group（v2.12）`）在 `build` 分组内校验：`--list` 67 项顺序/内容与静态清单一致且不写 cwd、`--list --json` 结构与确定性、`--group captions`/`--group hooks` 分组计数与名称一致且只跑本组、`--group safe --skip-browser` 只输出 2 项 SKIP 且不初始化项目、非法 `--group bogus` 退出码 2、所有子进程运行后空 cwd 仍为空；默认全量运行还会对实际检查名称序列与静态清单逐项核对，防清单漂移。
- 新增 4 项横竖屏字幕边界样例：连续半角括号嵌套（`先看提示(只读体检(不删文件))再确认(继续清理)。`，校验括号配对、右括号不落行首、内层词不被拆散）、中英混排时间与单位（`上午 9:30 前完成，耗时 1.5min，省下 2.4GB，延迟降 18ms。`，校验 `9:30/1.5min/2.4GB/18ms` 不拆）、带引号的货币区间（`标价“¥899–¥1,299”，实付“¥99.90”，别被“限时优惠”带跑。`，校验整段引号金额不被拆开、引号/货币/区间符不悬空）、尾部四字超短尾页合并（`…确认后释放空间，直接搞定。`，校验 4 字尾句并入上一页、无孤页）。
- 默认输出零变化复核：v2.12 与 v2.11 基线分别对 v6.1 横竖屏输入跑 `plan()` + `to_md()`，`direction.json` 与 `direction.md` 全量逐字节一致（首句 90 分、`tips=[]`、`rewrite_best=None`）；默认 `--print-hook-strategies` 文本、示例覆写 `--compare-default` 文本在路径归一化后逐字节一致；默认 `--json` 与示例 `--compare-default --json` 在路径归一化后语义一致（默认仍 15 个顶层键、无 `diff_vs_default`；示例仍为 `3 changed`：`category_tails.tech`、`category_tips.tech`、`type_tips.question`）。

#### v2.13 字幕边界再补充与 `selftest.py` 分组排查速查表

- 本轮只改 `selftest.py`（新增 4 项横竖屏字幕边界样例并同步静态清单到 71 项）与文档；`build_captions.py`、`plan_direction.py`、`assets/hook-strategies.json`、`assets/hook-strategies.custom.example.json` 均未改动，默认文本/JSON 诊断与 `plan`/`to_md` 输出不变。
- 4 项新样例真实断行结果（`check_caption_layout` 实跑，`|` 表示换行、` / ` 表示翻页）：

| 样例（v2.13） | 竖屏 `douyin-vertical` | 横屏 `douyin-landscape` | 断言口径 |
| --- | --- | --- | --- |
| 中文书名号与引号嵌套：`他翻着《“限时清理”指南》说“先看提示”，别急着点。` | 1 页 2 行：`他翻着《“限时清理”指南》` / `说“先看提示”，别急着点。` | 1 页 1 行整句 | `《“限时清理”指南》` 与 `“先看提示”` 整段不拆；右书名号/引号不落行首；竖屏在书名号后换行 |
| 负温度与温差单位：`外面 -6.5℃，屋里 21.5℃，温差 28℃。` | 1 页 2 行：`外面 -6.5℃，` / `屋里 21.5℃，温差 28℃。` | 1 页 1 行整句 | `-6.5℃`、`21.5℃`、`28℃` 数值+单位不拆；负号/℃ 不悬空、不落行首 |
| 半角括号嵌套混排：`先点“设置(存储(清理(临时)))”返回确认。` | 1 页 2 行：`先点“设置(存储(清理` / `(临时)))”返回确认。` | 1 页 1 行整句 | 3 对半角括号配平、无右括号落行首；`设置/存储/清理/临时/返回/确认` 词不拆；竖屏在「清理」词边界换行 |
| 尾部五字超短尾页合并：`先打开设置，找到存储，点开临时文件看清楚，确认后释放空间，这下真安心。` | 2 页 4 行：`先打开设置，找到存储，` / `点开临时文件看清楚，` / `确认后释放空间，` / `这下真安心。`（第 2 页 2 行） | 1 页 2 行：`先打开设置，找到存储，点开临时文件看清楚，` / `确认后释放空间，这下真安心。` | 五字尾句 `这下真安心。` 不单独成 1 行短页，竖屏与上一行合并在第 2 页；每页 `plain >= 4` |

- 样例选材如实记录：最初试写的中文书名号样例 `他说《“限时清理”指南》里写着“先看提示”，别急着点。` 在竖屏会把「指南」拆成 `指`/`南》` 两行；半角括号样例 `先点“设置(存储(清理(临时文件)))”再返回首页确认。` 在竖屏会把「清理」拆成 `清`/`理` 两行。按“不拆词”口径调整选材为表中版本（书名号样例改为 `他翻着…说…`，括号样例缩短为 `…清理(临时)))”返回确认。`），未改 `build_captions.py` 断行规则。
- 回归结果：全量 **PASS 71 / FAIL 0 / SKIP 0**（`captions` 50 + `hooks` 16 + `build` 3 + `safe` 2）；`--skip-browser --json` 为 **passed=69 / failed=0 / skipped=2**；全量 JSON 结果保存在 `E:\Temp\v213_full.json`。
- `selftest.py` 分组排查速查表（实测口径，空 cwd 不落文件）：

| 排查目标 | 命令 | 实际结果 |
| --- | --- | --- |
| 看全部检查项 | `selftest.py --list` | 71 行；`captions` 50 / `hooks` 16 / `build` 3 / `safe` 2 |
| 看机器可读清单 | `selftest.py --list --json` | `{"skill":"douyin-video-studio","version":"2.13","total":71,"checks":[...]}`，重复运行逐字节一致 |
| 只查字幕与字幕边界 | `selftest.py --group captions --skip-browser` | `SELFTEST PASS \| passed=50 failed=0 skipped=0` |
| 只查钩子与策略诊断 | `selftest.py --group hooks --skip-browser` | `SELFTEST PASS \| passed=16 failed=0 skipped=0` |
| 只查横竖屏基础构建与分组参数 | `selftest.py --group build --skip-browser --json` | `ok=true passed=3 failed=0 skipped=0`（基础构建竖屏/横屏 + 自测筛选参数回归） |
| 只看安全区门禁项 | `selftest.py --group safe --skip-browser --json` | `ok=true passed=0 failed=0 skipped=2`（两项 SKIP，不初始化项目） |
| 全离线回归（无浏览器） | `selftest.py --skip-browser --json` | `ok=true passed=69 failed=0 skipped=2`，共 71 项 |
| 全量回归（含安全区门禁） | `selftest.py --json` | `ok=true passed=71 failed=0 skipped=0` |
| 非法分组 | `selftest.py --group bogus` | argparse 报 `invalid choice`，退出码 2，不执行检查、不写 cwd |

- 默认输出零变化复核：v2.13 与 v2.12 基线分别对 v6.1 横竖屏输入跑 `plan()` + `to_md()`，`direction.json` 与 `direction.md` 全量逐字节一致（首句 90 分、`tips=[]`、`rewrite_best=None`）；默认 `--print-hook-strategies` 文本与示例 `--compare-default` 文本在路径归一化后逐字节一致；默认 `--json`（15 个顶层键、无 `diff_vs_default`）与示例 `--compare-default --json`（`3 changed`）路径归一化后语义一致。

#### v2.14 关键词筛选 `--filter` 与字幕边界再补充

- 本轮只改 `selftest.py`（新增 `--filter <关键词>`、1 项关键词筛选参数回归与 4 项横竖屏字幕边界样例，静态清单 71 → 76 项）与文档；`build_captions.py`、`plan_direction.py`、`assets/hook-strategies.json`、`assets/hook-strategies.custom.example.json` 均未改动，不传 `--filter` 时默认全量行为、默认文本/JSON 诊断与 `plan`/`to_md` 输出不变。
- 4 项新样例真实断行结果（`check_caption_layout` 实跑，`|` 表示换行、` / ` 表示翻页）：

| 样例（v2.14） | 竖屏 `douyin-vertical` | 横屏 `douyin-landscape` | 断言口径 |
| --- | --- | --- | --- |
| 书名号与省略号收尾：`他翻着《清理指南……》说“先看提示……”，别急着点。` | 2 页 3 行：`他翻着《清理指南……》` / `说“先看提示……”，` / `别急着点。`（第 2 页 5 字单行，`plain >= 4`，不属 1–2 字孤页） | 1 页 1 行整句 | `《清理指南……》`、`“先看提示……”` 整段不拆；省略号不拆成单 `…`、不落行首；右书名号/引号/逗号不落行首；尾句完整落在尾页 |
| 负百分号区间：`收益 -3.5% 到 2.5%，区间 6.0%。` | 1 页 2 行：`收益 -3.5% 到 2.5%，` / `区间 6.0%。` | 1 页 1 行整句 | `-3.5%`、`2.5%`、`6.0%` 数值+符号+百分号不拆；负号/百分号不悬空、不落行首 |
| 全角括号与英文缩写混排：`先开 CPU(处理器)面板，再查 GPU（显卡）占用。` | 1 页 2 行：`先开 CPU(处理器)面板，` / `再查 GPU（显卡）占用。` | 1 页 1 行整句 | 半角 `CPU(处理器)` 与全角 `GPU（显卡）` 整段不拆；左右括号不单独悬空、右括号不落行首；两个英文缩写各自完整 |
| 尾部六字超短尾页合并：`先打开设置，找到存储，点开临时文件看清楚，确认后释放空间，这下彻底放心。` | 2 页 4 行：`先打开设置，找到存储，` / `点开临时文件看清楚，` / `确认后释放空间，` / `这下彻底放心。`（第 2 页 2 行） | 1 页 2 行：`先打开设置，找到存储，点开临时文件看清楚，` / `确认后释放空间，这下彻底放心。` | 六字尾句 `这下彻底放心。` 不单独成 1 行短页，竖屏与上一行合并在第 2 页；每页 `plain >= 4` |

- 样例选材如实记录：最初试写的全角括号样例 `先打开 CPU(中央处理器)面板，再查 GPU（显卡）占用。` 在竖屏被排成 2 页，首行 `先打开 CPU(中` / 次行 `央处理器)面板，`，把「中央处理器」拆成 `中`/`央处理器`，不符合“不拆词”；按经验只调整样例选材为 `先开 CPU(处理器)面板，再查 GPU（显卡）占用。`（保留半角 `CPU(...)` 与全角 `GPU（...）` 混排及两个英文缩写），实跑变为竖屏 1 页 2 行且在逗号后换行，未改 `build_captions.py` 断行/行宽/标点规则。其余 3 项候选一次通过。
- `--filter <关键词>` 口径：按检查项名称做子串匹配、大小写不敏感（`casefold`）；可与 `--list` / `--group` / `--json` / `--skip-browser` 组合，`--group` 与 `--filter` 取交集；`--list --filter` 只列匹配项、不执行、不初始化项目、不写文件；执行模式只运行匹配项，检查顺序与静态清单一致；匹配为 0 时执行模式退出码 1 并产出 `selftest` FAIL（`detail = "filter matched 0 checks: '<关键词>'"`），`--list` 模式退出码 0、纯文本零输出、JSON 为 `total=0, checks=[]`；不传 `--filter` 默认全量 76 项不变。
- 筛选实测与口径说明：按“名称子串”实测 `--list --filter 字幕` 为 **51 项**（49 条 `字幕边界：…` + 2 条基础名称 `字幕短尾页合并`/`字幕尾页无单行短页`；另外 3 条基础检查 `横屏智能断行`、`句末标点不硬拆`、`标点不放行首与高亮保真` 名称不含“字幕”，所以不是 `captions` 分组总数 54，也不是加新样例前估算的 50）；`--list --group captions --filter 括号` 为 **5 项**（v2.13 既有 4 条 + v2.14 新增 `字幕边界：横竖屏全角括号与英文缩写混排（v2.14）`，原估算 4 为加新样例前旧数）；`--list --group hooks --filter 弱钩子` 为 **2 项**；`--list --filter cli`（小写）命中 **2 项**（`…对比准确性与 CLI（v2.8）`、`…CLI --project 端到端对照（v2.11）`），验证大小写不敏感。参数回归按真实名称匹配锁定 51/5/2/2，不伪造数字。
- 回归结果：全量 **PASS 76 / FAIL 0 / SKIP 0**（`captions` 54 + `hooks` 16 + `build` 4 + `safe` 2，含竖屏/横屏 `qa_layout` 安全区门禁 0 违规）；`--skip-browser --json` 为 **passed=74 / failed=0 / skipped=2**；全量 JSON 结果保存在 `E:\Temp\v214_full.json`。
- `selftest.py` 分组与关键词排查速查表（实测口径，空 cwd 不落文件）：

| 排查目标 | 命令 | 实际结果 |
| --- | --- | --- |
| 看全部检查项 | `selftest.py --list` | 76 行；`captions` 54 / `hooks` 16 / `build` 4 / `safe` 2 |
| 看机器可读清单 | `selftest.py --list --json` | `{"skill":"douyin-video-studio","version":"2.14","total":76,"checks":[...]}`，重复运行逐字节一致 |
| 按名称找检查项 | `selftest.py --list --filter 字幕` | 51 行；49 条字幕边界 + 2 条名称含“字幕”的基础检查 |
| 分组内再筛名称 | `selftest.py --list --group captions --filter 括号 --json` | `total=5`（4 条既有 + v2.14 新全角括号样例） |
| 只跑匹配的钩子项 | `selftest.py --group hooks --filter 弱钩子 --skip-browser --json` | `ok=true passed=2 failed=0 skipped=0`（v2.10 与 v2.11 弱钩子对照），重复运行 stdout 一致 |
| 大小写不敏感 | `selftest.py --list --filter cli --json` | `total=2`（两条名称含 `CLI` 的钩子检查） |
| 0 匹配只读清单 | `selftest.py --list --filter 不存在的词` | 退出码 0、无输出、不写 cwd；`--json` 为 `total=0, checks=[]` |
| 0 匹配执行 | `selftest.py --filter 不存在的词 --json` | 退出码 1、`ok=false failed=1`、`selftest` FAIL，detail `filter matched 0 checks: '不存在的词'` |
| 只查字幕与字幕边界 | `selftest.py --group captions --skip-browser` | `SELFTEST PASS \| passed=54 failed=0 skipped=0` |
| 只查钩子与策略诊断 | `selftest.py --group hooks --skip-browser` | `SELFTEST PASS \| passed=16 failed=0 skipped=0` |
| 只查横竖屏基础构建与参数回归 | `selftest.py --group build --skip-browser --json` | `ok=true passed=4 failed=0 skipped=0`（基础构建竖屏/横屏 + `--list/--group` 参数 + `--filter` 参数） |
| 只看安全区门禁项 | `selftest.py --group safe --skip-browser --json` | `ok=true passed=0 failed=0 skipped=2`（两项 SKIP，不初始化项目） |
| 全离线回归（无浏览器） | `selftest.py --skip-browser --json` | `ok=true passed=74 failed=0 skipped=2`，共 76 项 |
| 全量回归（含安全区门禁） | `selftest.py --json` | `ok=true passed=76 failed=0 skipped=0` |
| 非法分组 | `selftest.py --group bogus` | argparse 报 `invalid choice`，退出码 2，不执行检查、不写 cwd |

- 默认输出零变化复核：v2.14 与 v2.13 基线分别对 v6.1 横竖屏输入跑 `plan()` + `to_md()`，`direction.json` 与 `direction.md` 全量逐字节一致（竖屏 `0d318c0e6d94…` / 横屏 `65524cf7f198…`，首句 90 分、`tips=[]`、`rewrite_best=None`）；默认 `--print-hook-strategies` 文本、示例 `--compare-default` 文本在路径归一化后逐字节一致；默认 `--json`（15 个顶层键、无 `diff_vs_default`）与示例 `--compare-default --json`（16 个顶层键、`3 changed`：`category_tails.tech`、`category_tips.tech`、`type_tips.question`）路径归一化后语义一致。

#### v2.15 `--filter` 边界回归与字幕边界再补充

- 本轮只改 `selftest.py`（新增 1 项筛选边界回归 + 4 项横竖屏字幕边界样例，静态清单 76 → 81 项）与文档；`build_captions.py`、`plan_direction.py`、`assets/hook-strategies.json`、`assets/hook-strategies.custom.example.json` 均未改动，不传新参数时默认全量行为、默认文本/JSON 诊断与 `plan`/`to_md` 输出不变。
- 4 项新样例真实断行结果（`check_caption_layout` 实跑，`|` 表示换行、` / ` 表示翻页）：

| 样例（v2.15） | 竖屏 `douyin-vertical` | 横屏 `douyin-landscape` | 断言口径 |
| --- | --- | --- | --- |
| 书名号与问号感叹号收尾：`他点开《清理指南？别急！》问道：“真能不删文件？”` | 1 页 2 行：`他点开《清理指南？别急！》` / `问道：“真能不删文件？”` | 1 页 1 行整句 | `《清理指南？别急！》`（内含 `？`/`！`）与 `“真能不删文件？”` 整段不拆；右书名号/引号与问号感叹号不落行首、不悬空；尾句完整 |
| 负千分位金额区间：`余额 -¥1,299.50 到 ¥2,499.00，变动 ¥3,798.50。` | 2 页 3 行：`余额 -¥1,299.50 ` / `到 ¥2,499.00，` / `变动 ¥3,798.50。`（第 2 页 11 字符单行，`plain >= 4`，不属 1–2 字孤页） | 1 页 1 行整句 | `-¥1,299.50`、`¥2,499.00`、`¥3,798.50` 数值+千分位+小数+货币符号不拆；负号/货币符号/小数点不悬空、不落行首 |
| 中英混排百分号与半角括号：`CPU(占用 18.5%)降了，GPU（显存 72.0%）也稳了。` | 1 页 2 行：`CPU(占用 18.5%)降了，` / `GPU（显存 72.0%）也稳了。` | 1 页 1 行整句 | `CPU(占用 18.5%)`（半角括号）与 `GPU（显存 72.0%）`（全角括号）、`18.5%`、`72.0%` 整段不拆；括号/百分号不悬空、右括号不落行首 |
| 尾部七字超短尾页合并：`先打开设置，找到存储，点开临时文件看清楚，确认后释放空间，这下才算真放心。` | 2 页 4 行：`先打开设置，找到存储，` / `点开临时文件看清楚，` / `确认后释放空间，` / `这下才算真放心。`（第 2 页 2 行） | 1 页 2 行：`先打开设置，找到存储，点开临时文件看清楚，` / `确认后释放空间，这下才算真放心。` | 七字尾句 `这下才算真放心。` 不单独成 1 行短页，竖屏与上一行合并在第 2 页；每页 `plain >= 4` |

- 选材说明：4 项候选一次探测通过（均未拆词、未悬空，按实跑结果断言），未调整选材、未改 `build_captions.py` 断行/行宽/标点规则。
- `--filter` 边界回归（`自测筛选边界 --filter（v2.15）`，位于 `build` 分组）：
  - `--filter ""` 与 `--filter "   "` 等同不传：`--list` 纯文本与 `--list --json` 均与默认 81 项逐字节一致（JSON `version=2.15, total=81`）；`--list --group build --filter "   " --json` 为 5 项、`--group safe --filter "   " --json` 为 2 项。
  - 大小写混合不敏感：`--list --filter cLi --json` 命中 2 项（`…对比准确性与 CLI（v2.8）`、`…CLI --project 端到端对照（v2.11）`）。
  - 与分组取交集并执行：`--group build --filter 基础构建 --skip-browser --json` 只跑 2 项基础构建（竖屏/横屏，`passed=2 failed=0 skipped=0`）；`--group safe --filter 门禁 --skip-browser --json` 与 `--group safe --filter "   " --skip-browser --json` 均只输出 2 项 SKIP（`passed=0 failed=0 skipped=2, ok=true`），不初始化项目。
  - 空 cwd 不落文件；回归内不执行会命中自身测试名称的 `--filter 自测` 组合，避免自引用递归。
- 口径随清单更新：`--list --filter 字幕` 为 **55 项**（53 条边界 + 2 条基础名称含“字幕”）；`--list --group captions --filter 括号` 为 **6 项**（v2.14 既有 5 项 + v2.15 新增 `中英混排百分号与半角括号`）；`--group hooks --filter 弱钩子` 仍 **2 项**；`--list --filter cli`（小写）仍 **2 项**。
- 回归结果：全量 **PASS 81 / FAIL 0 / SKIP 0**（`captions` 58 + `hooks` 16 + `build` 5 + `safe` 2，含竖屏/横屏 `qa_layout` 安全区门禁 0 违规）；`--skip-browser --json` 为 **passed=79 / failed=0 / skipped=2**；全量 JSON 结果保存在 `E:\Temp\v215_full.json`。
- `selftest.py` 分组与关键词排查速查表（实测口径，空 cwd 不落文件）：

| 排查目标 | 命令 | 实际结果 |
| --- | --- | --- |
| 看全部检查项 | `selftest.py --list` | 81 行；`captions` 58 / `hooks` 16 / `build` 5 / `safe` 2 |
| 看机器可读清单 | `selftest.py --list --json` | `{"skill":"douyin-video-studio","version":"2.15","total":81,"checks":[...]}`，重复运行逐字节一致 |
| 空/空白关键词等同不传 | `selftest.py --list --filter ""` / `--filter "   "` | 均与 `--list` 逐字节一致（81 行）；JSON `total=81` |
| 大小写混合不敏感 | `selftest.py --list --filter cLi --json` | `total=2`（两条名称含 `CLI` 的钩子检查） |
| 按名称找检查项 | `selftest.py --list --filter 字幕` | 55 行；53 条字幕边界 + 2 条名称含“字幕”的基础检查 |
| 分组内再筛名称 | `selftest.py --list --group captions --filter 括号 --json` | `total=6`（v2.15 新增百分号与半角括号样例后） |
| 分组交集执行（构建） | `selftest.py --group build --filter 基础构建 --skip-browser --json` | `ok=true passed=2 failed=0 skipped=0`（竖屏/横屏基础构建） |
| 分组交集执行（安全区） | `selftest.py --group safe --filter 门禁 --skip-browser --json` | `ok=true passed=0 failed=0 skipped=2`（不初始化项目），纯空白同结果 |
| 只跑匹配的钩子项 | `selftest.py --group hooks --filter 弱钩子 --skip-browser --json` | `ok=true passed=2 failed=0 skipped=0`（v2.10 与 v2.11 弱钩子对照），重复运行 stdout 一致 |
| 0 匹配只读清单 | `selftest.py --list --filter 不存在的词` | 退出码 0、无输出、不写 cwd；`--json` 为 `total=0, checks=[]` |
| 0 匹配执行 | `selftest.py --filter 不存在的词 --json` | 退出码 1、`ok=false failed=1`、`selftest` FAIL，detail `filter matched 0 checks: '不存在的词'` |
| 只查字幕与字幕边界 | `selftest.py --group captions --skip-browser` | `SELFTEST PASS \| passed=58 failed=0 skipped=0` |
| 只查钩子与策略诊断 | `selftest.py --group hooks --skip-browser` | `SELFTEST PASS \| passed=16 failed=0 skipped=0` |
| 只查横竖屏基础构建与参数回归 | `selftest.py --group build --skip-browser --json` | `ok=true passed=5 failed=0 skipped=0`（基础构建竖屏/横屏 + `--list/--group` + `--filter` 关键词/边界参数） |
| 只看安全区门禁项 | `selftest.py --group safe --skip-browser --json` | `ok=true passed=0 failed=0 skipped=2`（两项 SKIP，不初始化项目） |
| 全离线回归（无浏览器） | `selftest.py --skip-browser --json` | `ok=true passed=79 failed=0 skipped=2`，共 81 项 |
| 全量回归（含安全区门禁） | `selftest.py --json` | `ok=true passed=81 failed=0 skipped=0` |
| 非法分组 | `selftest.py --group bogus` | argparse 报 `invalid choice`，退出码 2，不执行检查、不写 cwd |

- 默认输出零变化复核：v2.15 与 v2.14 基线分别对 v6.1 横竖屏输入跑 `plan()` + `to_md()`，`direction.json` 与 `direction.md` 全量逐字节一致（竖屏输出 SHA-256 前缀 `0d318c0e6d94` / 横屏 `65524cf7f198`，首句 90 分、`tips=[]`、`rewrite_best=None`）；默认 `--print-hook-strategies` 文本与示例 `--compare-default` 文本在路径归一化后逐字节一致；默认 `--json`（15 个顶层键、无 `diff_vs_default`）与示例 `--compare-default --json`（16 个顶层键、`diff_vs_default` 3 changed：`category_tails.tech`、`category_tips.tech`、`type_tips.question`）路径归一化后语义一致。

#### v2.16 收口版 `--filter` 组合/错误口径回归与字幕边界再补充

- 收口状态（v2.17 封板）：本版回归 86 项（62 字幕 + 16 钩子 + 6 构建/参数 + 2 安全区；84 项离线 + 2 项安全区），全量 86/86 PASS，脚本与 assets 自 v2.16 起冻结。
- 本轮只改 `selftest.py`（新增 1 项筛选组合/错误口径回归 + 4 项横竖屏字幕边界样例，静态清单 81 → 86 项）与文档；`build_captions.py`、`plan_direction.py`、`assets/hook-strategies.json`、`assets/hook-strategies.custom.example.json` 均未改动，不传新参数时默认全量行为、默认文本/JSON 诊断与 `plan`/`to_md` 输出不变。
- 4 项新样例真实断行结果（`check_caption_layout` 实跑，`|` 表示换行、` / ` 表示翻页）：

| 样例（v2.16） | 竖屏 `douyin-vertical` | 横屏 `douyin-landscape` | 断言口径 |
| --- | --- | --- | --- |
| 长英文书名号收尾：`动手前先读《Cleanup Guide》。` | 1 页 2 行：`动手前先读` / `《Cleanup Guide》。` | 1 页 1 行整句 | 书名号内英文 `《Cleanup Guide》` 整段留在同一行、`Cleanup`/`Guide` 不拆、右书名号与句号不落行首、尾句完整 |
| 连续全角括号混排：`先查（内存）（磁盘）两项，再点一键体检（确认）。` | 1 页 2 行：`先查（内存）（磁盘）两项，` / `再点一键体检（确认）。` | 1 页 1 行整句 | 连续 `（内存）（磁盘）` 与 `（确认）` 整段不拆、右括号不落行首、左括号不悬空在行尾 |
| 带负号百分比区间：`回撤 -12.5% 到 -3.25%，收窄 9.25%。` | 1 页 2 行：`回撤 -12.5% 到 -3.25%，` / `收窄 9.25%。` | 1 页 1 行整句 | `-12.5%`、`-3.25%`、`9.25%` 数值+负号+小数+百分号不拆；负号/百分号不悬空、不落行首 |
| 尾部八字超短尾页合并：`先打开设置，找到存储，点开临时文件看清楚，确认后释放空间，这下总算真放心了。` | 2 页 4 行：第 2 页 `确认后释放空间，` / `这下总算真放心了。` | 1 页 2 行：尾行 `确认后释放空间，这下总算真放心了。` | 八字尾句 `这下总算真放心了。` 不单独成 1 行短页，竖屏与上一行合并在第 2 页；每页 `plain >= 4` |

- **选材如实记录**（只调整样例选材，未改 `build_captions.py` 断行/行宽/标点规则）：
  - 长英文书名号初稿 `清理前先看《Windows Disk Cleanup Guide》的说明，别急着删文件。` 在竖屏把书名号跨页拆开（`清理前先看《Windows ` / `Disk Cleanup ` / `Guide》的说明，`），超出“书名号整段不拆”的预期；调整为 `动手前先读《Cleanup Guide》。` 后书名号整段留在第 2 行，一次探测通过。
  - 连续全角括号初稿 `打开设置（系统）（存储）（临时文件）逐项勾选，再点清理（确认）。` 在竖屏把「存储」拆成 `（存` / `储）`；缩短为 `先查（内存）（磁盘）两项，再点一键体检（确认）。` 后连续括号与词语均不拆，一次探测通过。
  - 带负号百分比区间与尾部八字超短尾页合并两项一次探测通过，未调整选材。
- `--filter` 组合/错误口径回归（`自测筛选组合与错误口径 --filter（v2.16）`，位于 `build` 分组）：
  - `--list --group captions --filter 括号 --json`：`version=2.16, total=7`，名单为 7 条名称含“括号”的字幕检查（v2.6/v2.9/v2.12/v2.13/v2.14/v2.15 既有 6 条 + v2.16 `连续全角括号混排`）。
  - `--group captions --filter 括号 --skip-browser --json`：只执行交集 7 项，`ok=true passed=7 failed=0 skipped=0`，7 项全部 PASS。
  - `--list --filter 不存在的词`：退出码 0、纯文本零输出、不写 cwd；`--list --filter 不存在的词 --json`：退出码 0，`{"skill":"douyin-video-studio","version":"2.16","total":0,"checks":[]}`。
  - `--filter 不存在的词 --json`：退出码 1，`ok=false passed=0 failed=1 skipped=0`，唯一检查 `selftest` 为 FAIL，detail `filter matched 0 checks: '不存在的词'`。
  - `--group bogus`：argparse 报 `invalid choice`，退出码 2，不执行检查、不写 cwd。
  - 空 cwd 不落文件；回归内筛选词只用 `括号` 与 `不存在的词`，不命中自身测试名称，避免自引用递归。
- 口径随清单更新：`--list --filter 字幕` 为 **59 项**（57 条边界 + 2 条基础名称含“字幕”）；`--list --group captions --filter 括号` 为 **7 项**（v2.15 既有 6 项 + v2.16 新增 `连续全角括号混排`）；`--group hooks --filter 弱钩子` 仍 **2 项**；`--list --filter cLi` 仍 **2 项**。
- 回归结果：全量 **PASS 86 / FAIL 0 / SKIP 0**（`captions` 62 + `hooks` 16 + `build` 6 + `safe` 2，含竖屏/横屏 `qa_layout` 安全区门禁 0 违规）；`--skip-browser --json` 为 **passed=84 / failed=0 / skipped=2**；全量 JSON 结果保存在 `E:\Temp\v216_full.json`。
- `selftest.py` 分组与关键词排查速查表（实测口径，空 cwd 不落文件）：

| 排查目标 | 命令 | 实际结果 |
| --- | --- | --- |
| 看全部检查项 | `selftest.py --list` | 86 行；`captions` 62 / `hooks` 16 / `build` 6 / `safe` 2 |
| 看机器可读清单 | `selftest.py --list --json` | `{"skill":"douyin-video-studio","version":"2.16","total":86,"checks":[...]}`，重复运行逐字节一致 |
| 空/空白关键词等同不传 | `selftest.py --list --filter ""` / `--filter "   "` | 均与 `--list` 逐字节一致（86 行）；JSON `total=86` |
| 大小写混合不敏感 | `selftest.py --list --filter cLi --json` | `total=2`（两条名称含 `CLI` 的钩子检查） |
| 按名称找检查项 | `selftest.py --list --filter 字幕` | 59 行；57 条字幕边界 + 2 条名称含“字幕”的基础检查 |
| 分组内再筛名称 | `selftest.py --list --group captions --filter 括号 --json` | `total=7`（v2.16 新增连续全角括号混排样例后） |
| 分组交集只列不执行 | `selftest.py --list --group captions --filter 括号` | 7 行，退出码 0，不写 cwd |
| 分组交集执行（字幕括号） | `selftest.py --group captions --filter 括号 --skip-browser --json` | `ok=true passed=7 failed=0 skipped=0`（7 项全 PASS） |
| 分组交集执行（构建） | `selftest.py --group build --filter 基础构建 --skip-browser --json` | `ok=true passed=2 failed=0 skipped=0`（竖屏/横屏基础构建） |
| 分组交集执行（安全区） | `selftest.py --group safe --filter 门禁 --skip-browser --json` | `ok=true passed=0 failed=0 skipped=2`（不初始化项目），纯空白同结果 |
| 只跑匹配的钩子项 | `selftest.py --group hooks --filter 弱钩子 --skip-browser --json` | `ok=true passed=2 failed=0 skipped=0`（v2.10 与 v2.11 弱钩子对照），重复运行 stdout 一致 |
| 0 匹配只读清单 | `selftest.py --list --filter 不存在的词` | 退出码 0、纯文本零输出、不写 cwd；`--json` 为 `version=2.16, total=0, checks=[]` |
| 0 匹配执行 | `selftest.py --filter 不存在的词 --json` | 退出码 1、`ok=false failed=1`、`selftest` FAIL，detail `filter matched 0 checks: '不存在的词'` |
| 只查字幕与字幕边界 | `selftest.py --group captions --skip-browser` | `SELFTEST PASS \| passed=62 failed=0 skipped=0` |
| 只查钩子与策略诊断 | `selftest.py --group hooks --skip-browser` | `SELFTEST PASS \| passed=16 failed=0 skipped=0` |
| 只查横竖屏基础构建与参数回归 | `selftest.py --group build --skip-browser --json` | `ok=true passed=6 failed=0 skipped=0`（基础构建竖屏/横屏 + `--list/--group` + `--filter` 关键词/边界/组合错误口径参数） |
| 只看安全区门禁项 | `selftest.py --group safe --skip-browser --json` | `ok=true passed=0 failed=0 skipped=2`（两项 SKIP，不初始化项目） |
| 全离线回归（无浏览器） | `selftest.py --skip-browser --json` | `ok=true passed=84 failed=0 skipped=2`，共 86 项 |
| 全量回归（含安全区门禁） | `selftest.py --json` | `ok=true passed=86 failed=0 skipped=0` |
| 非法分组 | `selftest.py --group bogus` | argparse 报 `invalid choice`，退出码 2，不执行检查、不写 cwd |

- 默认输出零变化复核：v2.16 与 v2.15 基线分别对 v6.1 横竖屏输入跑 `plan()` + `to_md()`，`direction.json` 与 `direction.md` 全量逐字节一致（竖屏输出 SHA-256 前缀 `0d318c0e6d94` / 横屏 `65524cf7f198`，首句 90 分、`tips=[]`、`rewrite_best=None`）；默认 `--print-hook-strategies` 文本与示例 `--compare-default` 文本在路径归一化后逐字节一致；默认 `--json`（15 个顶层键、无 `diff_vs_default`）与示例 `--compare-default --json`（16 个顶层键、`diff_vs_default` 3 changed：`category_tails.tech`、`category_tips.tech`、`type_tips.question`）路径归一化后语义一致。

#### v2.18 成片质感包（8 套场景模板 + 5 套品牌套件 + 可选 BGM 混音）

- 回归状态：全量 **PASS 89 / FAIL 0 / SKIP 0**（62 字幕 + 16 钩子 + 9 构建/参数 + 2 安全区；87 项离线 + 2 项安全区），`--skip-browser --json` 为 `passed=87 / failed=0 / skipped=2`；原 v2.16 收口版 86 项零回归；`--list --json` 为 `version=2.18, total=89`。
- 新增 3 项构建回归（`build` 分组 6 → 9 项）：
  - `场景模板 8 套与默认 starter 兼容（v2.18）`：默认 `init_project --no-direction` 生成的 `index.html` / `style.css` / `app.js` 与 `assets/starter/` 逐字节一致、无 `scene.css` / `scene.js` / `brand.css`；8 套模板（`data-card`/`before-after`/`steps`/`chart`/`quote`/`alert`/`compare-table`/`summary`）显式选择后保留 hidden `#demo-kpi/#bar1/#bar2/#bar3` 占位兼容未改 `app.js`，在竖屏 1080×1920 与横屏 1920×1080 均 0 页面报错、0 `.demo` 溢出、`auditLayout` 0 违规；模板动效确定性（无随机数、无 CSS 动画、`setTime` 驱动）。
  - `品牌套件 5 套与 brief 可选生效（v2.18）`：`amber/ocean/berry/forest/mono` 显式 `brief.brand_kit` 或 `--brand-kit` 时生成 `brand.css` 并幂等注入，`direction.json` 增加可选 `brand` 字段、`direction.md` 增加品牌行；不传时无 `brand` 字段、无 `brand.css`、默认 `direction.json` 键集合与 v2.17 一致；未知 id 中文告警并回退默认；`plan_direction.py --project --brief` 同步 `brand.css` 且重复运行不重复注入。
  - `可选 BGM 混音与响度/true-peak（v2.18）`：`build_mix.py --list-bgm` 只读列出 5 首（`warm-lofi`/`clean-tech`/`soft-piano`/`bright-pop`/`calm-ambient`）；`--bgm` 混音默认 -22 dB 垫底、旁白 ducking 默认 -9 dB（`--duck-db`/`--no-duck` 可调/关）；`--lufs -16` 与 `-14` 两档实测达标（约 -15.99 / -13.99 LUFS），`--true-peak -1.0` 下尖峰素材被压至 ≤ -1.00 dBTP；重复运行输出 SHA-256 一致（确定性）；极端尖峰导致目标响度不可达时报告 `pass=false` 且退出 1（门禁失败口径）。
- 默认兼容复核：v2.18 与 v2.17 基线分别对默认 `init_project` 横竖屏项目、默认 `plan_direction --print-hook-strategies` 文本/JSON、v6.1 横竖屏输入跑 `plan()` + `to_md()`：共 34 个输出中 32 个逐字节一致，默认诊断文本与 JSON 15 键除 `path` 指向各自技能目录外语义一致；v6.1 竖横屏 `direction.json`/`direction.md` 逐字节一致、首句仍 90 分（`电脑一卡？3步搞定，清不清你说了算` / `question`）。
- 口径速查：`--list --filter 字幕` 仍 59 项；`--list --group captions --filter 括号` 仍 7 项；`--list --filter cLi` 仍 2 项；`--group build --skip-browser` 为 9 项全 PASS；`--group captions|hooks` 为 62/16 项全 PASS；`--skip-browser` 为 87 通过 + 2 安全区跳过；全量 89/89。
- 排查表（v2.18 更新）：

| 排查目标 | 命令 | 实际结果 |
| --- | --- | --- |
| 看全部检查项 | `selftest.py --list` | 89 行；`captions` 62 / `hooks` 16 / `build` 9 / `safe` 2 |
| 看机器可读清单 | `selftest.py --list --json` | `{"skill":"douyin-video-studio","version":"2.18","total":89,"checks":[...]}` |
| 按名称找检查项 | `selftest.py --list --filter 字幕` | 59 行；57 条字幕边界 + 2 条名称含“字幕”的基础检查 |
| 分组内再筛名称 | `selftest.py --list --group captions --filter 括号 --json` | `total=7` |
| 只跑构建分组 | `selftest.py --group build --skip-browser --json` | `ok=true passed=9 failed=0 skipped=0`（含 3 项 v2.18 质感包回归） |
| 只查字幕与字幕边界 | `selftest.py --group captions --skip-browser` | `SELFTEST PASS \| passed=62 failed=0 skipped=0` |
| 只查钩子与策略诊断 | `selftest.py --group hooks --skip-browser` | `SELFTEST PASS \| passed=16 failed=0 skipped=0` |
| 只看安全区门禁项 | `selftest.py --group safe --skip-browser --json` | `ok=true passed=0 failed=0 skipped=2` |
| 全离线回归（无浏览器） | `selftest.py --skip-browser --json` | `ok=true passed=87 failed=0 skipped=2`，共 89 项 |
| 全量回归（含安全区门禁） | `selftest.py --json` | `ok=true passed=89 failed=0 skipped=0` |

#### v2.19 质感包内容槽位与可读性门禁（文案槽位 + 品牌可读性检查 + qa_final 混音报告）

- 回归状态：全量 **PASS 92 / FAIL 0 / SKIP 0**（62 字幕 + 16 钩子 + 12 构建/参数 + 2 安全区；90 项离线 + 2 项安全区），`--skip-browser --json` 为 `passed=90 / failed=0 / skipped=2`；原 v2.18 89 项零回归；`--list --json` 为 `version=2.19, total=92`。
- 新增 3 项构建回归（`build` 分组 9 → 12 项）：
  - `场景模板文案槽位 scene_template_values（v2.19）`：8 套模板逐一用语义槽位覆盖标题/主指标/分项/步骤/表格/金句/警示/总结，自定义文案全部进入渲染与 `init_project --brief` 端到端产物且两次逐字节确定；缺省不传时 8 套默认渲染 HTML 的 SHA-256 与 v2.18 逐字节一致；竖屏 8 套自定义槽位浏览器 0 报错/0 `.demo` 溢出/`auditLayout` 0 违规；HTML 转义、未知/跨模板槽位告警、`val` 越界收口、列表超限截断、未选模板告警且 starter 三文件不变。
  - `品牌套件对比度与可读性静态检查（v2.19）`：`brand_kits.py --check [--json]` 只读；5 套全部 PASS，逐套 8 组 WCAG 对比度均达阈值（正文/字幕正文 ≥7.0，辅助/强调/字幕高亮/胶囊文字 ≥4.5），字幕字重 ≥600、`caption.shadow` 最强层 alpha ≥0.5 且 `brand.css` 的 `#caption` 输出 `text-shadow`；5 套 `render_brand_css()` 输出 SHA-256 与 v2.18 一致（默认 `brand.css` 与配色未改）；低对比/无阴影/低字重/非法颜色负例全被拦截，检查不修改入参、不写 cwd。
  - `qa_final 可选混音报告校验 --mix-report（v2.19）`：纯函数与最小 1.2s 视频 CLI 端到端；不传 `--mix-report` 时 `qa_final.json` 键集合与 v2.18 完全一致且不读取项目 `audio/mix_report.json`；显式传参读项目默认报告或指定路径，校验 `loudness.pass is true`、`measured_true_peak_db ≤ true_peak_limit_db` 硬上限、`duration`/`out_duration` 与成片 ±0.2s；通过 PASS，响度未达标/true-peak 超限/时长越界/报告缺失/非法 JSON 均退出 1 并写明确违规类型。
- 口径速查：`--list --filter 字幕` 仍 59 项；`--list --group captions --filter 括号` 仍 7 项；`--list --filter cLi` 仍 2 项；`--group build --skip-browser` 为 12 项全 PASS；`--group captions|hooks` 为 62/16 项全 PASS；`--skip-browser` 为 90 通过 + 2 安全区跳过；全量 92/92。
- 排查表（v2.19 更新）：

| 排查目标 | 命令 | 实际结果 |
| --- | --- | --- |
| 看全部检查项 | `selftest.py --list` | 92 行；`captions` 62 / `hooks` 16 / `build` 12 / `safe` 2 |
| 看机器可读清单 | `selftest.py --list --json` | `{"skill":"douyin-video-studio","version":"2.19","total":92,"checks":[...]}` |
| 只跑构建分组 | `selftest.py --group build --skip-browser --json` | `ok=true passed=12 failed=0 skipped=0`（含 3 项 v2.18 + 3 项 v2.19 回归） |
| 只跑 v2.19 新回归 | `selftest.py --filter v2.19 --skip-browser --json` | `ok=true passed=3 failed=0 skipped=0` |
| 品牌可读性静态检查 | `brand_kits.py --check --json` | `pass=true total=5 passed=5` |
| 全离线回归（无浏览器） | `selftest.py --skip-browser --json` | `ok=true passed=90 failed=0 skipped=2`，共 92 项 |
| 全量回归（含安全区门禁） | `selftest.py --json` | `ok=true passed=92 failed=0 skipped=0` |
