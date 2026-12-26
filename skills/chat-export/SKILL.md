---
name: chat-export
description: >-
  Export chat logs and personal data from Arena, Claude, Genspark, 元宝, 豆包,
  and 幕布. Use when finding one exported conversation or note, or when
  re-running an export. Scripts live in this skill. The Markdown and its index
  stay in ~/thinkerdoerprompter.
---

# Chat export

This skill is how to export chats and 幕布, and how to find one file after it has been exported. The exported Markdown and its index stay in the notes repo, next to each other.

Diaries and morning summaries are not exports. Their paths are in `~/thinkerdoerprompter/AGENTS.md`.

## Where things are

| | Path |
|---|---|
| Chat Markdown, attachments, cookies, `index.json`, `INDEX.md` | `~/thinkerdoerprompter/chats/<name>/` |
| 幕布 Markdown, images, `manifest.json`, `INDEX.md` | `~/thinkerdoerprompter/pre-notes/mubu/` (repo root, not under `chats/`) |
| Older 幕布 text that is not byte-identical, and its manifest | `~/thinkerdoerprompter/pre-notes/mubu/_原始结构/` |
| Notion export | `~/thinkerdoerprompter/pre-notes/notion/` |
| Scripts | this skill: `chats/yuanbao/`, `chats/arena/export.py`, `chats/yuanbao-2/run.sh`, `mubu/tools/` |

`<name>` is `arena`, `arena-2`, `claude`, `claude-2`, `genspark`, `genspark-2`, `yuanbao`, `yuanbao-2`, `aistudio`, or `doubao`.

An index field named `md` is relative to that directory. Doubao's source file is `conversations.txt` in `chats/doubao/`. `derived/` is a slice of it.

## Find one conversation

```bash
jq -r '.conversations[] | [(.createdAt // "")[0:10], .title, .md] | @tsv' \
  ~/thinkerdoerprompter/chats/arena-2/index.json | head
jq -r '.conversations[] | [.file[0:10], .group, .title] | @tsv' \
  ~/thinkerdoerprompter/chats/yuanbao/index.json | head
jq -r '.docs[] | [.group, .name, .md] | @tsv' \
  ~/thinkerdoerprompter/pre-notes/mubu/manifest.json | head
rg -n --color=never '关键词' ~/thinkerdoerprompter/chats/yuanbao/md ~/thinkerdoerprompter/pre-notes/mubu/md
```

Open the one `md` path the index names. Account notes such as `user.md` stay beside the Markdown.

## Re-export

Scripts write Markdown and the index into the same directory. Set `YUANBAO_META` or `ARENA_META` only when the index must go somewhere else. Setting only `YUANBAO_OUT` or `ARENA_OUT` writes everything there.

```bash
# 元宝第二账号。cookie 已在内容目录，且被 gitignore。
~/.agents/skills/chat-export/chats/yuanbao-2/run.sh
```

Yuanbao: `chats/yuanbao/{export,render,media,audit}.py`. Arena: `chats/arena/export.py`. AI Studio: `chats/aistudio/{export,decode,cookies_from_chrome}.py` (zero-click cookie decrypt from local Chrome profile; `--authuser 1` for liz041218888@gmail.com). 幕布: `mubu/tools/`. A fresh export may write `raw/` beside the Markdown while it runs. Render deletes a 元宝 JSON once its Markdown exists. Do not keep a JSON copy of text that already has Markdown, and do not copy cookies into this skill.

After any chat export, run `python3 ~/thinkerdoerprompter/tools/normalize_chats.py` so new Markdown files are bucketed into `md/YY-MM/DD_短标题.md` (redundant year-month, hash suffixes, and ugly punctuation stripped) with synced `index.json`/`INDEX.md`.
