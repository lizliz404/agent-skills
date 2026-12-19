# Paseo agent profiles and fallback presets

Host providers enabled in `~/.paseo/config.json`: `devin` (ACP via `/home/liz/.local/bin/devin acp`), `antigravity` (`agy`), and `pi`. Unused providers (`opencode`, `copilot`, `claude`, `codex`, `omp`, `muse`) stay disabled.

All profiles explicitly pin a verified `provider`, `model`, `modeId` (omitted for `pi`), and `thinkingOptionId` because MCP `create_agent` strictly rejects bare `provider` without `/<model>`, cross-provider spawns (`antigravity` -> `devin`) reject missing `settings.modeId`, and `pi` defaults risk disabled/throttled Magpie routes (`magpie/agy-cli/*` 403, `commandcode/google/gemini-4-argon` 403; `opencode-go/deepseek-v4.1-flash-fast` was re-verified live on 2026-12-19 with `magpie-probe`). Reload edits without restarting via `paseo reload --json` and verify with `test-paseo-ops`.

| Profile | Provider / Model | Mode | Thinking | Role |
|---|---|---|---|---|
| `impl-worktree` | `devin/swe-2-1-medium` | `bypass` | `max` | Scoped implementation, bug fixes, dead-code removal, PR via `fleet-gh`, ledger `--drop` |
| `e2e-human` | `antigravity/gemini-4-neon` | `auto` | `high` | Read-only `:9223` Chrome buyer QA with `e2e-human-guard` (`min >= 9.0`, `P0 = 0`) |
| `wheel-hygiene-audit` | `pi/magpie/commandcode/deepseek/deepseek-v4.1-flash-fast` | — | `high` | Read-only diff check for reinvented wheels, dead code, and clutter (cap 150 lines, 5 cuts) |
| `sec-boundary-audit` | `devin/swe-2-1-medium` | `plan` | `max` | Read-only auth, tenant, SSRF, XSS, and leak audit (P0/P1 with repro, cap 120 lines) |
| `it-handover-audit` | `antigravity/gemini-4-neon` | `plan` | `high` | Read-only handover check every 3 merged PRs or weekly; propose only lints/tests or deletions (cap 150 lines) |
| `storefront-pr-audit` | `pi/magpie/commandcode/deepseek/deepseek-v4.1-flash-fast` | — | `high` | Public storefront & share-PR audit/refine (verified vision `'Red'` on `deepseek-v4.1-flash-fast`): favicon, 1200×630 OG card, static-HTML meta, first-screen hook (`>= 9.0` bar, cap 120 lines) |
| `text-organizer` | `antigravity/gemini-4-hydrogen` | `full-access` | `high` | Voice-transcript & raw-note cleanup (整理模式, `writing/_system/prompt-library.md` §1): strip fillers, repetition and excessive profanity, tighten fragmented logic, fix grammar and punctuation while preserving views, facts and voice; writes `YY.MM.DD-主题-整理稿.md`, never overwrites the raw transcript |
| `mobile-refine` | `pi/magpie/commandcode/deepseek/deepseek-v4.1-flash-fast` | — | `high` | Multi-device dynamic refinement & QA (phone/tablet/desktop × touch/mouse/gyro states) using hidden `mobile-native` + `frontend-visual-qa` skills, isolated `:9223` Chromium, live transition + overlay-layer checks per `references/multi-device-profiles.md` |
| `coordinator` | `pi/magpie/opencode-go/deepseek-v4.1-flash-fast` | — | `high` | Coordinator: decompose, judge, dispatch to visible Paseo workers, verify, and report; act directly on reversible no-decision work; accept only by running the real check and reading it back (cap 120 lines) |
