---
name: dev-wheel
description: Cross-repo wheel lookup, AST search, and workspace indexing across ~/dev and ~/dev/repos via dev-wheel CLI.
disable-model-invocation: true
---

# dev-wheel

Fast cross-repo code and wheel discovery without pulling external repos into context blindly.

## Quick Commands

- Search wheels before implementing UI, agent harness, or canvas logic:
  - `dev-wheel search "<query>" --group ui`
  - `dev-wheel search "<query>" --group agent`
  - `dev-wheel search "<query>" --group canvas`
  - `dev-wheel search "<query>" --group active`
  - `dev-wheel search "<query>" --repo assistant-ui`
- Extract exact symbol / AST block:
  - `dev-wheel extract <path/to/file.ts>:<line>`
- Inspect workspace inventory or regenerate catalog (`~/dev/INDEX.md`, `~/dev/manifest.yaml`):
  - `dev-wheel list [--json] [--group ui|agent|canvas|active]`
  - `dev-wheel index`
- Check workspace hygiene invariants (worktrees, stray deps, symlinks, fleet SOT, uv FS parity, disk):
  - `dev-wheel doctor`

## Write vs Read Boundary

- `~/dev/repos/*` is **read-only reference material** for all coding tasks.
- Always pair `dev-wheel search` (read-only lookup) with your task card's write fence (only modify explicitly assigned repo/worktree paths).
