# Optional Module: Amap District Geo-Fencing & Liepin MCP

> Read this reference ONLY when the user explicitly needs:
> 1. **Strict district/commute radius filtering** (e.g., within 3 km of a specific tech park or avoiding specific districts); OR
> 2. **Platform-only Liepin supplemental applying** for roles with no verified direct hiring email.
>
> Liepin is NOT the anchor of `job-hunt` — skip this file completely for normal city-wide or remote direct email outreach.

## Table of Contents

1. [MCP Server Setup & Credentials](#1-mcp-server-setup--credentials)
2. [Geo-Fencing & Liepin Batch CLI Commands](#2-geo-fencing--liepin-batch-cli-commands)
3. [Liepin Rate-Limit & Delivery Contract (Verified 2026-08-01)](#3-liepin-rate-limit--delivery-contract-verified-2026-08-01)
4. [Official Reference Links](#4-official-reference-links)

---

## 1. MCP Server Setup & Credentials

| Server | Transport | Capability | Hard Rules |
|---|---|---|---|
| `amap` | `npx` stdio `@amap/amap-maps-mcp-server` | Geocoding, radius POI search, routing, weather | **NEVER** switch back to HTTP URL (`mcp.amap.com` is POST-only; GET-SSE returns 405/500) |
| `liepin` | HTTP `https://open-agent.liepin.com/mcp/user` | Job search, apply, stored resume (header `x-user-token`) | `tools/list` is public — a green connect does NOT prove auth succeeded; always verify by calling `search-jobs` |

- **Environment variables** (reference path only, never echo values): `AMAP_MAPS_API_KEY`, `MCP_LIEPIN_API_KEY`.
- **Key discovery order**: process env → `~/.hermes/.env` → `./.env` → Hermes profile `.env` (or pass `--env <path>` explicitly).
- **Runtime prerequisites**: Node.js ≥ 22 for `npx @amap/amap-maps-mcp-server`; Liepin token expires every **90 days**.
- **Hermes config helper**: If `amap` is missing `timeout: 120` in Hermes `config.yaml` (e.g., `~/.hermes/config.yaml` or profile configs), run:
  ```bash
  python3 scripts/ensure_amap_timeout.py          # dry-run
  python3 scripts/ensure_amap_timeout.py --yes    # apply idempotently
  ```
  For Hermes MCP registration and reload workflow, consult the `native-mcp` skill.

---

## 2. Geo-Fencing & Liepin Batch CLI Commands

```bash
# Forward: radius around target address -> check active Liepin jobs
python3 scripts/geo_job_hunt.py forward \
  --address "目标圆心地址" --radius 3000 --city 杭州 \
  --job "实习|产品|AI|Agent" --max-companies 30 \
  --state-file state.json --diff-only --format json --out /tmp/hunt.json

# Reverse: search jobs -> verify whether company lies inside radius
python3 scripts/geo_job_hunt.py reverse \
  --job "AI产品实习" --city 杭州 --address "目标圆心地址" --radius 3000

# Import hunt results, preview dry-run, apply batch, and check 3-day follow-ups
python3 scripts/apply_tracker.py import-json --input /tmp/hunt.json
python3 scripts/apply_batch.py --hunt /tmp/hunt.json --max 20 --dry-run
python3 scripts/apply_batch.py --hunt /tmp/hunt.json --max 20 --tracker-file apply-list.json
python3 scripts/apply_tracker.py due
```

---

## 3. Liepin Rate-Limit & Delivery Contract (Verified 2026-08-01)

- **Rate-limit behavior**:
  - Official limit is 60 calls/min shared across search, view, resume, and apply.
  - Observed in practice: ~1.2s consecutive calls trigger an **HTTP 200** JSON body containing `「请求过于频繁」`. Recovery appears hourly-scale, and polling every 4 minutes **self-renews the lock**.
- **Built-in script defaults**:
  - Steady interval **`>= 2.0s`** (never set below `1.5s`).
  - Backoff **90–120s** on limit hit; slow recovery (`×0.97`) after successes.
  - **Stop on ≥ 2 consecutive rate limits** (`exit 3`).
  - Quiet watchdog: run `scripts/probe_limit.py` via cron every **6h** (not every few minutes).
  - **Hermes cron symlink trap**: Hermes cron rejects symlinked scripts; after updating source scripts, copy concrete files (`probe_limit.py`, `liepin_common.py`) into the profile scripts folder and verify with `md5sum`.
- **Apply semantics & `OK_UNVERIFIED`**:
  - `user-apply-job` sends only `{jobId, jobKind}` and uses the resume already stored in the Liepin account (does not upload a local PDF).
  - Without a verified live-apply receipt fixture, error-free responses are conservatively labeled `OK_UNVERIFIED`.
  - HR replies arrive via **Liepin App messages + SMS** (not readable via MCP). Close the loop using `python3 scripts/apply_tracker.py due` (default 3-day follow-up reminder).
- **CLI flag naming conventions (backward compatibility)**:
  - `--extra-keywords` is comma-delimited (`,`); `--job` and `--resume-keywords` are pipe-delimited (`|`).
  - Interval/backoff flags are `--liepin-sleep` / `--liepin-backoff` (default 90s) in `geo_job_hunt.py`, and `--sleep` / `--backoff` (default 120s) in `apply_batch.py`.
  - `address` is city-level; `salaryFloor` / `salaryCap` are strings.

---

## 4. Official Reference Links

### Liepin

| Link | Purpose |
|---|---|
| [https://www.liepin.com/mcp/auth#config](https://www.liepin.com/mcp/auth#config) | Generate/renew Liepin token (90 days; re-fetch on `401`) |
| [https://www.liepin.com/mcp/server](https://www.liepin.com/mcp/server) | Official FAQ: capability limits, 60/min quota, App/SMS feedback |
| [https://open-agent.liepin.com/mcp/user](https://open-agent.liepin.com/mcp/user) | MCP JSON-RPC endpoint (`tools/list` is public POST, no key) |
| [https://github.com/liepin-tech-2026/liepin-job-mcp](https://github.com/liepin-tech-2026/liepin-job-mcp) | Official repo README cross-check |

### Amap

| Link | Purpose |
|---|---|
| [https://developer.amap.com/api/mcp-server/gettingstarted](https://developer.amap.com/api/mcp-server/gettingstarted) | Amap MCP Server `npx` stdio quickstart |
| [https://lbs.amap.com/api/mcp-server/create-project-and-key](https://lbs.amap.com/api/mcp-server/create-project-and-key) | Create `AMAP_MAPS_API_KEY` |
| [https://lbs.amap.com/api/webservice/guide/api/search](https://lbs.amap.com/api/webservice/guide/api/search) | `place/around` REST parameters & response schema |
| [https://lbs.amap.com/api/webservice/guide/api/georegeo](https://lbs.amap.com/api/webservice/guide/api/georegeo) | Geocoding REST response schema |
| [https://registry.npmjs.org/@amap/amap-maps-mcp-server](https://registry.npmjs.org/@amap/amap-maps-mcp-server) | npm package metadata (use registry API when npmjs page returns 403) |
