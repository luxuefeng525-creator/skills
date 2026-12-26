# -*- coding: utf-8 -*-
"""douyin-video-studio v2.22 回归自测（离线确定性，一键运行）。

覆盖：
  1) 字幕：短尾页合并/重排、智能断行、标点不放行首、行宽/行数上限、高亮保真、确定性
  2) 字幕边界：横竖屏 ASCII/数字、引号省略号、高亮跨行、长句多页尾页；v2.4 中英混排、价格/百分比、长引号、尾页合并；v2.5 多语速、长数字、英文缩写、混合引号、尾页合并；v2.6 中英混排长句多标点、全半角括号、连续数字与单位、超短尾页合并；v2.7 安全区上下留白超短尾页、数字配全角标点、英文专有名词长句、连续问号感叹号；v2.8 超长英文缩写链、货币符号与价格区间、引号套引号长句、平台底部 UI 遮挡边缘超短尾页合并；v2.9 中英混排货币区间、无空格超长英文链、嵌套括号与引号、尾部单字超短尾页合并；v2.10 中英混排小数与单位、连续全角逗号顿号、超长千分位数字配货币符号、尾部两字超短尾页合并；v2.11 连续问号感叹号混合、中英混排百分号区间、带小数的货币价格区间、尾部三字超短尾页合并；v2.12 连续半角括号嵌套、中英混排时间与单位、带引号的货币区间、尾部四字超短尾页合并；v2.13 中文书名号与引号嵌套、负温度与温差单位、半角括号嵌套混排、尾部五字超短尾页合并；v2.14 书名号与省略号收尾、负百分号区间、全角括号与英文缩写混排、尾部六字超短尾页合并；v2.15 书名号与问号感叹号收尾、负千分位金额区间、中英混排百分号与半角括号、尾部七字超短尾页合并；v2.16 长英文书名号收尾、连续全角括号混排、带负号百分比区间、尾部八字超短尾页合并
  3) 基础构建：横竖屏 init_project + captions/SRT/direction 产物齐全；v2.18 新增 8 套场景模板（含默认 starter 逐字节兼容与浏览器溢出/审计检查）、5 套品牌套件、可选 BGM 混音与 -14/-16 LUFS + true-peak 限制回归；v2.19 新增 brief.scene_template_values 文案槽位、品牌套件对比度/可读性静态检查、qa_final 可选 --mix-report 混音校验回归；v2.22 新增 5 类情感预设与旁白规格生成、可选 build_voice 装配与时间轴同步、声学自检与对照摘要回归
  4) 钩子评估：输出结构不变、评分口径不变、v2.2 新提示、v2.3 多候选改写择优与确定性；v2.4 类目/钩子类型候选策略与提示；v2.5 策略配置化/缺省回退/覆写确定性；v2.6 只读诊断/来源识别/校验告警/默认输出零变化；v2.7 诊断 JSON 输出/字段齐全/文本同源/确定性与只读；v2.8 --compare-default 差异摘要/新增改动缺失/文本与 JSON 同源/只读零写入/默认零变化；v2.9 示例覆写配置零告警加载/差异项准确/只读与默认零变化；v2.10 弱钩子默认配置与示例覆写配置 plan_hook/to_md 对照（真实差异与共同项、键集合/阈值不变、确定性）；v2.11 --project CLI 端到端弱钩子默认/示例对照（临时夹具、与 API 一致、确定性）；v2.12 --group/--list 分组筛选参数（默认全量行为零变化）；v2.14 --filter 关键词子串筛选（与 --list/--group 组合、大小写不敏感、0 匹配执行退出 1）；v2.15 --filter 空/空白、大小写混合与 build/safe 交集边界回归；v2.16 --filter 组合/错误口径边界回归（captions∩括号执行、0 匹配 list/执行口径、非法分组退出 2、空 cwd 不落文件）
  5) 安全区：Playwright 运行 qa_layout.py，横竖屏 0 违规

用法:
  python selftest.py                 # 全量自测（含安全区浏览器门禁）
  python selftest.py --json          # 机器可读结果
  python selftest.py --skip-browser  # 跳过安全区浏览器项（无浏览器环境）
  python selftest.py --list [--json] # 只列出检查项名称/分组，不执行检查、不写文件
  python selftest.py --group <captions|hooks|build|safe>  # 只跑指定分组
  python selftest.py --filter <关键词> # 按检查项名称子串筛选（大小写不敏感；空/纯空白等同不传；可与 --list/--group 组合）
  python selftest.py --keep-temp     # 保留临时构建产物便于排查
退出码：0 全部通过；1 有失败项。
"""

from selftest_lib.common import (SKILL, SCRIPTS, ASSETS, PROFILES, HOOK_KEYS,
                                 SCORE_DETAIL_KEYS, REWRITE_BEST_KEYS, NO_MARK,
                                 name_matches_filter, clean_plain, strip_direction_json,
                                 _run)
from selftest_lib.manifest import CHECK_MANIFEST, CHECK_GROUPS, CHECK_MANIFEST_ITEMS
from selftest_lib.captions import check_caption_layout, test_captions
from selftest_lib.hooks import test_hook
from selftest_lib.build_core import (test_build_and_safe_zone, test_selftest_cli_options_v212,
                                     test_selftest_filter_v214, test_selftest_filter_v215,
                                     test_selftest_filter_v216)
from selftest_lib.quality import (test_scene_templates_v218, test_brand_kits_v218,
                                  test_bgm_mix_v218, test_scene_template_values_v219,
                                  test_brand_readability_v219, test_qa_final_mix_report_v219,
                                  _write_mix_test_wav)
from selftest_lib.voice import (test_voice_emotion_spec_v222, test_build_voice_v222,
                                test_voice_acoustic_v222)
from selftest_lib.cli import main

if __name__ == "__main__":
    main()
