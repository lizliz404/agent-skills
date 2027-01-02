---
name: paseo-delivery-playbooks
description: Agent-native Paseo coordination, Turn 1 executable world-state probes, typed JSONL run ledger and status renderer, anti-pseudo-decision autonomy rules, structural real-human E2E gate, PR-first worktree discipline, and read-only audit profiles.
disable-model-invocation: true
---

# Paseo delivery playbooks

This skill replaces legacy `fleet-orch` prose receipts and multi-hop relay chains (`secretary`, `boss`, `watchdog`, `hc`) with direct Paseo subagents, executable world-state probes, a typed JSONL ledger, and programmatic E2E validation.

## Core delivery rules

1. **Run an executable world-state probe at Turn 1.** Never trust markdown docs or prior turns for git SHAs, active worktrees, local database paths, or live release state. Run `scripts/env-truth-probe --repo <cwd> --json` first (delegates automatically to `ops/env_truth.py` or `./env-truth` when present). See [env-truth-contract.md](references/env-truth-contract.md).
2. **Write typed ledger events instead of prose receipts.** Record probe snapshots, tasks, QA runs (including `--cost-usd`, `--latency-s`, `--replicates`, and `--held-out-passed`), human decisions, and shift handoffs via `scripts/paseo-ledger`. Render Liz's one-screen dashboard (including `Fleet bottleneck`: `waiting_on_human` vs `waiting_on_workers`) with `paseo-ledger status --format md`, give cold-start agents `status --format json`, and mirror live state to Paseo via `update_workspace(metadata=...)` using `paseo-ledger workspace-patch`. Attach heavy evidence (diffs, test logs, screenshots) to GitHub PRs via `scripts/fleet-gh`. See [coordination-and-ledger.md](references/coordination-and-ledger.md).
3. **Never block on pseudo-decisions.** Execute positive-EV work directly via Paseo subagents (merging green PRs, cleaning dead code and stale worktrees, running checks and audits, deploying vetted fixes when authorized for the campaign). Escalate to Liz only for four closed categories (`product_fork`, `money_billing`, `irreversible_prod`, `external_account`), defined so that merge/push/CI deploy/package build/upload to a product's existing channels is NOT escalation — only data loss, force-push, credentials, new accounts or channels, Liz's personal voice, billing, or product forks. Never end with "要我做吗/你拍板/A or B" for authorized work, and never say "尚未" when the next step is executable. See [coordination-and-ledger.md](references/coordination-and-ledger.md).
4. **Gate real-human E2E structurally.** Cold-start QA runs must sample real multi-turn human cadence with `scripts/e2e-human-guard sample`, test in isolated `:9223` Chrome, validate the resulting transcript with `scripts/e2e-human-guard validate`, and pass `--guard-json` into `paseo-ledger record qa`. `PASS_9OF10` fails closed if `min(6 scores) < 9.0`, `p0_count > 0`, `turns_count < 3`, or `human_guard_passed` is false. See [e2e-human-structural-gate.md](references/e2e-human-structural-gate.md) and [e2e-browser-isolation.md](references/e2e-browser-isolation.md).
5. **Use PR-first orthogonal worktrees and mechanical checks.** Keep at most 2 to 3 concurrent write PRs per repo on disjoint directories. Before editing, check existing repo symbols with `rg` and `~/dev/repos/` with `dev-wheel search`, verify the fix targets the root cause, and mark `Human Visual Gate` (`none` or `required-before-deploy`). Cap CI auto-fix loops at 2 rounds. Turn recurring bugs into lints or AST checks rather than longer prompts. See [pr-first-and-ast-gates.md](references/pr-first-and-ast-gates.md) and [context-ablation-audit.md](references/context-ablation-audit.md).

## Paseo control plane

Run one Coordinator plus visible Paseo subagents. Never add relay tiers or shell polling daemons. Load `paseo-ops` (or run `paseo-preflight`) for the live provider/model/modeId matrix and measured quirks.

- **Never dispatch hidden harness-internal subagents (`invoke_subagent`) when Paseo is available.** Always spawn visible Paseo agents via Paseo MCP `create_agent` (for automatic `notifyOnFinish: true` wakeup) or via `paseo-spawn --profile ...` / `paseo run --no-wait --json --workspace <workspace_id> ...` (note: CLI `paseo run` does not register `finish-subscriptions`, so pair it with `paseo agent wait` or explicit pushback).
- Call `list_profiles` first when spawning a subagent (or `paseo-spawn --profile <id> --mcp-json`). All 6 host profiles pin verified `model` and `thinkingOptionId` values in `~/.paseo/config.json`; fallback presets live in [paseo-profiles-presets.md](references/paseo-profiles-presets.md).
- Set `labels` (`role`, `campaign`, `task_id`, `target_sha`) on `create_agent` or `paseo run --label`, leave `notifyOnFinish: true`, and watch open PRs with `subscribe_change_request` (for `hanzili/*` repos where default `gh` auth lacks access, use `fleet-gh` + `create_heartbeat` instead).
- `~/.local/bin/paseo` now points directly to the fast `@getpaseo/cli` Node binary (`~86 ms`, clean JSON stdout); use `paseo-desktop` if launching the GUI from a shell.

| Role | Workspace mode | Mission and hard output cap |
|---|---|---|
| `impl-worktree` | Isolated Paseo worktree (`worktree-hydrate`) | Run Turn 1 probe, check existing assets, fix root cause, run targeted gates, open PR via `fleet-gh`, record task with `paseo-ledger --drop` |
| `e2e-human` | Read-only local checkout + `:9223` Chrome | Sample real human cadence via `e2e-human-guard`, run 3 to 5 turn live audit, validate transcript, record QA verdict (`min >= 9.0`, `P0 = 0`) |
| `wheel-hygiene-audit` | Read-only | Flag reinvented wheels, dead code, and repo clutter. Cap at 150 lines and 5 actionable cuts |
| `sec-boundary-audit` | Read-only | Audit auth, tenant isolation, SSRF, XSS, and error or secret leaks. Report P0 and P1 with repro proof only. Cap at 120 lines |
| `it-handover-audit` | Read-only (every 3 merged PRs or weekly) | Subtractive distiller: review diffs, ledger blockers, repeated rejections, CI gates, and stale docs. Propose ONLY new lints/tests or dead-code/prose deletions. Carry `[STOP-THE-LINE]` veto. Cap at 150 lines |
| `storefront-pr-audit` | Read-only (or isolated worktree in refine mode) | Audit & elevate public first-impression surfaces: favicon (16/32/180px), 1200×630 OG/Twitter share cards, static-HTML title/description/canonical, first-screen hook, and reuse of repo/local brand wheels. Score 0–10 (`>= 9.0` bar). Cap at 120 lines |

## Scripts

All scripts live in `scripts/` using Python 3 stdlib only. Symlink them into `~/.local/bin/` to expose them on `PATH`.

- [scripts/env-truth-probe](scripts/env-truth-probe). Turn 1 executable world-state probe and `ops/env_truth.py` dispatcher (`env.truth/v1`).
- [scripts/paseo-ledger](scripts/paseo-ledger). Typed append-only JSONL run ledger (`paseo.ledger/v1`), lockless `--drop` writer, staleness detector, one-screen dashboard renderer, and Paseo `workspace-patch` exporter.
- [scripts/e2e-human-guard](scripts/e2e-human-guard). Mechanical real-human session sampler (SQLite, read-only Postgres, JSON/JSONL) and structural multi-turn E2E validator (`e2e.human.guard/v1`).
- [scripts/npd-e2e-secret-env](scripts/npd-e2e-secret-env). Secret-injecting E2E command wrapper: keeps Markdown credentials out of agent transcripts, injects `NPD_E2E_EMAIL`/`NPD_E2E_PASSWORD`, redacts exact values and password fragments, and refuses secrets on child command lines.
- [scripts/fleet-gh](scripts/fleet-gh). Repo-aware `gh` wrapper routing `hanzili/*` through `~/.agents/secrets/github-oauth-hanzili.token` and falling back to default `gh` auth.
- [scripts/worktree-hydrate](scripts/worktree-hydrate). Worktree setup helper (`.worktreeinclude` copy, Btrfs/XFS reflink `node_modules`, offline `uv sync`) for `paseo.json` setup scripts.
- [scripts/magpie-probe](scripts/magpie-probe). Live 8-token completion probe against local `magpie` gateway (`127.0.0.1:3425`) before running `pi` batches.
- [scripts/test-playbooks](scripts/test-playbooks). Rerunnable unit test suite verifying `env-truth-probe`, `paseo-ledger`, and `e2e-human-guard`.

## Reference index

- [references/meta-prompt.md](references/meta-prompt.md). Paseo-native Meta Prompt (Delusional yet Pragmatic, paradigm discipline, Founder Mode, 9/10 bar, and Paseo autonomy).
- [references/worker-principles.md](references/worker-principles.md). Distilled worker execution posture, engineering principles, and PR/ledger reporting hygiene (Cursor tooling stripped).
- [references/coordination-and-ledger.md](references/coordination-and-ledger.md). Two-layer ledger model, Paseo metadata sync, autonomy boundaries, and shift reset protocol.
- [references/env-truth-contract.md](references/env-truth-contract.md). Turn 1 probe discovery order, `env.truth/v1` schema, and repo `ops/env_truth.py` plus `paseo.json` template.
- [references/e2e-human-structural-gate.md](references/e2e-human-structural-gate.md). Three-step mechanical real-human E2E pipeline and 6-element bottleneck scoring rules.
- [references/e2e-browser-isolation.md](references/e2e-browser-isolation.md). Dedicated `:9223` Chrome CDP contract and test account hygiene.
- [references/pr-first-and-ast-gates.md](references/pr-first-and-ast-gates.md). PR-first worktree loop, PR template, and mechanical AST guardrails.
- [references/paseo-profiles-presets.md](references/paseo-profiles-presets.md). Copy-ready Paseo agent profile definitions and provider fallback rules.
- [references/context-ablation-audit.md](references/context-ablation-audit.md). Empirical blinded A/B/C audit for replacing prose instructions with executable checks.
