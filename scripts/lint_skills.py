#!/usr/bin/env python3
"""Mechanical repo hygiene guardrail for public skills under skills/."""
from __future__ import annotations

import argparse
import re
import subprocess
import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
SKILLS_DIR = REPO_ROOT / "skills"

FORBIDDEN_PATTERNS: list[tuple[str, re.Pattern[str]]] = [
    ("personal Linux path (/home/liz/)", re.compile(r"/home/liz/")),
    ("hardcoded server path (/home/ubuntu/)", re.compile(r"/home/ubuntu/")),
    ("Hermes home path (~/.hermes)", re.compile(r"~/\.hermes\b")),
    ("Hermes profile path (.hermes/profiles)", re.compile(r"\.hermes/profiles\b")),
    ("Hermes secrets path (.hermes/secrets)", re.compile(r"\.hermes/secrets\b")),
]
GMAIL_RE = re.compile(r"\b([A-Za-z0-9._%+-]+)@gmail\.com\b", re.IGNORECASE)
SAFE_GMAIL_LOCALS = {"example", "user", "you", "your-email", "your.email", "name", "alice", "bob"}
REF_LINK_RE = re.compile(r"\]\((references/[^)\s]+)\)")
FRONTMATTER_HERMES_RE = re.compile(r"(?m)^\s*hermes\s*:")
SKIP_DIRS = {"__pycache__", ".git", "node_modules", ".venv", "venv"}


def collect_files(repo: Path, include_all: bool) -> list[Path]:
    if not include_all:
        raw = subprocess.check_output(["git", "-C", str(repo), "ls-files", "-z", "skills/"])
        return sorted(
            repo / rel
            for rel in (p.decode("utf-8") for p in raw.split(b"\0") if p)
            if (repo / rel).is_file()
        )
    files: list[Path] = []
    for p in sorted((repo / "skills").rglob("*")):
        if not p.is_file():
            continue
        if any(part in SKIP_DIRS for part in p.parts):
            continue
        files.append(p)
    return files


def check_frontmatter(skill_md: Path, max_lines: int, strict_lines: bool, errors: list[str], warnings: list[str]) -> None:
    rel = skill_md.relative_to(REPO_ROOT)
    text = skill_md.read_text(encoding="utf-8")
    lines = text.splitlines()
    if len(lines) > max_lines:
        msg = f"{rel}: {len(lines)} lines exceeds {max_lines}-line budget"
        (errors if strict_lines else warnings).append(msg)

    if not text.startswith("---\n") and not text.startswith("---\r\n"):
        errors.append(f"{rel}: missing YAML frontmatter opening '---'")
        return
    parts = text.split("---", 2)
    if len(parts) < 3:
        errors.append(f"{rel}: unterminated YAML frontmatter")
        return
    fm = parts[1]
    if not re.search(r"(?m)^name:\s*\S+", fm):
        errors.append(f"{rel}: frontmatter missing 'name'")
    if not re.search(r"(?m)^description:\s*\S+", fm):
        errors.append(f"{rel}: frontmatter missing 'description'")
    if FRONTMATTER_HERMES_RE.search(fm):
        errors.append(f"{rel}: frontmatter contains forbidden 'hermes:' metadata block")

    skill_dir = skill_md.parent
    for target in sorted(set(REF_LINK_RE.findall(text))):
        clean_target = target.split("#", 1)[0]
        if not (skill_dir / clean_target).exists():
            errors.append(f"{rel}: broken reference link '{target}'")


def check_file_hygiene(path: Path, errors: list[str]) -> None:
    rel = path.relative_to(REPO_ROOT)
    if "vendor" in rel.parts:
        return
    try:
        raw = path.read_bytes()
    except OSError:
        return
    if b"\x00" in raw[:4096]:
        return
    try:
        text = raw.decode("utf-8")
    except UnicodeDecodeError:
        return
    for lineno, line in enumerate(text.splitlines(), 1):
        for label, pat in FORBIDDEN_PATTERNS:
            if pat.search(line):
                errors.append(f"{rel}:{lineno}: contains {label}")
        for match in GMAIL_RE.finditer(line):
            if match.group(1).lower() not in SAFE_GMAIL_LOCALS:
                errors.append(f"{rel}:{lineno}: contains personal Gmail address '{match.group(0)}'")


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Lint public agent skills for structure and portability hygiene.")
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--tracked-only", action="store_true", default=True, help="Scan git-tracked files under skills/ (default).")
    mode.add_argument("--all", dest="include_all", action="store_true", help="Scan all files under skills/ including untracked.")
    parser.add_argument("--exclude-skill", action="append", default=[], metavar="NAME", help="Exclude a skill dir by name (repeatable).")
    parser.add_argument("--max-lines", type=int, default=600, help="SKILL.md line-count budget (default: 600).")
    parser.add_argument("--strict-lines", action="store_true", help="Treat SKILL.md line-count warnings as errors.")
    args = parser.parse_args(argv)

    excluded = set(args.exclude_skill)
    files = collect_files(REPO_ROOT, include_all=args.include_all)
    by_skill: dict[str, list[Path]] = {}
    for f in files:
        rel = f.relative_to(SKILLS_DIR)
        skill_name = rel.parts[0]
        if skill_name in excluded:
            continue
        by_skill.setdefault(skill_name, []).append(f)

    errors: list[str] = []
    warnings: list[str] = []

    for skill_name, skill_files in sorted(by_skill.items()):
        skill_dir = SKILLS_DIR / skill_name
        root_skill_md = skill_dir / "SKILL.md"
        nested_skill_md = skill_dir / "skill" / "SKILL.md"
        if nested_skill_md.is_file():
            errors.append(f"skills/{skill_name}/skill/SKILL.md: nested skill/ directory forbidden; flatten to skills/{skill_name}/SKILL.md")
        if not root_skill_md.is_file():
            errors.append(f"skills/{skill_name}/: missing root SKILL.md")
        else:
            check_frontmatter(root_skill_md, args.max_lines, args.strict_lines, errors, warnings)
        for path in skill_files:
            check_file_hygiene(path, errors)

    for w in warnings:
        print(f"WARN:  {w}")
    for e in errors:
        print(f"ERROR: {e}")

    print(f"Checked {len(by_skill)} skills ({sum(len(v) for v in by_skill.values())} files): {len(errors)} error(s), {len(warnings)} warning(s).")
    return 1 if errors else 0


if __name__ == "__main__":
    raise SystemExit(main())
