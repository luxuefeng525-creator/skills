# 案例：ComfyUI 本地短剧生产环境 · 横屏宣传片

用 `douyin-video-studio` Skill 把 `E:\ComfyUI`（一套本地短剧生产环境）做成 16:9 宣传片，**全程用真实出片帧**，不生成画面、不自动配音。

## 效果

| 文件 | 说明 |
| --- | --- |
| `final.mp4` | 1920×1080 / 41.77s / 30fps / H.264 + AAC（含中文旁白 + 自动音效），17.0 MB |
| `cover.png` | 1920×1080 封面 |
| `contact_sheet.jpg` | 4 帧联系表（2 / 8.5 / 14 / 21s） |
| `frame_01_fasth3.jpg` | 路线 A：FastH3 双机样片 + 规格卡 |
| `frame_02_charswap.jpg` | 路线 B：Character Swap 三联对比 |
| `frame_03_steps.jpg` | 开工三步 + 环境表 |

## 素材来源（全部真实）

来自 `E:\ComfyUI`：

- `ComfyUI/output/fasth3_trim_sample5s_*.mp4` → 抽帧为 `assets/fast`（62 帧）与 `assets/dusk`（62 帧，首尾帧黄昏镜头）
- `ComfyUI/output/xmf_charswap_cmp*.png` → `assets/swap`（20 帧，GT / ref2va / 结果三联对比）
- `使用说明_短剧生产环境.md` → 提炼卖点与参数

环境事实：RTX 5060 8GB / 32GB 内存 / ComfyUI 0.46.0 便携版 / 模型约 79.46GB 全本地 / 实测 22 帧 ≈ 85 秒。

## 旁白（可选情感旁白链路，本案例已启用）

Skill 本体**不擅自 TTS**（尊重"用你已有音色/不自动配音"的铁律），但提供可选链路：用外部 TTS 合成逐句 clips，再由 `build_voice.py` 按真实时长回写时间轴。本案例用 `edge-tts`（`zh-CN-XiaoxiaoNeural`）合成 5 句，`voice_emotion.py` 按 5 类预设自动分配 `rate/pitch/volume/pause`，`build_voice.py --emotion-spec` 装配为 `audio/narration.wav`。

装配后 `timeline.total` 由 28s 变为 **41.77s**（按真实配音时长），需重跑字幕 → 导演 → 音效 → 门禁 → 渲染 → 合成。

## 时间轴结构（5 句）

| 句 | 时间 | 分镜 | 字幕 |
| --- | --- | --- | --- |
| N01 | 0.4–5.6s | segA 双机 + FastH3 规格 | 这是装在 E 盘的 ComfyUI 短剧生产环境：RTX 5060 8GB 显卡，模型全部本地化。 |
| N02 | 6.1–11.2s | segA（rail 高亮路线 A） | 路线 A FastH3 固定 8 步出片，768×1344 竖屏，带原生同步音频。 |
| N03 | 11.7–16.9s | segB 三联对比 | 路线 B 角色换装：GT、ref2va 与生成结果三联对比，8GB 显卡直接跑。 |
| N04 | 17.4–22.6s | segC 开工三步 + 环境表 | 开工三步：双击启动脚本，打开本地界面 127.0.0.1:8188，载入工作流。 |
| N05 | 23.1–27.6s | segC | 从提示词到带声成片，全程离线，8GB 显卡也能做短剧。 |

真实帧序列由 `promo.js` 注入（在 starter `app.js` 之上叠加，不改运镜 / 字幕 / 门禁）；分镜样式在 `promo.css`。

## 复现命令

```powershell
$S = "<skill 目录>\scripts"
# 1) 初始化横屏项目
& python "$S\init_project.py" --path <proj> --profile douyin-landscape --brief brief.json
# 2) 放入真实素材与 promo.css / promo.js，编辑 timeline.json
# 2.5) 可选旁白：edge-tts 合成逐句 clips 到 audio/voice_clips/，再装配
& python "$S\voice_emotion.py" --timeline <proj>\timeline.json --out <proj>\narration_spec.json
& python "$S\build_voice.py" --project <proj> --emotion-spec <proj>\narration_spec.json
# 3) 字幕 → 导演 → 音效（装配后必须按新时间轴重跑）
& python "$S\build_captions.py" --project <proj>
& python "$S\plan_direction.py" --project <proj> --brief brief.json --teardown teardown.json
& python "$S\build_sfx.py" --project <proj>
# 4) 门禁 → 渲染 → 合成 → 终检 → 封面
& python "$S\qa_layout.py" --project <proj>
& python "$S\render_frames.py" --project <proj>
& python "$S\assemble_video.py" --project <proj> --sfx <proj>\audio\sfx_mix.wav --out <proj>\out\final.mp4
& python "$S\qa_final.py" --project <proj> --video <proj>\out\final.mp4
& python "$S\make_cover.py" --project <proj>
```

也可一条龙：`python "$S\finalize.py" --project <proj>`。

## 质量门禁（实测）

- `qa_layout`：34 采样，**0 违规**（字幕在专属字幕带、不压画面、无溢出）
- `qa_final`：**PASS**
- 渲染：840 帧，无缺帧；合成 8.5s

## 这个案例体现了 Skill 的哪些能力

自动时间轴与字幕断行、自动导演（运镜 / 转场 / 音效计划）、平台安全区门禁、真实素材分镜注入、逐帧渲染与 H.264 合成、封面生成。默认无 BGM、无 CTA、不发布、不登录平台。
