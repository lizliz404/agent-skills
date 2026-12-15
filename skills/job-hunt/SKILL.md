---
name: job-hunt
description: "Use when running an active job or internship search — from clarifying target roles, city/commute (optional Amap MCP), and co-building or sharpening a resume, to multi-source role hunting, email verification, paced outreach, and reply/bounce triage."
version: 7.1.0
license: MIT
disable-model-invocation: true
---

# Job Hunt Workflow (`job-hunt` v7.1.0)

## Step 0: Read First, Then Meet the User Where They Are

Before asking anything, inspect the user's message, attached files, and available tools silently. **Hide all internal labels** (`Tier 1/2/3`, `DoH`, `MX`, `gws`, `NDA gate`) from beginners; run technical checks quietly under the hood.

- **Power-user bypass (Read On Demand)**: if the user already brings what a step needs, skip onboarding silently and jump straight to the matching branch:
  - **No target list yet** → Step 1 (after clarifying target + resume).
  - **Targets ready, emails unverified** → Step 1.2 + Step 3.
  - **Verified targets + resume PDF/URL + ready mailbox** → Step 4 only.
  - **Replies or bounces arriving** → Step 5 only.
- **Guided Conversation Mode (when the user starts open-ended, e.g. pastes this link and says "帮我找工作/实习")**:
  - Act like a sharp, grounded partner unfolding the search step by step — **never** dump a questionnaire or setup checklist on turn 1.
  - **1-question discipline**: echo what you already know, give a 1-line reason if helpful, ask **one** focused question at a time, and stop to wait for their reply. End suggested options with an open escape hatch ("直接说你的想法也行").
  - **Natural unfolding order**:
    1. **Role & location**: if missing, ask what kind of role/internship and which city (or remote) they are aiming for — if they have no idea yet, offer to work backwards from what they have done. Once a city is named, casually offer **optional Amap geo/commute filtering** ("如果想卡住处/园区通勤圈，发个大概位置我可以用高德地图帮你筛；不挑位置就直接按城市/远程搜，很多公司官网和招聘帖也会标地址").
    2. **Resume state**: before hunting or applying, check where their resume stands — **no resume yet** → offer to co-build one together from scratch; **already have a resume** → offer to read and sharpen it so it presents them solidly; **already solid / "直接找岗"** → skip straight ahead.
    3. **Mailbox / client readiness (just-in-time)**: only bring up mailbox connectors or local CLI when moving into outreach or inbox triage. If no mailbox is connected yet, explain what connecting unlocks and offer either quick setup or copy-ready email drafts as a zero-friction fallback.

## Execution Tiers (Internal Routing)

| Tier | Runtime | Path |
|---|---|---|
| **1 — Connectors / Connected Apps** (default, zero CLI) | ChatGPT, Claude, Grok Bot, WorkBuddy, 豆包工作, QQ Agent Mail | Built-in mailbox connectors + web search + cloud PDF generation. Attachment support differs by client; verify before sending. |
| **2 — Local CLI** (optional) | Claude Code, Codex, OpenCode, Pi, Devin with shell + authenticated `gws` | Stdlib Python: `verify_targets_mx.py` → `gws_dispatch.py` → `triage_inbox.py`. |
| **3 — Manual Packet** | No mailbox connector or CLI yet | Verified target table + per-company drafts + clean PDF for manual send. |

Client & mailbox matrix: [references/connectors-mailboxes.md](references/connectors-mailboxes.md). Tier 2 flags and scripts: [references/cli-gws-dispatch.md](references/cli-gws-dispatch.md).

## Step 1: Sourcing (+ Optional Amap Location / Commute)

1. **Collect active openings** from CN and global open channels: 实习僧, Bonjour, V2EX, 牛客, xboss, global boards, company Careers pages (often the best direct source for startups), X, 即刻, WeChat OA, web search. Drop closed, stale, or below-floor roles immediately.
2. **Optional Amap geo/commute module**: if the user wants companies around a specific address/park or wants real door-to-door commute time checked, use Amap MCP (`@amap/amap-maps-mcp-server`, `npx` stdio) — decoupled from any single job board. Details & POI noise filter: [references/optional-amap-geo.md](references/optional-amap-geo.md).
3. **Trace the official hiring email** on the company's own Careers page, official post, or founder's post.
   - Never guess emails (`hr@`, `jobs@`, `campus@`).
   - Cross-check aggregator mirrors (e.g. `upcv.tech`); they have listed fabricated and typo domains that bounce as `NXDOMAIN`.
   - No verified email → move the role to the Platform-Only Queue (ATS form / Liepin web / Boss / WeChat).
4. **Read X / social images**: founders often put city, role, or email in a photo or poster while the text says nothing. Scan broad hiring intent (`招人`, `找队友`, `looking for`, `join us`, `DM`, `发简历`) and inspect media: Grok Bot reads X media natively; other agents can fetch JSON + lossless image URLs via `https://api.fxtwitter.com/<handle>/status/<id>` and inspect with vision.

Platform `curl` friendliness, V2EX `data-cfemail` decoding, global channels: [references/sourcing-channels.md](references/sourcing-channels.md).

## Step 2: Resume Co-Build / Audit, Hosted Link & NDA Gate

Handle by the user's current resume state (full co-build & audit playbook in [references/resume-craft.md](references/resume-craft.md)):

- **No resume yet**: co-build conversationally (1 question/turn — pull concrete projects, deliverables, links; never invent metrics), then export one clean PDF (`姓名-简历.pdf`).
- **Existing resume**: read it first and audit honestly — cut empty self-praise, surface buried proof/links, align top-half evidence to the target role, confirm changes with the user, then export a clean PDF.
- **Already solid**: pass through without unnecessary rewriting.

For every outgoing resume:
1. **Host the same PDF at a stable public HTTPS URL** (personal site, unlisted Drive, portfolio) and confirm it opens logged out.
   - ChatGPT and Claude native Gmail connectors cannot practically attach a newly generated PDF. Use the hosted URL, save drafts and attach manually, or send via an attachment-capable channel (Grok Bot to Gmail/Outlook, WorkBuddy QQ Mail, QQ Agent Mail, `gws` CLI, or a mail client). Never write "PDF 已附" unless the sent message carries the file.
2. **Run positive & negative assertions before any send**: accurate name/contact/public link, and zero confidential client names, internal codenames, unreleased metrics, or private tokens anywhere in the PDF, filename, subject, body, or hosted URL.

Mailbox comparison & why Gmail is the default (free + widest connector support): [references/connectors-mailboxes.md](references/connectors-mailboxes.md).

## Step 3: Pre-Send Cleaning & Domain Verification

Three bad-domain hard bounces in one burst can trip consumer Gmail `5.7.1` and block healthy targets in the same wave.

1. Remove blacklisted companies, closed postings, below-floor roles, and anyone already emailed (`in:sent to:<email>`).
2. Verify recipient domains:
   - **Tier 2**: `python3 scripts/verify_targets_mx.py targets.md --skip-strikethrough` (parallel Google DoH MX; drop `NXDOMAIN`, re-check `NO_MX` on the official site).
   - **Tier 1 / 3**: confirm the email domain matches the company's live official site, or query `https://dns.google/resolve?name=<domain>&type=MX`. Unverified domains go to the Platform-Only Queue.
3. Pick the delivery route for this batch up front: direct PDF attachment, hosted URL only, or drafts for manual attachment.

## Step 4: Outreach Copy & Paced Dispatch

**Copy contract** — every email is a 3–4 sentence human note:

- **Subject**: follow any JD format verbatim (`【岗位 + 城市 + 姓名】`, `应聘岗位-姓名-到岗时间`); otherwise `姓名｜应聘方向（1–2 个可验证硬信号 · 城市）`.
- **Sentence 1**: who you are + exact role/track.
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

**By tier**: Tier 2 runs `python3 scripts/gws_dispatch.py` (defaults to `--dry-run`; enforces NDA gate, MX skip, `in:sent` dedup, batch cap, jitter, async bounce probe, receipt log; see [references/cli-gws-dispatch.md](references/cli-gws-dispatch.md)). Tier 3 delivers one send-ready packet.

## Step 5: Reply & Bounce Triage

Scan non-sent mail (`newer_than:7d -in:sent`) and sort into three queues:

1. **Human replies** — match to the sent log and surface immediately for follow-up.
2. **Auto-acks** — log as pending and keep watching the thread.
3. **Hard bounces** — act by cause: `NXDOMAIN` drop and re-verify on the official site; `550 5.1.1` find an alternate official email or move to the Platform-Only Queue; `5.7.1` cool down and resend later in a small batch; anything else inspect manually.

Tier 2: `python3 scripts/triage_inbox.py --days 7 --sent-log ./sent-log.md --out ./inbox-triage.md`.

## References

| File | Read when... |
|---|---|
| [references/resume-craft.md](references/resume-craft.md) | Co-building a resume from scratch, auditing/sharpening an existing resume, PDF + hosted URL + NDA gate |
| [references/sourcing-channels.md](references/sourcing-channels.md) | Checking CN platform `curl` access, global channels, mirror-site traps, or X image reading |
| [references/optional-amap-geo.md](references/optional-amap-geo.md) | Filtering roles by commute time or discovering nearby companies with Amap MCP |
| [references/connectors-mailboxes.md](references/connectors-mailboxes.md) | Choosing a Tier 1 client/mailbox, attachment support, hosted resume URL, Gmail vs Fastmail JMAP vs QQ Mail |
| [references/cli-gws-dispatch.md](references/cli-gws-dispatch.md) | Running Tier 2 scripts, flags, async bounce probe, script inventory, `gws` quirks |
