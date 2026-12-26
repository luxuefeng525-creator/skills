# douyin-video-studio

抖音横竖屏口播 / 动态演示片自动化 Skill：**拆同行爆款 → 需求定位 → 自动导演 → 逐帧渲染 → 合成 H.264 成片**，同一份时间轴产出画面、运镜转场、自动音效、字幕、SRT 与封面。

当前版本见 [SKILL.md](SKILL.md) frontmatter 的 `metadata.version`；版本记录见 [CHANGELOG.md](CHANGELOG.md)。

## 适用场景

- 抖音/小红书等平台的竖屏 9:16 口播、知识教程、软件演示片、真机录屏 + 配音 + 字幕短片，或横屏 16:9 版本。
- 需要先拆解同行爆款（钩子、逐镜时长、节奏、音效、公式），再按对标结果自动导演。
- 需要按平台安全区放置字幕、自动加音效、逐帧渲染并做终检与封面。
- 要把横屏改竖屏（或反向），或修复现有项目的字幕被遮挡/裁切问题。
- 要把这套制作流程作为跨宿主可复用的 Agent Skill 使用。

不负责：通用剪辑软件替代、AI 图像/视频生成、自动 TTS 配音（可选情感旁白链路只生成规格与装配，外部合成逐句 clips）。

## 环境依赖

- Python 3.10+
- Python 包：`playwright`、`Pillow`
- 外部工具：`ffmpeg`、`ffprobe`，以及本机 Edge 或 Chrome（用于逐帧渲染与布局门禁）
- 可选定位方式：`BROWSER_PATH`、`FFMPEG_PATH`、`FFPROBE_PATH`；未设置时按 PATH 与当前用户 WinGet 目录查找（见 `scripts/env_paths.py`）
- Windows / macOS / Linux

## 快速开始

在项目目录里，先让 Agent 读取 `SKILL.md` 并按其工作流程执行。核心命令示例：

```powershell
$py = "python"
$S  = "<本 skill 所在目录>\scripts"
$env:PYTHONIOENCODING = "utf-8"

# 1) 拆爆款（或 --example 跑示例）
& $py "$S\viral_teardown.py" --in teardown_input.json --out teardown.json --md teardown.md

# 2) 初始化项目（自动生成时间轴/字幕/导演脚本）
& $py "$S\init_project.py" --path <proj> --profile douyin-vertical --brief brief.json

# 3) 常用流水线：字幕 → 导演 → 音效 → 布局门禁 → 渲染 → 合成 → 终检/封面
& $py "$S\build_captions.py" --project <proj>
& $py "$S\plan_direction.py" --project <proj>
& $py "$S\build_sfx.py" --project <proj>
& $py "$S\qa_layout.py" --project <proj>
& $py "$S\render_frames.py" --project <proj>
& $py "$S\assemble_video.py" --project <proj> --out <proj>\out\final.mp4
& $py "$S\qa_final.py" --project <proj> --video <proj>\out\final.mp4
& $py "$S\make_cover.py" --project <proj>
```

完整步骤、门禁和命令参数以 [SKILL.md](SKILL.md) 为准；目录与 schema 见 [references/pipeline.md](references/pipeline.md)。

## 快速上手 3 行

```powershell
& $py "$S\make_draft.py" --topic "你的主题" --project <proj> --both --final   # 一句话 → 双画幅精渲染成片
& $py "$S\finalize.py" --project <proj> --both                                  # 或：草稿确认后单独定稿
& $py "$S\check_skill.py"; & $py "$S\selftest.py" --json                        # 规范校验 + 95 项回归
```

## 能力矩阵

| 能力 | 入口 | 说明 |
| --- | --- | --- |
| 快速草稿 | `make_draft.py` | 一句话 / brief → 草稿成片约 15-20s，含门禁与封面 |
| 自动时间轴 | `autotime.py` | 按 `key_points` 生成 cue 与时间分配，兼容横竖屏 |
| 钩子优化 | `make_draft.py` 内 | `plan_direction` 评分 → 采纳 `rewrite_best` 重排时间轴 |
| 布局门禁 | `qa_layout.py --draft` / 默认 | 安全区 / 遮挡 / 溢出；草稿减采样、定稿全采样 |
| 智能拆解 | `teardown_fast.py` + `collect_teardown.example.py` | 真实输入 / 采集器优先，超时 / 失败 / 离线降级示例；骨架定义 provider 契约 |
| 精渲染定稿 | `finalize.py` | 门禁 → 渲染 → 合成 → 终检 → 封面 |
| 横竖屏双出 | `--both`（`make_draft` / `finalize`） | 同一 timeline 出两条画幅 |
| 一键全流程 | `make_draft --both --final` | 一句话 → 双画幅精渲染成片 |
| 规范校验 | `check_skill.py` | 29 项（frontmatter / 体量 / 语法 / 清单 / 触发评测 / 合规） |
| 触发评测 | `run_trigger_eval.py` / `evals/` | 规则基线 + 真实宿主模型抽测 |

## 快速草稿（draft，先确认内容再定稿）

```powershell
& $py "$S\make_draft.py" --topic "电脑变慢怎么只读体检" --project <proj>   # 一句话需求 → 草稿成片
& $py "$S\make_draft.py" --brief brief.json --project <proj>              # 现成 brief → 草稿成片
& $py "$S\make_draft.py" --brief brief.json --project <proj> --both       # 横竖屏一键双出
& $py "$S\make_draft.py" --brief brief.json --project <proj> --both --final   # 一句话 → 双画幅精渲染成片
& $py "$S\make_draft.py" --project <proj> --skip-build                    # 已有项目，只重跑渲染+合成
```

默认 fps=10 / scale=0.4，**从一句话到草稿成片约 15-20s**（含 `init_project`、`autotime.py` 按 `key_points` 生成时间轴、`plan_direction` 评分 + 钩子自动改写闭环、`teardown_fast.py` 智能拆解选源：真实输入/采集器优先、失败降级示例）；链末自动跑 `qa_layout --draft`（布局门禁，违规即非 0）与 `make_cover --draft`（低分辨率封面），一次产出「成片 + 封面 + 门禁」。只写 `frames_draft/` 与 `out/final_draft.*`，**不动**精渲染的 `frames/` 与 `out/final.mp4`。参数、提速原理与边界见 [references/pipeline.md](references/pipeline.md) 4.3。草稿确认后一条命令定稿：

```powershell
& $py "$S\finalize.py" --project <proj>     # 门禁 → 精渲染 → 合成 → 终检 → 封面
& $py "$S\finalize.py" --project <proj> --both   # 横竖屏双出定稿
```

复用已确认的 timeline/captions/direction，输出 `out/final.mp4` + `out/cover.png`，门禁 FAIL 返回非 0。见 [references/pipeline.md](references/pipeline.md) 4.4。

## 可选增强（默认不启用，不传参时默认链路不变）

- 场景模板 8 套、品牌套件 5 套、可选 BGM 混音与混音报告校验：见 `references/pipeline.md` 4.1。
- 情感旁白规格与装配（不调用 TTS、不联网）：见 `references/pipeline.md` 4.2。

## 安装与全宿主同步

`scripts/install_hosts.py` 会把本 Skill 复制到中央库与 Codex，并给已存在的其他宿主目录建立链接：

- 实体副本：`~/.agents/skills`、`~/.codex/skills`
- 链接宿主（存在才处理）：`~/.claude/skills`、`~/.gemini/skills`、`~/.cursor/skills`、`~/.trae/skills`、`~/.iflow/skills`、`~/.codebuddy/skills`、`~/.copilot/skills`、`~/Doubao/skills`

```powershell
& $py "$S\install_hosts.py"            # 同步 + 校验
& $py "$S\install_hosts.py" --dry-run  # 只看计划
& $py "$S\install_hosts.py" --strict   # 任一宿主未就绪返回非 0
```

## 校验与自测

```powershell
# Skill 规范校验：frontmatter / SKILL.md 体量 / 引用文件 / 硬编码路径 / 脚本语法 / 自测清单 / 触发评测 / 合规文件
& $py "$S\check_skill.py" [--json]

# 回归自测（95 项：62 字幕 + 16 钩子 + 15 构建/参数 + 2 安全区）
& $py "$S\selftest.py" --list [--json]
& $py "$S\selftest.py" --group hooks --json
& $py "$S\selftest.py" --skip-browser --json
& $py "$S\selftest.py" --json
```

## 触发评测

验证 `description` 是否让本 Skill 该触发时触发、不该触发时不触发：

```powershell
& $py "$S\run_trigger_eval.py" [--json]                          # 规则代理基线（CI 可跑）
& $py "$S\run_trigger_eval.py" --mode prompt --out evals\prompts  # 生成真实宿主判定提示词
```

- 评测集 `evals/trigger_cases.jsonl`（12 正例 / 8 负例）；真实宿主抽测留档 `evals/trigger_eval_20261226.jsonl`。
- 口径与扩充规范见 [evals/README.md](evals/README.md)。

## 参与贡献

改动流程、校验与同步、提交规范见 [CONTRIBUTING.md](CONTRIBUTING.md)。只改本源目录，改动后先跑 `check_skill.py` 与 `selftest.py`，再 `install_hosts.py --strict` 同步宿主。

## 目录结构

- `SKILL.md`：入口规则与工作流程
- `CHANGELOG.md`：版本记录
- `CONTRIBUTING.md` / `NOTICE` / `SECURITY.md` / `.gitignore`：贡献流程、安全与开源合规；`.github/ISSUE_TEMPLATE/`：issue 模板
- `assets/`：画幅/类目/运镜/公式/钩子策略/场景模板/品牌套件/BGM/情感预设与 starter 模板
- `references/`：流水线、爆款拆解、导演规则、安全区、调研笔记（历史归档在 `references/archive/`）
- `scripts/`：制作脚本与 `selftest.py`；自测实现拆分在 `scripts/selftest_lib/`
- `evals/`：触发评测集、真实抽测留档与说明
- `scripts/check_skill.py`：只读规范校验器

## 许可

[Apache License 2.0](LICENSE)（`SKILL.md` frontmatter 的 `license: Apache-2.0`）。

- 可自由使用、修改、商用与再分发，需保留许可与版权 notices；修改过的文件需注明已修改。
- 含明确专利授权；不授予商标使用权。
- 内嵌的品牌套件为通用配色、BGM 为程序确定性合成，无第三方版权素材。
- 版权与素材声明见 [NOTICE](NOTICE)；安全说明见 [SECURITY.md](SECURITY.md)。
- 版权归属：`2026 雪峰`。
