# skills

雪峰的 Agent Skill 总仓库。每个子目录是一个独立的 Skill，可以单独安装到 AI 助手里使用，互不影响。

- 仓库地址：https://github.com/luxuefeng525-creator/skills
- 维护者：雪峰
- 许可：Apache-2.0（根目录 `LICENSE`；各 Skill 子目录内另有自己的 `LICENSE` / `NOTICE`）

## 本仓库包含的 Skill

| Skill 名称 | 目录 | 版本 | 一句话说明 |
| --- | --- | --- | --- |
| douyin-video-studio | [`douyin-video-studio/`](douyin-video-studio/) | v2.23 | 抖音横竖屏口播 / 动态演示片全自动制作：拆同行爆款 → 需求定位 → 自动导演 → 逐帧渲染 → 合成 H.264 成片 |

> 以后新增 Skill 时，在仓库根目录新建同名子目录（如 `my-new-skill/`），并把该 Skill 加进上表；版本标签统一用 `<skill>-v<版本>`，例如 `douyin-video-studio-v2.23`。

---

## 案例

- [ComfyUI 本地短剧生产环境 · 横屏宣传片](examples/comfyui-promo/)：用真实出片帧（FastH3 样片、Character Swap 三联对比）做 16:9 宣传片，含 `final.mp4`、封面、联系表、复现命令与门禁数据。

# douyin-video-studio 使用指南（小白版）

## 它能帮你做什么

给它一句话主题，它就能自动做出一条抖音短视频，包含：标题、字幕、动态演示画面、运镜转场、自动音效、封面，最后合成 MP4 成片。支持竖屏（9:16，抖音默认）和横屏（16:9）。

**它不是全自动的 AI 生成工具**：它不调用 AI 生成图片/视频，也不做自动配音。画面来自内置的可视化模板（`assets/starter/`），需要配音时默认使用你放在项目里的 `audio/narration.wav`；可选「情感旁白」链路只负责生成逐句规格与装配，外部合成好的语音 clips 需要你自己提供。

**最适合的场景**：知识口播、软件演示、真机录屏 + 配音 + 字幕短片、把横屏改竖屏、修复字幕被平台按钮遮挡。

## 开始前：装好这 4 样东西

| 需要的东西 | 说明 | 怎么确认已装好 |
| --- | --- | --- |
| Python 3.10+ | 运行脚本用 | 终端输入 `python --version` 或 `python3 --version` |
| Python 包 `playwright`、`Pillow` | 渲染和图片处理 | 终端输入 `python -m pip install playwright Pillow` |
| `ffmpeg` 和 `ffprobe` | 合成视频、处理音频 | 终端输入 `ffmpeg -version`、`ffprobe -version` |
| Edge 或 Chrome 浏览器 | 逐帧渲染页面 | 电脑能正常打开 Edge/Chrome 即可 |

如果 `ffmpeg` / `ffprobe` 不在系统 PATH 里，可以设置环境变量 `FFMPEG_PATH` / `FFPROBE_PATH` 指向可执行文件；浏览器找不到时可设置 `BROWSER_PATH`。支持 Windows、macOS、Linux。

## 第 1 步：把仓库拿到本地

已安装 Git 的话：

```bash
git clone https://github.com/luxuefeng525-creator/skills.git
cd skills
```

不想用 Git：打开 GitHub 页面，点绿色的 **Code → Download ZIP**，解压后进入解压出来的 `skills` 目录。

下面命令里的 `<skill目录>` 指本仓库里的 `douyin-video-studio` 文件夹的完整路径，例如：

- Windows：`D:\work\skills\douyin-video-studio`
- macOS / Linux：`/home/你的用户名/skills/douyin-video-studio`

## 第 2 步：装进你的 AI 助手（推荐）

本 Skill 可以给 Claude、Codex、Gemini、Cursor、Trae、iFlow、CodeBuddy、Copilot、豆包等 AI 助手使用。在仓库根目录执行（Windows PowerShell 示例，macOS/Linux 把 `python` 换成 `python3`）：

```powershell
cd <仓库根目录>
python douyin-video-studio\scripts\install_hosts.py
```

它会把这套 Skill 复制到：

- `~/.agents/skills`、`~/.codex/skills`（总是同步）
- 其他宿主目录（`~/.claude/skills`、`~/.gemini/skills`、`~/.cursor/skills`、`~/.trae/skills`、`~/.iflow/skills`、`~/.codebuddy/skills`、`~/.copilot/skills`、`~/Doubao/skills`）——只在你电脑上已经存在对应目录时才复制

常用参数：

```powershell
python douyin-video-studio\scripts\install_hosts.py --dry-run   # 只看计划，不实际复制
python douyin-video-studio\scripts\install_hosts.py --strict    # 有宿主没同步成功就报错退出
```

装完后重启你的 AI 助手（或重新打开会话），它就能识别到 `douyin-video-studio` 这个 Skill。

## 第 3 步：跟 AI 助手说一句话就能开工

在支持 Skill 的 AI 助手里直接说需求，例如：

> 用 douyin-video-studio 做一个竖屏短视频，主题是「打工人怎么只花 10 分钟吃好早餐」，时长 30 秒左右，4 个要点，不要广告感。

或者要横竖屏两个版本：

> 用 douyin-video-studio 做一个横竖屏双版本的演示片，主题是「为什么你的短视频没人看」，拆一下同行爆款再自动导演，直接出成片。

AI 助手会读取 `douyin-video-studio/SKILL.md` 里的工作流程（拆同行爆款 → 写需求定位 → 生成时间轴和字幕 → 自动导演 → 布局检查 → 逐帧渲染 → 合成 → 终检 → 封面）来执行。你只需要在它给出草稿后确认或提修改意见。

## 第 4 步：看结果、改稿

- 草稿阶段输出：`out/final_draft.mp4`（低帧率、小尺寸预览片），以及 `frames_draft/`、`out/cover_draft.png`。草稿不会覆盖精渲染文件。
- 定稿输出：`out/final.mp4` 成片 + `out/cover.png` 封面。
- 同时出横竖屏（`--both`）时，会生成两个项目目录：`<项目名>-vertical` 和 `<项目名>-landscape`，各自有自己的 `out/final.mp4` 和 `out/cover.png`。
- 不满意就直接告诉 AI 助手哪里要改（标题、某句字幕、节奏、配色等），或者自己改项目里的 `brief.json` / `timeline.json` 后让它重新生成。

## 不用 AI 助手：命令行直接跑

在仓库根目录打开 PowerShell（macOS/Linux 用 `python3` 并把反斜杠改成正斜杠）：

```powershell
$py = "python"
$S  = "<skill目录>\scripts"
$env:PYTHONIOENCODING = "utf-8"
```

**方式一：一句话直接出成片（最快）**

```powershell
# 只出竖屏草稿（约 15-20 秒成片，速度快）
& $py "$S\make_draft.py" --topic "为什么你的短视频没人看" --project D:\work\my-video

# 草稿确认后，一句命令精渲染定稿
& $py "$S\finalize.py" --project D:\work\my-video

# 一步到位：横竖屏双版本，直接出精渲染成片
& $py "$S\make_draft.py" --topic "为什么你的短视频没人看" --project D:\work\my-video --both --final
```

**方式二：自己写需求文件 brief.json（更可控）**

复制 `douyin-video-studio/assets/templates/brief.template.json` 为 `brief.json`，按下面说明填写，然后：

```powershell
& $py "$S\make_draft.py" --brief brief.json --project D:\work\my-video --both --final
```

`brief.json` 常用字段：

| 字段 | 含义 |
| --- | --- |
| `topic` | 视频主题（必填） |
| `audience` | 目标观众 |
| `goal` | 想让观众看完做什么 / 记住什么 |
| `duration_target` | 目标时长（秒），默认 30 秒以内 |
| `tone` | 语气风格 |
| `key_points` | 内容要点列表（自动生成字幕和时间轴用） |
| `must_show` | 必须出现的画面/信息 |
| `avoid` | 不要出现的内容 |
| `constraints` | 约束：`no_ad` 不要广告感、`no_cta` 不要引导关注、`bgm` 背景音乐、`sfx` 音效开关等 |
| `hook` | 开头钩子文案 |
| `reference_teardown` | 参考的爆款拆解文件名 |

**方式三：分步手动执行（需要精细控制时）**

```powershell
& $py "$S\viral_teardown.py" --in teardown_input.json --out teardown.json --md teardown.md   # 拆同行爆款
& $py "$S\init_project.py" --path D:\work\my-video --profile douyin-vertical --brief brief.json --teardown teardown.json  # 初始化项目
& $py "$S\build_captions.py" --project D:\work\my-video     # 生成字幕
& $py "$S\plan_direction.py" --project D:\work\my-video     # 自动导演（运镜/转场/音效计划）
& $py "$S\build_sfx.py" --project D:\work\my-video          # 生成音效
& $py "$S\qa_layout.py" --project D:\work\my-video          # 布局门禁检查（必须 0 违规）
& $py "$S\render_frames.py" --project D:\work\my-video --workers 6   # 逐帧渲染
& $py "$S\assemble_video.py" --project D:\work\my-video --out D:\work\my-video\out\final.mp4  # 合成成片
& $py "$S\qa_final.py" --project D:\work\my-video --video D:\work\my-video\out\final.mp4       # 终检
& $py "$S\make_cover.py" --project D:\work\my-video         # 生成封面
```

完整流程和目录结构说明见 [`douyin-video-studio/SKILL.md`](douyin-video-studio/SKILL.md) 与 [`douyin-video-studio/references/pipeline.md`](douyin-video-studio/references/pipeline.md)。示例如下：

```powershell
& $py "$S\viral_teardown.py" --example --out teardown.json --md teardown.md   # 不采集，用内置示例拆解
```

## 常见问题

| 现象 | 处理办法 |
| --- | --- |
| 中文输出乱码 | 执行前先设置 `$env:PYTHONIOENCODING = "utf-8"`（PowerShell）或 `export PYTHONIOENCODING=utf-8`（macOS/Linux） |
| 提示找不到 ffmpeg / ffprobe | 把 ffmpeg 加入系统 PATH，或设置 `FFMPEG_PATH`、`FFPROBE_PATH` 指向可执行文件 |
| 提示找不到浏览器 | 安装 Edge 或 Chrome，或设置 `BROWSER_PATH` 指向浏览器可执行文件 |
| 字幕被抖音按钮挡住 / 压到画面 | 这是布局门禁要拦的问题；跑 `qa_layout.py --project <项目>`，看 `preview/debug_overlay.jpg`；不要手动移动字幕到非字幕带区域 |
| 草稿不满意 | 直接告诉 AI 助手改哪里，或编辑项目里的 `brief.json` / `timeline.json` 后重跑 `finalize.py` |
| 想检查环境是否正常 | `& $py "$S\check_skill.py"`（29 项规范校验）和 `& $py "$S\selftest.py" --json`（95 项回归测试） |

## 给维护者 / 贡献者

- 只修改 `douyin-video-studio/` 源目录，不要改上级目录里的其他文件。
- 改动后按顺序跑：`check_skill.py` → `selftest.py --json` → `install_hosts.py --strict`，并核对每个宿主目录与源目录逐文件哈希一致。
- 版本记录写在 `douyin-video-studio/CHANGELOG.md`；发布标签用 `douyin-video-studio-v2.23` 这种带 Skill 名前缀的格式。
- 提交规范、校验清单与贡献流程见 [`douyin-video-studio/CONTRIBUTING.md`](douyin-video-studio/CONTRIBUTING.md)。

---

## 许可

本仓库及各 Skill 采用 [Apache License 2.0](LICENSE)。版权归属：`2026 雪峰`。各 Skill 的素材与声明见对应目录下的 `NOTICE`、`SECURITY.md`。
