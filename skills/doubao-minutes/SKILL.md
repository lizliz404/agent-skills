---
name: doubao-minutes
description: "Transcribe a voice recording (m4a/aac/mp3/wav) with Doubao 语音妙记 → 转录纪要 (timestamps, speakers, summary, chapters, todo, Q&A). Use whenever Liz says 妙记, 转录, 录音转文字, 语音笔记, 地下室走路复盘, 手机录音, transcribe this recording, or hands over an audio file to turn into text. Do NOT hunt for keys, skills or references: run the command below."
version: 1.0.0
license: MIT
---

# Doubao 语音妙记 (one command)

**Run directly:** `doubao-minutes <recording.m4a>`   (first check: `doubao-minutes --check`)

That is the whole procedure. Defaults: workdir `~/.cache/doubao-minutes/<stem>`, title = file stem, drafts in `<workdir>/out/` (`<title>-转录纪要.md`, `录音清单.md`). Override with `--title "26.12.19-主题"`, `--out-dir`, `--fixes fixes.json`.

Facts you must not rediscover:

- **Key:** fixed file `~/.agents/secrets/bytedance-volcengine-doubao.env` (`DOUBAO_API_KEY`). The script reads it itself. Never `cat`/echo it, never ask Liz where it is.
- **Why an upload exists:** the minutes API takes `Input.Offline.FileURL` only (no base64/binary), so the script remuxes to ADTS AAC, puts a private temp object on R2, presigns 3 h, submits **once**, polls, downloads, validates, deletes the object. All automatic and resumable; it never resubmits once a TaskID exists.
- **Cost:** one real run bills (≈¥1 for 28 min). Use `--dry-run` (probe + plan, offline) or `--render-only --workdir D` (offline, from saved `results/*.json`) to test. Never submit a second task for the same recording.
- **Not this script's job:** the 整理稿 (文字整理师 step, rules in `~/thinkerdoerprompter/events/AGENTS.md`).
- Contract, parameters, failure recovery: `../doubao-tts/references/doubao-minutes.md`. Plain verbatim text without summaries: Flash ASR in `../doubao-tts/SKILL.md`.

If `doubao-minutes` is not on PATH: `~/.agents/skills/doubao-minutes/scripts/doubao-minutes`, or `ln -sf` that file into `~/.local/bin/`.
