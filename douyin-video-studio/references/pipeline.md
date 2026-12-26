# 制作流水线与目录结构

> v2.19 质感包内容槽位与可读性门禁口径：回归 92 项（62 字幕 + 16 钩子 + 12 构建/参数 + 2 安全区；90 项离线 + 2 项安全区），全量 92/92 PASS、`--skip-browser` 90 通过 + 2 跳过，原 v2.18 成片质感包 89 项零回归；默认 starter 输出、默认文本/JSON 诊断与 `plan`/`to_md` 输出与 v2.18 逐字节一致。新增 `brief.scene_template_values` 8 套模板文案槽位、品牌套件对比度/字幕可读性静态检查（5 套全 PASS）、`qa_final.py --mix-report` 可选混音报告校验（不传时与 v2.18 一致）。

> v2.20 回归修复（短样片端到端验收发现）：`build_mix.py` 的 `alimiter` 预留 0.25 dB 余量并在超限时自动再压（最多 3 次），`loudness.pass` 改为硬上限判定（实测 TP ≤ `--true-peak`，不再允许 +0.2 dB 容差），输出按采样点精确收口（`apad=whole_len` + `atrim=end_sample`，修复 26.01s 被截成 25.92s）；`make_cover.py` 竖屏封面改用 620px 固定取景框 + `object-fit:cover` 裁切，修复 9:16 整帧截图导致标题与 kicker 重叠；`selftest.py` 对应 3 条断言由 ≤ -0.8 收紧为 ≤ -1.0，回归总数仍 92 项。
> v2.22 情感旁白规格与可选配音链路：回归 95 项（62 字幕 + 16 钩子 + 15 构建/参数 + 2 安全区；93 项离线 + 2 项安全区），新增 `assets/voice-emotion-presets.json`（5 类预设）、`scripts/voice_emotion.py`（旁白规格 + 声学自检对照）、`scripts/build_voice.py`（显式 `--emotion-spec` 可选装配，按真实时长回写 `timeline.json/timeline.js`）；默认 starter、默认文本/JSON 诊断与 `plan`/`to_md` 与 v2.20 逐字节一致，不调用 TTS、不联网、不读取或改动 `voice_pack`。
> v2.18 成片质感包口径：回归 89 项（62 字幕 + 16 钩子 + 9 构建/参数 + 2 安全区；87 项离线 + 2 项安全区），全量 89/89 PASS、`--skip-browser` 87 通过 + 2 跳过，原 v2.16 收口版 86 项零回归；默认 starter 输出、默认文本/JSON 诊断与 `plan`/`to_md` 输出与 v2.17 一致。新增 8 套场景模板 / 5 套品牌套件 / 5 首可选 BGM 与 `build_mix.py` 混音，全部显式可选、不传走默认。

## 1. 阶段与门禁（顺序不可跳）

```
拆同行爆款 viral_teardown.py（teardown.json）→ 写 brief.json（需求定位）
→ 选画幅(profile) → init_project（自动生成 captions + direction.json/.js/.md）
→ 填 timeline.json / 接素材 → build_captions → plan_direction（自动导演：黄金三秒/运镜/转场/音效）
→ build_sfx（生成 audio/sfx_mix.wav）
→ qa_layout（布局门禁，0 违规才继续）
→ render_frames（多进程逐帧渲染，可断点续跑）
→ assemble_video --audio 旁白 --sfx 音效轨（X264 High + bt709 + faststart）
→ qa_final（规格/首帧/响度/联系表）+ make_cover（封面 PNG）
→ Read 联系表与封面目检 → 交付（可选 install_hosts.py 全宿主同步）
```

> 只想用纯布局模板（不要自动运镜/音效）时：`init_project --no-direction`，app.js 会自动退化为原模板动效，其余流程不变。

任何一步 FAIL 都先修再走下一步；不要用“先出片再改”的方式绕门禁。

## 2. 项目目录

```
<project>/
  index.html style.css app.js     # 由 assets/starter 复制；镜头层 #cam 包住画面，放素材只改 #cam 内部
  profile.json / profile.js       # 画幅、安全区、字号（来自 platform-profiles.json 的一个预设）
  timeline.json / timeline.js     # 口播 cue + 标注卡 + meta（唯一时间源）
  captions.json / captions.js / captions.srt  # 由 build_captions.py 生成，勿手改
  direction.json / direction.js / direction.md # 由 plan_direction.py 生成：运镜/转场/音效/黄金三秒/对标（v2.18 显式 brand_kit 时增加可选 brand 字段）
  scene.css / scene.js           # v2.18 可选：仅 --scene-template 或 brief.scene_template 时注入
  brand.css                      # v2.18 可选：仅 --brand-kit 或 brief.brand_kit 时生成并注入
  audio/narration.wav             # 旁白母带（可选；无音轨则成片静音）
  narration_spec.json / .md       # v2.22 可选：voice_emotion.py 生成的情感旁白规格（不改变默认链路）
  audio/voice_clips/<id>.wav      # v2.22 可选：外部合成好的逐句 clips（build_voice.py 读取）
  audio/voice_report.json         # v2.22 可选：build_voice.py 装配报告（raw/trim/out 时长、增益、峰值、起止）
  audio/acoustic_report.json/.md  # v2.22 可选：voice_emotion.py --check 声学自检与对照摘要
  audio/sfx/<kind>.wav            # build_sfx.py 合成的音效素材（whoosh/whip/pop/click/tick/ding/impact/riser/chime/sparkle）
  audio/sfx_mix.wav / sfx_report.json  # 完整时长音效轨 + 事件/密度/峰值报告
  audio/mix.wav / mix_report.json # v2.18 可选：build_mix.py 输出的混音与响度/true-peak 报告
  frames/f_00001.jpg ...          # 渲染帧（1 基、连续）
  out/final.mp4                   # 成片
  out/cover.png                   # 封面（make_cover.py 生成）
  qa_layout.json / qa_final.json / qa/contact_sheet.jpg / qa_tmp/
```

## 3. 时间轴 `timeline.json`

```json
{
  "version": 1, "total": 12.0,
  "meta": { "chapter": "01", "chapterName": "章节名", "title": "大标题", "sub": "副标题" },
  "rail": [ { "chip": "录屏", "head": "标注标题", "sub": "一句说明" } ],
  "cues": {
    "N01": { "id": "N01", "start": 0.4, "end": 4.0, "text": "整句旁白，用[[双括号]]标出要变琥珀色的关键词。" }
  }
}
```

- `total` 必须 ≥ 最后一句 `end`，最好留 0.3–0.5s 尾气。
- 旁白 cue 的 `start/end` 必须来自真实录音/母带时间戳，不要拍脑袋；竖屏按 ~4 字/秒语速控句长。
- `[[ ]]` 只能包 2–6 个字的关键词，别跨标点。
- 标注卡行数由预设 `rail.rows` 决定（竖 2、横 3）；多出来的条目不会显示，按画幅分别精简 `rail`。

## 4. 把模板占位窗口换成真机素材

模板里 `#win .viewport > #cam > .demo` 只是骨架（`#cam` 是镜头层，app.js 的推拉摇移/移焦/转场都作用在它身上，**替换素材时保留 `#cam` 这一层**）。替换方式二选一：

**A. 静帧/局部特写**：把图片放 `assets/`，将 `.demo` 换成
`<div class="shot"><img id="shot" src="assets/shot-a.jpg"></div>`，几何仍受 `#win` 盒子约束（`width:100%;height:100%;object-fit:cover`）。
在 `app.js` 的 `setTime(t)` 末尾按时间切换 `#shot.src`（先预加载所有图片，`TL_READY` 在所有图 `decode()` 完成后再置 true，避免渲染出空帧）。

**B. 真机录屏帧序列**：先用 ffmpeg 抽帧到 `assets/rec/s1/f_00001.jpg ...`，并把每个片段的起始/有效区间写进 `timeline.json` 的自定义字段（如 `meta.clips`）。`setTime(t)` 里根据 `t` 选片段和帧号设置 `img.src`，同样要预加载或按需 `await img.decode()`（`setTime` 可返回 Promise；`render_frames.py` 已 `evaluate` 等待 Promise 完成后再截图）。

注意：
- 抽帧要避开加载态、切页残帧（v2 实测 s2 前 29 帧、s3 前 30 帧、s5 前 5 帧是脏帧；s4 从第 310 帧起切页）。用联系表先目检录屏，再写有效区间。
- 录屏里有密码/密钥/本机用户名/私人路径/真实进程名/节点代理面板的，先裁剪、打码或不选该片段；节点/代理相关功能不上镜、不触碰。

## 4.1 可选成片质感增强（场景模板 / 品牌套件 / 可选 BGM 混音 / 文案槽位与可读性门禁）

默认不启用任何新功能，以下各项都要显式选择。示例（`brief.json` 片段与命令，按需取用）：

```json
{
  "scene_template": "data-card",
  "scene_template_values": {
    "title": "本周任务复盘",
    "main_metric": {"label": "按时完成率", "value": 96, "unit": "%", "pill": "比上周 +8%"},
    "metrics": [{"label": "需求交付", "value": "12/12", "val": 1.0}, {"label": "返工", "value": "1 项", "val": 0.1}],
    "foot": "数据来自本周站会"
  }
}
```

```powershell
& $py "$S\init_project.py" --path <proj> --profile douyin-vertical --brief brief.json --scene-template data-card --brand-kit ocean
& $py "$S\build_mix.py" --list-bgm
& $py "$S\build_mix.py" --project <proj> --bgm warm-lofi --lufs -16 --true-peak -1.0
& $py "$S\brand_kits.py" --check [--json]
# 混好的 audio\mix.wav 可传给 assemble_video.py --audio <proj>\audio\mix.wav；默认传 narration.wav 的链路不变
```

各项说明：

- **场景模板（8 套）**：`data-card` 数据卡、`before-after` 前后对比、`steps` 步骤清单、`chart` 图表、`quote` 引用金句、`alert` 警告提醒、`compare-table` 对比表格、`summary` 收尾总结。
  - 启用：`init_project.py --scene-template data-card`，或在 `brief.json` 写 `"scene_template": "data-card"`。
  - 行为：只替换项目副本 `.demo` 内部，写项目 `scene.css` / `scene.js` 并注入 `<link href="scene.css">` 与 `<script src="scene.js">`；保留隐藏占位 `#demo-kpi/#bar1/#bar2/#bar3` 以兼容未改的 starter `app.js`，不修改 `assets/starter/` 三文件。
  - 动效：`scene-runtime.js` 包装 `window.setTime(t)` 做确定性计数/条形/淡入，无随机数、无 CSS 动画；8 套模板在竖屏 1080×1920 与横屏 1920×1080 均通过浏览器 0 报错、0 `.demo` 溢出、`qa_layout` 0 违规。
  - **文案槽位**：在 `brief.json` 增加可选对象 `"scene_template_values"`（仅在选择场景模板时由 `init_project.py` 读取；空 `{}` 或不传时沿用示例文案，输出与 v2.18 逐字节一致；未选模板却提供该字段会输出 `scene warn:` 并忽略）。支持语义槽位与模板 id 直写（可混用，模板 id 直写优先）：
    - 通用：`kicker`、`foot`、`title`（chart/alert 主标题；其余模板映射到眉题，quote 映射到金句正文）、`sub`（alert）、`tagline`（summary）、`text`/`by`（quote）、`badge`（chart）、`delta`（before-after）、`pill`（data-card）。
    - 数据卡：`main_metric{label,value,unit,pill}`、`metrics[{label,value,val}]`（≤3 项，`val` 0~1）。
    - 前后对比：`before` / `after`（`tag,big,unit,note`）。
    - 步骤清单：`items` 或 `steps[{num?,title,note}]`（≤4 项；字符串项只给标题）。
    - 图表：`bars[{label,val}]`（≤7 项，`val` 0~1）。
    - 金句：`quote{text,by}`；警示：`alert{title,sub,items}`（≤3 项）；对比表格：`table{headers,rows}` 或顶层 `headers`/`rows`（headers 固定 3 列，rows ≤4 项）；收尾总结：`summary{items,tagline}`（≤3 项）。
    - 容错：未知槽位、跨模板槽位、类型不符给中文 `scene warn:` 并忽略；列表超限截断；`val` 越界收口 0~1；文案全部 HTML 转义；重复运行输出逐字节确定。
- **品牌套件（5 套）**：`amber` 暖阳琥珀、`ocean` 科技青蓝、`berry` 莓果暮光、`forest` 森林护眼、`mono` 极简黑白。
  - 启用：`init_project.py --brand-kit ocean`（优先于 brief），或在 `brief.json` 写 `"brand_kit": "ocean"`；`plan_direction.py --project` 也会同步 `brand.css` 且重复运行不重复注入。
  - 行为：生成项目 `brand.css`（配色/字幕样式/圆角/光效），`direction.json` 增加可选 `brand` 字段、`direction.md` 增加 `**品牌套件**：name（id）`。不传时无 `brand.css`、无 `brand` 字段，默认 `direction.json` 键集合与 v2.17 一致；未知 id 中文告警并回退默认，不写 `brand.css`。
  - **可读性静态检查**：`python brand_kits.py --check [--json]` 只读检查 5 套：8 组 WCAG 对比度（`ink/bg ≥7.0`、`ink/panel ≥7.0`、`muted/bg ≥4.5`、`accent2/bg ≥4.5`、`accent2/panel ≥4.5`、`accent_ink/soft ≥4.5`、`caption.color/bg ≥7.0`、`caption.highlight/bg ≥4.5`）+ 字幕字重 ≥600 + `caption.shadow` 最强层 alpha ≥0.5 且 `brand.css` 的 `#caption` 输出 `text-shadow`；5/5 PASS 退出 0。不改 `render_brand_css()` 默认输出与配色。
- **可选 BGM 混音（5 首）**：`assets/bgm-library.json` 内置纯标准库确定性合成配方：`warm-lofi` 暖阳 Lo-fi (bpm=78)、`clean-tech` 科技清透 (bpm=96)、`soft-piano` 柔光钢琴 (bpm=72)、`bright-pop` 明快节拍 (bpm=110)、`calm-ambient` 留白氛围 (bpm=60)。
  - 启用：`build_mix.py --project <proj> --bgm warm-lofi --lufs -16 --true-peak -1.0`；`--bgm none` 或 `--no-duck` 可关闭；`--list-bgm` 只读列曲目。
  - 混音链：旁白侧链 ducking（默认 -9 dB，`--duck-db` 可调）、BGM 默认增益 -22 dB、可选 `--sfx`；两遍 ffmpeg `loudnorm`（默认 -16 LUFS，支持 -14 等 -24..-8）+ 192k 重采样 + `alimiter` 后回 44.1k，写项目 `audio/mix.wav` 与 `audio/mix_report.json`（含 duration / out_duration / inputs / bgm / loudness / premix_peak / out_sha256，不写绝对路径）。`alimiter` 预留 0.25 dB 余量，若重采样后实测 true-peak 仍超上限则自动再压（最多 3 次），确保实测 `measured_true_peak_db ≤ true_peak_limit_db` 严格成立。
  - 门禁：报告 `pass=false` 且退出 1 表示响度或 true-peak 未达标（true-peak 为硬上限，与 `qa_final.py --mix-report` 同口径；先调低增益/重混，不要放宽容差）；重复运行输出 SHA-256 一致（确定性）。
  - 默认链路不变：不运行 `build_mix.py`、不传 `--bgm` 时，`assemble_video.py` 仍按 v2.17 原逻辑输出无 BGM 成片；`build_sfx.py` 与 `assemble_video.py` 未改。
- **成片终检的可选混音报告校验**：`qa_final.py --project <proj> --video <proj>\out\final.mp4 --mix-report [PATH]`。不传 `--mix-report` 时不读取 `audio/mix_report.json`、不加字段，输出与不传时完全一致；显式传参时校验 ① `loudness.pass is true`、② `measured_true_peak_db ≤ true_peak_limit_db` 硬上限、③ `duration` 与 `out_duration`（若存在）相对成片时长偏差 ≤0.2s；违规/报告缺失/非法 JSON 均记硬性违规并退出 1，`qa_final.json` 增加 `mix_report` 摘要。

## 4.2 可选情感旁白规格与配音装配（显式启用，不改默认）

默认链路不读取本节的任何文件；只有显式调用 `voice_emotion.py` / `build_voice.py` 才启用。设计目的是把“有情绪起伏”的旁白流程从临时样片固化成可复现的工具链：**本 Skill 不调用 TTS、不联网、不读取 `voice_pack`**，逐句 `<id>.wav` 由外部已授权/可用的中文情感配音合成后提供。

```powershell
# 1) 5 类预设只读列表
& $py "$S\voice_emotion.py" --list-presets [--json]
# 2) 从 timeline 只读生成逐句规格（不改 timeline、不产音频）
& $py "$S\voice_emotion.py" --timeline proj\timeline.json --out proj\narration_spec.json --md proj\narration_spec.md [--preset auto|痛点压低] [--gap-ms 450] [--lead-in-ms 250] [--tail-ms 550]
# 3) 把外部合成好的逐句 <id>.wav 放到 proj\audio\voice_clips\ 后显式装配
& $py "$S\build_voice.py" --project proj --emotion-spec proj\narration_spec.json [--clips-dir audio\voice_clips] [--out proj\audio\narration.wav] [--report proj\audio\voice_report.json] [--gap-ms 450] [--lead-in-ms 250] [--tail-ms 550]
# 4) 声学自检 + 可选对照摘要（JSON/MD）
& $py "$S\voice_emotion.py" --check --audio proj\audio\narration.wav --timeline proj\timeline.json --spec proj\narration_spec.json --out proj\audio\acoustic_report.json --md proj\audio\acoustic_report.md [--compare baseline.json]
```

- **预设**（`assets/voice-emotion-presets.json`）：列表型 `presets`，5 个 id 为 `question-hook`（疑问钩子，钩子：疑问/停顿）、`pain-low`（痛点压低，痛点：压低/放慢/共鸣）、`data-steady`（数据笃定，数据：笃定/重音）、`turn-bright`（转折轻快，转折：轻快/推进）、`warm-close`（温暖收尾，收尾：放缓/收束）；字段 `id/name/role/desc/emotion/rate/pitch_st/volume_db/pause_after_ms/intra_pause_ms/pause_note/keywords`。
- **自动选预设**：cue 显式 `emotion_preset`/`voice_preset` > CLI `--preset` > 问号/疑问词 → `question-hook` > 最后一句 → `warm-close` > 痛点词 → `pain-low` > 首句 → `question-hook` > 转折词 → `turn-bright` > 数据词 → `data-steady` > 收尾词 → `warm-close` > 中间句奇偶交替 `turn-bright`/`data-steady`。未知显式 cue 预设写入 `warnings` 并回退自动；未知 `--preset` 报错退出 1。
- **规格 JSON 结构**：`version/timeline/clips_dir/gap_policy/lead_in_ms/tail_ms/cues[]`；每句 `id/role/preset/preset_name/emotion/text/rate/pitch/pitch_st/volume_db/pause_after_ms/intra_pause_ms/pause_note/clip`。`gap_policy` 为 `per_cue_pause_after_ms` 或 `fixed_gap_ms`；`clips_dir` 默认 `audio/voice_clips`，相对 `narration_spec.json` 所在目录解析。规格与报告不写绝对路径。
- **`build_voice.py` 装配口径**：`--emotion-spec` 必填；优先 ffmpeg 解码为 44.1k 立体声 16-bit，缺 ffmpeg 时只接受 44.1k/16-bit/立体声 WAV；按 20ms 窗/5ms 移、-40dB 裁首尾静音（前后保留约 20ms/50ms），逐句 `volume_db` 增益后峰值 >0.97 自动等比压回，10ms 淡入淡出；`start = 前句 end + 前句 pause_after_ms`（或固定 `--gap-ms`/spec `gap_ms`），首句 `lead_in_ms`（默认 250），末句后 `tail_ms`（默认 550）形成 `total`；按真实 clip 时长回写 `timeline.json` 的 `cues[].start/end` 与 `total`（保留其余字段），用 `build_captions.write_js` 同步 `timeline.js`，混出 `audio/narration.wav`（44.1k/立体声/16-bit，整轨峰值上限 0.99）和 `audio/voice_report.json`。所有片段先解码校验成功后才写文件，缺片段不破坏既有产物；同输入重复运行 `timeline.json/timeline.js/narration.wav/voice_report.json` 逐字节一致。
- **装配后重跑**：cue 起止已被 `build_voice.py` 改写，必须按默认顺序重跑 `build_captions.py` → `plan_direction.py` → `build_sfx.py` → `qa_layout.py` → `render_frames.py`（清旧 `frames/`）→ `assemble_video.py --audio proj\audio\narration.wav`（或 `build_mix.py` 产出的 `audio\mix.wav`）→ `qa_final.py` / `make_cover.py`，否则字幕/运镜/音效仍按旧时间轴。
- **声学自检 `--check`**：F0 用 YIN 45ms 窗/10ms 帧移、75–420Hz、去八度跳变（有 numpy 走 FFT-YIN；无 numpy 回退标准库近似路径），同时计算 F0 标准差（Hz/半音）、5–95% 音域、语速（去标点字数/有效发声秒）、句内停顿（RMS < -36dB 且 ≥0.14s）、RMS 动态（> -38dB 有效帧，20ms/10ms）、句间停顿（相邻 cue `next.start - prev.end`）。JSON 顶层含 `version/method/audio/duration_s/cues/inter_cue_pauses/summary`（有 `--compare` 时增 `comparison`）；`--compare` 接受参考报告 JSON 或参考音频（音频需配 `--compare-timeline`），输出 7 项 `baseline/current/delta/delta_pct/improved` 与 `emotion_gate`，仅当 `f0_std_hz_mean` 与 `inter_cue_pause_s_mean` 同时高于参考时 `pass=true`。`--check` 只读输入音频/timeline，不修改它们。
- **默认链路不受影响**：不调用这两个脚本时，`init_project.py`、`build_sfx.py`、`build_mix.py`、`assemble_video.py`、`assets/starter/` 与 v2.20 行为一致；`selftest.py` 新增 3 项构建回归（情绪预设与规格、装配与时间轴同步、声学自检与对照），原 92 项零回归，全量 95 项。

## 4.3 快速草稿档（draft：先确认内容，再定稿）

**定位**：草稿档用画质换速度，只用于快速确认内容、节奏、字幕与layout；**定稿仍走默认精渲染**。draft 只写 `frames_draft/` 与 `out/final_draft.mp4`，不动 `frames/` 与 `out/final.mp4`。

```powershell
# 一句话 → 草稿成片（自动 init_project + 示例拆解 + 字幕/导演/音效/draft 渲染/合成）
& $py "$S\make_draft.py" --topic "电脑变慢怎么只读体检" --project <proj>
& $py "$S\make_draft.py" --brief brief.json --project <proj>     # 现成 brief
& $py "$S\make_draft.py" --project <proj> --skip-build           # 已有项目，只重跑渲染+合成
& $py "$S\make_draft.py" --project <proj> --draft-fps 12 --draft-scale 0.35  # 更激进
```

- **入口**：`--topic`（一句话需求，自动生成最小 `brief.json`）/ `--brief`（现成 brief）/ 仅 `--project`（已有项目）。`--teardown` 缺省时用 `viral_teardown.py --example` 生成示例拆解（`--no-example-teardown` 可关），无网络也能跑。
- **自动时间轴**：`--topic` / `--brief` 模式下 `make_draft` 调 `scripts/autotime.py`，按 `brief.key_points`（≤4 条）生成逐句 cue 与时间分配（按字数比例，夹紧 1.5–6s，句间 0.4s，首尾留白），并**同步** `timeline.json` 与 `timeline.js`（含 `fps`，否则 app.js 仍显示模板标题）；`key_points` 为空时退回 `topic` 一句，不编造。`--no-autotime` 可关。
- **钩子自动优化闭环**：`autotime`（初始）→ `plan_direction`（对首句评分并给 `hook.rewrite_best`）→ `autotime --direction`（若改写评分高于原句则采纳为新首句，并按新字数重新分配时间轴）→ 复跑 `captions` 与 `direction`。实测首句由 60 分（`C 盘红了不等于要删东西，先看占用排名`）自动改为 90 分（补数字 + 结果词），`--no-hook-polish` 可关。
- **重渲清帧**：`render_frames.py` 非 `--resume` 时先清掉输出目录内同前缀旧帧，避免草稿反复运行时残留帧污染时长与末尾画面（实测 212→208 帧场景已修）。
- **采集器契约与骨架**：`scripts/collect_teardown.example.py` 定义 provider 契约（`--topic/--keywords` → 符合 `teardown.template.json` 的 JSON，**≥3 shots**，只填可确认事实、拿不到删 metrics，失败返回非 0）；默认 dry-run 出模板，`--engine bing` 用 playwright 做只读演示采集（带超时 / UA，不绕过反爬）。接入：`make_draft.py --teardown-provider "..." --teardown-provider-out real.json`；`teardown_fast.py` 校验 shots≥3，不合规 / 超时 / 失败一律降级示例。
- **智能拆解选源**：`scripts/teardown_fast.py` 按 离线 > `--in`（真实输入）> `--provider`（采集命令，`--timeout` 超时）> 示例 决定输入，再调 `viral_teardown.py` 分析；`make_draft.py` 默认走它（`--teardown-input` / `--teardown-provider` / `--teardown-timeout` / `--offline` 可控制）。**真实采集由 Agent 用宿主浏览器完成**（`viral_teardown.py` 本身不联网），脚本层只做编排与降级。
- **横竖屏一键双出**：`make_draft.py --both` 用同一 timeline / brief 分别 init 到 `<proj>-vertical` / `<proj>-landscape` 跑完整草稿链（各自 profile 的 autotime 标题/rail 限长 + 门禁 + 封面），输出两条 `final_draft.mp4` 并打印各自耗时。实测 20.77s 项目双出 **37.7s**，两画幅各 **0 违规**（`autotime` 的 rail 限长按 profile 宽度，兼容横屏）。
- **草稿门禁与封面**：`qa_layout.py --draft`（`--max-samples` 默认降到 8 + 关 `.orb` / `#grain` / `#vig` / `#sheen` / `#flash`；因 `auditLayout()` 用 `getBoundingClientRect`，**不缩放视口**以免坐标等比变化破坏与 profile 阈值的可比性，判定与精渲染同口径）；`make_cover.py --draft`（`--draft-scale 0.5`，`#cv` 等比 `transform:scale()`，输出 `out/cover_draft.png`）。`make_draft.py` 默认在链末跑这两步（`--no-draft-qa` 可关），门禁违规时链路返回非 0。
- **产物**：`brief.json`、`teardown.json/.md`、`index.html`/`timeline.*`/`captions.*`/`direction.*`、`audio/sfx_mix.wav`、`frames_draft/`、`out/final_draft.mp4`。精渲染的 `frames/` 与 `out/final.mp4` 不受影响。

- **`render_frames.py --draft`**：`--draft-fps`（默认 10）、`--draft-quality`（默认 50）、`--draft-scale`（默认 0.4，缩小舞台视口以少渲染像素）、`--workers`（draft 默认 16，实测 8 即饱和）。输出 `frames_draft/d_*.jpg`。
- **`assemble_video.py --draft`**：读 `frames_draft/`，`--draft-fps`（默认 12，需与渲染一致）、`--draft-crf`（默认 28）、`--draft-preset`（默认 veryfast），坏帧阈值放宽到 800 bytes，输出 `out/final_draft.mp4`。
- **提速原理**：软件渲染下每帧开销主要来自 1080×1920 的多层 `blur(70px)` / `mix-blend-mode` / feTurbulence 颗粒。draft 注入 CSS 关闭 `.orb` 滤镜与 `#grain/#vig/#sheen/#flash`，并把舞台按 `--draft-scale` 整体 `transform:scale()` 缩小（`--u` 由 profile 尺寸计算，与视口无关，布局不变）。
- **实测**：① 23.35s / 701 帧精渲染项目：`render_frames` 53s + `assemble_video` 6.8s ≈ 60s；draft（fps10 / scale0.4）约 14s + 1.8s ≈ 16s，约 **3.5-4x**。② 一句话需求（`--topic`，模板 12s 片）**从需求到草稿成片 16.0s**（含 `init_project` + 示例拆解 + 全链路）。更激进（fps12 / scale0.35）渲染可到 6-7s。**物理上限由逐帧截图决定，无法达到 100x**；要更快只能缩更低分辨率 / 更低帧率，代价是预览粗糙。
- **边界**：draft 画面**不能**用于定稿、发布或画质判断；`--draft-scale` 非 1 时输出分辨率等比降低，需 `--draft-scale 1.0` 才与精渲染同尺寸。

## 4.4 一键定稿（草稿确认后，精渲染全链路）

草稿确认后一条命令出成片：

```powershell
& $py "$S\finalize.py" --project <proj>            # 默认含门禁
& $py "$S\finalize.py" --project <proj> --skip-qa  # 跳过门禁
& $py "$S\finalize.py" --project <proj> --skip-cover
```

- **步骤**：`qa_layout`（全采样门禁）→ `render_frames`（默认 30fps / 高质量 / 6 workers）→ `assemble_video --audio narration.wav --sfx sfx_mix.wav` → `qa_final` → `make_cover`。
- **输出**：`out/final.mp4`、`out/cover.png`；标题 / 副标题缺省读项目 `brief.json` 的 `topic` / `goal`（`--title` / `--sub` 可覆盖）。
- **门禁**：`qa_layout` 或 `qa_final` FAIL 时 `finalize.py` 返回非 0（`--skip-qa` 可关门禁）。
- **实测**：20.77s 竖屏项目，定稿链路约 114-125s（精渲染为大头），`fails=none`，产出 `final.mp4` + `cover.png`（1080×1920）。
- **横竖屏双出定稿**：`finalize.py --both` 对 `<proj>-vertical` / `<proj>-landscape` 分别跑上述全链路，输出各自 `out/final.mp4` + `out/cover.png` 并打印耗时；实测 20.77s 项目双出 **113s**（竖屏 48.9s / 横屏 64.0s），四件产物齐全、门禁全 PASS。
- **一句话 → 双画幅定稿**：`make_draft.py --both --final` 串起「双出草稿（各过 draft 门禁）→ `finalize.py --both`（各过全采样门禁 + qa_final + 封面）」，打印草稿 / 定稿 / 总耗时与 4 件产物路径；实测 20.77s 项目全流程 **264.7s**（草稿 37.0s + 定稿 227.6s），`fails=none`。
- **精渲染 workers 实测**（624 帧 1080×1920@30）：4 workers ≈85-100s 最优，6 ≈100-115s，10-12 ≈115-125s（重帧下并发竞争反而更慢）。故非 draft 默认 workers 由 6 改为 **4**；draft 帧轻（低分辨率 / 去滤镜），仍用 16（8-16 已饱和）。结论：提高并发无收益，**精渲染 60s 内不可达**。

## 5. 脚本参数速查

```powershell
$py = "E:\Python314\python.exe"   # 任意带 playwright/Pillow 的 Python 3
$S  = "<skill目录>\scripts"
$env:PYTHONIOENCODING = "utf-8"

& $py "$S\viral_teardown.py" --example --out teardown.json --md teardown.md
& $py "$S\viral_teardown.py" --in teardown_input.json --out teardown.json --md teardown.md
& $py "$S\init_project.py" --path D:\work\v --profile douyin-vertical --brief brief.json --teardown teardown.json [--scene-template data-card] [--brand-kit ocean]
& $py "$S\build_captions.py" --timeline proj\timeline.json --profile proj\profile.json --out proj\captions.json --srt proj\captions.srt
& $py "$S\plan_direction.py" --project proj --brief brief.json --teardown teardown.json [--category tech] [--hook-strategies assets\hook-strategies.json]
& $py "$S\plan_direction.py" --print-hook-strategies [--hook-strategies assets\hook-strategies.json] [--json] [--compare-default]  # v2.6-v2.10 只读诊断：文本或同源 JSON，可附默认差异；示例覆写配置见 assets\hook-strategies.custom.example.json
& $py "$S\build_sfx.py" --project proj [--gain-offset -2]
& $py "$S\build_mix.py" --list-bgm  # v2.18 只读列出 5 首可选 BGM
& $py "$S\build_mix.py" --project proj [--audio proj\audio\narration.wav] [--sfx proj\audio\sfx_mix.wav] [--bgm warm-lofi|none] [--bgm-gain -22] [--duck-db -9|--no-duck] [--lufs -16|-14] [--true-peak -1.0] [--out proj\audio\mix.wav]
& $py "$S\voice_emotion.py" --list-presets [--json]  # v2.22 5 类情感预置只读列表
& $py "$S\voice_emotion.py" --timeline proj\timeline.json --out proj\narration_spec.json --md proj\narration_spec.md [--preset auto|id|中文名] [--gap-ms N] [--lead-in-ms 250] [--tail-ms 550]  # v2.22 逐句规格
& $py "$S\build_voice.py" --project proj --emotion-spec proj\narration_spec.json [--clips-dir audio\voice_clips] [--out proj\audio\narration.wav] [--report proj\audio\voice_report.json] [--gap-ms N] [--lead-in-ms N] [--tail-ms N]  # v2.22 显式可选装配
& $py "$S\voice_emotion.py" --check --audio proj\audio\narration.wav --timeline proj\timeline.json [--spec proj\narration_spec.json] [--out acoustic_report.json] [--md acoustic_report.md] [--compare baseline.json] [--json]  # v2.22 声学自检
& $py "$S\qa_layout.py" --project proj --shots-dir proj\preview
& $py "$S\render_frames.py" --project proj --workers 6 [--start 0 --end 900 --resume] [--quality 90]
& $py "$S\assemble_video.py" --project proj --audio proj\audio\narration.wav --sfx proj\audio\sfx_mix.wav --out proj\out\final.mp4 [--crf 18]
& $py "$S\brand_kits.py" --check [--json]  # v2.19 只读静态检查 5 套品牌对比度/字幕可读性（5/5 PASS 退出 0）
& $py "$S\qa_final.py" --project proj --video proj\out\final.mp4 [--allow-black-start] [--mix-report [mix_report路径]]  # v2.19 可选混音报告校验；不传时与 v2.18 一致
& $py "$S\make_cover.py" --project proj --title "主标题" --sub "副标题" --kicker "产品 / 栏目名" --foot "完整演示 03:31" --shot proj\out\win_shot.jpg --out proj\out\cover.png
& $py "$S\selftest.py" [--json] [--skip-browser] [--list] [--group <captions|hooks|build|safe>] [--filter <关键词>]  # v2.22 回归自测（字幕/边界/钩子多候选与配置策略/只读诊断与 JSON/默认差异对比/示例覆写配置/弱钩子示例对照/CLI 端到端对照/构建/分组与关键词参数/筛选边界/筛选组合与错误口径/v2.18 场景模板/品牌套件/BGM 混音/v2.19 文案槽位/品牌可读性/qa_final 混音报告/v2.22 情感预设/旁白规格/可选装配/声学自检对照/安全区，全量 95 项：62 字幕 + 16 钩子 + 15 构建/参数 + 2 安全区；93 项离线 + 2 项安全区；原 v2.20 92 项零回归；--list 只列名称/分组且不执行不写文件，--group 只跑指定分组，--filter 按名称子串筛选且大小写不敏感、空/纯空白等同不传、与 --group 取交集，0 匹配执行退出 1、--list 退出 0，非法分组退出 2）
& $py "$S\install_hosts.py" [--json --strict]     # 同步到全部 AI 宿主
```

- 环境变量：`BROWSER_PATH`/`EDGE_PATH`（默认自动找 Edge/Chrome）、`FFMPEG_PATH` / `FFPROBE_PATH`（默认 PATH 或 WinGet 安装目录）。
- 渲染速度参考：1080×1920 约 9–15 fps（6 进程）；28s 竖屏约 1.5 分钟，210s 竖屏约 8–11 分钟。可 `--start/--end` 分块，`--resume` 跳过已有帧（只补缺帧，不覆盖旧帧）。
- 无音轨合成会得到静音 MP4，`qa_final.py` 给出 `no_audio_track` 警告（演示片/供用户自己加 BGM 时正常）；只有音效轨时也是正常音轨，但响度会低于 -16 LUFS 触发 warning。
- 首帧亮度 < 3 会被判 `first_frame_too_dark`：模板首帧标题即淡入可见；若确需黑场开场，显式加 `--allow-black-start`。
- 音效轨 `sfx_mix.wav` 是完整时长的立体声 PCM（44.1kHz/16-bit），峰值保护在 -1 dBFS 内；单独重做音效只需重跑 `build_sfx.py` + `assemble_video.py`（约几秒），不用重渲画面。

## 6. 常见坑

- **file:// 不能 fetch JSON**：所以 profile/timeline/captions 都由 `init_project.py` 生成 `window.*` 的 `.js` 再 `<script>` 引入。
- **CSS 过渡与随机数会破坏逐帧确定性**：只允许 `setTime(t)` 里按时间算位置/透明度；不要用 CSS `transition/animation`、`Math.random()`、当前时钟。
- **字幕被挡**：八成是字幕没放安全区或内容区压到了字幕区。改 `zones` 而不是靠 `bottom` 硬猜；改完必须 `qa_layout.py` 通过并 `Read` 静帧目检。
- **横屏不能等比放大竖屏版式**：横屏是“左舞台 + 右标注 + 底部整行字幕带”的另一套 zone，共用同一份 `timeline.json`。
- **Web 字体/缺字**：用系统自带 `Microsoft YaHei / PingFang SC`，数字字母用 `Segoe UI`；中文引号「」和生僻字先渲染验证。
- **渲染残留**：改 JS/CSS 后旧 `frames/` 不会自动更新；要么删掉重渲，要么只 `--resume` 补缺口。合成前 `assemble_video.py` 会检查连续性。
- **联系表必须真看一眼**：`qa_final.py` 输出 `qa/contact_sheet.jpg`，用 Read 打开目检字幕位置、是否压字/溢出/黑帧、运镜是否露边，再交付。
- **新模板的确定性**：运镜/转场/扫光/闪白/颗粒/字幕动画全部在 `setTime(t)` 里算；不要往 `style.css` 加 `transition/animation`，也不要引入 `Math.random()`/`Date.now()`，否则逐帧渲染会抖动、不可复现。
- **忘记重跑导演**：改过 `timeline.json`（cue 时间/文案/rail）后不跑 `plan_direction.py`，画面运镜/音效还是旧的拍点；改完必须 `build_captions → plan_direction → build_sfx` 三条一起重跑。
- **v2.4/v2.5/v2.6/v2.7/v2.8/v2.9/v2.10/v2.11 钩子多候选与策略配置**：`plan_direction.py` 会生成多条改写候选并按规则分择优，v2.4 起按 `category`（类目）与 `hook_type`（钩子类型）追加候选尾词/改写基底与提示；v2.5 起这些策略表优先读取 `assets/hook-strategies.json`（支持 `--hook-strategies` 或 `DOUYIN_HOOK_STRATEGIES_PATH` 覆写、按类目/类型部分覆写）；v2.6 起 `--print-hook-strategies` 可只读诊断当前生效来源（`default` / `explicit` / `env` / `fallback_builtin`）、实际覆写项、四张表与各类目/类型数量及告警，不依赖 `--project`、不写任何文件；v2.7 起支持 `--print-hook-strategies --json` 输出同源机器可读诊断（含 `source/source_label/origin/path/loaded/fallback_reason/overrides/override_keys/counts/category_counts/type_counts/warnings` 与四张生效策略表 `strategies`），`sort_keys` 固定字段顺序、重复运行逐字节一致，不传 `--json` 时文本诊断逐字节不变；v2.8 起支持 `--compare-default` 只读输出与内置默认的逐键差异摘要（`added / changed / missing` 键与四张表差异条数），配 `--json` 时新增 `diff_vs_default` 字段，不传该参数时文本与 JSON 15 键零变化；v2.9 起提供 `assets/hook-strategies.custom.example.json` 部分覆写示例（零告警加载，`--compare-default` 准确列出 3 项 changed），真实文本/JSON 输出示例见 `references/viral-teardown.md` v2.9 节；v2.10 起 `references/viral-teardown.md` 增补同一 tech 弱钩子在默认与示例覆写配置下的 `plan_hook` / `to_md` 真实输出对照（相同字段如实列出；示例尾词 `3步搞定你的踩坑` 进入候选，`rewrite_best` 由 79/+29 变为 80/+30，提示切换为示例文案），`selftest.py` 增对照回归锁定实际差异与共同项、键集合/阈值不变、确定可复现；v2.11 起补 `plan_direction.py --project` 临时项目夹具 CLI 端到端对照回归（`direction.json` 的 `hook` 与 `plan_hook` API 一致、`direction.md` 与 `to_md` API 逐字节一致、除 `hook` 外字段一致、重复运行确定、空 cwd 不落额外文件），真实用法见 `references/viral-teardown.md` v2.11 节；v2.12 起 `selftest.py` 支持 `--list [--json]` 与 `--group <captions|hooks|build|safe>`（`--list` 只读输出检查项名称/分组、不执行、不初始化项目、不写文件；`--group` 只跑对应分组，非法分组 argparse 退出 2；默认不传仍全量），v2.13 清单扩到 71 项，v2.14 新增 `--filter <关键词>` 名称子串筛选（大小写不敏感，可与 `--list`/`--group`/`--json`/`--skip-browser` 组合，`--group` 与 `--filter` 取交集；`--list --filter` 只列匹配项且不执行不写文件；执行只跑匹配项；0 匹配执行退出 1 并给出 detail、`--list` 退出 0；不传仍全量 76 项 = captions 54 / hooks 16 / build 4 / safe 2），v2.15 补 `--filter` 边界回归（空/纯空白等同不传、`cLi` 混合大小写、`--group build --filter 基础构建` 2 项、`--group safe --filter 门禁`/纯空白 2 项 SKIP、空 cwd 不落文件）并扩到全量 81 项（captions 58 / hooks 16 / build 5 / safe 2；79 项离线 + 2 项安全区），v2.16 再补 `--filter` 组合与错误口径回归（`--group captions --filter 括号` 交集 7 项全 PASS、0 匹配 `--list` 退出 0 零输出与 `--list --json` `total=0/checks=[]`、0 匹配执行退出 1 `ok=false failed=1`、`--group bogus` 退出 2、空 cwd 不落文件）并扩到全量 86 项（captions 62 / hooks 16 / build 6 / safe 2；84 项离线 + 2 项安全区），4 项新字幕边界样例、`--filter` 实测命令与分组速查表见 `references/viral-teardown.md` v2.16 节；`plan_direction.py` 本身与默认/示例策略配置未改，默认诊断/`plan`/`to_md` 零变化；`load_hook_strategies` 对非法字段类型、未知类目/类型键、未知配置节给出明确告警（stderr 与 `warnings_out`）并忽略，合法项继续生效；文件缺失/JSON 损坏/顶层非对象回退内置默认。默认行为与 v2.5 逐字节一致，只写入 `direction.json/.md` 的建议字段，不会自动改 `timeline.json` 或旁白；要采用改写需人工改文案并重跑全链路。`hook` / `score_detail` / `rewrite_best` 的 JSON 键集合与评分阈值保持不变；强钩子仍保持 `tips=[]`、`rewrite_best=None`。
- **v2.4/v2.5/v2.6/v2.7/v2.8/v2.9/v2.10/v2.11/v2.12/v2.13/v2.14/v2.15/v2.16 字幕数字与边界回归**：`build_captions.py` 不把数字内部 `. , :` 当子句断点（如 `6.5 折`、`1,299 元`、`12:30`），句末标点后的闭合引号/括号/省略号黏在同一子句；`selftest.py` 的横竖屏边界样例覆盖多语速、长数字、英文缩写、混合引号、尾页合并、中英混排长句多标点、全半角括号、连续数字与单位、超短尾页合并、安全区上下留白超短尾页、数字配全角标点、英文专有名词长句、连续问号感叹号、超长英文缩写链、货币符号与价格区间、引号套引号长句、平台底部 UI 遮挡边缘超短尾页合并、中英混排货币区间、无空格超长英文链、嵌套括号与引号、尾部单字超短尾页合并、中英混排小数与单位、连续全角逗号顿号、超长千分位数字配货币符号、尾部两字超短尾页合并、连续问号感叹号混合、中英混排百分号区间、带小数的货币价格区间、尾部三字超短尾页合并、连续半角括号嵌套、中英混排时间与单位、带引号的货币区间、尾部四字超短尾页合并、中文书名号与引号嵌套、负温度与温差单位、半角括号嵌套混排、尾部五字超短尾页合并、书名号与省略号收尾、负百分号区间、全角括号与英文缩写混排、尾部六字超短尾页合并、书名号与问号感叹号收尾、负千分位金额区间、中英混排百分号与半角括号、尾部七字超短尾页合并、长英文书名号收尾、连续全角括号混排、带负号百分比区间、尾部八字超短尾页合并等，全量 86 项（84 项离线 + 2 项横竖屏安全区门禁；v2.12 新增分组参数回归 1 项，v2.14 新增关键词筛选回归 1 项，v2.15 新增筛选边界回归 1 项，v2.16 新增筛选组合与错误口径回归 1 项；v2.17 收口封板未改脚本与资产；v2.18 回归扩到 89 项 = 上述 86 项 + 3 项成片质感包构建回归，87 项离线 + 2 项安全区；v2.19 回归扩到 92 项 = 上述 89 项 + 3 项（文案槽位/品牌可读性/qa_final 混音报告），90 项离线 + 2 项安全区，原 89 项零回归）。
- **v2.18 成片质感包（可选，不改默认）**：场景模板只在 `--scene-template` 或 `brief.scene_template` 显式选择时替换 `.demo` 并注入 `scene.css`/`scene.js`；品牌套件只在 `--brand-kit` 或 `brief.brand_kit` 时生成 `brand.css` 并在 `direction.json` 增加可选 `brand` 字段；默认 starter 三文件与默认 `direction.json` 键集合保持不变。`build_mix.py` 的 `--bgm`/`--lufs`/`--true-peak` 为可选混音，默认出片仍用 `narration.wav` + `sfx_mix.wav`，`assemble_video.py` 未改。场景模板运行时禁用随机数与 CSS 动画；混音报告 `pass=false`（响度或 true-peak 超限）时先调低 BGM/旁白增益或重混，不要放宽阈值。
- **v2.19 质感包内容槽位与可读性门禁（可选，不改默认）**：`brief.scene_template_values` 只作用于显式选择的场景模板（不传/空对象沿用示例文案，模板默认 HTML 与 v2.18 逐字节一致）；`scene_templates.py` 的 `resolve_template_values()` 合并语义槽位与模板 id 直写字段并返回中文告警；`brand_kits.py --check [--json]` 静态检查 5 套对比度/字幕可读性全 PASS 且不改 `brand.css` 输出与配色；`qa_final.py --mix-report [PATH]` 只在显式传参时校验混音报告（`loudness.pass`、true-peak 硬上限、duration/out_duration ±0.2s），不传时不读报告、不加字段。`assemble_video.py`、`build_sfx.py`、默认出片链路与 `assets/starter/` 未改。
- **v2.22 情感旁白（可选，不改默认）**：`voice_emotion.py` 只读生成 `narration_spec.json/.md` 或做 `--check` 声学自检，不调用 TTS、不联网、不改 timeline/音频；`build_voice.py` 必须显式 `--emotion-spec`，按真实 clip 时长改写 `timeline.json/timeline.js`，装配后要重跑字幕/导演/音效/门禁/渲染/合成；clips 由外部合成，不从 `voice_pack` 自动取音，不写死密钥，不发布、不登录平台。`init_project.py`、`build_sfx.py`、`build_mix.py`、`assemble_video.py`、`make_cover.py` 与默认 starter 均未改动。
- **旧项目升级**：老项目（v1/v2/v3 等自带 app.js，没有 `#cam/direction.js`）不受影响，继续按老流程渲染；只有用 `init_project.py` 新建的模板项目才吃自动导演。
- **跨宿主路径**：脚本只依赖自身相对路径；换宿主/换机器后用 `install_hosts.py` 重新同步，再用 `python <skill>/scripts/<x>.py` 调起；Windows 之外把 `.exe` 路径/`$py` 换成 `python3` 即可。