# Tier 1 Reference: Email Connectors & Mailbox Choices (Verified 2026-12-15)

> Read this when choosing a zero-CLI client/mailbox, deciding how the resume PDF will actually reach the recipient, or comparing Gmail vs Fastmail JMAP vs QQ Mail.
> Consumer connectors change fast. The matrix below reflects vendor docs and hands-on reports available on **2026-12-15**; re-verify before a large batch.

## Table of Contents

1. [Capability Matrix](#1-capability-matrix)
2. [The Attachment Trap (Read This First)](#2-the-attachment-trap-read-this-first)
3. [Hosted Resume URL Recipe](#3-hosted-resume-url-recipe)
4. [Mailbox Comparison: Gmail vs Fastmail JMAP vs QQ Mail](#4-mailbox-comparison-gmail-vs-fastmail-jmap-vs-qq-mail)
5. [Pacing & Triage with Connectors](#5-pacing--triage-with-connectors)

---

## 1. Capability Matrix

| Client / Tier | Mailboxes | Read & send | Outgoing PDF attachment | Notes |
|---|---|---|---|---|
| **ChatGPT** (web; Plus/Pro/Business/Enterprise) | Gmail, Outlook | Search, read, draft, send text | **No** (not documented; hands-on tests June 2026 + open feature request Oct 24, 2026) | Cloud sandbox can generate a PDF but cannot attach it to a Gmail/Outlook send. Gmail sending is web-only, not on Free/Go, and not offered on Plus/Pro in EEA/CH/UK. |
| **Claude** (all plans) | Gmail (+ Google Calendar/Drive) | Search, read, draft, send/reply/forward | **No practical native path** | Reads incoming attachments up to ~12 MB (needs code execution + file creation). Outgoing new attachments are not in the help docs; Microsoft 365 connector rejects attachments in write tools; Gmail `create_draft` accepts attachments only as inline base64 (Nov 24, 2026 schema), which is impractical for a normal PDF. |
| **Grok Bot** | Gmail, Outlook (+ Google Drive/OneDrive) | Search, read, draft, send/reply/forward | **Yes** — can attach files the Bot prepared to a Gmail/Outlook draft and send them | Native X search (no X account needed) + web search. Bot also gets its own `@mail.grokbot.com` address: up to 10 attachments, 10 MB each, 25 MB total, 50 recipients. Best zero-CLI end-to-end path for Gmail users. |
| **WorkBuddy** | QQ Mail; 海外版 adds Outlook/Gmail (Oct 2026) | QQ Mail connector: QR auth, account info, read inbox last month, send, optional delete | **Yes** on QQ Mail (local file as attachment) | Domestic build is Tencent-centric: QQ Mail, Tencent Docs, Tencent Meeting, TAPD, Tencent Drive + custom MCP. Also has its own Agent Mail inbox (`我的邮箱`, `xxx.agent@qq.com`). |
| **豆包工作** (desktop) | QQ Mail, NetEase Mail (no Gmail connector documented) | Read/send/manage attachments via connectors | Use WorkBuddy / QQ Agent Mail / manual attach if exact attachment behavior is unverified | Plain 豆包 chat without a connector only drafts copy. It is **豆包工作** desktop with 连接器 that can send through QQ Mail. Do not claim "豆包 connects Gmail". |
| **QQ Agent Mail** (`agent.qq.com`) | Dedicated `xxx@agent.qq.com` inbox | OAuth CLI via WeChat scan; supports WorkBuddy, 豆包超能模式, Claude Code, Codex, OpenCode, Cursor, etc. | **Yes** — up to 20 MB, 50 attachments | Isolated from your personal QQ mailbox. 1 GB storage, 50 sends/day. Good clean-sender option for CN users. |
| **`gws` CLI** (Tier 2) | Gmail / Google Workspace | Full Gmail API via local shell | **Yes** | Requires Python 3.10+, local shell, and working `gws` OAuth; see `cli-gws-dispatch.md`. |

---

## 2. The Attachment Trap (Read This First)

The single most common false assumption in Tier 1:

> "I asked ChatGPT to draw a PDF resume in its cloud sandbox, then send the email with Gmail connected — done."

**No.** ChatGPT's native Gmail/Outlook connector cannot attach files to outgoing mail. Claude's Gmail connector sends and reads mail, but does not expose a practical "attach a newly generated PDF" path either. If you send that way, the recipient gets a text-only email; the PDF stays in the sandbox.

Three reliable ways out, in order of preference:

1. **Host the resume PDF at a stable public HTTPS URL** and put it in the email body (works in every client, including ChatGPT/Claude).
2. **Create a draft, then attach the PDF manually** in Gmail/Outlook before sending (best when HR/ATS may require a real attachment).
3. **Route sending through an attachment-capable channel**: Grok Bot, WorkBuddy QQ Mail connector, QQ Agent Mail, `gws` CLI, or manual client.

Never write "PDF 已附" unless you verified the sent message actually carries the file. For high-stakes targets, send the hosted link **and** attach the PDF where the channel allows it.

---

## 3. Hosted Resume URL Recipe

- Put the file at a stable path you control: `https://your-site/resume.pdf` (e.g. `https://example.com/resume.pdf`) or a permissioned/unlisted Drive link.
- Filename should be clean: `姓名-简历.pdf` (no `v3_final_2026` noise).
- Open the URL in a private window (logged-out) and confirm it loads; check that link sharing is not accidentally exposing a whole folder.
- Re-check the same negative NDA gate on the hosted file: no confidential client names, internal codenames, unreleased metrics, private tokens.
- Keep the link identical across the batch so you can spot stale uploads.

---

## 4. Mailbox Comparison: Gmail vs Fastmail JMAP vs QQ Mail

| Mailbox | Strengths | Weaknesses | Best for |
|---|---|---|---|
| **Gmail** | Free; human-familiar; **the broadest consumer connector ecosystem** (ChatGPT, Claude, Grok Bot, WorkBuddy overseas, custom MCPs); good search operators; Google Drive for hosting. | Consumer burst protection (`5.7.1`) can block healthy targets after bounces; local CLI needs OAuth/Cloud setup; native ChatGPT/Claude connectors lack outgoing attachments. | Most ordinary users and anyone whose clients already connect Gmail. |
| **Fastmail (JMAP)** | Technically the most agent-friendly: JMAP (RFC 8620/8621/9610), pure HTTP+JSON, scoped revocable API tokens, no OAuth review maze, existing MCP/skills; $5/mo, custom domains, privacy-focused. | Costs money; far fewer consumer connectors; recipients see a non-Gmail address. | Agent-native personal infrastructure, people with their own domain, headless/local agents. |
| **QQ Mail (personal)** | Free; ubiquitous in China; official connectors from WorkBuddy and 豆包工作; human-familiar to CN HR. | Legacy automation is IMAP/SMTP + authorization code, with risk-control lockouts; personal inbox exposure. Prefer connectors or Agent Mail over scripting the personal inbox. | CN users who already live in QQ Mail and want a one-click connector. |
| **QQ Agent Mail** | Dedicated agent identity; OAuth CLI; isolated from personal mail; attachments 20 MB / 50 files; 50 sends/day; works with many agents. | One more address; HR replies land in Agent Mail (forward or check via agent). | CN users who want a clean, isolated sender without exposing personal QQ mail. |

**Bottom line:** Gmail is the right *default* because it is free and every consumer agent connects it — not because its API is the most open. If someone asks for the most agent-friendly protocol, the honest answer is Fastmail JMAP. For CN users without Gmail access, WorkBuddy / 豆包工作 QQ Mail connectors or QQ Agent Mail are the realistic starting points.

---

## 5. Pacing & Triage with Connectors

- **Draft first**: ask the agent to show the batch or save drafts; review recipients, subject, body, and attachment path before any send.
- **Same anti-`5.7.1` rules apply**: ≤8 per wave, 15–30 seconds apart, dedup against `in:sent`, stop immediately on `5.7.1` / `Message blocked` / `mailer-daemon` bounce.
- **Verify the sent item**: open the Sent message and confirm the hosted link works and, when applicable, the attachment filename is present.
- **Triage query**: ask the connector to pull non-sent mail (`newer_than:7d -in:sent` or equivalent) and bucket into human replies / auto-acks / hard bounces. If the connector lacks labels or advanced filters, read in small recent batches and classify manually.
- **Remember the mailbox is the bottleneck, not the client**: switching from ChatGPT to Claude to Grok does not reset Gmail's outbound limits. Cool down or use a second clean mailbox/Agent Mail after a `5.7.1`.
