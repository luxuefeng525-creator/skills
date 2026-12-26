# 爆款拆解 → 需求定位 → 对标制作（所有类目通用）

> 原则：**任何类目，先拆同行爆款，再定位用户需求，最后才动手做视频。** 拆解不是“看一眼觉得好看”，而是把钩子、镜头、节奏、音效、文案量化成数字，再用公式把节拍复用到自己的片上。

> 版本历史（v2.3–v2.19 的版本日志与真实输出样例）见 `references/archive/viral-teardown-history.md`。


## 一、四步流水线（不可跳）

```
① 采集同行爆款  →  ② viral_teardown.py 量化拆解  →  ③ 写 brief 定位需求  →  ④ plan_direction.py 对标自动导演
     (浏览器/搜索/视频解析/ASR)        teardown.json / .md          brief.json             direction.json / .js / .md
```

- 一条视频至少拆 **1 条** 对标爆款（同平台 + 同类目 + 同目标人群）；没有条件拆时，用 `assets/templates/teardown.example.json` 的字段口径做“轻拆解”：只看前 3 秒钩子 + 逐镜时长 + 是否有音效/转场，不编造点赞等数据。
- 用户只要“做一条视频”而没给参考时：默认由 Agent 先按类目去搜同类爆款（抖音/小红书/B 站等用宿主可用的浏览器、搜索、`video_search`/`extract_video`、ASR 工具），拆完再建项目；搜索不可用时，至少按 `assets/viral-formulas.json` 的类目默认公式拆自己的脚本。

## 二、怎么采集（宿主工具无关，有什么用什么）

| 步骤 | 要拿到的事实 | 可用手段（按宿主实际能力选） |
| --- | --- | --- |
| 找对标 | 同平台、同类目、近 30 天高互动视频 2–3 条 | 浏览器/搜索/`video_search`；记链接、作者、时长、类目、公开可见的点赞/评论/收藏（拿不到就留空，不编） |
| 拆口播 | 逐句文案与起止时间 | 视频下载/解析 + 语音转写（ASR）；或平台自动字幕；或用户提供的文稿 |
| 拆画面 | 每镜的画面内容、景别、运镜、转场 | 抽帧看联系表（每 0.5–1s 一帧）；观察推拉摇移/甩镜/闪白/切点 |
| 拆声音 | 有没有音效、在哪、什么类型 | 听 + 看时间轴：开场冲击、转场风声、点击/弹出、强调铃音、结尾收束；BGM 单独标注（本 Skill 默认不加 BGM） |
| 拆钩子 | 前 3 秒文案 + 画面 + 第几秒给第一个结果 | 逐帧看 0–3s，记录 `hook.end` / `payoff_at` / `type` |

> 采集红线：不登录他人账号、不抓付费/私密内容、不编数据；涉及隐私的画面（密码、手机号、真实姓名）不写入拆解。

## 三、填 `teardown_input.json`（见 `assets/templates/teardown.template.json`）

核心字段：

```json
{
  "reference": { "platform": "douyin", "url": "", "author": "", "title": "", "duration": 28.0, "metrics": {"likes": 0}, "category": "tech" },
  "hook": { "end": 3.0, "type": "pain_point", "text": "前 3 秒原句", "visual": "前 3 秒画面", "payoff_at": 2.6 },
  "shots": [ { "t0": 0.0, "t1": 2.6, "visual": "…", "shot_size": "特写", "camera": "hook_punch", "text": "…", "sfx": "impact", "transition": "cut" } ],
  "formula_hint": "", "strengths": ["…"], "weak_spots": ["…"]
}
```

`camera` 用 `assets/motion-presets.json` 的名字（没有对应就写 `static`）；`sfx` 用 `sfx_lib.py` 的 10 种名字（`whoosh/whip/pop/click/tick/ding/impact/riser/chime/sparkle`）或 `none`；`transition` 用 `assets/motion-presets.json` 的 `transitions` 名字。

## 四、量化拆解：`viral_teardown.py`（新旧两套口径并存）

```powershell
& $py "$S\viral_teardown.py" --in teardown_input.json --out teardown.json --md teardown.md
& $py "$S\viral_teardown.py" --example --out teardown.json --md teardown.md   # 自测示例
```

输出 `teardown.json`（喂给 `plan_direction.py --teardown`）+ `teardown.md`（给人看）：

| 维度 | 权重 | 确定性规则（节选） |
| --- | --- | --- |
| 黄金三秒 hook | 30% | 钩子 ≤3.0s 得 25 分；首结果 ≤3.2s 得 20 分；文案含「你 / 否定警示 / 数字 / 疑问 / 痛点 / 利益」且 ≤18 字得 0–30 分；画面描述具体得 0–15 分 |
| 镜头节奏 rhythm | 22% | 平均镜头 2.2–4.2s 得 40；≥3 种景别 20；≥3 种转场 20；最长镜 ≤6s 20 |
| 声音设计 sound | 16% | 有音效 30；每 10s 2–9 个 30；有 impact/whoosh 15；有 chime/ding 15；有 riser/pop 10 |
| 信息密度 info | 16% | 3–6.5 字/秒 50；每镜几乎都有文案 30；单镜均长 ≤22 字 20 |
| 包装 packaging | 16% | ≥3 种运镜 40；非静止画面占比 ≥60% 30；开场有音效 15；≥2 种转场 15 |

综合分 → 等级 S(≥85) / A(≥75) / B(≥62) / C。输出里的 `benchmarks` 就是对标基准：`hook_sec / payoff_at / avg_shot_sec / sfx_density_per_10s / transitions / camera_mix / formula_id / formula_beats`。

### 校准口径（口播教程类宽容；旧口径完整保留在 `legacy.scores`）

- 触发条件：`scoring_profile` 留空（auto）时，**全片 0 音效 + 0 转场**（纯口播/硬切教程的典型形态）自动启用「口播教程类宽容口径」；也可在输入里写 `"scoring_profile": "oral_tutorial"` 强制启用或 `"standard"` 关闭。有音效或有转场的视频与 v2.0 完全一致（内置示例 96 分 S 不变）。
- 两条放宽：① **声音设计**：全片无音效不再按 0 分惩罚（旧口径只有 10 分），改按**中性基准 60** 计；② **包装质量**：无转场已在「镜头节奏」扣过分，包装维度不再重复扣分，按剩余 85 分制（运镜 40 + 非静止 30 + 开场音效 15）折算成 0–100。
- 不改的部分：黄金三秒、镜头节奏、信息密度三维沿用 v2.0 规则；综合分权重 30 / 22 / 16 / 16 / 16 与等级线 S≥85 / A≥75 / B≥62 / C 不变。因此**工艺分只说明做得好不好，不代表能不能爆**，要配合下面的「爆款验证」一起读。
- **爆款验证**（`viral_verification`，只标注、不参与打分）：点赞 ≥100 万 → 现象级爆款；≥10 万 → 爆款已验证（10 万+赞）；≥1 万 → 高互动；≥1 千 → 小爆款；不足 1 千 → 常规互动；没给点赞 → 不做爆款验证。字段 `level / label / verified / comment_like_ratio`，`teardown.md` 头部与「爆款验证」行同时显示。
- 输出结构：`scores`（v2.1 校准分，含 `profile / adjusted / legacy_overall / legacy_grade`）、`legacy.scores`（v2.0 旧分明细）、`scoring.notes`（每条调整的中文理由）、`viral_verification`。
- 实测回归（2026-12-24，ref1 / ref2 / ref3 三条真实同行）：综合 **48→58（C）/ 53→62（B）/ 38→47（C）**；声音 10→60、包装 55→65（ref3 25→29）；三条点赞 39.97 万 / 16.17 万 / 25.03 万，均标「爆款已验证（10 万+赞）」。

### 钩子改写模板（`analyze_hook` 内置）

`analyze_hook(hook, texts)` 返回的 `score_detail` 新增 `missing / tips / rewrites / rewrite_best`：缺数字（文案无 `\d`）或缺 2–3 秒回报（无 `省/赚/搞定/解决/一眼/直接/告别/再也不/提升/变成`）时，给出可直接套用的改写模板 + 具体示例 + 规则预估分（示例与原始分用同一把尺 `_score_hook_text`，只改文案，不改钩子时长/画面/人工分）。

- 两条都缺 / 只缺数字：在原句后补「数字 + 结果词」——`{原句}，3 步搞定`；会超 28 字时自动去掉逗号、紧贴句尾，仍超 28 字时顺手去掉「那么 / 其实 / 的话」等口头填充词，尽量不触发长句扣分。模板里的数字可换 `10 秒 / 省下 XX`，结果词可换 `一眼看懂 / 直接解决`。
- 只缺回报：在原句后补结果词——`{原句}，照着做就能搞定`（可换 `少走弯路 / 一眼看懂 / 直接省事`）。
- 实测（规则预估分）：ref1 钩子 51 → 66（+15，去「那么」后 28 字压进不扣分线）；ref2 66 → 81（+15）；ref3 29 → 44（+15）；v5 首句 87 → 90（+3）。
- `plan_direction.py` 直接复用：`direction.md`「黄金三秒」会列出两条建议 + 改写模板 + 改写示例（标注「仅规则预估，未改旁白/成片」），`direction.json` 的 `hook.tip_details / hook.rewrite_best` 可直接被前端或后续脚本读取。

### 钩子候选策略与只读诊断（`plan_direction.py`）

- 四张表 `category_tails / type_tails / category_tips / type_tips` 存在 `assets/hook-strategies.json`；`plan_direction.py` 启动时优先读取该资产，也支持 `--hook-strategies <路径>` 或环境变量 `DOUYIN_HOOK_STRATEGIES_PATH` 指定配置。配置可按类目/类型部分覆写，未写的键沿用内置默认；文件缺失、JSON 损坏或字段类型无效时逐项回退内置默认并输出中文告警（默认写 stderr）。`assets/hook-strategies.custom.example.json` 是部分覆写示例（只覆写 `category_tails.tech`、`category_tips.tech`、`type_tips.question` 三个键），不替代默认配置。
- 候选仍全部经 `_score_hook_text` 同一把尺过滤缺口，按「规则预估分高 → 字更少 → 生成顺序」确定性排序；`rewrite_best` 固定字段 `text / score / delta / fixes`；强钩子保持 `tips=[]`、`rewrite_best=None`。不传诊断参数时 `plan` / `to_md` / `direction.json` / `direction.md` 的默认输出不变。
- 只读诊断：`plan_direction.py --print-hook-strategies [--hook-strategies <路径>] [--json] [--compare-default]`，不依赖 `--project`、不写任何文件。输出当前生效配置来源（`default` 资产 / `explicit` 指定路径 / `env` 环境变量 / `fallback_builtin` 内置回退）、路径、加载与回退原因、实际覆写项、四张策略表及告警列表。
- `--json` 输出与文本诊断同源的机器可读 JSON：`version / skill / source / source_label / origin / path / loaded / fallback_reason / overrides / override_keys / warnings / counts / category_counts / type_counts / strategies`；加 `--compare-default` 时新增 `diff_vs_default`（`identical / total_diff_keys / added_keys / changed_keys / missing_keys / sections`）。文本模式加 `--compare-default` 会在末尾追加 `diff_vs_default:` 逐键差异区块（`+` 新增、`~` 改动、`-` 缺失；无差异显示 `identical`）。
- 两个诊断参数仅可与 `--print-hook-strategies` 搭配，单独使用会 argparse 报错。

## 五、爆款公式库（`assets/viral-formulas.json`）

| 公式 id | 名称 | 适用类目 | 节拍（beats → 场景角色） |
| --- | --- | --- | --- |
| `pain-solution-proof` | 痛点 → 方案 → 实证 → 收口 | tech / general / finance / ecommerce / education | hook → pain → demo → proof → ending |
| `contrarian-truth` | 反常识 → 破误区 → 讲真相 → 给方法 → 总结 | knowledge / beauty / finance | hook → pain → reveal → demo → ending |
| `result-first` | 结果前置 → 过程拆解 → 复现步骤 → 收口 | tech / ecommerce / food / travel | hook → demo → demo → proof → ending |
| `list-countdown` | 数字清单 / 盘点体 | knowledge / finance / ecommerce | hook → demo ×3 → ending |
| `story-emotion` | 故事共鸣体 | story / education | hook → pain → reveal → ending |
| `before-after` | 前后对比体 | beauty / ecommerce / tech / food | hook → reveal → demo → proof → ending |
| `question-answer` | 提问解答体 | knowledge / education / finance | hook → reveal → pain → demo → ending |

- `viral_teardown.py` 用 `formula_hint` 或“信号词命中 + 类目匹配”自动识别公式；`plan_direction.py` 再把本片节拍向该公式/拆解基准靠拢（`alignment` 校验）。
- **公式拆解后怎么做出爆款视频**：公式只给“节拍顺序”，爆不爆取决于每一拍是否做到：① 钩子拍 ≤3s 且前 2–3s 有回报；② 每拍只讲一件事、字幕 ≤2 行；③ 运镜跟着角色走（见 `references/direction-rules.md`）；④ 音效卡在节拍/强调点上且不抢人声；⑤ 结尾一句可复述的记忆点、不喊口号。

## 六、需求定位：`brief.json`（见 `assets/templates/brief.template.json`）

先回答清楚再动手（缺项会让 `plan_direction.py` 少信息，但不阻塞）：

1. `topic`：一句话说清讲什么；`category`：类目（留空则按关键词自动归类，`assets/categories.json`）。
2. `audience`：人群 + 场景；`goal`：看完让他知道/做什么（不是“求关注”）。
3. `duration_target`：目标时长（15/30/60s）；`tone`：语气。
4. `key_points`：≤4 条；`must_show` / `avoid`：必须出现与绝不能出现的内容。
5. `constraints`：`no_ad` / `no_cta` / `bgm`（默认 false，不加 BGM）/ `sfx`（默认 true）/ `sfx_gain_offset_db`（太吵填 -2）。
6. `hook.text`：可留空（用 timeline 第一句并自动评分）；`reference_teardown`：teardown.json 路径。
7. 可选质感字段（不传走默认）：`scene_template`（8 套场景模板 id）、`scene_template_values`（模板文案槽位，仅选模板时生效）、`brand_kit`（5 套品牌套件 id）。

> 若用户只给了一句“帮我做个 XX 视频”，Agent 应先用 1–2 个关键问题补齐 `audience/goal`，其余按类目默认值推进，不要卡在问卷上。

## 七、对标进入制作：`plan_direction.py --teardown`

```powershell
& $py "$S\plan_direction.py" --project <proj> --brief brief.json --teardown teardown.json
```

它读 `teardown.benchmarks` 做三件事：
1. **音效预算**：总音效数 ≤ 同行密度 × 时长 × 1.2（并保留 impact/riser/切场/whip/ding/收尾 的优先级取舍）。同行是纯口播/无音效（`sfx_density_per_10s=0`，常见于口播+硬切教程）时，预算收紧到最低 3 个克制音效（开场 impact、钩子 riser、收尾 chime），既不像同行那样全干，也不会音效密度超标导致 `alignment` FAIL：`alignment` 对「同行 0 音效」按 1.0 的宽容基线算上限（`max(1.0×1.35, 1.0+1.0)=2.0 个/10s`），`direction.md` 对标表里「同行爆款」一栏仍如实显示实测 `0.0`。
2. **alignment 对标校验**：黄金三秒时长、平均节拍时长（±35% 容差内）、音效密度三项逐条 PASS/FAIL，写进 `direction.json` 与 `direction.md`。
3. **公式节拍对照**：列出“本片节拍 vs 同行公式节拍”，供人工复核差异（如本片多了 demo 拍）。

## 八、情感旁白与钩子衔接

- 爆款拆解里的钩子（黄金三秒）落到旁白时，可走显式可选的情感旁白规格：`voice_emotion.py --timeline` 按“首句疑问/钩子 → 中间痛点压低/数据笃定/转折轻快 → 末句温暖收尾”启发式给每句建议 `rate / pitch / volume_db / pause_after_ms / intra_pause_ms`，写入 `narration_spec.json`；不调用 TTS、不联网、不修改 `timeline.json`。
- 钩子句需要“疑问/停顿”时优先 `question-hook`（`？`/`为什么`/`先别` 等关键词或首句位置命中）；痛点段用 `pain-low`（卡/慢/崩/返工/红了等）；数据/结果段用 `data-steady`（数字/GB/%/秒/指标等）；转折/好消息用 `turn-bright`（不过/其实/反而等）；收尾用 `warm-close`（最后/记住/看清了等）。项目可在 cue 上显式写 `emotion_preset` 或 `voice_preset` 覆盖启发式。
- 外部合成好的逐句 `<id>.wav` 放到 `<project>/audio/voice_clips/` 后，显式运行 `build_voice.py --emotion-spec <spec>`：裁首尾静音、逐句增益、按真实时长回写 `timeline.json/timeline.js` 并混出 `narration.wav`；装配后重跑字幕/导演/音效/门禁/渲染/合成。可用 `voice_emotion.py --check --compare <参考摘要.json>` 量化 F0 标准差、语速、句内/句间停顿、RMS 动态是否较参考版更有起伏；门禁通过不等于听感通过，仍需人工试听。
- 默认链路不启用本功能；不因为使用情感旁白而修改爆款公式、钩子评分或 `teardown.json` 的口径。
