# Tier 2 Reference: CLI Automation (`gws` + Stdlib Python Scripts)

> Read this reference ONLY when running **Tier 2 (Terminal CLI Automation)** with local shell access, Python ≥ 3.10, and an authenticated `gws` CLI.
> Zero-CLI users (ChatGPT Gmail connector, Grok Bot, Claude MCP) do NOT need `gws` or Google Cloud setup — stay on Tier 1 in `SKILL.md`.

## Table of Contents

1. [MX Preflight: `scripts/verify_targets_mx.py`](#1-mx-preflight-scriptsverify_targets_mxpy)
2. [Anti-`5.7.1` Dispatch: `scripts/gws_dispatch.py`](#2-anti-571-dispatch-scriptsgws_dispatchpy)
3. [Inbox Reply & Bounce Triage: `scripts/triage_inbox.py`](#3-inbox-reply--bounce-triage-scriptstriage_inboxpy)
4. [Full Script Inventory (Stdlib Only)](#4-full-script-inventory-stdlib-only)
5. [Verified Field Lessons & Official Links](#5-verified-field-lessons--official-links)

---

## 1. MX Preflight: `scripts/verify_targets_mx.py`

Extracts emails from Markdown, CSV, JSON, or stdin, deduplicates by domain, and queries Google DoH (`https://dns.google/resolve?name=<domain>&type=MX`) in parallel.

- **Statuses**:
  - `OK_MX`: Valid MX record present (excluding RFC 7505 Null MX `0 .`).
  - `NXDOMAIN`: Domain does not exist (DNS `Status=3`) — **must drop or re-verify on the official website**.
  - `NO_MX`: Domain exists but has no MX record (or advertises `0 .` null MX).
  - `ERROR`: DNS `SERVFAIL` or network timeout.
- **Exit Codes**:
  - `0`: Gate passed.
  - `1`: Input/parse error or zero emails extracted.
  - `2`: Gate blocked (`NXDOMAIN` / `ERROR`, or `NO_MX` unless `--allow-no-mx`).

```bash
# Check Markdown target table (skip ~~eliminated~~ rows), enforce exit-code gate
python3 scripts/verify_targets_mx.py targets.md --skip-strikethrough

# Check JSON/CSV/stdin with structured JSON output
python3 scripts/verify_targets_mx.py targets.json --json

# Allow NO_MX and block only NXDOMAIN / ERROR
python3 scripts/verify_targets_mx.py targets.csv --allow-no-mx
```

Run `python3 scripts/verify_targets_mx.py --help` for all flags.

---

## 2. Anti-`5.7.1` Dispatch: `scripts/gws_dispatch.py`

### Why These Defenses Exist (Verified 2026-12-14)

Sending ~20 consecutive direct-application emails with the same PDF attachment from a consumer Gmail account — while hitting 3 hard bounces (`NXDOMAIN` fake domains + nonexistent mailbox) — immediately tripped Gmail's outbound burst protection **`550 5.7.1 Message rejected`** (`https://support.google.com/mail/?p=69585`), causing subsequent emails to completely healthy MX domains in the same run to bounce as collateral damage.

### Built-in Guardrails (7 Defenses)

| Guardrail | Default Behavior | Details |
|---|---|---|
| **Safe dry-run default** | `--dry-run` | Never touches Gmail send/draft unless `--send` or `--draft` is explicitly passed |
| **NDA / forbidden-word gate** | `--forbidden` / `--forbidden-file` | Scans `subject`, `body`, and attachment filename; any hit aborts the entire batch (`exit 2`) |
| **MX preflight filter** | Enabled (`--no-check-mx` to disable) | Automatically skips `NXDOMAIN` (`--strict-mx` also skips `NO_MX` / `ERROR`) |
| **Batch + `in:sent` dedup** | Always dedups batch; checks `in:sent` on send/draft | Runs `gws gmail +triage --query "in:sent to:<email>"` before sending to prevent duplicate outreach |
| **Batch cap + jitter** | `--batch-size 8`, `--min-delay 15`, `--max-delay 30` | Caps live wave at 8 (extras marked `DEFERRED_BATCH_LIMIT`), sleeps 15–30s randomly between sends |
| **Post-send async bounce probe** | Enabled (`--async-bounce-wait 5`, disable via `--no-check-async-bounce`) | Polls inbox for `mailer-daemon` limit bounces right after sending and trips circuit breaker early |
| **Circuit breaker + receipt log** | Trips on `5.7.1` / `Message blocked` / 2 consecutive errors (`exit 3`) | Halts remaining tasks immediately and writes every sent Gmail Message ID to Markdown receipt log |

### Task JSON Schema (`tasks.json`)

Accepts a top-level list or `{"tasks": [...]}`:

```json
[
  {
    "company": "Example Team",
    "to": "hiring@example.com",
    "subject": "张三｜AI 产品实习（独立作品集 · 杭州）",
    "body": "你好，我是张三...\n在线简历：https://example.com/resume.pdf\n微信：your-wechat-id",
    "attach": "./resume-clean.pdf"
  }
]
```

### Commands

```bash
# 1. Dry-run preview (validates fields, attachment, NDA words, dedup, MX — sends nothing)
python3 scripts/gws_dispatch.py --tasks tasks.json \
  --forbidden "ConfidentialClientA,InternalProjectX"

# 2. Save to Gmail Drafts for human review first
python3 scripts/gws_dispatch.py --tasks tasks.json \
  --forbidden-file ./nda-terms.txt \
  --draft --log-out ./sent-log-draft.md

# 3. Live batched send (<=8 per wave, 15-30s jitter, in:sent dedup, async bounce probe, receipt log)
python3 scripts/gws_dispatch.py --tasks tasks.json \
  --forbidden-file ./nda-terms.txt \
  --send --batch-size 8 --min-delay 15 --max-delay 30 \
  --log-out ./sent-log.md
```

Run `python3 scripts/gws_dispatch.py --help` for all flags.

---

## 3. Inbox Reply & Bounce Triage: `scripts/triage_inbox.py`

Fetches non-sent Gmail messages (default `newer_than:7d -in:sent`) and sorts them into actionable buckets:

1. **Human Replies**: Cross-references `--sent-log` to map back to company names for immediate follow-up.
2. **Auto-Acks**: ATS / HR auto-confirmations logged as pending (if a real human replies later on the same thread, it surfaces in bucket 1).
3. **Hard Bounces** (classified by root cause with original recipient extracted):
   - `NXDOMAIN` → Drop fake domain, re-check official website + `verify_targets_mx.py`.
   - `Address not found` (`550 5.1.1` / `user unknown`) → Look for alternate official email or move to platform-only queue.
   - `5.7.1 rate-block` → Target domain is valid; cool down and re-send singly/small-batch later.
   - `Other bounce` → Inspect diagnostic text manually.

```bash
# Scan last 7 days, match sent log, output Markdown triage report
python3 scripts/triage_inbox.py --days 7 --sent-log ./sent-log.md --out ./inbox-triage.md

# Scan last 3 days as JSON (including other notifications/subscriptions)
python3 scripts/triage_inbox.py --days 3 --include-other --json
```

---

## 4. Full Script Inventory (Stdlib Only)

All 9 bundled scripts require only Python 3.10+ standard library (zero `pip install`):

| Script | Tier / Role | Purpose |
|---|---|---|
| `scripts/verify_targets_mx.py` | **Tier 2 · Preflight** | Extract emails from md/csv/json/stdin, parallel Google DoH MX check (`OK_MX`/`NXDOMAIN`/`NO_MX`), exit gate |
| `scripts/gws_dispatch.py` | **Tier 2 · Dispatch** | Safe dry-run default; NDA gate, dedup, MX skip, `in:sent` check, anti-`5.7.1` pacing, async bounce probe, receipt log |
| `scripts/triage_inbox.py` | **Tier 2 · Triage** | Pull recent non-sent Gmail messages and split human replies / auto-acks / classified hard bounces |
| `scripts/geo_job_hunt.py` | Optional · Geo-Fence | Amap radius company discovery ↔ Liepin open jobs (`forward`/`reverse`/diff/md\|json\|html) |
| `scripts/liepin_common.py` | Optional · Liepin Lib | `.env` discovery, SSE/HTTP client, rate-limit detector, adaptive `LiepinClient` |
| `scripts/apply_batch.py` | Optional · Liepin Apply | Hunt JSON → `user-apply-job` (marks unverified success as `OK_UNVERIFIED`) |
| `scripts/apply_tracker.py` | Optional · Tracker | Local application ledger (`add`/`list`/`set`/`due`/`export`/`import-json`) |
| `scripts/probe_limit.py` | Optional · Watchdog | Quiet Liepin rate-limit probe + `probe_state.json` diagnostics |
| `scripts/ensure_amap_timeout.py` | Optional · Config Fix | Idempotently add `amap.timeout: 120` to Hermes `config.yaml` |

---

## 5. Verified Field Lessons & Official Links

- **`gws` stderr keyring noise**: `gws` may print keyring/config notices to stderr or prefix stdout; JSON parsers should tolerate non-JSON leading/trailing lines (already handled in `gws_dispatch.py` and `triage_inbox.py`).

| Reference | When to Consult |
|---|---|
| [https://dns.google/resolve](https://dns.google/resolve) | Google DoH JSON API used by `verify_targets_mx.py` (`type=MX`) |
| `gws gmail +send --help` / `+triage --help` / `+read --help` | Exact `gws` CLI flags for sending, `in:sent` lookup, and message reading |
| [https://support.google.com/mail/?p=69585](https://support.google.com/mail/?p=69585) | Gmail `5.7.1` outbound rate-block and cooldown guidance |
| `https://api.fxtwitter.com/<handle>/status/<id>` | Fetch full X tweet JSON and lossless image URLs for multimodal reading |
