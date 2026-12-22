#!/usr/bin/env python3
"""Preview, add or audit the collaboration files of one Git working tree."""
import argparse
import datetime as dt
import os
from pathlib import Path
import re
import stat
import subprocess
import sys

TEMPLATES = Path(__file__).resolve().parents[1] / "assets" / "templates"
FILES = (
    "README.md", "AGENTS.md", "PROGRESS.md", "HANDOFF.md",
    "docs/PRD.md", "docs/phase-01/PRD.md", "docs/ARCHITECTURE.md",
    "docs/DECISIONS.md", "docs/TASKS.md", ".github/pull_request_template.md",
)
TOKEN = re.compile(r"\{\{(PROJECT|GOAL|DATE|BRANCH|BASE|AGENT)\}\}")
TASK = re.compile(r"T-[0-9]{3,}")
STATES = {"TODO", "IN_PROGRESS", "BLOCKED", "REVIEW", "DONE"}
EMPTY = {"", "-", "—", "待定", "待补", "待核实", "待填写", "待确认"}


def git(root, *args, allowed=(0,)):
    env = {k: v for k, v in os.environ.items() if not k.startswith("GIT_")}
    proc = subprocess.run(
        ["git", "-C", str(root), "-c", "core.fsmonitor=false", *args],
        capture_output=True, encoding="utf-8", errors="replace", env=env,
    )
    if proc.returncode not in allowed:
        raise ValueError(proc.stderr.strip() or f"Git 读取失败 {args[0]}")
    return proc.stdout.rstrip("\n")


def file_kind(path):
    try:
        meta = path.lstat()
    except FileNotFoundError:
        return "missing"
    if stat.S_ISLNK(meta.st_mode) or getattr(meta, "st_file_attributes", 0) & 0x400:
        raise ValueError(f"拒绝符号链接或重解析点 {path}")
    if stat.S_ISDIR(meta.st_mode):
        return "directory"
    if stat.S_ISREG(meta.st_mode):
        return "file"
    raise ValueError(f"拒绝特殊文件 {path}")


def inspect(root, relative):
    path = root / relative
    for parent in reversed(path.relative_to(root).parents):
        if file_kind(root / parent) == "file":
            raise ValueError(f"父路径不是目录 {root / parent}")
    kind = file_kind(path)
    if kind == "directory":
        raise ValueError(f"目标文件名已被目录占用 {path}")
    return kind == "file"


def metadata(root, args):
    head = git(root, "rev-parse", "--verify", "--quiet", "HEAD", allowed=(0, 1))
    branch = git(root, "symbolic-ref", "-q", "--short", "HEAD", allowed=(0, 1))
    if not head and not branch:
        raise ValueError("无法确定 Git 基线")
    values = {
        "PROJECT": args.name if args.name is not None else root.name,
        "GOAL": args.goal if args.goal is not None else "项目目标待确认。",
        "DATE": (args.date or dt.datetime.now(dt.timezone.utc).date()).isoformat(),
        "BRANCH": branch or "DETACHED", "BASE": head or "UNBORN",
        "AGENT": args.agent,
    }
    for key, value in values.items():
        if (not value.strip() or not value.isprintable() or len(value) > 300
                or any(c in value for c in ("{{", "}}", "<", ">", "]("))):
            raise ValueError(f"{key} 需要 1–300 个可打印的单行纯文本字符，不能含模板或链接标记")
    return values


def render(values):
    result = {}
    for path in FILES:
        src = (TEMPLATES / (path + ".tmpl")).read_text(encoding="utf-8")
        output = TOKEN.sub(lambda m: values[m.group(1)], src)
        if not output.strip() or "{{" in output or "}}" in output:
            raise ValueError(f"模板为空或有未识别变量 {path}")
        result[path] = output
    return result


def audit_tasks(docs, errors):
    rows = {}
    table = docs.get("docs/TASKS.md", "")
    for line in table.splitlines():
        if not line.strip().startswith("|"):
            continue
        cells = [v.strip() for v in line.strip().strip("|").split("|")]
        if cells[0] == "ID" or re.fullmatch(r":?-+:?", cells[0]):
            continue
        if len(cells) != 8 or not TASK.fullmatch(cells[0]):
            errors.append(f"任务行格式错误，需 8 列及 T-001 形式的编号 {cells[0]}")
            continue
        key, title, deps, state, owner, branch, base, evidence = cells
        if key in rows:
            errors.append(f"重复编号 {key}")
        rows[key] = [] if deps == "-" else re.split(r"[,，]\s*", deps)
        if not title or state not in STATES:
            errors.append(f"{key} 缺少名称或状态无效")
        if not re.search(rf"^### {key}\b", table, re.M):
            errors.append(f"{key} 缺少任务卡")
        if state != "TODO":
            if owner in EMPTY or branch in EMPTY or not re.fullmatch(
                r"UNBORN|[0-9a-fA-F]{7,64}", base
            ):
                errors.append(f"{key} 缺少负责人、分支或有效基准")
        if state in {"BLOCKED", "REVIEW", "DONE"}:
            if evidence in EMPTY:
                errors.append(f"{key} 缺少证据或阻塞说明")
            for path in ("PROGRESS.md", "HANDOFF.md"):
                if not re.search(rf"^## [^\n]*\b{key}\b", docs.get(path, ""), re.M):
                    errors.append(f"{key} 缺少 {path} 二级标题记录")
    if not rows:
        errors.append("未找到任务台账数据行")
    for key, deps in rows.items():
        for dep in deps:
            if dep not in rows or dep == key:
                errors.append(f"{key} 依赖不存在或指向自身 {dep}")


def audit(root, exists):
    errors, docs = [], {}
    for path in FILES:
        if not exists[path]:
            errors.append(f"缺失 {path}")
            continue
        content = (root / path).read_text(encoding="utf-8-sig")
        docs[path] = content
        if not content.strip() or TOKEN.search(content):
            errors.append(f"文件为空或存在未替换变量 {path}")
    if "AGENTS.md" not in docs.get("README.md", ""):
        errors.append("请在保留原文的前提下为 README.md 增加 AGENTS.md 入口")
    for path in ("PROGRESS.md", "HANDOFF.md", "docs/TASKS.md"):
        if path not in docs.get("AGENTS.md", ""):
            errors.append(f"AGENTS.md 尚未引用 {path}")
    audit_tasks(docs, errors)
    for error in errors:
        print(f"FAIL {error}", file=sys.stderr)
    if errors:
        return 1
    print(f"OK {len(FILES)} 份文件与任务记录通过结构检查。验收证据需要人工核实。")
    return 0


def run(args):
    if file_kind(args.target) != "directory":
        raise ValueError("请指定已创建的 Git 工作区根目录")
    root = args.target.resolve(strict=True)
    if file_kind(root / ".git") == "missing" or not root.samefile(
        git(root, "rev-parse", "--show-toplevel")
    ):
        raise ValueError("目标必须是 Git 工作区根目录")
    exists = {path: inspect(root, path) for path in FILES}
    if args.check:
        return audit(root, exists)

    planned = render(metadata(root, args))
    missing = [path for path in FILES if not exists[path]]
    if missing:
        tracked = git(root, "ls-files", "-z", "--", *missing)
        removed = git(root, "diff", "--cached", "--name-only", "-z",
                      "--diff-filter=D", "--", *missing)
        ignored = git(root, "check-ignore", "--", *missing, allowed=(0, 1)).replace("\n", "\0")
        if tracked or removed or ignored:
            paths = (tracked + removed + ignored).strip("\0").replace("\0", ", ")
            raise ValueError(f"有跟踪文件缺失、已暂存删除或被忽略的目标，请先核查 {paths}")

    print(f"目标 {root}")
    for path in FILES:
        if exists[path]:
            print(f"KEEP   {path}")
        elif args.apply:
            # Recheck immediately before writing. Exclusive creation never truncates a file.
            if inspect(root, path):
                raise ValueError(f"出现并发写入，请重新检查 {path}")
            (root / path).parent.mkdir(parents=True, exist_ok=True)
            with (root / path).open("x", encoding="utf-8", newline="\n") as out:
                out.write(planned[path])
            print(f"CREATE {path}")
        else:
            print(f"PLAN   {path}")
    print("已写入缺失项，请复核差异并执行 --check。" if args.apply
          else "仅预览。加 --apply 写入缺失项。")
    return 0


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("target", type=Path, help="已克隆或已 git init 的工作区根目录")
    parser.add_argument("--name", help="项目名，默认取目录名")
    parser.add_argument("--goal", help="仓库所有者提供的单行目标")
    parser.add_argument("--agent", default="初始化工具", help="交接署名")
    parser.add_argument("--date", type=dt.date.fromisoformat, help="YYYY-MM-DD，默认 UTC 当天")
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--dry-run", action="store_true", help="预览，默认模式")
    mode.add_argument("--apply", action="store_true", help="仅新建缺失文件")
    mode.add_argument("--check", action="store_true", help="只读检查文件结构和任务记录")
    try:
        return run(parser.parse_args())
    except (OSError, ValueError) as exc:
        print(f"ERROR {exc}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main())
