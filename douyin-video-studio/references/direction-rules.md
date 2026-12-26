# 自动导演规则：黄金三秒 / 影视级运镜 / 转场 / 音效（全自动，确定性）

> 由 `scripts/plan_direction.py` 生成 `direction.json / direction.js / direction.md`；`assets/starter/app.js` 在 `window.setTime(t)` 里按 `direction` 计算变换（无 CSS 动画、无随机数）；`scripts/build_sfx.py` 按 `direction.sfx` 合成音效轨。**同一份输入永远得到同一份输出**，可复现、可逐帧渲染。
>
> v2.19 补充：默认 `direction.json` / `to_md` 与 v2.18/v2.17 逐字节一致；`brief.scene_template_values` 只影响场景模板渲染，不进入导演算法与 `direction` 输出；`brand_kits.py --check [--json]` 只读检查 5 套品牌对比度与字幕可读性（不改 `brand.css` 输出与配色）；`qa_final.py --mix-report [PATH]` 为可选混音报告校验，不传给时 `qa_final.json` 与 v2.18 一致；当前回归 92 项（62 字幕 + 16 钩子 + 12 构建/参数 + 2 安全区；90 项离线 + 2 项安全区）。

> v2.18 成片质感包补充：默认 `direction.json` / `to_md` 与 v2.17 逐字节一致；仅在 `brief.brand_kit` 或 `init_project.py --brand-kit` 显式选择品牌套件时，`direction.json` 增加可选 `brand` 字段（`id`/`name` 等）、`direction.md` 增加 `**品牌套件**：name（id）`。场景模板与可选 BGM 混音不改变导演算法、运镜/转场/音效规则与评分口径。

## 一、黄金三秒（0–3s 规则）

1. **时长**：钩子拍固定为 `0 – 3.0s`（timeline 第一句更长时会在 3.0s 处切成续拍）。
2. **四件套**：一句话里尽量同时有 ①点名「你/人群」②痛点或反常识/提问 ③具体数字 ④2–3s 内给回报（`先看3处 / 省了… / 一眼看清`）。
3. **类型**（自动识别，写入 `direction.hook.type`）：`pain_point` 痛点直击 / `contrarian` 反常识 / `result_first` 结果前置 / `question` 提问共鸣 / `number_list` 数字清单 / `identity_callout` 点名人群 / `benefit` 利益承诺。
4. **评分**（0–100，规则见 `scripts/viral_teardown.py::analyze_hook`）：钩子时长 ≤3.0s（25）+ 首结果 ≤3.2s（20）+ 文案力度（≤30：你/否定警示/数字/疑问/痛点词/利益词/≤18 字）+ 画面具体度（≤15）。`direction.hook.tips` 给出逐条改进建议（如“首句压到 18 字以内”“加入「你」”）。
5. **画面**：第一拍必须用 `hook_punch` 运镜（0.24s 内 1.16→1.02 冲击收束 + 轻震），配合 `impact`（或类目较克制时用 `pop`）+ 收尾前的 `riser`；首帧必须有内容（不能黑场）。

## 二、运镜语法（`assets/motion-presets.json`）

| 运镜 preset | 何时用（角色 role） | 画面效果 | 强度 k |
| --- | --- | --- | --- |
| `hook_punch` | hook 开场钩子 | 1.16→1.02 急收 + 轻震 0.22s | 固定类目强度×1.15 |
| `dolly_in` | demo / proof 演示推进 | 沿镜头轴 1→1.16 推到焦点锚点 | ×1.0 |
| `snap_zoom` | proof / reveal 数据·结论 | 0.3s 急推到 1.14 后缓漂 | ×1.05 |
| `push_in` | pain / info / ending | 缓推 1→1.08 + 微上移 | ×1.0 |
| `pull_out` | reveal / ending | 1.10→1 拉远揭示 | ×0.8（ending） |
| `pan_right` / `pan_left` | demo / info 浏览界面 | 1.07 倍裁切下横移 ±3% | ×1.0 |
| `tilt_up` | info / demo | 1.06 倍下自下而上摇 | ×1.0 |
| `orbit` | demo / reveal 产品美感 | 1.05→1.09 轻微旋转 ±0.8° | ×1.0 |
| `parallax` | demo / info 长句 | 窗口轻移 + 背景光斑反向（视差） | ×1.0 |
| `rack_focus` | pain / reveal 切题 | 0.22s 从 blur 7px→0 移焦入画 | ×1.0 |
| `float` / `breathe` | info / ending 留白 | 极慢漂浮 / 呼吸感缩放 | — |

- **选镜规则**：hook 用 `hook_punch`；demo/info 按类目 `camera_prefs` 轮流取且不与上一拍重复；proof 用 `snap_zoom`（连续则 `dolly_in`）；reveal 用 `pull_out`；ending 用 `pull_out`（连续则 `breathe`）；pain 用 `push_in`（连续则 `rack_focus`）。
- **焦点锚点 (fx,fy)**：默认 hook 居中 (0.5,0.5)；demo/info/proof 依次 0.50 / 0.42 / 0.58 轮换，proof 的 fy=0.48；可在 `timeline` 的 cue 上写 `"focus": [0.35, 0.55]` 覆盖。
- **缩放幅度** = `k × preset 基准`；`k = 类目 intensity × 角色系数`，限制在 0.55–1.5。`.cam` 层 `transform-origin` 即 (fx,fy)，缩放不会越界露黑边（模板窗口底色与画面一致）。
- **改法**：调 `assets/categories.json` 的 `intensity`（0.5 克制 – 1.4 强节奏）或 `camera_prefs` 顺序；单拍覆盖在 `timeline` 的 cue 上加 `"role"` / `"focus"` 重新跑 `plan_direction.py`。

## 三、转场语法（`assets/motion-presets.json` → transitions）

| 转场 | 时长 | 何时自动选用 |
| --- | --- | --- |
| `cut` | 0 | 第一拍；同场景连续句（不做作） |
| `zoom_punch` | 0.26s | hook → 下一拍；一般转折（1.10→1 + 透明度 0.55→1） |
| `whip_left` / `whip_right` | 0.30s | 同角色连续拍（demo→demo、info→info）左右交替，带 12px 运动模糊 |
| `flash` | 0.30s | 揭晓/标题类 `reveal` 拍；**10 秒内最多 1 次**，类目 intensity ≥0.85 才启用 |
| `blur_dissolve` | 0.38s | 进入 ending；pain ↔ demo/reveal 切题（16px→0 虚化溶入） |
| `push_up` | 0.32s | 类目允许时的常规切场（y+32px→0） |

- 每拍入场叠加在镜头上：`translate + scale + blur + opacity`；同时 `#win #sheen` 做 0.78s 扫光（`sin(πu)` 进出），`#flash` 做 0.55 峰值白闪。
- 转场永远服务节拍；不要为了炫技把 `flash` / `whip` 用在相邻两拍。

## 四、音效语法（`scripts/sfx_lib.py` → `build_sfx.py`）

| 音效 kind | 何时自动加（规则） | 默认增益 | 听感 |
| --- | --- | --- | --- |
| `whoosh` | 第 0.03s 开场；每次切场（zoom_punch / blur_dissolve / push_up） | -18 / -17 dB | 柔和风噪，左→右轻扫 |
| `whip` | 入场转场为 `whip_left` / `whip_right` | -15 dB | 更快更亮，声像跟方向（±0.28） |
| `impact` | hook 拍 t=0.10s（类目 intensity ≥0.8） | -14 dB | 低频冲击 + 噪声瞬态 |
| `riser` | hook 结束前 1.18s 起（hook ≥1.7s 时），收在切点 | -18 dB | 上扬噪声+音高，制造期待 |
| `pop` / `click` | 每条标注卡激活（`rail[i].t` 或均匀分布）；类目 `sfx.accent` 决定 | -18~-20 | 短促弹出 / 机械轻点 |
| `tick` | 字幕翻页（类目 `sfx.tick=true` 时） | -26 dB | 极轻高频点 |
| `ding` | 实证/揭示拍（或带数字的演示拍）出现 `[[高亮]]` 字幕 | -20 dB | 清亮铃音 |
| `chime` | 收尾拍（`min(total-2.3, 尾拍起点)`） | -16 dB | 三音铃和声 |
| `sparkle` | 收尾揭示（类目 intensity ≥0.9），chime 后 0.14s | -21 dB | 高频碎光 |

规则与上限：
- **最小间隔 0.30s**：冲突时保留优先级高者（impact 100 > chime 95 > riser 85 > whip 80 > whoosh 78 > ding 76 > pop 75 > click 74 > sparkle 50 > tick 20）。
- **密度上限**：`cap = round(类目 sfx.density_per_10s × 时长/10)`；有 teardown 时再取 `min(cap, round(同行密度×时长/10×1.2))`；超限按优先级丢弃。
- **增益保护**：单事件增益限制在 -30 ~ -10 dBFS（`brief.constraints.sfx_max_gain_db` 可再压低）；`build_sfx.py` 混合峰值超过 -1 dBFS 自动整体等比压回；整体偏移用 `--gain-offset -2` 或 `brief.constraints.sfx_gain_offset_db`。
- **关掉**：`brief.constraints.sfx=false` → `direction.sfx=[]`，`build_sfx.py` 输出静音轨（或直接不传 `--sfx` 给 `assemble_video.py`）。
- **不抢人声**：音效峰值约 -15 dBFS，旁白保持 -16 LUFS；`assemble_video.py --audio 旁白 --sfx audio/sfx_mix.wav` 用 `amix(normalize=0)` 叠加，不做 BGM（`bgm:false` 默认）。

## 五、类目风格包（`assets/categories.json`）

10 个类目（自动按关键词归类，可 `--category` 强制）：`general` 通用、`tech` 科技/数码/软件演示、`knowledge` 知识科普/教程、`food` 美食/餐饮探店、`beauty` 美妆/个护、`ecommerce` 电商带货/好物、`travel` 旅行/生活方式、`story` 剧情/情感、`finance` 财经/职场/商业、`education` 教育/亲子/母婴。

每个类目定义：`intensity`、`camera_prefs`、`transitions`、`sfx{open,transition,accent,accent_gain,tick,reveal,ending,density_per_10s}`、`hook_types`、`caption_anim`。新增类目只需在 JSON 里加一项 + `plan_direction.py` 的 `CAT_ORDER` 加 id。

## 六、`direction.json` 结构（app.js 消费的字段）

```json
{
  "category": "tech", "total": 28.0,
  "hook": {"t0": 0, "t1": 3.0, "type": "question", "score": 90, "tips": ["…"]},
  "beats": [{
    "id": "B1", "t0": 0.0, "t1": 3.0, "role": "hook", "cue_id": "N01", "text": "…",
    "camera": {"preset": "hook_punch", "k": 1.15, "fx": 0.5, "fy": 0.5},
    "transition_in": "cut", "transition_dur": 0.0,
    "caption_anim": "pop", "shake": 1.0, "accent": false
  }],
  "sfx": [{"t": 0.10, "kind": "impact", "gain": -14.0, "pan": 0.0}],
  "sfx_stats": {"count": 8, "by_kind": {"impact": 1}, "density_per_10s": 2.86, "cap": 8},
  "alignment": {"reference_title": "…", "formula_id": "pain-solution-proof", "pass": true, "checks": []}
}
```

- `app.js` 对 `DIRECTION` 做**无依赖容错**：没有 `direction.js` 时退化为原模板动效（不报错、门禁照过）。
- v2.18 可选 `brand` 字段：仅在显式品牌套件时出现（如 `"brand": {"id": "ocean", "name": "科技青蓝", ...}`），供 `direction.md` 与交付核对；不传品牌套件时该字段不存在，原有键集合与顺序不变。
- 改 `timeline`（cue 时间/文案/rail）后必须重跑 `plan_direction.py` 并 `build_sfx.py`；改 `direction.json` 手调时记得同步 `direction.js`（`write_js` 生成的 `window.DIRECTION = …`）。
- 改了 app.js/style.css 必须清 `frames/` 重渲染；只改音效轨不需要重渲画面，重跑 `build_sfx.py` + `assemble_video.py` 即可。v2.18 可选 BGM 混音用 `build_mix.py` 生成 `audio/mix.wav` 后再交给 `assemble_video.py --audio`，默认链路不变。

## 七、情感旁白韵律与可选装配（v2.22）

- **默认不启用**：没有显式调用 `voice_emotion.py` / `build_voice.py` 时，旁白、导演、音效、混音与 v2.20 完全一致。
- **5 类情感预设**（`assets/voice-emotion-presets.json`）：`question-hook` 疑问钩子（钩子：疑问、停顿，rate 0.96 / pitch +0.10st / volume -0.5dB / pause 480ms / 句内建议 300ms）、`pain-low` 痛点压低（痛点：压低、放慢，0.92 / -0.15st / -0.8dB / 500ms / 260ms）、`data-steady` 数据笃定（数据：笃定、重音，1.00 / +0.00st / +0.2dB / 480ms / 240ms）、`turn-bright` 转折轻快（转折：轻快推进，1.05 / +0.15st / +0.3dB / 460ms / 220ms）、`warm-close` 温暖收尾（收尾：放缓、收束，0.93 / -0.10st / -0.2dB / 540ms / 250ms）。`rate/pitch/volume` 是交给外部 TTS 的逐句导演目标，本 Skill 不直接调用 TTS。
- **预设选择顺序**：cue 显式 `emotion_preset`/`voice_preset` > CLI `--preset` > 问号/疑问词 → `question-hook` > 最后一句 → `warm-close` > 痛点词 → `pain-low` > 首句 → `question-hook` > 转折词 → `turn-bright` > 数据词 → `data-steady` > 收尾词 → `warm-close` > 中间句奇偶交替 `turn-bright`/`data-steady`。未知显式 cue 预设告警并回退自动；未知 `--preset` 报错退出 1。
- **留白规则**：`pause_after_ms` 是句后到下一句的空白，`intra_pause_ms` 是句内标点处建议停顿；`voice_emotion.py --gap-ms` 可把句后留白固定为同一值（`gap_policy=fixed_gap_ms`），开头/结尾留白默认 `lead_in_ms=250` / `tail_ms=550`。实际停顿与 F0/响度仍以合成后的波形为准，用 `voice_emotion.py --check` 实测，不把规划值当实测值。
- **与导演/音效对齐**：`build_voice.py` 会按 clips 真实时长改写 `timeline.json` 的 `cues[].start/end` 与 `total` 并同步 `timeline.js`；装配后必须重跑 `build_captions.py` → `plan_direction.py` → `build_sfx.py` → `qa_layout.py` → `render_frames.py` → `assemble_video.py`。否则运镜拍点、转场、音效和字幕还停在旧时间轴。
- **风格边界**：情感靠语速/音高/音量/停顿的逐句变化（如 F0 标准差与句间停顿高于平铺直读），不是靠喊叫或嘶吼；外部配音按用户指定音色或已授权音色合成，不读取或改动 `voice_pack`，不写死密钥，不登录平台、不发布。