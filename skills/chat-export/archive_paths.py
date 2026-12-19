"""Export scripts live next to this file.
Markdown, attachments, cookies, and the indexes live in ~/thinkerdoerprompter.
"""

from __future__ import annotations

import os
from pathlib import Path

REPO = Path.home() / "thinkerdoerprompter"
SKILL = Path(__file__).resolve().parent


def chats(name: str) -> Path:
    return REPO / "chats" / name


def mubu() -> Path:
    return REPO / "mubu"


def split_roots(env_out: str, env_meta: str, name: str) -> tuple[Path, Path]:
    """Return (content, index_dir).

    By default both are ~/thinkerdoerprompter/chats/<name>. Markdown,
    attachments, cookies, and index.json / INDEX.md stay together. Raw JSON
    exists only while an export is running. If only OUT is set, both are that
    path. Set META as well to write the index somewhere else.
    """
    if os.environ.get(env_out):
        content = Path(os.environ[env_out])
        meta = Path(os.environ[env_meta]) if os.environ.get(env_meta) else content
        return content, meta
    content = chats(name)
    return content, content
