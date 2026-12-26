# 参与贡献

本 Skill 以 `D:\04_开发工具\skills\douyin-video-studio` 为**唯一开发源目录**，许可为 [Apache-2.0](LICENSE)。欢迎按下面的流程改进。

## 改动流程

1. **先改源目录**：只改 `douyin-video-studio\`，不在业务项目或宿主副本里改。
2. **改前备份**：大改前把源目录复制到 `_baseline\` 并生成 `.sha256` 清单，便于回滚与逐文件比对。
3. **先文档后代码**：涉及流程/参数变更，先更新 `SKILL.md` 与 `references/`，再改脚本。
4. **跑校验**：
   ```powershell
   & python "$PWD\scripts\check_skill.py" --json   # 规范校验（frontmatter/体量/路径/语法/自测清单/触发评测）
   & python "$PWD\scripts\selftest.py" --json      # 全量回归（95 项）
   ```
5. **同步宿主**：`& python "$PWD\scripts\install_hosts.py" --strict`，确认 `ready 11/11`。
6. **更新文档**：`CHANGELOG.md` 记版本，`SKILL.md`/`references/` 同步，根目录 `进度看板.md` 记最终文件数与哈希。

## 触发评测

新增能力或调整 `description` 后，必须同步 `evals/trigger_cases.jsonl` 并跑：

```powershell
& python "$PWD\scripts\run_trigger_eval.py" --json
```

正例触发率需 100%、负例误触发率需 0%。评测集要**正负例同步扩**，避免只加正例造成虚高。

## 提交信息

沿用 Conventional Commits：`feat/fix/docs/style/refactor/test/chore(<scope>): <subject>`。

## 不要做

- 不硬编码用户目录 / 绝对路径（用 `scripts/env_paths.py` 动态定位）。
- 不改默认输出链路（`selftest.py` 会验证默认输出逐字节一致）。
- 不吞异常、不硬编码密钥、不把调试代码留给下游。
