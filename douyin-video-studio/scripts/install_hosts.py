# -*- coding: utf-8 -*-
"""一条命令把本 Skill 同步到本机全部 AI 宿主（全宿主通用）。

机制（与主流 Agent Skills 目录约定一致）：
  · 中央库：~/.agents/skills/<name>      ← 实体副本（唯一维护点之一）
  · Codex ：~/.codex/skills/<name>        ← 实体副本
  · 其余宿主（存在才处理）：~/.claude/skills、~/.gemini/skills、~/.cursor/skills、~/.trae/skills、
    ~/.iflow/skills、~/.codebuddy/skills、~/.copilot/skills、~/Doubao/skills
    → Windows 用 NTFS Junction（mklink /J，不需要管理员），macOS/Linux 用 symlink，全部指向中央库。
一份文件全宿主生效：以后只改源目录，重跑本脚本即可（或直接改中央库）。

用法:
  python install_hosts.py                 # 同步 + 校验
  python install_hosts.py --dry-run       # 只看计划
  python install_hosts.py --force         # 目标位置已有同名实体目录时，替换为链接（谨慎）
  python install_hosts.py --json          # 机器可读校验结果
  python install_hosts.py --hosts ~/.claude/skills,~/Doubao/skills   # 只处理指定宿主
退出码：默认 0；加 --strict 时只要有宿主未就绪就返回 1。
"""
import argparse, json, os, re, shutil, subprocess, sys

HOME = os.path.expanduser("~")
COPY_HOSTS = [".agents/skills", ".codex/skills"]
LINK_HOSTS = [".claude/skills", ".gemini/skills", ".cursor/skills", ".trae/skills", ".iflow/skills",
              ".codebuddy/skills", ".copilot/skills", "Doubao/skills"]
IGNORE = shutil.ignore_patterns(".git", "__pycache__", "*.pyc", "*.pyo", ".DS_Store", "Thumbs.db", "*.tmp")


def skill_name(src):
    p = os.path.join(src, "SKILL.md")
    try:
        head = open(p, encoding="utf-8").read(2000)
    except Exception:
        raise SystemExit("找不到 SKILL.md: " + p)
    m = re.search(r"^name:\s*([\w\-]+)\s*$", head, re.M)
    return m.group(1) if m else os.path.basename(src.rstrip("/\\"))


def expand_host(rel):
    """把 ~/.xxx/skills 正确展开成绝对路径。
    注意：Windows 上 os.path.expanduser('~/.claude') 不会展开（正斜杠被当成用户名的一部分），
    会静默变成相对当前目录的路径——这里统一先用 HOME 拼接，再兜底 expanduser。"""
    p = rel.strip()
    if p == "~":
        p = HOME
    elif p.startswith("~/") or p.startswith("~\\"):
        p = os.path.join(HOME, p[2:])
    else:
        p = os.path.expanduser(p.replace("/", os.sep))
    if not os.path.isabs(p):
        p = os.path.join(HOME, p)
    return os.path.abspath(p)


def front_name(path):
    try:
        head = open(path, encoding="utf-8").read(2000)
        m = re.search(r"^name:\s*([\w\-]+)\s*$", head, re.M)
        return m.group(1) if m else ""
    except Exception:
        return ""


def is_link(p):
    try:
        if os.path.islink(p): return True
    except Exception:
        pass
    f = getattr(os.path, "isjunction", None)
    try:
        return bool(f and f(p))
    except Exception:
        return False


def link_target(p):
    try:
        return os.path.realpath(os.readlink(p))
    except Exception:
        return ""


def make_link(link, target):
    os.makedirs(os.path.dirname(link), exist_ok=True)
    if os.name == "nt":
        ps = "New-Item -ItemType Junction -Path '%s' -Target '%s' | Out-Null" % (link.replace("'", "''"), target.replace("'", "''"))
        r = subprocess.run(["powershell", "-NoProfile", "-Command", ps], capture_output=True, text=True, encoding="utf-8", errors="replace")
        if r.returncode != 0:
            raise RuntimeError("junction failed: " + (r.stderr or r.stdout).strip()[:200])
    else:
        os.symlink(target, link)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--skill-dir", default=os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
    ap.add_argument("--hosts", default="", help="逗号分隔的宿主 skills 目录（支持 ~ 展开）；缺省用内置 10 个宿主")
    ap.add_argument("--dry-run", action="store_true")
    ap.add_argument("--force", action="store_true")
    ap.add_argument("--strict", action="store_true")
    ap.add_argument("--json", action="store_true")
    a = ap.parse_args()
    src = os.path.abspath(a.skill_dir)
    name = skill_name(src)
    hosts = [h.strip() for h in a.hosts.split(",") if h.strip()] if a.hosts else (COPY_HOSTS + LINK_HOSTS)
    central = os.path.abspath(os.path.join(HOME, ".agents", "skills", name))
    rows = []
    if os.path.abspath(src) != os.path.abspath(central):
        if not a.dry_run:
            os.makedirs(os.path.dirname(central), exist_ok=True)
            shutil.copytree(src, central, dirs_exist_ok=True, ignore=IGNORE)
        rows.append({"host": "~/.agents/skills (中央库)", "path": central, "mode": "copy", "status": "OK" if (a.dry_run or os.path.isfile(os.path.join(central, "SKILL.md"))) else "FAIL"})
    else:
        rows.append({"host": "~/.agents/skills (中央库=源)", "path": central, "mode": "source", "status": "OK"})
    for rel in hosts:
        hd = expand_host(rel)
        dst = os.path.join(hd, name)
        mode = "copy" if rel in COPY_HOSTS else "link"
        row = {"host": rel, "path": dst, "mode": mode}
        if os.path.abspath(dst) in (os.path.abspath(src), os.path.abspath(central)):
            row["status"] = "OK"; row["note"] = "同中央库"; rows.append(row); continue
        if mode == "copy":
            if a.dry_run:
                row["status"] = "DRY"
            else:
                try:
                    os.makedirs(hd, exist_ok=True)
                    shutil.copytree(src if os.path.abspath(src) != os.path.abspath(central) else central, dst, dirs_exist_ok=True, ignore=IGNORE)
                    ok = os.path.isfile(os.path.join(dst, "SKILL.md")) and front_name(os.path.join(dst, "SKILL.md")) == name
                    row["status"] = "OK" if ok else "FAIL(复制后读不到 SKILL.md)"
                except Exception as e:
                    row["status"] = "FAIL"; row["error"] = str(e)[:120]
            rows.append(row); continue
        # link 模式
        exists = os.path.lexists(dst)
        if exists:
            if is_link(dst):
                cur = link_target(dst)
                if cur == os.path.realpath(central):
                    row["status"] = "OK"; rows.append(row); continue
                if a.dry_run:
                    row["status"] = "RETARGET(dry)"; rows.append(row); continue
                try:
                    os.rmdir(dst) if os.name == "nt" else os.unlink(dst)
                except Exception:
                    try: os.unlink(dst)
                    except Exception: pass
            elif os.path.isdir(dst):
                if not a.force:
                    row["status"] = "SKIP(实体目录已存在，加 --force 才替换)"; rows.append(row); continue
                if a.dry_run:
                    row["status"] = "REPLACE(dry)"; rows.append(row); continue
                shutil.rmtree(dst)
            else:
                row["status"] = "SKIP(同名文件)"; rows.append(row); continue
        if a.dry_run:
            row["status"] = "LINK(dry)"; rows.append(row); continue
        try:
            make_link(dst, central)
            ok = os.path.isfile(os.path.join(dst, "SKILL.md")) and front_name(os.path.join(dst, "SKILL.md")) == name
            row["status"] = "OK" if ok else "FAIL(链接后读不到 SKILL.md)"
        except Exception as e:
            row["status"] = "FAIL"; row["error"] = str(e)[:160]
        rows.append(row)
    ready = sum(1 for r in rows if r["status"] == "OK")
    if a.json:
        print(json.dumps({"skill": name, "source": src, "central": central, "ready": ready, "total": len(rows), "hosts": rows}, ensure_ascii=False, indent=1))
    else:
        print("INSTALL_HOSTS | skill=%s | ready=%d/%d | %s" % (name, ready, len(rows), "DRY-RUN" if a.dry_run else "done"))
        for r in rows:
            print("  [%-8s] %-22s %s%s" % (r["mode"], r["host"], r["status"], ("  <- " + r.get("error", "")) if r.get("error") else ""))
            print("             %s" % r.get("path", ""))
        print("  source :", src)
        print("  central:", central)
        print("  新开宿主会话后生效（已打开的会话启动时只读一次技能表）。")
    bad = [r for r in rows if r["status"] == "FAIL"]
    if a.strict and bad:
        sys.exit(1)


if __name__ == "__main__":
    main()