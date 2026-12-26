# 联网调研：同类工具与 Agent Skill 是怎么做短视频的

调研时间：2026-12-24。结论用于确定 `douyin-video-studio` 的设计取舍。

> **v2.19 质感包内容槽位与可读性门禁落地（2026-12-24）**：对照同类工具的“模板文案参数化/品牌对比度校验/成片混音验收”能力，本版在不改默认输出的前提下补齐三项：`brief.scene_template_values` 8 套场景模板语义槽位与模板 id 直写（`scene_templates.py`，缺省沿用示例文案）、5 套品牌套件 8 组 WCAG 对比度 + 字幕字重/阴影静态检查（`brand_kits.py --check [--json]`，默认 `brand.css` 逐字节不变）、`qa_final.py --mix-report [PATH]` 可选混音报告校验（响度/true-peak 硬上限/时长 ±0.2s，不传时与 v2.18 一致）。回归 92 项（62 字幕 + 16 钩子 + 12 构建/参数 + 2 安全区；90 项离线 + 2 项安全区），原 v2.18 89 项零回归。

> **v2.18 成片质感包落地（2026-12-24）**：对照同类工具的“模板族/品牌风格/自动配乐与响度归一化”能力，本版在保持默认无 BGM、默认 starter 逐字节不变的前提下补齐三项可选能力：8 套场景模板（`assets/scene-templates.json` + `scene-templates.css` + `scene-runtime.js`）、5 套品牌套件（`assets/brand-kits.json`）、5 首纯标准库确定性 BGM 与旁白 ducking / -14 或 -16 LUFS / true-peak 门禁（`assets/bgm-library.json` + `bgm_lib.py` + `build_mix.py`）。原 v2.16 收口版 86 项零回归。

## 1. 主流工具：平台预设 + 版式族，而不是“一把梭缩放”

- **AutoClip**（开源，长视频自动切片）：按目标平台的画幅/时长规则筛选片段；抖音、小红书默认竖版，B 站长视频走横版；本地渲染并导出封面与文案包。
- **OpenShorts**（开源）：支持长视频转 9:16 / 1:1 / 4:5 / 16:9，按场景选 TRACK / GENERAL / SPLIT / SCREENCAST；双人对话时把字幕放在拼接缝处，避免挡住任何一方。
- **MoneyPrinterTurbo**：内置 9:16 1080×1920、16:9 1920×1080、1:1 等比例；字幕位置支持预设和自定义百分比 `custom_position`，按画面比例定位。

**采纳**：`assets/platform-profiles.json` 用命名预设描述画幅、遮挡区、内容分区、字号；横竖屏各有一套布局，不靠缩放。

## 2. 竖屏平台 UI 遮挡是硬约束

多方安全区参考（1080×1920）：
- TikTok/Reels/Shorts 三者合集：x 120–780、y 288–1248。
- 单平台：TikTok 顶 240 / 底 660 / 右 300；Reels 顶 270 / 底 670 / 左右 65；Shorts 顶 288 / 底 672 / 左 48 / 右 192。
- TikTok 模板量测：顶 198 / 底 528 / 右 185；WaveSpeed：顶 14%（269）/ 底 25%（480）/ 左 6%（65）/ 右 16%（173）。
- 字幕经验值：字号约画面高度 1/30–1/22（1080×1920 约 64–88px）；字幕块高 ≤ 画面 1/6；单条 1–7s；中文 ≤ 9 字/秒、单行 ≤ 18 字；要在真机全屏复核。

**采纳**：`douyin-vertical` 预留上 180 / 下 480 / 左 60 / 右 120；专属字幕带放在 y 1246–1420（位于安全区底部、遮挡带上方），字号 64px、最多 2 行、每行 12 汉字当量。`douyin-landscape` 预留上 60 / 下 150 / 左 70 / 右 160，字幕带放在舞台与标注下方 y 802–930。

## 3. 程序化视频 / Agent Skill 的工程做法

- **Remotion captions kit**：提供 `safeArea: tiktok | reels | shorts | all` 与分数化 `edgeOffset / paddingX`，把安全区做成参数。
- **Remotion “一场景三尺寸”**：强调 16:9 / 9:16 / 1:1 分别布局而非裁剪缩放；用 `u = min(w,h)/1080` 做尺寸单位，竖屏限制 top 10% / bottom 20% / right 15%；横竖版分别检查安全区。
- **Kadenzo（Claude Code 做视频）**：检查区顶 200 / 底 280 / 右 160（右列 y 820–1640），字号 ≥ 24px。
- **词级/句级时间戳对齐**：用真实 SRT 或词级时间戳驱动整条时间轴；字幕按“页”切分，每页限制词数/时长/行数。
- **渲染前 contact sheet / 静帧目检**：Motion Video skill 把“渲染前出 contact sheet、逐帧看碰撞/溢出/遮挡”设为硬门禁；ffmpeg clip-editor skill 要求导出后抽中帧 PNG 看一眼再汇报；另有分块可恢复渲染的实践。

**采纳**：
1. 一个 `timeline.json` 驱动画面、字幕页、SRT，同一时间源；
2. 字幕分页由 `build_captions.py` 完成（`[[高亮]]` 保真、按字宽折行、标点不放行首、按字符权重分时）；
3. `qa_layout.py` 在渲染前抽样 `window.auditLayout()`，检查内容越安全区、内容压字幕带、字幕出带/超行/超宽/字号过小、文本溢出，违规直接非零退出；
4. `?debug=1` 叠加平台遮挡区/安全区/分区/字幕带虚线框，配 `qa_layout.py --shots-dir` 与 `qa_final.py` 的 12 格联系表做人工目检；
5. 逐帧渲染分块 + `--resume` 可恢复，先过门禁再渲染。

## 4. 与旧版 v2 的差异

| 问题（v2） | 现方案 |
|---|---|
| 字幕 `bottom:104px`、46px、单条可到 3 行，落入竖屏底部遮挡带 | 专属字幕带在安全区内 y 1246–1420；64px，≤2 行，≤12 字/行 |
| 标注栏宽 1030 越过右侧按钮列 | 标注区 x 70–950，安全区右界 960；右 120 留空 |
| 只有 9:16 一套坐标写死 | `platform-profiles.json` 驱动，同一 timeline 可分别 init 竖屏/横屏项目 |
| 首帧全黑（fade-in） | 模板首帧即有可见标题/舞台；`qa_final.py` 默认拦截首帧亮度 < 3 |
| 无自动布局验收，靠抽帧肉眼查 | `qa_layout.py` 渲染前硬门禁 + `qa_final.py` 成片门禁 |
| 流程散在一次性脚本里 | Skill：模板 + 7 个脚本 + 3 份 reference，一条命令链可复现 |

## 5. 参考链接

- AutoClip：https://feinterview.poetries.top/ai-monitor/news/zhouxiaoka-autoclip ；https://blog.csdn.net/qq1360400/article/details/171289629 ；https://github.com/zhouxiaoka/autoclip
- OpenShorts：https://www.trackmcp.com/tool/mutonby--openshorts ；https://nuowa.net/3022 ；https://openshorts.io/
- MoneyPrinterTurbo：https://github.de/harry0703/MoneyPrinterTurbo ；https://l.wales/posts/moneyprinterturbo-一站式-ai-短视频生成工具-1787626258296 ；https://instagit.com/harry0703/MoneyPrinterTurbo/moneyprinterturbo-video-customization/
- 安全区：https://www.npmjs.com/package/vertical-safe-zones ；https://shotstack.io/learn/vertical-video-safe-zones/ ；https://wavespeed.ai/zh-CN/free-tools/vertical-safe-zone-checker ；https://smilesub.cn/blog/douyin-subtitle-guide ；https://rightblogger.com/blog/tiktok-safe-zone-template ；https://reelcaption.cc/tools/safe-zone-checker
- Remotion / Claude 工作流：https://www.npmjs.com/package/remotion-captions-kit ；https://dev.to/kael_studioph/one-remotion-scene-three-sizes-169-916-and-11-without-cropping-27cd ；https://blog.51cto.com/MageByte/15156934 ；https://kadenzo.app/blog/make-videos-with-claude-code ；https://www.inskillclaude.com/es/articles/ai-reels-claude-code-mastery/05-remotion-reels-with-agent-skills
- Agent Skill 实践：https://www.skillsdirectory.com/skills/kaid0x-motion-video ；https://siri2moon.com/posts/build-claude-code-skill-remotion-video-editor ；https://taku.ai/blog/claude-video-skills ；http://raw.githubusercontent.com/kajisho5/ffmpeg-skill/HEAD/examples/README.md ；https://getclaudeskills.com/skills/pr-walkthrough-video-tldraw

## 6. v2.21–v2.22 情感旁白落地笔记（内部实测）

- **问题不是“有没有语音”，而是“有没有起伏”**：Windows 系统占位 TTS（Huihui/Kangkang）逐句平铺直读，作为质感样片旁白不合格；v2.21 改用外部中文情感配音逐句合成后，两方向样片的 F0 标准差分别较占位版提高约 55.8% / 26.1%，句间停顿从约 0.38s 提升到约 0.52s，试听与机检均通过。
- **可复用的工程做法**：先把“情绪”拆成 5 类可执行预设（疑问钩子/痛点压低/数据笃定/转折轻快/温暖收尾），每类只给 `rate/pitch_st/volume_db/pause_after_ms/intra_pause_ms` 五个参数；用 `voice_emotion.py` 从 timeline 自动生成逐句规格；外部合成 `<id>.wav` 后用 `build_voice.py` 裁首尾静音、按增益混音并按真实片长回写 timeline。
- **可验证的声学口径**：不要用“听起来有感情”自证，改用可复算指标：YIN F0 标准差/半音标准差、5–95% 音域、去标点语速、句内 ≥0.14s 停顿、句间停顿、有效帧 RMS 动态；用 `--compare` 对照参考摘要并输出 `emotion_gate`（F0 标准差与句间停顿同时更高才 PASS）。指标只证明起伏与节奏变化，最终仍要人工试听与联系表目检。
- **边界**：Skill 本体不集成登录型 TTS 接口、不写死密钥、不读取或改动 `voice_pack`；v2.22 只沉淀规格生成、可选装配与声学自检，默认 starter/诊断/`plan`/`to_md` 与 v2.20 逐字节一致，不重出 v6.1、不发布、不登录平台。