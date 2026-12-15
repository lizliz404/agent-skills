---
name: job-hunt
description: "Use when running an active job or internship search: sourcing roles, fixing resume attachment delivery or NDA checks, sending paced applications, or triaging replies and bounces. Skip generic career advice and resume polishing."
version: 7.0.0
license: MIT
disable-model-invocation: true
---

# Job Hunt Workflow (`job-hunt` v7.0.0)

## Read On Demand

Read only the branch and reference you need for the user's current state. Do not run the whole loop when parts already exist.

**First Turn for Beginners:** When a user simply pastes this link and asks for help job hunting or applying, ask only 3 plain questions: (1) target role & city/remote preference, (2) whether they already have a resume or rough notes, and (3) which AI client & mailbox they use. Do not dump internal jargon (`Tier 1/2/3`, `DoH`, `MX`, `gws`, `NDA gate`) in turn 1 — run those checks quietly under the hood.

- **No target list** → Step 1, then Step 3–4.
- **Targets, emails unverified** → Step 1.2 + Step 3.
- **Verified targets + resume PDF/URL + connected mailbox** → Step 4 only.
- **Replies or bounces arriving** → Step 5 only.
- **No mailbox connector and no CLI** → Tier 3 manual packet, or connect a mailbox first.

## Execution Tiers

| Tier | Runtime | Path |
|---|---|---|
| **1 — Connectors / Connected Apps** (default, zero CLI) | ChatGPT, Claude, Grok Bot, WorkBuddy, 豆包工作, QQ Agent Mail | Built-in mailbox connectors + web search + cloud PDF generation. Mailbox and attachment support differ by client; verify before sending. |
| **2 — Local CLI** (optional) | Claude Code, Codex, OpenCode, Pi, Devin with shell + authenticated `gws` | Stdlib Python: `verify_targets_mx.py` → `gws_dispatch.py` → `triage_inbox.py`. |
| **3 — Manual Packet** | No mailbox connector or CLI yet | Verified target table + per-company drafts + clean PDF for manual send. |

Client matrix: [references/connectors-mailboxes.md](references/connectors-mailboxes.md). Tier 2 flags and scripts: [references/cli-gws-dispatch.md](references/cli-gws-dispatch.md).

## Step 1: Sourcing

1. **Collect active openings** from CN and global open channels: 实习僧, Bonjour, V2EX, 牛客, xboss, global boards, company Careers pages, X, 即刻, WeChat OA, web search. Drop closed, stale, or below-floor roles immediately.
2. **Trace the official hiring email** on the company's own Careers page, official post, or founder's post.
   - Never guess emails (`hr@`, `jobs@`, `campus@`).
   - Cross-check aggregator mirrors (e.g. `upcv.tech`); they have listed fabricated and typo domains that bounce as `NXDOMAIN`.
   - No verified email → move the role to the Platform-Only Queue (ATS form / Liepin web / Boss / WeChat).
3. **Read X / social images**: founders often put city, role, or email in a photo or poster while the text says nothing. Scan broad hiring intent (`招人`, `找队友`, `looking for`, `join us`, `DM`, `发简历`) and inspect the media: Grok Bot reads X media natively; other agents can fetch JSON + lossless image URLs via `https://api.fxtwitter.com/<handle>/status/<id>` and read them with vision.

Platform `curl` friendliness, V2EX `data-cfemail` decoding, global channels: [references/sourcing-channels.md](references/sourcing-channels.md).

## Step 2: Resume Artifact, Hosted Link & NDA Gate

1. **Build one clean PDF** from a structured source (HTML/CSS or TOML + build script) or a cloud sandbox. Use a normal filename (`姓名-简历.pdf`, not `v3_final_2026`).
2. **Also host the same PDF at a stable public HTTPS URL** (personal site, unlisted Drive, portfolio page) and confirm it opens logged out.
   - ChatGPT and Claude native Gmail connectors cannot practically attach a newly generated PDF. Use the hosted URL, save a draft and attach manually, or send through an attachment-capable channel (Grok Bot to Gmail/Outlook, WorkBuddy QQ Mail, QQ Agent Mail, `gws` CLI, or a mail client). Never write "PDF 已附" unless the sent message carries the file.
3. **Run both assertions before any send**:
   - Positive: name, contact info, and public link are accurate.
   - Negative (NDA gate): zero confidential client names, internal codenames, unreleased metrics, or private tokens in the PDF, filename, subject, body, or hosted URL. If hit, stop and fix.

Mailbox capability matrix, Gmail vs Fastmail JMAP vs QQ Mail, and why Gmail is the default (free + widest connector support, not the most open protocol): [references/connectors-mailboxes.md](references/connectors-mailboxes.md).

## Step 3: Pre-Send Cleaning & Domain Verification

Three bad-domain hard bounces in one burst can trip Gmail `5.7.1` and block healthy targets in the same wave.

1. Remove blacklisted companies, closed postings, below-floor roles, and anyone already emailed (`in:sent to:<email>`).
2. Verify recipient domains:
   - **Tier 2**: `python3 scripts/verify_targets_mx.py targets.md --skip-strikethrough` (parallel Google DoH MX; drop `NXDOMAIN`, re-check `NO_MX` on the official site).
   - **Tier 1 / 3**: confirm the email domain matches the company's live official site, or query `https://dns.google/resolve?name=<domain>&type=MX`. Send unverified domains to the Platform-Only Queue.
3. Pick the delivery route for this batch up front: direct PDF attachment, hosted URL only, or drafts for manual attachment.

## Step 4: Outreach Copy & Paced Dispatch

**Copy contract** — every email is a 3–4 sentence human note:

- **Subject**: follow any JD format verbatim (e.g. `【岗位 + 城市 + 姓名】`, `应聘岗位-姓名-到岗时间`). Otherwise `姓名｜应聘方向（1–2 个可验证硬信号 · 城市）`.
- **Sentence 1**: who you are + the exact role/track.
- **Sentence 2**: 1–2 concrete projects or deliverables tailored to the team, with links.
- **Sentence 3**: hosted resume link + clean PDF attachment where supported + WeChat/direct contact. Omit "PDF 已附" if the channel cannot attach.
- **Keep out**: full resume repetition, unrelated backstory, AI clichés ("AI 正在重塑行业", "虽然我是在校生但我学习能力很强").

Sanitized example:

```text
主题：张三｜AI 产品与增长实习（独立工具站日活 5k · 杭州）

你好，我是张三，想申请贵团队的 AI 产品 / 增长实习生。
我独立上线过两个基于工作流的 Web 小工具（示例：https://example.com/work），覆盖从需求拆解到海外社媒获客的全链路。
在线简历：https://example.com/resume.pdf（同名 PDF 已附），如合适可随时约聊，微信：your-wechat-id。
```

**Dispatch guardrails (all tiers)** — ~20 consecutive same-attachment sends plus 3 bounces tripped consumer Gmail `550 5.7.1 Message rejected`:

1. Preview the verified batch or save drafts; get user confirmation before live sending.
2. Deduplicate against the current batch and Sent (`in:sent to:<email>`).
3. Send at most 8 emails per batch, 15–30 seconds apart; defer overflow to the next wave.
4. On `5.7.1`, `Message blocked`, a `mailer-daemon` rate-limit bounce, or 2 consecutive failures, stop immediately, log what went out, and wait for cooldown.

**By tier**: Tier 2 runs `python3 scripts/gws_dispatch.py` (defaults to `--dry-run`; enforces the NDA gate, MX skip, `in:sent` dedup, batch cap, jitter, async bounce probe, receipt log; see [references/cli-gws-dispatch.md](references/cli-gws-dispatch.md)). Tier 3 delivers one send-ready packet.

## Step 5: Reply & Bounce Triage

Scan non-sent mail (`newer_than:7d -in:sent`) and sort into three queues:

1. **Human replies** — match to the sent log and surface immediately for follow-up.
2. **Auto-acks** — log as pending and keep watching the thread.
3. **Hard bounces** — act by cause: `NXDOMAIN` drop and re-verify on the official site; `550 5.1.1` find an alternate official email or move to the Platform-Only Queue; `5.7.1` cool down and resend later in a small batch; anything else inspect manually.

Tier 2: `python3 scripts/triage_inbox.py --days 7 --sent-log ./sent-log.md --out ./inbox-triage.md`.

## References

| File | Read when... |
|---|---|
| [references/sourcing-channels.md](references/sourcing-channels.md) | Checking CN platform `curl` access, global channels, mirror-site traps, or X image reading |
| [references/connectors-mailboxes.md](references/connectors-mailboxes.md) | Choosing a Tier 1 client/mailbox, attachment support, hosted resume URL, Gmail vs Fastmail JMAP vs QQ Mail |
| [references/cli-gws-dispatch.md](references/cli-gws-dispatch.md) | Running Tier 2 scripts, flags, async bounce probe, script inventory, `gws` quirks |
| [README.md](README.md) | Quick start, prerequisites, unit tests |
