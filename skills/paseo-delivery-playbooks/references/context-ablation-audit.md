# Context-ablation and prose-to-code audit protocol

Use this blinded A/B/C audit to test whether `AGENTS.md`, skills, cursor rules, or spec markdown docs earn their context window. Convert every mechanically enforceable rule into code, types, lints, or scripts, and delete prose that fails the pre-registered prune rule.

## Paseo execution notes

- Run the audit in an isolated Paseo worktree using the Node `paseo` CLI (`/home/liz/.local/share/mise/installs/node/latest/bin/paseo run --new-workspace worktree ...`).
- Keep ablation replicate temp worktrees isolated under `/tmp/` and remove them after stripping identifying markers for blinded judging.
- Attach the scorecard and recommendations to a PR comment via `scripts/fleet-gh` and record a `task` event in `scripts/paseo-ledger` instead of writing local prose receipts. Open a PR for review rather than merging `main` directly.

## Verbatim audit prompt

```text
Audit all unstructured agent-facing text in this repo (AGENTS.md, skills, cursor rules, architecture and spec markdown docs) and replace as much of it as possible with executable code, types, lints, and tests. Then prove empirically what text actually earns its context window.

1. Inventory: list every doc, rule, and skill file, its byte size, and classify each claim into:
   - Restates code or types (delete)
   - Mechanically enforceable (convert into a linter, compiler check, typed API, or test, then delete the prose)
   - Irreducible judgment call (candidate to keep, only if concise)

2. Prune and enforce: move enforceable rules into CI, lints, and tests first, delete the dead prose, and shrink root instructions to only what automated checks cannot catch.

3. Run a blinded ablation eval before keeping any remaining instructions or skills:
   - Pick 1 to 2 representative real tasks from this repo with an objective rubric and stress tests.
   - Pre-register a prune rule before running (for example, drop the larger text set unless its median beats the smaller set by at least 2 points).
   - Run 3 fresh isolated replicates per condition on clean commits that differ ONLY in the text under test:
     - A: full current instructions and skills
     - B: domain-only instructions
     - C: minimal root instructions only (0 skills or extra docs)
   - Audit transcripts for leaks (verify which files were actually opened versus sitting in the system prompt).
   - Grade blinded diffs and built artifacts only (strip branch names, SHAs, and notes) using a separate judge model plus automated probe tests.

4. Report the scorecard, which docs and skills were never opened, where extra text helped or hurt, and delete everything that fails the pre-registered prune rule. Turn any recurring failure modes into tests or lints, not new prose.
```
