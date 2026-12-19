# Structural real-human E2E gate

Prose instructions telling QA agents to act like real buyers fail over time. Agents drift back to single-shot megascript prompts or synthetic redaction scripts. This protocol replaces prose reminders with a three-step mechanical gate enforced by `scripts/e2e-human-guard` and `scripts/paseo-ledger`.

## Mechanical 3-step QA pipeline

Run these steps in order on every cold-start `e2e-human` audit.

### Step 1. Sample real human cadence from read-only data

Before opening the browser, sample 3 real multi-turn human sessions from the mirror database or an exported JSON corpus:

```bash
# Option A: Read-only SQLite DB with sessions and session_messages tables
scripts/e2e-human-guard sample \
  --sqlite /path/to/mirror.db \
  --count 3 \
  --out /tmp/human-baseline.json

# Option B: Read-only Postgres mirror via psql (runs SET default_transaction_read_only = on)
scripts/e2e-human-guard sample \
  --postgres-url "$READONLY_MIRROR_DSN" \
  --count 3 \
  --out /tmp/human-baseline.json

# Option C: Read-only JSON or JSONL session export
scripts/e2e-human-guard sample \
  --json-corpus /path/to/human-sessions.jsonl \
  --count 3 \
  --out /tmp/human-baseline.json
```

The sampler mechanically filters out synthetic and system rows:

- Excludes titles containing `[AI-TEST`, `[演示]`, `onboarding`, `smoke test`, or `synthetic`.
- Excludes rows with `is_onboarding = 1`.
- Excludes sessions with fewer than 3 user turns.
- Emits privacy-safe structural metrics (`session_id`, `turns_count`, `turn_char_lengths`, `turn1_chars`, `median_turn_chars`, `short_steer_turns`, `stage_arc`) plus an empirical envelope (`recommended_turn1_cap`, `recommended_median_cap`) without dumping raw private user payloads.

Pick one sampled `session_id` as `human_sample_id` and match its multi-turn cadence on a fresh product category.

### Step 2. Execute live isolated `:9223` browser session and save transcript JSON

Attach only to `http://127.0.0.1:9223` using a whitelisted test account per [e2e-browser-isolation.md](e2e-browser-isolation.md). Never touch personal Chrome (`:9222`) or port `8799`. Credentials must be injected with `npd-e2e-secret-env -- <command>` rather than read into the agent transcript; the wrapper's redacted `--check` is the only permitted availability probe.

Verify these live behaviors in the browser:

1. Desktop (`1440x900`) and mobile (`390x844`) first screen with zero clipping or overflow.
2. Catalog search quality in both English and Chinese with verified image loading (`naturalWidth > 0`).
3. Multi-turn creation flow matching the sampled cadence (at least 3 user turns), F5 hard-refresh persistence, and zero child-element selection boxes on full-bleed visual pages (`visual_child_selectable_count == 0`).
4. Live export downloads (`.pptx`, `.pdf`, `.xlsx`) rendered to PNG via `soffice` and `pdftoppm`, inspected visually with `read_file`.
5. Network telemetry (`v3_request_count == 0`, zero console errors) and `POST /api/v4/studio/sessions/{sid}/share` with `{"shared_read": true}`.

Write the run transcript JSON to `/tmp/e2e-transcript.json`:

```json
{
	"session_id": "abc123def456",
	"session_title": "European Ceramic Mug Autumn Line 12-04 [AI-TEST r1]",
	"session_url": "https://radar.hanzilla.co/app/studio?session=abc123def456",
	"live_sha": "392e18ac21",
	"human_sample_id": "d39d49e0afdf",
	"f5_persisted": true,
	"shared_read": true,
	"visual_child_selectable_count": 0,
	"v3_request_count": 0,
	"console_error_count": 0,
	"user_turns": [
		"Check frosted ceramic mugs at German Action and KiK with photos and retail prices",
		"Skip mixed items and render 3 autumn colorways on that tall matte mug shape",
		"Use the terracotta one as page 1 full-bleed A4 portrait cover and add an English buyer quote sheet",
		"Adjust SKU 2 retail price to 9.99 EUR"
	]
}
```

### Step 3. Validate structure programmatically and record in `paseo-ledger`

Run the structural validator against the sampled baseline before recording any QA verdict:

```bash
scripts/e2e-human-guard validate /tmp/e2e-transcript.json \
  --baseline /tmp/human-baseline.json \
  > /tmp/e2e-guard-verdict.json
```

Feed the validator output directly into `paseo-ledger`:

```bash
scripts/paseo-ledger --campaign npd record qa \
  --id qa-20261204-r1 \
  --guard-json /tmp/e2e-guard-verdict.json \
  --scores "first_screen=9.2,search=9.1,chat=9.0,visual=9.1,export=9.2,stability=9.4" \
  --p0 0 \
  --verdict PASS_9OF10 \
  --session-url "https://radar.hanzilla.co/app/studio?session=abc123def456" \
  --evidence-path "/tmp/e2e-evidence-r1"
```

When `--guard-json` is passed, `paseo-ledger` reads `passed`, `turns_count`, `human_sample_id`, and `live_sha` straight from the validator file. A failing guard JSON cannot be overridden by command flags, and `PASS_9OF10` is rejected with exit code `2`.

## Structural invariants enforced by `e2e-human-guard validate`

| Check | Failure condition | Why it exists |
|---|---|---|
| Multi-turn floor | `turns_count < 3` | Blocks single-shot and two-turn synthetic runs |
| Turn 1 length cap | `turn1_chars > 140` (or `> baseline recommended_turn1_cap`) | Blocks single-turn robot megascripts |
| Turn 1 stage packing | Turn 1 packs 3 or more distinct stages (layout, image gen, quote table, selling points, export) | Enforces iterative human progression |
| Median turn length | `median_turn_chars > 120` (or `> baseline recommended_median_cap`) | Keeps prompts natural and concise |
| Short steer turn | Zero follow-up turns at or under 70 chars after Turn 1 | Real users send short corrections and checks |
| Duplicate turns | Identical repeated user prompts | Catches scripted retry loops |
| Synthetic redaction theater | Internal cost and margin redaction prompts (such as `$1.95` plus `44%` redaction drills) | Keeps QA focused on real buyer workflows |
| Title hygiene | Missing trailing `[AI-TEST ...]` suffix or placed as a prefix | Preserves readable session lists and clean filtering |
| Persistence and share | `f5_persisted != true`, `shared_read != true`, or non-HTTPS `session_url` | Guarantees Liz can click and verify live state |
| Full-bleed visual P0 | `visual_child_selectable_count > 0` | Blocks WPS-style child selection boxes on visual pages |
| Baseline binding | `human_sample_id` absent or not in sampled baseline | Proves the run sampled real human data |

## Objective 6-element bottleneck scoring rule

Score each of the 6 elements from `0.0` to `10.0` against objective industry SOTA (`10.0`):

1. `first_screen`. Clear first step within 3 seconds, zero clipping on desktop and mobile, and restrained hierarchy.
2. `search`. Fast high-relevance Chinese and English lookup, valid thumbnails, and zero cross-category noise.
3. `chat`. Accurate multi-turn intent handling, honest execution matching persisted state, and full F5 retention.
4. `visual`. Stable image generation, consistent variants, and zero child selection boxes on visual pages (`P0 = 0`).
5. `export`. Consistent aspect ratio and page order across `.pptx`, `.pdf`, and `.xlsx`, editable English table, and buyer-ready visuals.
6. `stability`. Zero P0 bugs, zero `/api/v3/` calls, zero console or page errors, and clear error recovery.

`paseo-ledger` computes the ship score as `min(scores)`. Do not average away a weak element. `PASS_9OF10` requires `min_score >= 9.0`, `p0_count == 0`, `held_out_passed` not false, and a passing `e2e-human-guard` verdict bound to the live `/health` SHA.

## Product eval calibration and regression rigor

Apply these three checks when fixing recurring LLM or retrieval bottlenecks (such as `shelf_search` or `buyer_export`):

1. **Human-judge calibration.** Every 10 audited sessions, compare Liz's manual 6-element grades against `e2e-human` scores. Whenever `e2e-human` scores `>= 9.0` on a run Liz rates `< 7.5`, encode the missed failure directly into `e2e-human-guard` or a repo regression test instead of adding prompt adjectives.
2. **3-replicate variance and 5 locked held-out cases.** Keep 15 to 20 real historical buyer queries (at least one third prior failures) plus 5 held-out queries never shown to the implementing worker. Run 3 replicates per fix to measure minimum and spread, verify the 5 held-out queries once at the end, and pass `--replicates 3 --held-out-passed` (or `--held-out-failed`, which blocks `PASS_9OF10`) into `paseo-ledger record qa`.
3. **Cost and latency beside quality.** Pass `--cost-usd` and `--latency-s` to `paseo-ledger record qa` on every eval run so quality gains are weighed against token spend and response time.
