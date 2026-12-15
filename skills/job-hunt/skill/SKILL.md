---
name: job-hunt
description: "Use when helping with an active job or internship search where a generic chat answer is not enough: scouting live roles and verified hiring emails across CN/global boards, careers pages, or X/Jike; fixing resume-PDF attachment delivery and NDA checks; sending paced human-style applications without Gmail 5.7.1 blocks; or triaging application replies and bounces. Skip for generic career advice or resume polishing, and do not run the full pipeline when the user already has verified targets + resume + a working mailbox — open only the branch needed."
version: 6.1.2
author: Liz + Hermes
license: MIT
metadata:
  hermes:
    tags: [jobs, internships, job-hunt, outreach, resume, gmail, gws, dns-mx, triage, x, amap, liepin, mcp]
    related_skills: [native-mcp]
disable-model-invocation: true
---

# AI Job Hunt Workflow v6.1.2 (`job-hunt`)

## 10× First-Principles Rule — Outcome First, Pipeline Never Ceremonial

- The deliverable is **real hiring conversations**, not completing Steps 1→5 in order. A skill is leverage, not a checklist.
- Reading `SKILL.md` once — or only the one reference you need — is often enough. If the minimum conditions already exist (**targets + resume PDF/URL + connected mailbox**), act directly and open only the needed branch: sourcing-only, resume/connector check, pacing/send, or triage-only.
- Ask the cheapest question each time: "What is the shortest path to a verified, human-style application in a real inbox?" Skip satisfied steps; never force `gws`, MX scripts, or sourcing ceremony when a connector plus a hosted PDF URL finishes the job.
- If the request is generic career advice, resume polishing, or an already-ready send batch, answer directly without loading the whole workflow.

**What This Skill Is — Scouting Map + Guidelines, Not CLI Handcuffs**
- **Scouting map + open input**: pre-scouted fetchable-vs-closed channels, resume/attachment/NDA rules, anti-`5.7.1` pacing and triage. Liepin is one optional source; pull from CN boards (实习僧 / Bonjour / V2EX / 牛客 / xboss), global boards & Careers pages, X, 即刻, WeChat OA, or Web Search.
- **AI resume**: HTML/TOML → clean PDF, or cloud-sandbox PDF; always also host a public HTTPS URL (ChatGPT/Claude Gmail connectors cannot practically attach new PDFs — Step 2).
- **Connectors first**: ChatGPT, Claude, Grok Bot, WorkBuddy, 豆包工作, QQ Agent Mail differ — verify the attachment path in [references/connectors-mailboxes.md](references/connectors-mailboxes.md); `gws` CLI is an optional local accelerator. Gmail is the default because it is free + universally supported by consumer connectors, not because its protocol is the most open (Fastmail JMAP is technically cleaner; CN users can use QQ Mail connectors / Agent Mail).

---

## Step 0: Pick the Minimum Path

Do only what the current state requires:

- **City/role idea, no target list** → Step 1 → Step 3–4.
- **Targets, but unverified emails** → Step 1.2 + Step 3.
- **Verified targets + resume PDF/URL + connected mailbox** → Step 4 only (copy, dedup, paced dispatch); if unsure about connector attachment, open Step 2 first.
- **Replies/bounces arriving** → Step 5 only.

Runtime tiers — use what already exists; do **not** force extra setup:

| Tier | Best For / Runtime | Mailbox & Execution Path | Extra Reference |
|---|---|---|---|
| **Tier 1 — Connectors / Connected Apps** *(Default · Zero CLI)* | **ChatGPT** (Web Search + cloud PDF + Gmail/Outlook; **no outgoing attachments**), **Grok Bot** (native X + web + Gmail/Outlook with file attachments), **Claude** (Gmail connector; read/send text), **WorkBuddy** (QQ Mail; overseas Gmail/Outlook), **豆包工作** (QQ/NetEase Mail), **QQ Agent Mail** (`agent.qq.com`) | Built-in Connectors + Web Search + cloud sandbox. Zero local CLI or Google Cloud setup. Verify the outgoing attachment path before sending (Step 2). | `references/connectors-mailboxes.md` · optional `references/sourcing-channels.md` |
| **Tier 2 — Optional Local CLI Automation** | Claude Code, Codex, Hermes, Pi, Devin, OpenCode with local shell + authenticated `gws` | Stdlib Python scripts: `verify_targets_mx.py` → `gws_dispatch.py` (async bounce probe) → `triage_inbox.py`. | `references/cli-gws-dispatch.md` |
| **Tier 3 — Manual Packet & Optional Modules** | No email connector yet, or strict district geo-fencing / Liepin supplement | Verified target table + 3–4 sentence drafts + clean PDF for 1-click human dispatch. | Optional: `references/optional-geo-liepin.md` |

---

## Step 1: Multi-Channel Sourcing (Open Input)

Run a **two-step high-leverage loop**:

1. **Collect active openings first**: Search or fetch recent roles from open CN + global channels (实习僧 / Bonjour / V2EX / 牛客 / xboss / global boards / company Careers pages / X / 即刻 / WeChat OA). Immediately drop closed, stale, or below-floor roles.
2. **Trace the official hiring email**: Find the public hiring address on the company's official Careers page, official post, or founder's original post.
   - **Never guess emails** (`hr@`, `jobs@`, `campus@`) when no public source lists one.
   - **Never trust third-party mirror domains blindly**: Aggregator mirrors (e.g., `upcv.tech`) have published fabricated/typo domains (`*-tech.com`, `*.ai`) that bounce with `NXDOMAIN` and damage sender reputation. Always cross-check mirror emails against the company's live official site.
   - **No verified email?** Move the role to a **Platform-Only Queue** (ATS form / Liepin / Boss / WeChat) instead of forcing a guessed address.
3. **Fix the X / Social visual blind spot**: Founders often put city, role, or email inside an **office wall photo or poster image** while tweet text says nothing. Build a founder/builder seed list in the target domain/city, scan broad hiring intent (`招人`, `找队友`, `looking for`, `join us`, `DM`, `发简历`) — not just `"city + intern"` — then read images: **Grok Bot** reads X media natively; other agents fetch JSON + lossless image URLs via `https://api.fxtwitter.com/<handle>/status/<id>` and inspect with vision.

> Need the CN platform `curl`-friendliness table (HTTP 200 vs 418/WAF/login walls), V2EX `data-cfemail` decoding, or global channel tactics? Read [references/sourcing-channels.md](references/sourcing-channels.md).

---

## Step 2: Lightweight AI Resume, Hosted Link & NDA Gate

Before drafting emails, prepare one clean reusable application artifact:

1. **Fast clean PDF**: Maintain one structured source file (HTML/CSS or TOML + build script) OR let a cloud-sandbox agent (ChatGPT, Claude, Grok Bot) draw a print-ready PDF, producing:
   - A clean PDF with a normal filename (e.g., `姓名-简历.pdf` — no `v3_final_2026` noise).
   - **A stable public HTTPS URL** for the same PDF (personal site `https://your-site/resume.pdf`, public/unlisted Drive, or portfolio page). ChatGPT/Claude native Gmail connectors cannot practically attach new PDFs, so this link carries the resume; confirm it opens logged-out.
2. **Match the attachment path to the connector** (full matrix in [references/connectors-mailboxes.md](references/connectors-mailboxes.md)):
   - **Can attach a prepared PDF**: Grok Bot (to Gmail/Outlook drafts), WorkBuddy QQ Mail connector, QQ Agent Mail, `gws` CLI, or manual send in any mail client.
   - **No practical outgoing PDF attachment**: ChatGPT / Claude native Gmail connectors. Use the hosted resume URL, OR save a draft and attach manually in Gmail, OR route sending through an attachment-capable connector above. Never claim "PDF attached" unless the sent message carries the file.
3. **Run two mandatory assertions before any send**: Positive check — name, contact info, public link are accurate. Negative check (NDA gate) — zero confidential client names, internal codenames, unreleased metrics, or private tokens in the PDF, filename, subject, body, or hosted URL; if hit, **STOP and fix**.

---

## Step 3: Pre-Send Cleaning & Email Verification

Clean the target list before sending (why: hitting 3 bad-domain hard bounces in a burst can trip consumer Gmail `5.7.1` protection and block valid targets in the same wave):

1. Remove blacklisted companies, closed postings, roles below salary/location floor, and anyone already emailed (`in:sent to:<email>`).
2. Verify recipient domains:
   - **Tier 2 (CLI)**: Run `python3 scripts/verify_targets_mx.py targets.md --skip-strikethrough` (parallel Google DoH MX check; drop `NXDOMAIN`, re-check `NO_MX` on official site).
   - **Tier 1 / Tier 3 (No CLI)**: Confirm the email domain matches the company's live official site/Careers page (or query `https://dns.google/resolve?name=<domain>&type=MX` if web fetch is available). Drop unverified domains into the Platform-Only Queue.
3. **Confirm the delivery route for this batch**: Decide up front whether Tier 1 will (a) attach the PDF directly, (b) include the hosted resume URL only, or (c) create drafts for manual attachment. Do not discover the attachment gap mid-batch.

---

## Step 4: Human-Style Copy & Anti-`5.7.1` Dispatch

### Outreach Copy Contract (Exact Shape)

Write every email as a **3–4 sentence human note** using these exact slots:

- **Subject**:
  - If the JD specifies a format (e.g., `【岗位 + 城市 + 姓名】`, `应聘岗位-姓名-到岗时间`), follow it **100% verbatim** so HR/ATS filters accept it.
  - Otherwise use: `姓名｜应聘方向（1–2 个可验证硬信号 · 城市）`.
- **Sentence 1**: Who I am + the exact role/track applied for.
- **Sentence 2**: 1–2 concrete projects or deliverables tailored to this team, with clickable link(s).
- **Sentence 3**: Hosted resume link + clean PDF attachment when the channel supports attachments (`姓名-简历.pdf`) + WeChat / direct contact. If the connector cannot attach files, send the hosted link only and do not write "PDF 已附".
- **Keep out**: repeating the whole resume, unrelated personal backstory, and AI clichés ("AI 正在重塑行业", "虽然我是在校生但我学习能力很强").

**Sanitized Example**:
```text
主题：张三｜AI 产品与增长实习（独立工具站日活 5k · 杭州）

你好，我是张三，想申请贵团队的 AI 产品 / 增长实习生。
我独立上线过两个基于工作流的 Web 小工具（示例：https://example.com/work），覆盖从需求拆解到海外社媒获客的全链路。
在线简历：https://example.com/resume.pdf（同名 PDF 已附），如合适可随时约聊，微信：your-wechat-id。
```

### Universal Dispatch Guardrails (ALL Tiers)

Real testing: ~20 consecutive same-attachment emails plus 3 bounces tripped consumer Gmail **`550 5.7.1 Message rejected`** and blocked healthy targets in the same batch. Enforce on **every tier**:

1. **Preview / Draft first**: Always show the verified batch (or save to Gmail Drafts) and get user confirmation before live sending.
2. **Deduplicate**: Check both the current batch and the Sent folder (`in:sent to:<email>`) so no target gets double-emailed.
3. **Pace in small waves**: Send at most **8 emails per batch** with **15–30 seconds** between sends. Defer overflow to the next wave.
4. **Stop on bounce (Circuit Breaker)**: If Gmail returns `5.7.1` / `Message blocked` / a `mailer-daemon` rate-limit bounce, or 2 consecutive sends fail, **STOP immediately**, log what went out, and wait for cooldown before retrying valid domains.

### Dispatch by Tier

- **Tier 1 (Email Connector)**: Draft/send via the connected mailbox (Gmail / Outlook / QQ Mail / Agent Mail) obeying all 4 guardrails; keep a simple sent log (Company, Email, Subject, Timestamp/Thread). Match the sender to the verified attachment path: **Grok Bot** attaches prepared PDFs to Gmail/Outlook; **WorkBuddy** sends local files via QQ Mail; **ChatGPT / Claude** Gmail connectors send text only — use the hosted resume URL or drafts + manual attach. CN users: WorkBuddy / 豆包工作 QQ Mail connectors, or **QQ Agent Mail** (`agent.qq.com`, isolated, OAuth CLI, 50 sends/day, 20 MB / 50 attachments).
- **Tier 2 (CLI `gws`)**: Run `python3 scripts/gws_dispatch.py` (defaults to `--dry-run`; enforces NDA gate, MX skip, `in:sent` dedup, `--batch-size 8`, 15–30s jitter, post-send async `mailer-daemon` bounce probe, and Markdown receipt log). See [references/cli-gws-dispatch.md](references/cli-gws-dispatch.md).
- **Tier 3 (Manual / Fallback)**: Deliver one clean send-ready packet (verified target table + per-company copy-paste Subject/Body + NDA-checked PDF) for 1-click human dispatch.

---

## Step 5: Reply & Bounce Triage Loop

After sending, scan non-sent messages (`newer_than:7d -in:sent`) and sort every thread into 3 queues:

1. **Human Replies**: Match back to the sent log by email/company and surface immediately for human follow-up.
2. **Auto-Acks**: ATS / HR auto-receipts — log as pending (keep watching the thread in case a human replies later).
3. **Hard Bounces** (action by root cause):
   - `NXDOMAIN` → fake/dead domain; drop and re-verify on the company's official website.
   - `550 5.1.1 / Address not found` → wrong alias; find an alternate official email or move to Platform-Only Queue.
   - `5.7.1 rate-block` → recipient domain is healthy; cool down and re-send singly/small-batch later.
   - `Other bounce` → inspect diagnostic manually.

- **Tier 1**: Query the connected mailbox (`newer_than:7d -in:sent` or equivalent recent inbox filter) and bucket results into the 3 queues above.
- **Tier 2**: Run `python3 scripts/triage_inbox.py --days 7 --sent-log ./sent-log.md --out ./inbox-triage.md`.
- **Tier 3**: Ask the user to paste reply/bounce headers or review their mailbox using the 3 queues above.

---

## Red Flags — STOP Before Proceeding

- Attempting to force `gws` CLI / Google Cloud Console setup when the user can simply connect Gmail / QQ Mail via **Connectors / Connected Apps** (Tier 1) or wants Tier 3 drafts.
- Guessing `hr@` / `jobs@` or sending to a mirror-site email without official-domain verification.
- Skipping the NDA negative check on resume PDF, filename, subject, body, or hosted URL.
- Sending more than 8 emails in one wave, skipping `in:sent` dedup, or continuing after a `5.7.1` / `mailer-daemon` bounce.
- Saying "PDF attached" when sending through ChatGPT / Claude native Gmail connectors — they do not attach a newly generated PDF; use the hosted resume URL or draft + manual attach.
- Assuming every client connects every mailbox: ChatGPT has Gmail/Outlook (not QQ Mail); 豆包工作 has QQ/NetEase Mail (no Gmail); WorkBuddy has QQ Mail domestically and Gmail only on overseas builds; Grok Bot has Gmail/Outlook.
- Claiming Gmail is the most agent-friendly mail protocol — Fastmail JMAP is technically cleaner; Gmail wins on being free + universally supported by consumer connectors.
- Putting personal PII, real target lists, or NDA terms into an open-source skill repo.

---

## References (Load Only When Needed)

| File | Read When... |
|---|---|
| [references/sourcing-channels.md](references/sourcing-channels.md) | Checking CN platform `curl` crawlability (实习僧/Bonjour/V2EX/牛客/xboss/猎聘/脉脉/拉勾/Boss), global open channels, mirror-site traps, or X/`api.fxtwitter.com` image reading |
| [references/connectors-mailboxes.md](references/connectors-mailboxes.md) | Choosing a Tier 1 client/mailbox, verifying outgoing attachment support (ChatGPT/Claude gaps vs Grok Bot/WorkBuddy/Agent Mail), hosting the resume PDF, or comparing Gmail vs Fastmail JMAP vs QQ Mail |
| [references/cli-gws-dispatch.md](references/cli-gws-dispatch.md) | Running **Tier 2** CLI scripts (`verify_targets_mx.py`, `gws_dispatch.py` flags & async bounce probe, `triage_inbox.py`, full 9-script inventory, `gws` quirks & links) |
| [references/optional-geo-liepin.md](references/optional-geo-liepin.md) | User explicitly asks for **district/commute radius geo-fencing (Amap)** or **Liepin MCP** supplemental batch applying |
| [README.md](README.md) | Installing on a new machine, checking Tier 1/2/3 prerequisites, or running unit tests |
