# CHANGELOG — douyin-video-studio

> 本文件保存各版本历史记录（自 `SKILL.md` 迁出，原文保留）；当前版本与元数据见 `SKILL.md` frontmatter，回归口径以 `scripts/selftest.py --list` 为准。
> 注：v2.17 收口与 v2.21 样片阶段未单列章节（v2.17 仅收口标注、v2.21 未改源目录），以历史文档为准。

## v2.23（2026-12-27）封版：草稿 / 定稿双画幅全流程（默认输出链路与 95 项回归口径不变）

> 本版在 v2.22 情感旁白链路上，新增「草稿 → 定稿」全链路自动化与 Agent Skill 规范化，默认 starter / 诊断 / `plan` / `to_md` 输出与 95 项回归口径不变。

- **Agent Skill 规范化（P1-P2）**：`SKILL.md` 精简化并分层（`references/` 渐进披露）；新增 `check_skill.py` 规范校验器（29 项）、`evals/` 触发评测（规则基线 + 真实模型抽测）、`CONTRIBUTING.md` / `NOTICE` / `.gitignore`（Apache-2.0）。
- **快速草稿档（P3）**：`render_frames.py --draft` / `assemble_video.py --draft`（低帧率 + 缩小舞台 + 关重滤镜，渲染约 4x）。
- **草稿全链路（P4-P7）**：`make_draft.py` 一句话 / brief → 草稿成片（约 15-20s），含 `autotime.py` 自动时间轴、`plan_direction` 钩子自动优化闭环、`qa_layout --draft` 门禁、`make_cover --draft` 封面。
- **定稿链路（P8-P9）**：`finalize.py` 一键精渲染（门禁 → 渲染 → 合成 → 终检 → 封面）；精渲染 workers 实测调优（默认 4）。
- **智能拆解选源（P10）**：`teardown_fast.py` 真实输入 / 采集器优先，超时 / 失败 / 离线降级示例。
- **横竖屏双出（P11-P13）**：`make_draft --both` / `finalize --both` / `make_draft --both --final`，一句话出双画幅精渲染成片（实测 20.77s 项目 264.7s）。
- **回归口径**：`selftest.py` 全量 95 项（62 字幕 + 16 钩子 + 15 构建/参数 + 2 安全区）不变；11 宿主同步一致。

### P15 采集器骨架与契约（真实拆解，示例非抓取）

- 新增 `scripts/collect_teardown.example.py`：定义 provider 契约（`--topic/--keywords` → 符合 `assets/templates/teardown.template.json` 的 JSON，**≥3 shots**，只填可确认事实、拿不到删 metrics，失败返回非 0）；默认 dry-run 仅出契约模板，`--engine bing` 用 playwright 做只读演示采集（自定义 UA、超时、不绕过反爬、失败降级）。
- `teardown_fast.py` 新增输入校验（JSON 可解析且 shots≥3）：provider 产出不合规 / 超时 / 失败一律降级示例（warn 提示），避免硬报错中断草稿链。
- 接入：`make_draft.py --teardown-provider "python collect_teardown.example.py --topic ... --out real.json" --teardown-provider-out real.json`；或手工填 `teardown_input.json` 后 `--teardown-input`。文档（`SKILL.md` 第 1 步、`references/pipeline.md` 4.3、`README.md`）已说明。
- **实测**：骨架 dry-run → 契约模板；provider 空 shots → 降级示例（warn）；`--in` 合规 → `source=real(--in)`；provider 命令失败 → 降级示例。
- 文档 `SKILL.md` / `references/pipeline.md` 4.3 / `README.md` / `teardown_fast.py` / `make_draft.py` 同步；回归 95 项不变，`check_skill.py` 29 项通过。

### P16 真机端到端验收 + 副标题限长修复

- **修复**：`autotime.py` 的 `meta.sub` 原固定 40 字，长 `goal` 导致副标题在 header 内 `text_overflow`（实测竖屏 sub 909px > header 880px）；改为按 profile `header.w / sub_px`（系数 0.85）动态限长，兼容横竖屏。
- **验收**：真实主题（科技，4 条 key_points，26s）跑 `make_draft.py --brief ... --both --final`，全流程 **309.6s**（草稿 41.7s + 定稿 268.0s），竖屏 / 横屏各 **0 违规**、门禁全 PASS。
- **目检（Read 实看）**：两方向联系表 4 帧（0.6 / 7 / 14 / 22s）与封面——字幕在专属字幕带、不压画面 / rail / 演示窗，标题 / 副标题 / rail 不溢出，演示窗数据在动（57 / 82 / 72 / 65%），无黑帧；钩子首句为优化后文案；封面无重叠。
- **成片 SHA-256**：竖屏 7,120,938 `a586cecd778a4c5e813ec8a6b79d930ee3587266d129b220f5628a4525110c93`；横屏 7,789,257 `309cc80468f53c986cec3bbbd286b22ec2f7d9ddd7ad6b9994d2b95b23d64eae`。
- 回归：`check_skill.py` 29 项、`selftest.py` **95/95**、宿主 11/11 与 **74/74** 哈希一致。

## v2.22（2026-12-26）Skill 规范整理（仅文档与元数据，脚本行为零变化）

- `description` 由 4057 字符精简为 387 字符，剔除版本变更日志（符合 Agent Skills 规范 ≤1024 字符）。
- 正文移除 v2.2–v2.22 版本日志块（共 19 段），历史原文迁入本文件；`SKILL.md` 只保留当前有效口径。
- frontmatter 增补 `license`（确认为 Apache-2.0，见下方许可口径）、`compatibility`、`metadata.version` / `metadata.updated`。
- 回归自测 95 项保持通过；默认 starter、默认诊断、`plan`/`to_md` 与安装同步行为不变。

## v2.22（2026-12-26）P1 Agent Skill 规范化打磨（结构拆分与校验器，默认行为不变）

- `SKILL.md` 压至 25,000 bytes / 201 行，移除版本号噪音；4.1 情感旁白与 8.1 质感增强压成「命令 + 指引」，完整参数与 JSON/命令示例迁入 `references/pipeline.md` 4.1 / 4.2。
- `references/viral-teardown.md` 的 v2.3–v2.19 历史日志原文迁入 `references/archive/viral-teardown-history.md`，正文保留当前方法论并新增「钩子候选策略与只读诊断」。
- 新增 `scripts/env_paths.py`：ffmpeg/ffprobe 按「环境变量 > PATH > 当前用户 WinGet 目录」定位，移除 `assemble_video.py` / `build_mix.py` / `qa_final.py` 中硬编码用户目录。
- `selftest.py` 拆成轻量入口 + `scripts/selftest_lib/`（common / manifest / captions / hooks / build_core / quality / voice / cli），`--list/--group/--filter/--json` 对外口径与 95 项检查名称保持不变。
- 新增 `scripts/check_skill.py`（frontmatter、体量、引用、硬编码路径、脚本语法、清单一致性、评测集）、`evals/trigger_cases.jsonl`（12 正例 / 8 负例）与根目录 `README.md`（安装、依赖、全宿主同步、校验与自测）。
- 实测：源目录 59 个有效文件 / 835,054 bytes（较改前 45 文件 / 817,194 bytes：修改 8、新增 14、删除 0，37 个文件逐字节未变）；`selftest.py --json` 95/95 PASS，`check_skill.py --json` 20 项通过（1 条 license 告警）。

### 许可口径确认（2026-12-26）：Apache-2.0

- 对标参考：Anthropic 官方示例 Skill 多数采用 Apache-2.0；社区头部项目 `obra/superpowers`、`vercel-labs/skills` 采用 MIT。本 Skill 含可执行脚本并可能商用分发，选 Apache-2.0：与规范制定方一致、带明确专利授权、不授予商标权。
- `SKILL.md` frontmatter `license` 由 `UNLICENSED` 改为 `Apache-2.0`；新增根目录 `LICENSE`（Apache License 2.0 全文，11,358 bytes）。
- 已核查素材：品牌套件为通用配色、BGM 为程序确定性合成，无第三方版权素材；版权行已确认为 `2026 雪峰`，LICENSE 附录 / `NOTICE` / `README.md` 三处已同步替换。
- `scripts/check_skill.py` 新增「license 与 LICENSE 文件一致」检查（共 21 项）；`README.md` 许可章节同步更新。
- 回归与宿主同步结果见下方 P1 记录与根目录 `进度看板.md`。

---

## v2.22（2026-12-26）P2 触发评测闭环与开源合规完备（默认行为不变）

- 新增 `scripts/run_trigger_eval.py`：对 `evals/trigger_cases.jsonl` 做规则代理判定（否定 / 排除优先，再匹配触发词），输出 TP/FN/TN/FP 与正例触发率、负例误触发率；`--mode prompt --out <dir>` 可生成真实宿主判定提示词。退出码 0 要求正例 100% 触发且负例 0 误触发。
- 真实宿主模型抽测留档 `evals/trigger_eval_20261226.jsonl`（模型 `claude-fable-5`，2026-12-26，12 正例 / 8 负例全部 `match`）；新增 `evals/README.md` 说明规则基线与真实模型金标准两种口径，以及评测集扩充规范。
- 新增开源合规三件套：`CONTRIBUTING.md`（改动流程 / 校验 / 全宿主同步 / 提交规范）、`NOTICE`（版权与素材声明）、`.gitignore`。
- `scripts/check_skill.py` 新增 4 项检查（触发评测规则判定、真实抽测留档格式、`CONTRIBUTING.md`、`NOTICE`），检查数 21 → 25。
- `SKILL.md` 正文与默认输出链路不变；回归 95 项口径不变。

---

## v2.22（2026-12-26）P3 快速草稿档与一键流水线（默认行为不变）

- 新增 `scripts/make_draft.py`：一键串起 `build_captions → plan_direction → build_sfx → render_frames --draft → assemble_video --draft`，输出每步耗时；支持 `--skip-build`（只重跑渲染+合成）与 `--skip-sfx`。
- `render_frames.py` 新增 `--draft`：`--draft-fps 10` / `--draft-quality 50` / `--draft-scale 0.4` / `--workers`（draft 默认 16），输出 `frames_draft/d_*.jpg`；draft 注入 CSS 关闭 `.orb` 模糊与 `#grain/#vig/#sheen/#flash`，并按比例 `transform:scale()` 缩小舞台（`--u` 由 profile 尺寸计算，与视口无关，布局不变）。默认（不传 --draft）行为逐字节不变。
- `assemble_video.py` 新增 `--draft`：读 `frames_draft/`，`--draft-fps 12` / `--draft-crf 28` / `--draft-preset veryfast`，坏帧阈值放宽到 800 bytes，输出 `out/final_draft.mp4`；非 draft 行为不变。
- **实测**（23.35s / 701 帧）：精渲染 `render_frames` 53s + `assemble_video` 6.8s ≈ 60s；draft（fps10 / scale0.4）约 14s + 1.8s ≈ 16s，约 **3.5-4x**；更激进 fps12 / scale0.35 渲染 6-7s。逐帧截图为物理瓶颈，**无法达 100x**。
- `SKILL.md` 新增「快速草稿」小节，`references/pipeline.md` 新增 4.3 节，`README.md` 同步；`check_skill.py` 增「scripts/make_draft.py 存在」检查（25 → 26 项）；回归 95 项不变。

---

## v2.22（2026-12-26）P4 草稿全链路：一句话 → 草稿成片（默认行为不变）

- `scripts/make_draft.py` 扩展为全链路：新增 `--topic`（一句话需求，按 `brief.template.json` 结构自动生成最小 `brief.json`）、`--brief`（现成 brief）、`--profile`、`--teardown`、`--no-example-teardown`；项目缺 `index.html` 时自动 `init_project`。
- 无 `--teardown` 时自动用 `viral_teardown.py --example` 生成示例拆解，无网络也能从需求直接出草稿。
- 步骤串起 `init → captions → direction → sfx → render --draft → assemble --draft`，`--skip-build` / `--skip-sfx` 保留。
- **实测**：一句话需求（模板 12s 片）从需求到草稿成片 **16.0s**（含 `init_project` + 示例拆解 + 全链路），产物含 `brief.json` / `teardown.json` / 项目文件 / `frames_draft/` / `out/final_draft.mp4`；精渲染产物不受影响。
- `SKILL.md` 快速草稿小节、`references/pipeline.md` 4.3、`README.md` 同步；回归 95 项不变，`check_skill.py` 26 项通过。

---

## v2.22（2026-12-26）P5 自动时间轴：草稿内容对上需求（默认行为不变）

- 新增 `scripts/autotime.py`：按 `brief.key_points`（≤4 条）生成逐句 cue 与时间分配（按字数比例，夹紧 1.5–6s，句间 0.4s，首尾留白），并**同步** `timeline.json` 与 `timeline.js`（含 `fps`，否则 app.js 仍显示模板标题）；`key_points` 为空时退回 `topic` 一句，不编造。
- `scripts/make_draft.py` 在 `--topic` / `--brief` 模式下自动调用 `autotime`（`--no-autotime` 可关），位于 `init` 之后、`captions` 之前，使标题 / 标注卡 / 字幕均来自需求而非 starter 模板。
- **实测**：`--brief`（4 条 key_points、目标 22s）→ 全链路 **18.5s**，`timeline.total=21.11s`，画面标题与 rail 均为需求内容。
- `check_skill.py` 增「scripts/autotime.py 存在」检查（26 → 27 项）；`SKILL.md` / `references/pipeline.md` 4.3 / `README.md` 同步；回归 95 项不变。

---

## v2.22（2026-12-26）P6 钩子自动优化闭环 + 重渲清帧（默认行为不变）

- `scripts/autotime.py` 新增 `--direction`：读 `direction.json` 的 `hook.rewrite_best`，当改写评分高于原首句时采纳为新首句，并按新字数重新分配时间轴、同步 `timeline.json/.js`；无建议或评分不优则保持原样（输出 `changed=0/1`）。
- `scripts/make_draft.py` 串成闭环：`autotime（初始）→ plan_direction（评分）→ autotime --direction（采纳改写）→ captions → direction（复核）→ sfx → render → assemble`；`--no-hook-polish` 可关。
- `scripts/render_frames.py` 非 `--resume` 时清掉输出目录同前缀旧帧，修复草稿反复运行时残留帧污染时长与末尾画面。
- **实测**：`--brief`（4 条 key_points）首句 60 分 → 自动改为 90 分（补数字 + 结果词），`timeline.total=20.77s`，全链路约 12-19s；重渲 212→208 帧残留已清，成片时长 20.77s 正确。
- 文档 `SKILL.md` / `references/pipeline.md` 4.3 / `README.md` 同步；回归 95 项不变，`check_skill.py` 27 项通过。

---

## v2.22（2026-12-26）P7 草稿链纳入布局门禁与封面（默认行为不变）

- `qa_layout.py` 新增 `--draft`：`--max-samples` 默认降到 8，注入 CSS 关 `.orb` 模糊与 `#grain` / `#vig` / `#sheen` / `#flash`；因 `auditLayout()` 用 `getBoundingClientRect`，**不缩放视口**以免坐标等比变化破坏判定，违规判定与精渲染同口径。
- `make_cover.py` 新增 `--draft` / `--draft-scale`（默认 0.5）：`#cv` 等比 `transform:scale()`，输出 `out/cover_draft.png`；默认（不传）输出与尺寸不变。
- `make_draft.py` 链末默认追加 `qa_layout --draft` 与 `make_cover --draft`（`--no-draft-qa` 可关），门禁违规时链路返回非 0。
- `autotime.py` 修标题溢出：按 profile 的 `zones.header.w / type.title_px`（系数 0.82）动态限长标题，避免 `text_overflow`（实测 890→0 违规）。
- **实测**：`--brief`（4 条 key_points）全链路 **18.7s**，产出 `out/final_draft.mp4` + `out/cover_draft.png`（540×960），`qa_layout --draft` 29 采样 **0 违规**、`fails=none`。
- 文档 `SKILL.md` / `references/pipeline.md` 4.3 / `README.md` 同步；回归 95 项不变，`check_skill.py` 27 项通过。

---

## v2.22（2026-12-26）P8 一键定稿：草稿 → 精渲染成片（默认行为不变）

- 新增 `scripts/finalize.py`：复用草稿已确认的 `timeline` / `captions` / `direction`，一条命令跑 `qa_layout`（全采样门禁）→ `render_frames`（默认 30fps / 高质量）→ `assemble_video --audio narration.wav --sfx sfx_mix.wav` → `qa_final` → `make_cover`，输出 `out/final.mp4` 与 `out/cover.png`；`qa_layout` / `qa_final` FAIL 时返回非 0（`--skip-qa` / `--skip-cover` 可关）。
- 标题 / 副标题缺省读项目 `brief.json` 的 `topic` / `goal`，`--title` / `--sub` 可覆盖。
- **实测**：20.77s 竖屏项目定稿链路 **125s**（精渲染 105s 为大头），`fails=none`，产出 6.65MB `final.mp4` + 1080×1920 `cover.png`。
- `check_skill.py` 增「scripts/finalize.py 存在」检查（27 → 28 项）；`SKILL.md` / `references/pipeline.md` 4.4 / `README.md` 同步；回归 95 项不变。

---

## v2.22（2026-12-26）P9 精渲染 workers 实测调优（默认 6 → 4，行为口径不变）

- 实测 `render_frames` 精渲染（624 帧 1080×1920@30）不同 workers：**4 ≈85-100s 最优、6 ≈100-115s、10-12 ≈115-125s**（重帧下并发竞争反而更慢）；JPEG 质量档（90/85/80/70）影响 <10%。
- 据此把非 draft 默认 workers 由 6 改为 **4**；draft 仍用 16（帧轻，8-16 已饱和）。**否定了「提高并发提速」的假设**（10-12 更慢），精渲染 60s 内不可达。
- `finalize.py` 与 `qa_final` 门禁口径不变（未传 `--workers`，自动用新默认 4）。
- **实测**：`finalize` 定稿链路 125s → **114s**（render 105s → 98s）。
- 文档 `SKILL.md` / `references/pipeline.md` 4.4 同步；回归 95 项不变，`check_skill.py` 28 项通过。

---

## v2.22（2026-12-26）P10 智能拆解选源：真实优先 + 超时降级（默认行为不变）

- 新增 `scripts/teardown_fast.py`：按 离线 > `--in`（真实输入）> `--provider`（采集命令，`--timeout` 超时）> 示例 决定输入，再调 `viral_teardown.py` 分析；输出 `TEARDOWN_FAST source=...` 标注来源。
- `make_draft.py` 默认改走 `teardown_fast`，新增 `--teardown-input` / `--teardown-provider` / `--teardown-provider-out` / `--teardown-timeout`（默认 5s，真实采集建议 60+）/ `--offline`。
- **诚实说明**：`viral_teardown.py` 本身不联网（无 requests / urllib / search），真实采集由 Agent 用宿主浏览器完成；脚本层提供 `--in`（采集结果）与 `--provider`（可插拔采集命令）两个入口 + 超时降级，不臆造采集能力。
- **对比实测**：同一 `--brief`，真实输入（拟真）→ 对标「电脑卡顿只读体检」结果「需调整」（节拍 4.15 vs 9.33）；`--offline` 示例 → 对标「电脑越用越卡？别急着重装」PASS；`direction.md` 对标段随输入变化。
- `check_skill.py` 增「scripts/teardown_fast.py 存在」检查（28 → 29 项）；`SKILL.md` / `references/pipeline.md` 4.3 / `README.md` 同步；回归 95 项不变。

---

## v2.22（2026-12-26）P11 横竖屏一键双出（默认行为不变）

- `make_draft.py` 新增 `--both`：用同一 timeline / brief 分别 init 到 `<proj>-vertical` / `<proj>-landscape`，各跑完整草稿链（autotime / direction / sfx / draft 渲染 / 合成 / 门禁 / 封面），输出两条 `final_draft.mp4` 并打印各自耗时；抽出 `run_chain`，单画幅行为不变。
- `autotime.py`：rail 标题限长改为按 profile `zones.rail.w / type.rail_title_px`（系数 0.55）动态计算（原固定 18 字），chip 缩短到 6 字，修复横屏 rail 标题 `text_overflow`（实测 60 处 → 0）。
- **实测**：20.77s 项目 `--both` 双出 **37.7s**（竖屏 18.3s / 横屏 19.2s），两画幅 `qa_layout --draft` 各 **0 违规**（29 / 26 采样），`fails=none`。
- 文档 `SKILL.md` / `references/pipeline.md` 4.3 / `README.md` 同步；回归 95 项不变，`check_skill.py` 29 项通过。

---

## v2.22（2026-12-26）P12 横竖屏双出定稿（默认行为不变）

- `finalize.py` 新增 `--both`：对 `<proj>-vertical` / `<proj>-landscape` 分别跑精渲染全链路（`qa_layout` 全采样 → `render_frames` → `assemble_video` → `qa_final` → `make_cover`），输出各自 `out/final.mp4` + `out/cover.png` 并打印耗时；缺目录或门禁 FAIL 返回非 0。标题 / 副标题缺省读项目 / 父目录 `brief.json` 或 `timeline.json` 的 `meta`。
- 与 `make_draft --both` 对称，形成「双出草稿 → 双出定稿」完整双画幅流水线。
- **实测**：20.77s 项目双出定稿 **113s**（竖屏 48.9s / 横屏 64.0s），四件产物齐全（`final.mp4` 6.6 / 7.2MB + `cover.png` 1080×1920 / 1920×1080），门禁全 PASS。
- 文档 `SKILL.md` / `references/pipeline.md` 4.4 / `README.md` 同步；回归 95 项不变，`check_skill.py` 29 项通过。

---

## v2.22（2026-12-26）P13 一句话 → 双画幅精渲染成片（默认行为不变）

- `make_draft.py` 新增 `--final`：草稿链（可配 `--both`）跑完并过 `qa_layout --draft` 后，自动调用 `finalize.py` 出精渲染成片（`--both` 时对两个子目录分别定稿）；任一定稿门禁 FAIL 则整体返回非 0；打印「草稿耗时 / 定稿耗时 / 总耗时」与两条 `final.mp4` + `cover.png` 路径。
- **实测**：`make_draft.py --brief ... --both --final` 一次走完，20.77s 项目全流程 **264.7s**（草稿 37.0s + 定稿 227.6s；竖屏定稿 90.6s / 横屏 137.0s），8 件产物（2 草稿 mp4 + 2 草稿封面 + 2 定稿 mp4 + 2 定稿封面）齐全，全部门禁 PASS、`fails=none`。
- 文档 `SKILL.md` / `references/pipeline.md` 4.4 / `README.md` 同步；回归 95 项不变，`check_skill.py` 29 项通过。

---

## v2.22 情感旁白规格与可选配音链路（回归 95 项：62 字幕 + 16 钩子 + 15 构建/参数 + 2 安全区；93 项离线 + 2 项安全区）

把 v2.21 试听通过的情感旁白做法沉淀进 Skill，但全部显式可选——新增 5 类预设 `question-hook`（疑问钩子）/ `pain-low`（痛点压低）/ `data-steady`（数据笃定）/ `turn-bright`（转折轻快）/ `warm-close`（温暖收尾），每条含建议 `rate / pitch_st / volume_db / pause_after_ms / intra_pause_ms / pause_note / keywords`；`voice_emotion.py` 只读生成逐句 `narration_spec.json/.md` 并可用 `--check` 实测 F0 标准差、语速、句内/句间停顿、RMS 动态及 `--compare` 对照摘要；`build_voice.py` 必须显式传 `--emotion-spec` 才运行，裁 clips 首尾静音、逐句增益、按真实片段时长回写 `timeline.json/.js` 并混出 `narration.wav`。默认 starter、默认文本/JSON 诊断与默认 `plan`/`to_md` 与 v2.20 逐字节一致；`build_mix.py`、`build_sfx.py`、`assemble_video.py`、`init_project.py` 未改；不调用 TTS、不联网、不写死密钥、不读取或改动 `voice_pack`。

## v2.20 回归修复（短样片端到端验收发现，不改默认链路）

`build_mix.py` 修正 true-peak 与时长口径——`alimiter` 预留 0.25 dB 余量并在超限时自动再压（最多 3 次），`loudness.pass` 按硬上限判定（报告实测 TP ≤ `--true-peak`，不再允许 +0.2 dB 容差），输出按采样点精确收口（`apad=whole_len` + `atrim=end_sample`，修复 44.1k 下 `atrim` 秒制把 26.01s 截成 25.92s 的问题），与 `qa_final.py --mix-report` 完全一致；`make_cover.py` 竖屏封面改用 620px 固定取景框 + `object-fit:cover` 裁切（修复 9:16 整帧截图把标题挤出并与 kicker 重叠的问题，横屏不变）；`selftest.py` 对应 3 条断言由 ≤ -0.8 收紧为 ≤ -1.0。回归仍为 92 项，默认 starter、默认文本/JSON 诊断与 `plan`/`to_md` 不变。

## v2.19 质感包内容槽位与可读性门禁（回归 92 项：62 字幕 + 16 钩子 + 12 构建/参数 + 2 安全区；90 项离线 + 2 项安全区）

8 套场景模板新增可选 `brief.scene_template_values` 文案槽位（标题/主指标/分项/步骤/表格/金句/警示/总结可覆盖，缺省沿用示例文案且默认输出与 v2.18 逐字节一致）；品牌套件新增对比度与字幕可读性静态检查（8 组 WCAG 对比度阈值 + 字幕描边/阴影存在性，5 套全 PASS，不改 `brand.css` 默认输出与配色）；`qa_final.py` 新增显式 `--mix-report` 可选混音校验（`loudness.pass`、true-peak 上限、`duration`/`out_duration` ±0.2s，不传时行为与 v2.18 一致）。原 v2.18 成片质感包 89 项零回归；全量 92/92 PASS，`--skip-browser` 90 通过 + 2 安全区跳过；默认 starter、默认文本/JSON 诊断与 `plan`/`to_md` 均与 v2.18 逐字节一致。

## v2.18 成片质感包（回归 89 项：62 字幕 + 16 钩子 + 9 构建/参数 + 2 安全区；87 项离线 + 2 项安全区）

新增 8 套可复用场景模板（数据卡/前后对比/步骤清单/图表/引用金句/警告提醒/对比表格/收尾总结）、5 套品牌套件（暖阳琥珀/科技青蓝/莓果暮光/森林护眼/极简黑白）、5 首可选 BGM 与旁白 ducking / -14 或 -16 LUFS 自动归一 / true-peak 限制；全部显式可选，不传时默认 starter 输出、默认文本/JSON 诊断与 `plan`/`to_md` 均与 v2.17 逐字节一致，原 v2.16 收口版 86 项零回归；全量 89/89 PASS，`--skip-browser` 87 通过 + 2 安全区跳过。

## v2.16 `--filter` 组合与错误口径回归 + 字幕边界再补充

`selftest.py` 新增「自测筛选组合与错误口径 --filter（v2.16）」1 项回归，校验 `--group captions --filter 括号 --skip-browser --json` 只执行交集 7 项且全 PASS（`--list --group captions --filter 括号 --json` 同为 7 项）、`--list --filter 不存在的词` 纯文本零输出退出 0、`--list --filter 不存在的词 --json` 为 `version=2.16, total=0, checks=[]` 退出 0、`--filter 不存在的词 --json` 执行退出 1 且 `ok=false failed=1`（detail `filter matched 0 checks: '不存在的词'`）、`--group bogus` argparse 退出 2 且不写 cwd、空 cwd 不落文件、执行测试不命中自身名称避免自引用递归；同步静态清单到 86 项（`captions` 62 / `hooks` 16 / `build` 6 / `safe` 2）：新增长英文书名号收尾（`动手前先读《Cleanup Guide》。`）、连续全角括号混排（`先查（内存）（磁盘）两项，再点一键体检（确认）。`）、带负号百分比区间（`回撤 -12.5% 到 -3.25%，收窄 9.25%。`）、尾部八字超短尾页合并（`…确认后释放空间，这下总算真放心了。`）4 项横竖屏字幕边界；4 项候选均一次探测通过（长英文书名号与连续全角括号初稿曾出现拆词，已按经验只调整选材，未改 `build_captions.py` 断行/行宽/标点规则）。实测全量 **PASS 86 / FAIL 0 / SKIP 0**（62 字幕 + 16 钩子 + 6 构建/参数 + 2 安全区；84 项离线 + 2 项安全区），`--skip-browser --json` 为 **passed=84 / failed=0 / skipped=2**；`--list` 86 项只读不写文件；`--group captions --skip-browser` 62 通过、`hooks` 16 通过、`build --skip-browser --json` 6 通过、`safe --skip-browser` 2 项 SKIP；名称子串口径随清单更新为 `--list --filter 字幕` 59 项（57 条边界 + 2 条基础名称含“字幕”）、`--list --group captions --filter 括号` 7 项（v2.16 新增连续全角括号样例）、`--group hooks --filter 弱钩子` 仍 2 项、`--list --filter cLi` 仍 2 项。`build_captions.py`、`plan_direction.py`、默认/示例策略配置均未改动，默认文本/JSON 诊断与 `plan`/`to_md` 输出、v6.1 首句 90 分不变。

## v2.15 筛选边界回归与字幕边界再补充

`selftest.py` 新增「自测筛选边界 --filter（v2.15）」1 项回归，校验 `--filter ""` 与 `--filter "   "` 等同不传（`--list` 文本与 JSON 均与默认 81 项逐字节一致）、`--filter cLi` 大小写混合不敏感命中 2 项、`--group build --filter 基础构建 --skip-browser --json` 只跑 2 项基础构建、`--group safe --filter 门禁 --skip-browser --json` 与 `--group safe --filter "   "` 均只输出 2 项 SKIP 且不初始化项目、空 cwd 不落文件、执行测试避免自引用递归；同步静态清单到 81 项（`captions` 58 / `hooks` 16 / `build` 5 / `safe` 2）：新增中文书名号与问号感叹号收尾（`他点开《清理指南？别急！》问道：“真能不删文件？”`）、负千分位金额区间（`余额 -¥1,299.50 到 ¥2,499.00，变动 ¥3,798.50。`）、中英混排百分号与半角括号（`CPU(占用 18.5%)降了，GPU（显存 72.0%）也稳了。`）、尾部七字超短尾页合并（`…确认后释放空间，这下才算真放心。`）4 项横竖屏字幕边界，4 项候选一次探测通过，未拆词、未悬空、未改 `build_captions.py`。实测全量 **PASS 81 / FAIL 0 / SKIP 0**（79 项离线 + 2 项安全区），`--skip-browser --json` 为 **passed=79 / failed=0 / skipped=2**；`--list` 81 项只读不写文件；`--group captions --skip-browser` 58 通过、`hooks` 16 通过、`build --skip-browser --json` 5 通过、`safe --skip-browser` 2 项 SKIP；名称子串口径随清单更新为 `--list --filter 字幕` 55 项、`--list --group captions --filter 括号` 6 项（含 v2.15 百分号与半角括号样例）、`--group hooks --filter 弱钩子` 2 项、`--list --filter cLi` 2 项。`build_captions.py`、`plan_direction.py`、默认/示例策略配置均未改动，默认文本/JSON 诊断与 `plan`/`to_md` 输出、v6.1 首句 90 分不变。

## v2.14 关键词筛选与字幕边界再补充

`selftest.py` 新增 `--filter <关键词>`（按检查项名称子串匹配、大小写不敏感，可与 `--list`/`--group`/`--json`/`--skip-browser` 组合，`--group` 与 `--filter` 取交集；`--list --filter` 只列匹配项且不执行不写文件；执行模式只运行匹配项且顺序与静态清单一致；0 匹配时执行退出 1 并给出 `filter matched 0 checks: ...`、`--list` 退出 0 零输出）并同步静态清单到 76 项（`captions` 54 / `hooks` 16 / `build` 4 / `safe` 2）：新增书名号与省略号收尾（`他翻着《清理指南……》说“先看提示……”，别急着点。`）、负百分号区间（`收益 -3.5% 到 2.5%，区间 6.0%。`）、全角括号与英文缩写混排（`先开 CPU(处理器)面板，再查 GPU（显卡）占用。`）、尾部六字超短尾页合并（`…确认后释放空间，这下彻底放心。`）4 项横竖屏字幕边界，以及「自测关键词筛选 --filter（v2.14）」1 项参数回归。实测全量 **PASS 76 / FAIL 0 / SKIP 0**（74 项离线 + 2 项安全区），`--skip-browser --json` 为 **passed=74 / failed=0 / skipped=2**；`--list` 76 项只读不写文件；`--group captions --skip-browser` 54 通过、`hooks` 16 通过、`build --skip-browser` 4 通过、`safe --skip-browser` 2 项 SKIP。按名称子串实测：`--list --filter 字幕` 为 51 项（49 条边界 + 2 条基础名称含“字幕”，3 条基础检查 `横屏智能断行`/`句末标点不硬拆`/`标点不放行首与高亮保真` 名称不含“字幕”），`--list --group captions --filter 括号` 为 5 项（4 条既有 + 新增全角括号样例），`--group hooks --filter 弱钩子` 只跑 2 项（重复运行 stdout 一致），`--list --filter cli` 大小写不敏感命中 2 项；原计划口径 50/4 为加新样例前估算，参数回归按真实名称匹配锁定 51/5 并在 `references/viral-teardown.md` v2.14 节如实记录。`build_captions.py`、`plan_direction.py`、默认/示例策略配置均未改动，默认文本/JSON 诊断与 `plan`/`to_md` 输出、v6.1 首句 90 分不变。

## v2.13 字幕边界再补充与分组速查

`selftest.py` 新增 4 项横竖屏字幕边界样例并同步静态清单到 71 项（`captions` 50 / `hooks` 16 / `build` 3 / `safe` 2）：中文书名号与引号嵌套（`他翻着《“限时清理”指南》说“先看提示”，别急着点。`）、负温度与温差单位（`外面 -6.5℃，屋里 21.5℃，温差 28℃。`）、半角括号嵌套混排（`先点“设置(存储(清理(临时)))”返回确认。`，竖屏在「清理」词边界换行，括号/引号配对且不落行首）、尾部五字超短尾页合并（`…确认后释放空间，这下真安心。`，竖屏尾页与上一行合并为 2 行页、无单行孤页）。实测全量 **PASS 71 / FAIL 0 / SKIP 0**，`--skip-browser` 为 69 通过 + 2 安全区跳过；`--list` 71 项只读不写文件；`--group captions --skip-browser` 50 通过、`hooks` 16 通过、`build --skip-browser` 3 通过、`safe --skip-browser` 2 项 SKIP；不传 `--group` 时默认全量 71 项。`references/viral-teardown.md` v2.13 节给出 4 项新样例真实断行结果与 `selftest.py` 分组排查速查表；`build_captions.py`、`plan_direction.py`、默认/示例策略配置均未改动，默认文本/JSON 诊断与 `plan`/`to_md` 输出、v6.1 首句 90 分不变。

## v2.12 回归自测分组筛选

`selftest.py` 新增 `--list [--json]`（只列检查项名称/分组，不执行检查、不初始化项目、不写文件）与 `--group <captions|hooks|build|safe>`（只跑指定分组；可组合 `--json` / `--skip-browser`，非法分组 argparse 退出码 2）。实测 `--list` 共 67 项（`captions` 46 / `hooks` 16 / `build` 3 / `safe` 2）；`--group captions --skip-browser` 46 通过、`--group hooks --skip-browser` 16 通过、`--group build --skip-browser` 3 通过（含分组参数回归）、`--group safe --skip-browser` 2 项 SKIP，均退出码 0；不传 `--group` 时默认全量 67 项（65 项离线 + 2 项横竖屏安全区门禁）与 v2.11 输出格式兼容。真实命令与输出见 `references/viral-teardown.md` v2.12 节；`plan_direction.py`、`build_captions.py`、默认/示例策略配置均未改动，默认文本/JSON 诊断与 `plan`/`to_md` 输出、v6.1 首句 90 分不变。

## v2.11 弱钩子 CLI 端到端对照

`references/viral-teardown.md` v2.11 节补充 `plan_direction.py --project` 在默认配置与 `assets/hook-strategies.custom.example.json` 下的临时项目夹具用法与真实结果；`selftest.py` 新增「钩子弱钩子 CLI `--project` 端到端对照（v2.11）」，验证 `direction.json` 的 `hook` 与 `plan_hook` API 一致、`direction.md` 与 `to_md` API 逐字节一致、除 `hook` 外其余字段完全相同、同命令重复运行确定可复现、空 cwd 不落额外文件；`plan_direction.py` 本身未改动，默认输出与配置不变。

## v2.10 弱钩子默认/示例对照

`references/viral-teardown.md` v2.10 节给出同一 tech 弱钩子在默认 `assets/hook-strategies.json` 与示例 `assets/hook-strategies.custom.example.json` 下的 `plan_hook` / `to_md` 真实输出对照（类型 `question`、基础分 `50`、前 8 条通用提示不变；示例尾词 `3步搞定你的踩坑` 进入候选并把 `rewrite_best` 从 `79 分/+29` 提到 `80 分/+30`，类目/类型提示切换为示例文案）；`selftest.py` 新增对照回归锁定实际相同字段与真实差异、键集合/阈值不变、输出确定可复现；默认配置与默认文本/JSON 诊断、`plan` / `to_md` 行为不变。强钩子（如 v6.1 首句）在默认与示例策略下均保持 90 分、`tips=[]`、`rewrite_best=None`。

## v2.9 策略覆写示例配置

新增 `assets/hook-strategies.custom.example.json`，只覆写 `category_tails.tech`、`category_tips.tech`、`type_tips.question` 三个键，其余键自动沿用内置默认；`load_hook_strategies_with_report` 实测零告警，`--compare-default` 得到 `3 changed, 0 added, 0 missing`，`--json` 的 `diff_vs_default` 与文本同源且确定可复现。用法：`plan_direction.py --print-hook-strategies --hook-strategies assets\hook-strategies.custom.example.json --compare-default [--json]`；也可用于 `--project` 或环境变量 `DOUYIN_HOOK_STRATEGIES_PATH`。本示例不改变默认 `assets/hook-strategies.json` 与默认 `plan` / `to_md` 行为。

## v2.8 策略诊断默认差异对比

在 `plan_direction.py --print-hook-strategies` 上增加可选 `--compare-default`，只读输出当前生效策略与内置默认的逐键差异摘要（新增/改动/缺失的类目或类型键、四张策略表各自差异条数），文本诊断末尾追加 `diff_vs_default:` 区块；与 `--json` 同用时在现有 15 个顶层键之外新增 `diff_vs_default` 字段（含 `identical` / `total_diff_keys` / `added_keys` / `changed_keys` / `missing_keys` / `sections`，每表含 `identical` / `diff_count` / `added` / `changed` / `missing`）；不传 `--compare-default` 时文本诊断与 `--json` 15 键逐字节不变；仍不写任何文件、不要求 `--project`、不改默认 `plan` / `to_md` 输出与 JSON 结构/阈值。

## v2.7 策略诊断 JSON 输出

`plan_direction.py --print-hook-strategies --json` 输出机器可读诊断（与文本诊断同源）：`source` / `source_label` / `origin` / `path` / `loaded` / `fallback_reason` / `overrides` / `override_keys` / `counts` / `category_counts` / `type_counts` / `warnings`，并附四张生效策略表 `strategies`（`category_tails` / `type_tails` / `category_tips` / `type_tips`）；字段顺序经 `sort_keys` 固定、重复运行逐字节一致；不传 `--json` 时文本诊断逐字节不变；仍不要求 `--project`、不写任何文件、不改默认 `plan` / `to_md` 输出与 JSON 结构/阈值。

## v2.6 钩子策略只读诊断与校验告警

`plan_direction.py --print-hook-strategies [--hook-strategies <路径>]` 不依赖 `--project`、不写任何文件，输出当前生效来源（`default` / `explicit` / `env` / `fallback_builtin`）、路径、加载/回退原因、实际覆写项、四张策略表与 10 类目/8 类型的尾词/提示数量、告警列表；默认配置输出 `overrides: none`、`warnings: none`。`load_hook_strategies` / `load_hook_strategies_with_report` 对非法字段类型、未知类目/类型键、未知配置节逐项告警（stderr 与 `warnings_out`）并忽略，合法项继续生效；文件缺失/JSON 损坏/顶层非对象回退内置默认。默认 `plan` / `to_md` / `direction.json` / `direction.md` 与 v2.5 逐字节一致，JSON 键集合与阈值语义不变，v6.1 首句仍 90 分。

## v2.5 钩子策略配置化

类目候选尾词、钩子类型候选尾词与提示抽到 `assets/hook-strategies.json`；`plan_direction.py` 启动时优先读取该配置（也支持 `--hook-strategies <路径>` 或环境变量 `DOUYIN_HOOK_STRATEGIES_PATH` 覆写），支持按类目/类型部分覆写；文件缺失、JSON 损坏或字段无效时逐项回退内置默认（与 v2.4 完全一致）。配置只影响改写建议/提示，`hook` / `score_detail` / `rewrite_best` 的 JSON 键集合与评分阈值语义不变；强钩子（如 v6.1 首句 90 分）保持 `tips=[]`、`rewrite_best=None`。

## v2.4 钩子候选策略

`plan_direction.py` 在 v2.3 多候选基础上，按 `category`（10 个类目）与 `hook_type`（提问/反常识/数字清单/结果前置/点名人群/痛点/利益/悬念）追加候选尾词与改写基底（补受众「你」/反常识前缀/提问前缀），仍只用 `_score_hook_text` 同一把尺过滤缺口并排序（规则分高 → 更短 → 生成顺序），`hook` / `score_detail` / `rewrite_best` 的 JSON 键集合与评分阈值语义不变；弱钩子额外追加类目与类型提示，强钩子（如 v6.1 首句 90 分）保持 `tips=[]` 与 `rewrite_best=None`。`direction.md` 候选区标出类目/类型，便于人工比较；改写仅作建议，不改旁白/成片。

## v2.3 钩子改写多候选择优

`plan_direction.py` 在原有 `analyze_hook` 评分尺上，对原句直补 / 去开场铺垫 / 去口头填充 / 疑问收尾改写 / 保留首个子句等基底 × 4 种数字或结果词尾生成多条候选（只补齐原有缺口），按「规则分高 → 更短 → 生成顺序」确定性排序；最优候选写入 `hook.rewrite_best` 与 `score_detail.rewrite_best`，`direction.md` 额外列出前 3 条候选与「当前选用」标记。钩子 JSON 键集合、`score_detail` 键集合与评分阈值语义保持不变，只改改写建议，不改旁白/成片。

## v2.2 字幕与钩子增强

`build_captions.py` 优先按标点子句断行、句末标点可悬挂 1 字、子句内按动态规划均衡行宽；极短尾页会自动合并或重排，不再出现 1–2 字孤页；默认仅在子句内断行能减少页数时才拆词。v2.4 起数字内部 `. , :`（如 6.5 折、1,299 元、12:30）不当作子句断点，句末闭合引号/括号/省略号黏在同一子句不漏到下一行行首。`plan_direction.py` 保持原钩子评分阈值与输出结构，新增黄金三秒时长/开场铺垫/弱分提示，并在 `direction.md` 生成「钩子体检」清单。改完字幕或导演逻辑先跑第 12 节回归自测。
