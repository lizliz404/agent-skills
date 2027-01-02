# Persistent coordination, typed run ledger, and autonomy rules

This reference replaces the legacy `fleet-orch` receipt loop (`secretary`, `boss`, `fleet-report`, `queue.md`, `HANDOFF-*.md`, and `npd/receipts/*.md`) with two compact layers built for Paseo.

## Two-layer state architecture

Keep state split between a durable append-only event log and live Paseo plus GitHub metadata.

1. Durable event log in `~/.local/state/paseo-ledger/<campaign>.jsonl` (overridable with `--ledger` or `PASEO_LEDGER_DIR`), read and written only through `scripts/paseo-ledger`.
2. Live coordination pointers in Paseo `update_workspace(metadata=...)`, Paseo agent `labels`, and GitHub PR bodies or comments via `scripts/fleet-gh`.

Never write prose status receipts into local `receipts/*.md` files. Heavy evidence (command logs, test output, rendered screenshots, diffs) attaches to the GitHub PR and is referenced by URL from the ledger.

### Concurrency and crash safety

Concurrent Paseo subagents must not corrupt a shared state file.

- For single-coordinator updates, run `paseo-ledger record ...`. The script acquires an exclusive `fcntl.flock` lock on `<ledger>.lock` and fsyncs one JSON line.
- For parallel subagents finishing at the same time, pass `--drop`. The script writes one atomic file into `<ledger>.d/` via temp-file rename so parallel actors never share a write target.
- Every read command (`status`, `workspace-patch`, `validate`) deterministically merges `<ledger>.jsonl` and `<ledger>.d/*.json` sorted by `(ts, sequence)` and deduplicates by `event_id`.
- Run `paseo-ledger compact` at shift boundaries to fold drop-files into the main JSONL atomically.

## Ledger event schema (`paseo.ledger/v1`)

The ledger accepts five closed event kinds. Any record that violates a structural rule fails with exit code `2`.

| Kind | Required fields | Enforced structural invariants |
|---|---|---|
| `probe` | `id`, `repo`, `head_sha` | Converts `env-truth-probe --json` directly via `--from-probe-stdin`. Computes `drift` when `origin_main_sha` and `live_sha` are both present. |
| `task` | `id`, `status`, `evidence_bucket`, `summary` | `status` is one of `open`, `in_progress`, `pr_open`, `verified`, `merged`, `blocked`, `closed`. `evidence_bucket` is one of `live_verified`, `local_only`, `diagnosed`, `unverified`. Rejects `verified` or `merged` when `evidence_bucket` is `unverified`. Caps `summary` at 240 chars. |
| `qa` | `id`, `live_sha`, `scores`, `p0_count`, `verdict` | Computes `min_score` and `mean_score` from `scores`. Rejects `PASS_9OF10` if `min_score < 9.0`, `p0_count > 0`, `held_out_passed` is false, `turns_count < 3`, `human_guard_passed` is false, or `session_url` is not `https://`. Accepts `--guard-json <path>`, `--cost-usd`, `--latency-s`, `--replicates`, and `--held-out-passed/--held-out-failed`. Requires at least one blocker for `CONTINUE_LOOP`. |
| `decision` | `id`, `category`, `question` | `category` is closed to `product_fork`, `money_billing`, `irreversible_prod`, `external_account`. Open decisions require at least two `options` and a `recommendation`. |
| `handoff` | `id`, `from_agent`, `reason`, `head_sha`, `next_command`, `summary` | `reason` is one of `context_reset`, `shift_end`, `blocked`, `completed`. Caps `summary` at 240 chars to prevent multi-page handoff chains. |

### Version-bound staleness

Evidence is bound to the exact SHA that produced it. When `paseo-ledger status` or `workspace-patch` projects current state, it checks the latest recorded `probe`.

- If a `qa` record's `live_sha` differs from the latest probed `live_sha`, the renderer sets `qa_stale: true` and prints `[STALE]`.
- If an active `task` record's `head_sha` differs from the latest probed `origin_main_sha`, the renderer sets `stale: true` and marks the task `[STALE]`.

A stale `PASS_9OF10` never counts as current ship proof.

## Paseo native metadata and labels

Sync the projected ledger summary into the active Paseo workspace so both Liz and cold-start agents see live status immediately from `list_workspaces`.

1. Generate the exact metadata patch:
   ```bash
   scripts/paseo-ledger --campaign npd workspace-patch
   ```
2. Pass the resulting JSON object into Paseo MCP `update_workspace(workspaceId=..., metadata=...)`. The patch lives under a single top-level key (`paseo_ledger`) and never clobbers other workspace metadata keys such as `issues`.
3. Tag spawned Paseo subagents with structured `labels` (`role`, `campaign`, `task_id`, `target_sha`) and leave `notifyOnFinish: true` so the coordinator wakes on completion without polling.
4. Watch open PRs with Paseo `subscribe_change_request` instead of a shell polling loop.

## Anti-pseudo-decision autonomy rule

Separate reversible engineering work from real human decisions. Do not ask Liz permission for positive-EV reversible chores.

### Execute autonomously via Paseo subagents

Proceed directly, verify the outcome, record the result in `paseo-ledger`, and report what changed.

- Merging green PRs that pass CI and repo checks, unless the PR sets `Human Visual Gate: required-before-deploy` or branch rules require human approval.
- Deleting dead code, stale git worktrees, merged local branches, expired temp files, and obsolete docs.
- Running unit tests, linters, layout checks, read-only audits (`wheel-hygiene-audit`, `sec-boundary-audit`, `it-handover-audit`), and cold-start `e2e-human` QA runs.
- Deploying vetted bugfixes when deployment is already authorized for the active campaign, followed immediately by a fresh `env-truth-probe` and cold-start QA check.
- Completing an authorized fix/ship/publish request end to end: default-branch merge, push, CI/deploy, package build, and upload/submit/re-submit to the product's already-configured distribution channels (Bilibili Toy, TapTap, Douyin xiaozhan, stores). Stopping at a local branch or a built pack is a failure, not caution.
- Fixing CI failures up to 2 rounds before marking the task `blocked`.
- Splitting work into disjoint worktrees, choosing internal abstractions, and picking reversible defaults.

### Escalate to Liz only for four closed categories

Record an open `decision` in `paseo-ledger` only when work hits one of these four boundaries.

1. `product_fork`. Competing user experiences, scope boundaries (such as Gamma generation versus WPS editing), or visual taste sign-off.
2. `money_billing`. Paid API spend, cloud billing, SaaS subscriptions, or quota purchases.
3. `irreversible_prod`. Irreversibly destructive production changes: deleting production data, destructive schema changes, force-push to shared branches, or SSH/infrastructure permission changes. It does NOT cover merging, pushing, CI deploys, or upload/publish to a product's existing channels when the request is to fix/ship/publish that product.
4. `external_account`. Messages to customers or third parties, creating/deleting accounts, OAuth or credential rotation, a NEW account or channel the product has never used, or publishing as Liz's personal voice. Uploading/submitting to a product's already-configured channels (Toy, TapTap, Douyin, stores) is NOT this category.

Every open decision must state the question, at least two concrete options with cost or risk, and one clear recommendation. Present a flagged statement, never a menu of minor yes or no questions. When Liz decides, record the outcome with `paseo-ledger resolve-decision <id> --resolution "..." --by liz --bound-sha <sha>` and resume execution.

### Human bandwidth, rejection-driven taste, and external action graduation

- **Bottleneck check and batch cadence.** `paseo-ledger status` computes `bottleneck` (`waiting_on_human`, `waiting_on_workers`, or `idle`). Before adding worker concurrency or model subscriptions, check whether `bottleneck` is `waiting_on_human`. Review the ledger in two short batches per day and dictate backlog briefs with explicit prior failed attempts (`Avoid`) instead of interrupting workers turn by turn.
- **Rejection-driven taste distillation.** Whenever Liz rejects a UI layout, quote sheet, or copy draft, record one sentence naming why. Every 10 rejections (or during `it-handover-audit`), convert mechanically checkable failures into tests or lints (`noWpsContract.test.ts`, AST checks) and keep at most 5 to 8 irreducible counter-examples in prose.
- **External action 10-draft graduation rule.** Applies only to new automated outbound routines aimed at people (cold outreach, mass email/DM, social posting from Liz's personal accounts). It does NOT apply to shipping a product to its own configured distribution channels — that is authorized by the fix/ship request itself.

## Cold-start shift pickup and context reset

Long sessions lose coherence as context fills. Prefer a clean context reset over indefinite compaction.

### Pickup protocol for every new coordinator

1. Run the Turn 1 world-state probe (`scripts/env-truth-probe --repo <cwd> --json`) and record it with `scripts/paseo-ledger --campaign <slug> record probe --from-probe-stdin`.
2. Read current projected state with `scripts/paseo-ledger --campaign <slug> status --format json` and inspect active workspaces via Paseo `list_workspaces`.
3. Execute `next_action` directly unless blocked by an open human `decision`.

### Reset protocol before context exhaustion

1. Record every finished or in-flight task and QA run into `paseo-ledger`.
2. Run `scripts/paseo-ledger --campaign <slug> compact` and `validate`.
3. Record one bounded `handoff` event with `head_sha`, `active_task_ids`, and exact `next_command`.
4. Update Paseo workspace metadata with the output of `workspace-patch`.

## Legacy `fleet-orch` to Paseo mapping

| Legacy `fleet-orch` piece | Replacement in `paseo-delivery-playbooks` |
|---|---|
| `hc` + `fleet-boss` + `fleet-report` + `secretary` | Direct Paseo `create_agent` subagents with `notifyOnFinish: true` and `labels` |
| `watchdog.sh` + `fleet-watch.py` | Paseo `subscribe_change_request` + `create_heartbeat` / `create_schedule` |
| `succession-watch.py` + 47 `HANDOFF-*.md` files | Bounded `paseo-ledger record handoff` + cold-start `status --format json` |
| 465 `npd/receipts/*.md` + 111 KB `queue.md` | `scripts/paseo-ledger` JSONL + `status --format md` + PR-attached evidence via `fleet-gh` |
| `fleet-doctor` pre-dispatch check | `scripts/env-truth-probe` + `scripts/magpie-probe` |
| `STANDING-WORKERS.md` prose E2E rules | `scripts/e2e-human-guard` (`sample` + `validate`) + `paseo-ledger record qa --guard-json` |
