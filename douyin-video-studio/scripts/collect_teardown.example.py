# -*- coding: utf-8 -*-
"""拆解采集器骨架与契约（示例，非真实抓取）。

契约（供 Agent 侧实现采集器时遵循）：
  输入：--topic/--keywords（主题或关键词）、--out（输出 JSON 路径）、--timeout（秒）
  输出：符合 assets/templates/teardown.template.json 的 JSON
  规则：只填**可确认**的事实；拿不到就删 metrics / 留空；不编造点赞等数据
  失败：返回非 0，stderr 提示「请降级到示例拆解」

本骨架默认 --dry-run（不联网，仅输出契约模板 + 待确认占位）；--engine bing 会用
playwright 只读公开搜索结果做**演示性**采集（带超时、自定义 UA、不绕过反爬）。
搜索引擎结果不等于同行爆款：真实拆解仍需按 SKILL.md 第 1 步用宿主浏览器做
视频解析 / 逐镜 / ASR 深度采集，并遵守目标站点条款与 robots。

用法:
  python collect_teardown.example.py --topic "电脑变慢怎么只读体检" --out real.json
  python collect_teardown.example.py --topic "..." --engine bing --out real.json --timeout 10
"""
import argparse
import json
import os
import sys

TEMPLATE_KEYS = ("reference", "hook", "shots", "formula_hint", "strengths", "weak_spots")


def empty_template(topic):
    """生成符合契约的空白模板（字段留空/占位，不编造）。"""
    return {
        "reference": {"platform": "douyin", "url": "", "author": "", "title": topic,
                      "duration": 0.0, "published": "", "metrics": {}, "category": ""},
        "hook": {"end": 0.0, "type": "", "text": "", "visual": "", "payoff_at": 0.0},
        "shots": [],
        "formula_hint": "",
        "strengths": [],
        "weak_spots": ["待人工确认（骨架未采集）"],
    }


def collect_bing(keywords, timeout):
    """演示性只读采集：抓取公开搜索前几条标题/链接（不等于爆款拆解）。"""
    from urllib.parse import quote_plus
    from playwright.sync_api import sync_playwright
    url = "https://www.bing.com/search?q=" + quote_plus(keywords)
    with sync_playwright() as p:
        b = p.chromium.launch(headless=True, timeout=timeout,
                              args=["--disable-gpu", "--no-sandbox", "--disable-dev-shm-usage"])
        pg = b.new_page(user_agent="douyin-video-studio-research/1.0 (read-only demo)")
        pg.goto(url, wait_until="domcontentloaded", timeout=timeout)
        items = pg.eval_on_selector_all(
            ".b_algo",
            "els => els.map(e => ({title: (e.querySelector('h2')||{}).innerText||'', url: (e.querySelector('a')||{}).href||''}))")[:5]
        b.close()
    return [it for it in items if it.get("title")]


def fill_from_items(tpl, keywords, items):
    """用搜索条目填**占位**字段；深度信息一律留空待人工。"""
    tpl["reference"]["title"] = keywords
    if items:
        tpl["reference"]["url"] = items[0].get("url", "")
        tpl["hook"]["text"] = items[0]["title"][:40]
        tpl["hook"]["visual"] = "待人工确认（搜索摘要，非视频画面）"
        tpl["shots"] = [{"t0": 0.0, "t1": 0.0, "visual": "待人工逐镜确认", "shot_size": "",
                         "camera": "static", "text": it["title"][:40], "sfx": "none",
                         "transition": "cut"} for it in items[:3]]
    tpl["weak_spots"] = ["骨架仅采到公开搜索摘要，需人工按 SKILL.md 第 1 步深度拆解"]
    return tpl


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--topic", default="")
    ap.add_argument("--keywords", default="")
    ap.add_argument("--engine", default="", choices=["", "bing"], help="空=骨架(dry-run)")
    ap.add_argument("--timeout", type=float, default=10.0)
    ap.add_argument("--out", required=True)
    a = ap.parse_args()
    keywords = (a.topic or a.keywords or "").strip()
    if not keywords:
        ap.error("需要 --topic 或 --keywords")
    tpl = empty_template(keywords)
    if a.engine:
        try:
            items = collect_bing(keywords, a.timeout)
        except Exception as e:
            print("采集失败：%s: %s" % (type(e).__name__, e), file=sys.stderr)
            print("提示：请降级到示例拆解（teardown_fast.py 会自动 --example）", file=sys.stderr)
            return 2
        tpl = fill_from_items(tpl, keywords, items)
        print("演示采集到 %d 条公开摘要（非爆款拆解，需人工深度拆解）" % len(items))
    else:
        print("骨架模式（未联网）：已生成契约模板，请人工按 SKILL.md 第 1 步填钩子/逐镜/音效，"
              "拿不到的字段留空或删除 metrics。")
    out = os.path.abspath(a.out)
    os.makedirs(os.path.dirname(out), exist_ok=True)
    with open(out, "w", encoding="utf-8") as f:
        json.dump(tpl, f, ensure_ascii=False, indent=2)
    print("COLLECT_OUT -> %s" % out)
    return 0


if __name__ == "__main__":
    sys.exit(main())
