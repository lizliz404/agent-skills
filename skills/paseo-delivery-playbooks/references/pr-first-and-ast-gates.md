# PR-first workflow and mechanical AST guardrails

This reference defines the git branch isolation loop, PR body contract, and static repo checks that replace repeated prompt instructions.

## 1. Dual GitHub account routing (`fleet-gh`)

Use `scripts/fleet-gh` instead of bare `gh` when working across `hanzili/*` and `lizliz404/*` repositories:

- `hanzili/*` remotes automatically load `~/.agents/secrets/github-oauth-hanzili.token` into `GH_TOKEN`.
- `lizliz404/*` and other remotes use default `gh` authentication.

## 2. PR-first execution loop

1. **Isolated worktree and branch.** Branch off fresh `origin/main` using a Paseo-managed worktree (`isolation: "worktree"`). Never commit or push directly to local `main`.
2. **Turn 1 truth probe.** Run `scripts/env-truth-probe --repo . --json` before editing so base SHA and worktree topology are verified.
3. **Lightweight local preflight.** Stay within local host RAM limits:
   - Fast structural check (under 5 seconds), such as `python3 ops/check_repo_layout.py` and `ruff check .`.
   - Targeted tests for changed slices only (`pytest ...`, `vitest ...`).
   - Built frontend bundle sync when required by repo contract.
4. **Open PR ready for review with proof attached.** Never open a draft PR unless requested. Keep the PR body under 40 lines using the template below, and attach detailed command output, test logs, or screenshots in a PR comment via `fleet-gh pr comment`. Record the PR URL and `head_sha` in `scripts/paseo-ledger` instead of writing local `receipts/*.md` files.
5. **CI auto-fix cap of 2 rounds.** Watch PR checks with Paseo `subscribe_change_request` or `fleet-gh pr checks <pr>`. Allow at most 2 automated fix pushes on CI failure. After round 2 fails, mark the task `blocked` in `paseo-ledger` with failing job URLs.
6. **Orthogonal concurrency.** Run at most 2 to 3 concurrent write PRs per repository on strictly disjoint directories.

## 3. Recommended `.github/PULL_REQUEST_TEMPLATE.md`

Keep PR bodies under 40 lines. Drop empty sections and link long logs or tables from a comment.

```markdown
## Why
<!-- Goal and user or system problem solved, plus linked issue -->

## What changed
<!-- Concise summary of files and behavior changed -->

## Scope
<!-- Existing repo symbols checked via rg, plus root-cause premise check -->

## Tradeoffs
<!-- Alternatives rejected and why -->

## Blast Radius
<!-- Affected modules, one-step revert path, and Human Visual Gate (`none` or `required-before-deploy`) -->

## Verification
<!-- Exact commands run, exit codes, CI link, and PR comment link for logs or screenshots -->
```

## 4. Mechanical AST and static rules

Encode recurring regressions into repo static checks (such as `ops/check_repo_layout.py`) instead of adding warning paragraphs to docs:

1. **Hardcoded blacklist regex ban.** Reject business-logic `re.compile(...)` or `*BLACKLIST*`, `*EXCLUDE*`, and `*HOMONYM*` patterns with 8 or more `|` branches unless explicitly allowlisted with rationale. Enforce taxonomy or database filtering instead.
2. **Legacy module isolation.** Forbid importing retired modules or symbols (such as `radar.agent_v3` or `DeckPane`) inside new generation directories, governed by a shrink-only allowlist.
3. **Internal error and asset tag leak guard.** Reject passing raw `traceback.format_exc()` or unredacted `str(exc)` directly into user-facing JSON `message`, `detail`, or `error` fields, and forbid rendering raw internal asset prefixes in UI fallbacks.
4. **Receipt clutter ban.** Reject adding new process `receipts/*.md` files in the repository once PR-attached evidence and `paseo-ledger` are active.
