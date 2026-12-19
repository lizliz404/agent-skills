# Turn 1 executable world-state probe contract

Do not rely on markdown files or prior chat messages for repository topology, branch state, active worktrees, local database paths, live release SHAs, or host health. Run an executable probe at Turn 1 and again after any merge or deploy.

## Discovery order at Turn 1

Run `scripts/env-truth-probe --repo <cwd> --json` at the start of every session. The dispatcher resolves probes in this order:

1. `<repo>/ops/env_truth.py --json` when present.
2. `<repo>/env-truth --json` when present and executable.
3. Built-in universal read-only probe inside `scripts/env-truth-probe`.

Pipe the JSON output into the campaign ledger when starting a shift:

```bash
scripts/env-truth-probe --repo /home/liz/dev/shelf-radar-core \
  --health-url https://radar.hanzilla.co/health --json \
  | tee /tmp/env-truth.json \
  | scripts/paseo-ledger --campaign npd record probe --from-probe-stdin
```

## Required JSON schema (`env.truth/v1`)

Repo-specific `ops/env_truth.py` scripts must emit a single JSON object on stdout when invoked with `--json` and exit `0` when the probe completes (warnings live in `warnings` rather than crashing the probe).

| Top-level key | Required fields | Purpose |
|---|---|---|
| `schema_version` | `"env.truth/v1"` | Contract version checked by downstream tools |
| `probed_at` | UTC ISO-8601 timestamp | Freshness proof |
| `repo` | Short repository name | Stable identifier for ledger grouping |
| `git` | `is_git`, `root`, `origin`, `branch`, `head_sha`, `origin_main_sha`, `dirty_files`, `worktrees_count`, `worktrees` | Exact local and remote git state |
| `paseo` | `paseo_json_exists`, `workspace_scripts`, `node_cli`, `appimage_on_path` | Detects managed workspace scripts and AppImage PATH traps |
| `runtime` | `disk_free_gb`, `mem_avail_mib`, `e2e_chrome_9223`, `magpie_gateway` | Host capacity and local service liveness |
| `databases` | List of `{path, size_bytes, mtime}` (and optional read-only row counts) | Verifies where mirror or local databases exist on disk |
| `production` | `health_url`, `http_status`, `live_release`, `drift_from_origin_main`, `error` | Compares live deployed SHA against `origin/main` |
| `warnings` | List of concrete warning strings | Highlights drift, dirty `main`, low disk or RAM, or unreachable `:9223` |

## Safety and hygiene rules

1. Strictly read-only. A world-state probe never writes repo files, mutates databases, starts background daemons, or modifies remote state.
2. Zero secrets in output. Strip credentials from remote URLs and database DSNs. Never emit API keys, tokens, cookies, or passwords.
3. Bounded timeouts on every external call. Pass separate connect and total read timeouts (for example `curl --connect-timeout 3 --max-time 8` inside a 10-second subprocess deadline).
4. Browser isolation. Check only `http://127.0.0.1:9223/json/version`. Never probe or attach to personal Chrome on `:9222` or port `8799`.
5. Node Paseo CLI check. Prefer `/home/liz/.local/share/mise/installs/node/latest/bin/paseo` for JSON automation because the AppImage binary on `~/.local/bin/paseo` writes desktop startup logs to stdout.

## Adding a repo-local `ops/env_truth.py` and `paseo.json` hook

When a repository needs domain-specific checks (such as Postgres mirror reachability, R2 bucket status, or frontend bundle sync), add `ops/env_truth.py` that extends the universal probe output:

```python
#!/usr/bin/env python3
"""Repo-specific Turn 1 world-state probe extending env.truth/v1."""
import json
import subprocess
import sys
from pathlib import Path

BASE_PROBE = Path.home() / ".agents/skills/paseo-delivery-playbooks/scripts/env-truth-probe"
REPO = Path(__file__).resolve().parent.parent


def main() -> int:
	raw = subprocess.check_output(
		[str(BASE_PROBE), "--repo", str(REPO), "--no-delegate", "--json", *sys.argv[1:]],
		text=True,
		timeout=20,
	)
	data = json.loads(raw)
	data["delegated"] = True
	# Append repo-specific read-only facts here (never secrets).
	print(json.dumps(data, ensure_ascii=False, indent=2))
	return 0


if __name__ == "__main__":
	raise SystemExit(main())
```

Expose both worktree hydration and the probe in `paseo.json` so Paseo can run them via `start_workspace_script` or `paseo script start`:

```json
{
	"scripts": {
		"setup": {
			"command": "worktree-hydrate"
		},
		"env-truth": {
			"command": "python3 ops/env_truth.py --json"
		}
	}
}
```
