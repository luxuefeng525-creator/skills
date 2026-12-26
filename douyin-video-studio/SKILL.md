---
name: douyin-video-studio
description: "抖音横竖屏口播/动态演示片全自动制作（爆款对标 → 自动导演 → 逐帧出片）：先拆同行爆款量化钩子/镜头/节奏/音效/公式，再做需求定位 brief，由自动导演决定黄金三秒钩子、影视级运镜与转场、字幕入场与音效计划；按平台安全区把字幕放进专属字幕带，不压画面、不落进抖音 UI 遮挡区，逐帧渲染并合成 H.264 成片，产出封面/SRT/口播稿/导演阐述；支持可选场景模板、品牌套件、BGM 混音与情感旁白链路，一条命令同步到全部 AI 宿主。当用户要制作或修复抖音口播视频、软件演示片、真机录屏+配音+字幕短片，要求黄金三秒、对标同行爆款、拆解爆款公式、自动加音效、影视级运镜、高级感动态效果，要把横屏改竖屏（或反过来），要解决字幕被挡/被平台按钮遮住，或要把视频制作流程做成跨宿主可复用自动化时使用。适用于科技/知识/美食/美妆/电商/旅行/剧情/财经/教育等所有类目。"
license: "Apache-2.0"
compatibility: "Python 3.10+、playwright、Pillow、ffmpeg/ffprobe、Edge/Chrome；Windows / macOS / Linux"
metadata:
  version: "2.23"
  updated: "2026-12-27"
---

# 抖音横竖屏口播 / 演示片工作室（爆款对标 → 自动导演 → 逐帧出片）

同一份时间轴 + 自动导演，产出「画面 + 运镜转场 + 自动音效 + 字幕 + SRT」的同源成片。先拆爆款、再定位需求、自动导演、过门禁、渲染合成、抽帧目检。

本 Skill 可在任意 AI 宿主（Claude / Codex / Gemini / Cursor / Trae / iFlow / CodeBuddy / Copilot / 豆包等）使用：脚本只依赖 Python 3 + playwright + Pillow + ffmpeg，路径均相对自身目录；一条命令同步全部宿主见第 11 步。

版本记录见 `CHANGELOG.md`；当前版本见 frontmatter `metadata.version`。

## 铁律

1. **先拆爆款，再做视频（所有类目）**：任何类目都先按 `references/viral-teardown.md` 拆 1 条同行爆款（钩子/逐镜/音效/公式）→ `viral_teardown.py` 量化 → `brief.json` 定位需求 → 再 `init_project` / `plan_direction`。无网络或拆不了时，至少按类目默认公式（`assets/viral-formulas.json`）与 `teardown.example.json` 口径做轻拆解；**不编造点赞等数据**。
2. **先确定画幅，再动工**：必须问清或由用户指定 `douyin-vertical`（9:16 1080×1920）或 `douyin-landscape`（16:9 1920×1080）。没指定且需立刻开工默认竖屏，并说明可一键出横屏。不要裁剪/放大硬凑另一画幅。
3. **字幕绝不压内容、绝不落进遮挡区**：字幕只允许待在 `zones.caption` 专属字幕带；标题/演示窗口/标注区都在安全区内且与字幕带零相交。改布局后必须 `qa_layout.py` 0 违规。
4. **先门禁后渲染**：`qa_layout` → 渲染 → 合成 → `qa_final` → Read 联系表目检，任何一步 FAIL 先修再走。禁止跳过门禁直接出片。
5. **默认无广告、无 BGM；音效只按 `direction.sfx` 自动加**：不加关注/评论/营销口播与 CTA；BGM 默认留给用户后期自己加（可选 BGM 库仅在显式 `build_mix.py --bgm` 或 `brief.bgm` 时启用，默认仍无 BGM）。音效由 `build_sfx.py` 程序化合成（纯标准库、无版权风险），增益压低不抢人声；用户说太吵用 `--gain-offset -2` 或 `brief.constraints.sfx=false`。不发布、不登录/操作任何平台账号。
6. **隐私与边界**：不进画面——密码、密钥、token、本机用户名、私人路径、真实进程名、网络节点/代理面板与任务明细；不改造、不测试、不展示节点相关功能。录屏先抽帧检查脏帧，只选干净区间。
7. **动态要丝滑、确定性**：所有动效（运镜/转场/扫光/闪白/颗粒/字幕动画）由 `window.setTime(t)` 按时间计算；禁 CSS transition/animation、随机数、当前时钟。首帧必须有可见内容，不能纯黑开场。
8. **旁白**：使用用户项目指定的音色/已有 `voice_pack`（不擅自换音色、不浪费已合成语音）；cue 起止以真实录音/母带为准；`[[关键词]]` 只包 2–6 字、不跨标点。
9. **测试片 ≤30 秒**：开发/验证 Skill 或试新模板时用 ≤30s 的时间轴（~900 帧内）跑全链路，别拿长片做冒烟测试。

## 工作流程

### 快速草稿（一句话 → 预览片，再定稿）
想快速看效果时用 draft 档：低帧率(10fps) + 缩小舞台(0.4) + 关重滤镜 + 快速编码。
```powershell
& $py "$S\make_draft.py" --topic "电脑变慢怎么只读体检" --project <proj>   # 一句话需求 → 草稿成片
& $py "$S\make_draft.py" --brief brief.json --project <proj>              # 现成 brief → 草稿成片
& $py "$S\make_draft.py" --project <proj> --skip-build                    # 已有项目，只重跑渲染+合成
& $py "$S\make_draft.py" --brief brief.json --project <proj> --both       # 横竖屏一键双出
& $py "$S\make_draft.py" --brief brief.json --project <proj> --both --final   # 一句话 → 双画幅精渲染成片
```
带 `--topic`/`--brief` 时会用 `scripts/autotime.py` 按 `key_points` 自动生成 `timeline.json/.js`（标题、标注卡、字幕都来自需求，不是模板示例）；随后 `plan_direction` 对首句钩子评分并给出 `hook.rewrite_best`，`autotime --direction` 在改写评分更高时自动采纳为新首句并重排时间轴（`--no-hook-polish` 可关），再复跑字幕与导演。无 `--teardown` 时经 `scripts/teardown_fast.py` 智能选源：`--teardown-input`（Agent 采集的真实输入）或 `--teardown-provider`（采集命令，超时降级）优先，失败 / 超时 / `--offline` 自动降级到内置示例。draft 只写 `frames_draft/` 与 `out/final_draft.mp4`，**不动** `frames/` 与 `out/final.mp4`；链路末尾自动跑 `qa_layout --draft`（减采样 + 关重滤镜，判定与精渲染同口径，违规即返回非 0）与 `make_cover --draft`（低分辨率封面），草稿一次产出「成片 + 封面 + 布局门禁」。确认内容/节奏/字幕后再走下面精渲染定稿。参数、边界与调优见 `references/pipeline.md` 4.3。

### 一键定稿（草稿确认后）
草稿确认后，一条命令出精渲染成片：
```powershell
& $py "$S\finalize.py" --project <proj>     # 门禁 → 精渲染 → 合成 → 终检 → 封面
& $py "$S\finalize.py" --project <proj> --both   # 横竖屏双出定稿（对应 make_draft --both）
```
复用已确认的 `timeline.json` / `captions.json` / `direction.json`，跑 `qa_layout`（全采样）→ `render_frames`（30fps / 高质量，默认 4 workers，实测精渲染最优；提高并发反而更慢）→ `assemble_video --audio narration.wav --sfx sfx_mix.wav` → `qa_final` → `make_cover`，输出 `out/final.mp4` 与 `out/cover.png`；任一门禁 FAIL 返回非 0。标题/副标题缺省读项目 `brief.json` 的 `topic/goal`。参数见 `references/pipeline.md` 4.4。

### 0. 读取现场与资料
- 先只读确认项目根目录、已有素材、旁白/音色、封面规范、进度看板，再干活。
- 资料按需读：`references/safe-zones.md`（安全区与字号依据）、`references/viral-teardown.md`（爆款拆解/需求定位/公式）、`references/direction-rules.md`（黄金三秒/运镜/转场/音效规则与参数）、`references/pipeline.md`（目录、schema、接真机素材、排坑）、`references/research-notes.md`（同类做法调研）。
- 命令示例（Windows PowerShell；macOS/Linux 用 `python3` 并把 `$S` 换成 `<skill目录>/scripts`）：
```powershell
$py = "E:\Python314\python.exe"   # 任意带 playwright、Pillow 的 Python 3
$S  = "<本 skill 所在目录>\scripts"
$env:PYTHONIOENCODING = "utf-8"
```
浏览器默认自动找 Edge/Chrome（Windows/macOS/Linux 常见路径）；找不到时设 `BROWSER_PATH`。ffmpeg 用 `FFMPEG_PATH` / `FFPROBE_PATH` 或 PATH。

### 1. 拆同行爆款（必做，所有类目）
```powershell
& $py "$S\viral_teardown.py" --in teardown_input.json --out teardown.json --md teardown.md   # 用宿主浏览器/搜索/视频解析/ASR 采集后填模板
& $py "$S\viral_teardown.py" --example --out teardown.json --md teardown.md                 # 自测示例
```
Agent 侧也可用采集器接入草稿链（契约见 `scripts/collect_teardown.example.py`）：`make_draft.py --teardown-provider "python $S\collect_teardown.example.py --topic <主题> --out real.json" --teardown-provider-out real.json`。契约：输出符合 `assets/templates/teardown.template.json`、**至少 3 个 shots**、只填可确认事实（拿不到删 metrics）、失败返回非 0；骨架默认 dry-run 出模板，`--engine bing` 演示只读采集。失败 / 超时 / `--offline` 自动降级示例。
产出：`teardown.json`（`hook / formula / benchmarks / playbook / scores` 校准分 / `legacy.scores` 旧口径分明细 / `scoring.notes` / `viral_verification`（爆款验证标注））+ `teardown.md`（人看的拆解报告，含新旧分对照与钩子改写示例）。填表见 `assets/templates/teardown.template.json`；评分口径与公式库见 `references/viral-teardown.md`。全片 0 音效 + 0 转场自动启用「口播教程类宽容口径」（无音效按中性 60 计、无转场不在包装重复扣分，旧分保留在 `legacy.scores`）；缺数字/缺 2–3 秒回报时 `analyze_hook` 直接给出改写模板与规则预估分。

### 2. 需求定位：写 `brief.json`
模板 `assets/templates/brief.template.json`：`topic / audience / goal / duration_target / tone / key_points / must_show / avoid / constraints{no_ad,no_cta,bgm,sfx,sfx_gain_offset_db} / hook / reference_teardown`。类目留空自动识别（`assets/categories.json` 10 个类目）。

### 3. 初始化项目（自动生成 captions + 自动导演 direction）
```powershell
& $py "$S\init_project.py" --path D:\work\my-video --profile douyin-vertical --brief brief.json --teardown teardown.json
# 同一份 timeline 出横屏：另起目录，换 profile
& $py "$S\init_project.py" --path D:\work\my-video-16x9 --profile douyin-landscape --timeline D:\work\my-video\timeline.json --brief brief.json --teardown teardown.json
# 只要纯布局模板、不要自动运镜/音效计划：加 --no-direction
```
生成 `index.html/style.css/app.js/profile.*/timeline.*/captions.*/captions.srt/direction.json/.js/.md`。

### 4. 写内容与接素材
- 编辑 `timeline.json`：`meta`（章节/标题/副标，可选 `scenes`）、`rail`（标注卡，竖屏 2 条、横屏 3 条可见，可写 `"t"` 指定激活秒）、`cues`（旁白句 + `[[高亮]]` + 真实起止秒，可选 `role` / `focus: [fx,fy]`）、`total`。
- 用真机录屏/截图替换 `.viewport > #cam > .demo` 占位：见 `references/pipeline.md` 第 4 节（预加载图片、`TL_READY` 等 decode、避开脏帧）。镜头层 `#cam` 放在 `.viewport` 内、包住画面内容即可继续吃自动运镜。
- 每次改动 `timeline.json` 后按顺序重算字幕与导演：
```powershell
& $py "$S\build_captions.py" --timeline <proj>\timeline.json --profile <proj>\profile.json --out <proj>\captions.json --srt <proj>\captions.srt
& $py "$S\plan_direction.py" --project <proj> --brief brief.json --teardown teardown.json
```
`plan_direction` 自动决定：黄金三秒钩子评分/类型/建议（缺数字、缺 2–3 秒回报时附改写模板、改写示例与规则预估分，写入 `hook.tip_details / hook.rewrite_best`）、每拍运镜 preset 与焦点、入场转场、字幕动画、震动、音效事件表、类目风格、对标校验（`alignment`），并写 `direction.json / direction.js / direction.md`（导演阐述 + 逐拍分镜表 + 音效表）。


#### 4.1 可选情感旁白规格与配音装配（显式启用，不改默认）

默认链路直接用你已有的 `audio/narration.wav`；只有想要“有情绪起伏”的旁白时才显式走这条可选链（不调用 TTS、不联网、不读 `voice_pack`；逐句 clips 由外部已授权的中文情感配音合成后放进 `<proj>\audio\voice_clips\<id>.wav`）：

```powershell
& $py "$S\voice_emotion.py" --list-presets [--json]                                  # 1) 5 类情感预设只读列表
& $py "$S\voice_emotion.py" --timeline <proj>\timeline.json --out <proj>\narration_spec.json --md <proj>\narration_spec.md [--preset auto|痛点压低] [--gap-ms 450]  # 2) 生成逐句旁白规格（不改 timeline，不产音频）
& $py "$S\build_voice.py" --project <proj> --emotion-spec <proj>\narration_spec.json [--clips-dir audio\voice_clips] [--out <proj>\audio\narration.wav] [--report <proj>\audio\voice_report.json]  # 3) 显式开关装配
& $py "$S\voice_emotion.py" --check --audio <proj>\audio\narration.wav --timeline <proj>\timeline.json --spec <proj>\narration_spec.json --out <proj>\audio\acoustic_report.json --md <proj>\audio\acoustic_report.md [--compare baseline.json]  # 4) 声学自检 + 对照
```

- 5 类预设、自动选预设顺序、规格字段、装配口径、声学自检与对照口径，以及 `--lead-in-ms / --tail-ms` 等可选参数详见 `references/pipeline.md` 4.2 节。
- **装配后必须重跑**：`build_voice.py` 会按真实 clip 时长改写 cue 起止，随后按常规顺序重跑 `build_captions.py` → `plan_direction.py` → `build_sfx.py` → `qa_layout.py` → 清旧 `frames/` 后 `render_frames.py` → `assemble_video.py`（`--audio <proj>\audio\narration.wav` 或混音后的 `audio\mix.wav`）→ `qa_final.py` / `make_cover.py`。

### 5. 生成音效轨（全自动）
```powershell
& $py "$S\build_sfx.py" --project <proj>          # 读 direction.sfx → audio/sfx/<kind>.wav + audio/sfx_mix.wav + sfx_report.json
```
何时加什么音效（详细规则见 `references/direction-rules.md` 第四节）：开场 `whoosh` + hook `impact` + 收点前 `riser`；切场 `whoosh` / 甩镜 `whip`；标注卡 `pop`/`click`；翻页 `tick`；实证/揭示 `ding`；收尾 `chime`（+`sparkle`）。最小间隔 0.30s、按类目与同行密度设上限、超限按优先级取舍。觉得太吵：`--gain-offset -2`；不要音效：`brief.constraints.sfx=false` 重跑 `plan_direction` + `build_sfx`。

### 6. 布局门禁（必过）
```powershell
& $py "$S\qa_layout.py" --project <proj> --shots-dir <proj>\preview
```
- `violations_count` 必须为 0 且 `page_errors` 为空；用 Read 看 `preview/debug_overlay.jpg`（红=平台遮挡区，黄点线=安全区，青虚线=内容区，蓝框=字幕带）和 `preview/shot_01.jpg`。
- 违规改 `profile.json` 的 `zones/type/caption`（或模板 CSS），不要改 `auditLayout` 判定阈值。

### 7. 逐帧渲染
```powershell
& $py "$S\render_frames.py" --project <proj> --workers 6
# 分块/续跑：--start 0 --end 900 --resume
```
- 输出 `frames/f_00001.jpg ...`（1 基、连续、30fps）。1080×1920 约 9–15 fps（6 进程）；长片先 `--end 300` 试渲一段看运镜/转场再全量。
- 改了 `app.js/style.css/direction.js/timeline.js` 必须删 `frames/` 重渲（`--resume` 只补缺帧不会覆盖旧帧）；只改音效轨无需重渲画面。

### 8. 合成成片
```powershell
& $py "$S\assemble_video.py" --project <proj> --audio <proj>\audio\narration.wav --sfx <proj>\audio\sfx_mix.wav --out <proj>\out\final.mp4
# 无旁白（静音演示片）去掉 --audio；不要音效去掉 --sfx；无音轨则完全静音
```
- 规格：H.264 High / yuv420p / bt709 / CRF 18 / slow / 2s GOP / faststart；旁白+音效 `amix(normalize=0)` 叠加后 AAC 192k 44.1kHz 立体声，裁到视频时长、尾部 0.6s 淡出。输出 `assemble_report.json`。

### 8.1 可选成片质感增强：场景模板 / 品牌套件 / 可选 BGM 混音

以下全部显式选择才生效，不传时默认链路逐字节不变：场景模板（8 套，含 `brief.scene_template_values` 文案槽位）、品牌套件（5 套，`brand_kits.py --check` 可读性自检）、可选 BGM 混音（5 首 + 旁白 ducking + LUFS/true-peak 门禁 + `qa_final --mix-report` 校验）。槽位字段、门禁口径与默认兼容说明见 `references/pipeline.md` 4.1 节。

```powershell
& $py "$S\init_project.py" --path <proj> --profile douyin-vertical --brief brief.json --scene-template data-card --brand-kit ocean
& $py "$S\build_mix.py" --list-bgm
& $py "$S\build_mix.py" --project <proj> --bgm warm-lofi --lufs -16 --true-peak -1.0
& $py "$S\brand_kits.py" --check [--json]
# 混好的 audio\mix.wav 可传给 assemble_video.py --audio <proj>\audio\mix.wav；默认传 narration.wav 的链路不变
```
- `mix_report.json` 的 `pass` 是门禁：响度超出容差或实测 true-peak 超过 `--true-peak` 上限时为 `false` 且退出 1（脚本会自动加 0.25 dB 余量重试）；先调低增益/重混，不要降阈值。


### 9. 成片终检、封面与交付
```powershell
& $py "$S\qa_final.py" --project <proj> --video <proj>\out\final.mp4
# 可选：显式校验混音报告（只带开关读 <proj>\audio\mix_report.json；也可 --mix-report <path>）
& $py "$S\qa_final.py" --project <proj> --video <proj>\out\final.mp4 --mix-report
& $py "$S\make_cover.py" --project <proj> --title "主标题" --sub "一句副标题" --kicker "真机实录 · 完整演示" --foot "完整演示 03:31" --shot <proj>\out\win_shot.jpg --out <proj>\out\cover.png
```
- 硬性门禁：编码/分辨率/帧率/像素格式/时长 ±0.2s/faststart/首帧平均亮度 ≥3。
- **可选混音报告校验（`--mix-report [PATH]`）**：只在显式传参时启用；不传时不读取 `audio/mix_report.json`、不加字段，`qa_final.json` 键集合与行为和不传时完全一致。显式传参时校验三项并写 `mix_report` 摘要：① `loudness.pass` 必须为 `true`（否则违规 `mix_loudness_fail`）；② `loudness.measured_true_peak_db ≤ loudness.true_peak_limit_db` 硬上限（否则 `mix_true_peak_exceeded`）；③ `duration` 与 `out_duration`（若存在）相对成片时长偏差 ≤0.2s（否则 `mix_duration_mismatch`）。报告缺失/非法 JSON 同样记为硬性违规（退出 1）；任一违规 `qa_final.json` 的 `pass=false`、退出码 1。
- 响度目标约 -16 LUFS ±1.5、真峰值 ≤ -1 dBTP（超了只警告：确认是否刻意再决定调 `build_sfx --gain-offset` 或重混）。
- **必须用 Read 打开 `qa/contact_sheet.jpg` 逐格目检**（字幕压不压内容、黑帧/空帧/溢出、运镜是否露边），封面 PNG 也 Read 目检（标题裁不裁切、截图变形没）。
- 交付清单：成片 MP4、封面 PNG、SRT、口播稿/分镜/导演阐述（`direction.md`）、QA 报告；更新项目进度看板。视频/图片用 RichMediaCard，文档/代码/看板用 present_files。
- 交付说明用白话讲清：做了什么、验收状态、未做的事、下一步；附工期估算（乐观/正常/偏慢+前提）与可直接复制的下一步指令块（当用户使用主树协作惯例时）。

### 10. 全类目与对标
- 类目：`general / tech / knowledge / food / beauty / ecommerce / travel / story / finance / education`，各自决定节奏强度、运镜偏好、转场词表、音效密度/口音色、钩子类型、字幕动画。新增类目改 `assets/categories.json` + `plan_direction.py` 的 `CAT_ORDER`。
- 对标：`teardown.json` 的 `benchmarks` 会限制音效预算并参与 `alignment` 校验（黄金三秒、平均节拍、音效密度）；`direction.md` 第四节列出逐项 PASS/FAIL 供复核。

### 11. 全宿主通用（安装 / 同步到全部 AI 宿主）
```powershell
& $py "$S\install_hosts.py"            # 复制到 ~/.agents/skills 与 ~/.codex/skills，其余宿主建 Junction/symlink 指向中央库
& $py "$S\install_hosts.py" --json --strict   # 机器可读校验，全部 OK 才退出 0
```
- 覆盖宿主：`.agents / .codex / .claude / .gemini / .cursor / .trae / .iflow / .codebuddy / .copilot / Doubao` 的 `skills/` 目录（本机存在的才处理；可用 `--hosts` 指定）。
- 一份文件全宿主生效：改完源目录重跑脚本；已打开的宿主会话需新开会话才重新加载技能表。

### 12. 回归自测（回归 95 项：62 字幕 + 16 钩子 + 15 构建/参数 + 2 安全区；改完脚本必跑）
```powershell
& $py "$S\selftest.py"                 # 全量 95 项：字幕断行/短尾页/边界 + 钩子策略与诊断 + 构建与参数 + 可选增强链路 + 安全区门禁
& $py "$S\selftest.py" --json          # 机器可读校验结果
& $py "$S\selftest.py" --skip-browser  # 无浏览器环境仅跑离线项（93 项通过、2 项安全区跳过）
& $py "$S\selftest.py" --list [--json] # 只读列出 95 项检查名称/分组（captions 62 / hooks 16 / build 15 / safe 2），不执行、不写文件
& $py "$S\selftest.py" --group captions   # 只跑字幕分组（62 项）
& $py "$S\selftest.py" --group hooks      # 只跑钩子分组（16 项）
& $py "$S\selftest.py" --group build      # 只跑构建分组（横竖屏基础构建 + 分组参数 + 关键词筛选 + 筛选边界 + 筛选组合/错误口径 + 场景模板/品牌套件/BGM 混音 + 文案槽位/品牌可读性/qa_final 混音报告 + 情感预设与规格/旁白装配与时间轴同步/声学自检与对照摘要，15 项）
& $py "$S\selftest.py" --group safe       # 只跑安全区门禁（2 项；配 --skip-browser 时 2 项 SKIP）
& $py "$S\selftest.py" --filter 字幕      # 按名称子串只跑含“字幕”的 59 项（与 --group 取交集；大小写不敏感；空/纯空白等同不传）
& $py "$S\selftest.py" --list --filter 括号 [--json]  # 只读列匹配项；0 匹配时退出 0 零输出（执行模式 0 匹配退出 1 并给出 detail）
& $py "$S\plan_direction.py" --print-hook-strategies [--hook-strategies assets\hook-strategies.json] [--json] [--compare-default]  # 只读诊断：文本或 JSON，可附默认差异，不写文件
& $py "$S\plan_direction.py" --print-hook-strategies --hook-strategies assets\hook-strategies.custom.example.json --compare-default --json  # 示例覆写配置诊断（零告警）
```
- 覆盖：字幕短尾页合并、尾页无单行短页、横屏智能断行、句末标点不硬拆、标点不放行首与高亮保真；横竖屏字幕边界样例（中文书名号/引号/括号嵌套、数字与单位/货币/百分比/温度、中英混排、超短尾页合并等，逐条名称见 `selftest.py --list`）；钩子输出结构、评分口径、多候选改写、类目/类型策略配置、只读诊断与对比、弱钩子对照；分组与关键词筛选参数；场景模板 8 套、品牌套件 5 套、可选 BGM 混音；文案槽位、品牌可读性静态检查、`qa_final --mix-report`；情感预设、旁白规格生成、可选旁白装配与时间轴同步、声学自检与对照；横竖屏 `init_project` 基础构建与 `qa_layout` 安全区 0 违规。
- 退出码 0 才算通过；失败先修再同步宿主，不把失败版本装进宿主目录。

## 故障速查

| 现象 | 处理 |
|---|---|
| `qa_layout` 报 `content_overlaps_caption_shelf` / `caption_overlaps_content` | 缩对应内容块高度或下移字幕带；内容与字幕带间隔 ≥12px |
| `caption_line_too_wide` / `text_overflow` | 降 `caption.font_px` / `title_px` / `rail_title_px`，或缩短文案；别让 `max_chars_per_line` 超物理宽度 |
| 运镜画面露黑边/底色 | `#cam` 必须包在 `.viewport` 内且 `.viewport` 底色与画面一致；缩放 ≥1 的 preset 不会露边，别改小 `k` 到 <0.5 |
| 字幕不动画/无运镜 | 项目缺 `direction.js`（旧项目）→ 跑 `plan_direction.py --project`；`<head>` 里需有 `<script src="direction.js">` |
| 改了 timeline 音效没变 | 重跑 `plan_direction.py` → `build_sfx.py`；只重渲画面不会改音效 |
| 音效太吵/太密 | `build_sfx.py --gain-offset -2`；或 `brief.constraints.sfx=false` 关掉；或调低 `categories.json` 的 `density_per_10s` |
| `alignment` FAIL | 看 `direction.md` 对标表：音效密度超了就降 cap；平均节拍偏长就拆句/加 cue；钩子超 3s 就压短首句 |
| `first_frame_too_dark` | 首帧不要从透明/黑场起步；确需黑场才 `--allow-black-start` 并在交付注明 |
| 改了 JS/CSS 成片没变 | 旧 `frames/` 未重渲：删对应帧或整目录重渲 |
| 字幕追上/慢于旁白 | 用真实母带时间重填 cue 的 `start/end`，别用估计值 |
| 横屏文字挤成一团 | 横屏是另一套 zone（左舞台/右标注/底部通栏字幕带），重跑 `init_project --profile douyin-landscape`，别硬改竖屏 CSS |
| 找不到浏览器/ffmpeg | 设 `BROWSER_PATH`、`FFMPEG_PATH`、`FFPROBE_PATH` |
| 旁白平铺直读、没有情绪起伏 | 用 4.1 可选链路：`voice_emotion.py --timeline` 生成 `narration_spec.json`，外部合成逐句 `<id>.wav` 放 `audio/voice_clips/`，再显式 `build_voice.py --emotion-spec`；不要用无情绪系统占位 TTS 直接当质感样片 |
| 用 `build_voice.py` 后字幕/运镜/音效与旁白对不上 | 它按真实 clip 时长改了 `timeline.json`；按顺序重跑 `build_captions.py` → `plan_direction.py` → `build_sfx.py`，清旧 `frames/` 后重渲再合成 |

## 参考文件与资源

- `references/viral-teardown.md`：爆款拆解采集、量化评分口径、公式库、需求定位 brief、对标校验。
- `references/direction-rules.md`：黄金三秒、运镜/转场/音效语法与参数、类目包、`direction.json` 结构。
- `references/safe-zones.md`：横竖屏安全区数字、字号/行数/字数规则、来源、改预设算法。
- `references/pipeline.md`：目录结构、时间轴 schema、真机录屏接入、可选质感增强（4.1）与可选情感旁白（4.2）完整参数、脚本参数速查、常见坑。
- `references/research-notes.md`：AutoClip / OpenShorts / MoneyPrinterTurbo / Remotion / Claude Code 视频 Skill 调研。
- `assets/`：`platform-profiles.json`（画幅预设）、`categories.json`（类目风格包）、`motion-presets.json`（运镜/转场目录）、`viral-formulas.json`（爆款公式库）、`hook-strategies.json`（钩子候选策略配置，支持只读诊断 `--print-hook-strategies` / `--json` 同源输出 / `--compare-default` 默认差异对比，可缺省回退）、`hook-strategies.custom.example.json`（部分覆写示例配置，用于演示 `--hook-strategies` 与 `--compare-default`，不替代默认配置）、`scene-templates.json` / `scene-templates.css` / `scene-runtime.js`（8 套场景模板配置、样式与确定性运行时）、`brand-kits.json`（5 套品牌套件）、`bgm-library.json`（5 首可选 BGM 合成配方）、`voice-emotion-presets.json`（5 类情感旁白预设：疑问钩子/痛点压低/数据笃定/转折轻快/温暖收尾，只给 rate/pitch/volume/pause 建议，默认链路不读取）、`templates/`（brief/teardown 模板与示例；brief 可选 `scene_template` / `scene_template_values` / `brand_kit` / `bgm` 字段）、`starter/`（HTML/CSS/JS 模板，保持默认逐字节一致）。
- `scripts/`：`viral_teardown.py`、`plan_direction.py`、`sfx_lib.py`、`build_sfx.py`、`init_project.py`、`build_captions.py`、`qa_layout.py`、`render_frames.py`、`assemble_video.py`、`qa_final.py`（显式 `--mix-report [PATH]` 可选混音报告校验，不传时不读取报告）、`make_cover.py`、`selftest.py`、`install_hosts.py`、`scene_templates.py`（模板加载/渲染/应用、文案槽位合并与校验）、`brand_kits.py`（品牌套件、对比度/字幕可读性静态检查 `--check [--json]`）、`bgm_lib.py`（BGM 合成库）、`build_mix.py`（可选混音/ducking/LUFS/true-peak 硬上限与采样点精确收口）、`voice_emotion.py`（情感预设读取、逐句旁白规格生成、声学自检与对照摘要）、`build_voice.py`（显式 `--emotion-spec` 可选旁白装配：裁静音/增益/时间轴同步/混音）、`env_paths.py`（ffmpeg/ffprobe 定位：环境变量 > PATH > 当前用户 WinGet 目录）。
