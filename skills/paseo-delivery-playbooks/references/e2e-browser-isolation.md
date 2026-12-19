# Isolated E2E browser contract (`:9223`)

All live browser verification runs against a dedicated Chrome instance on port `9223`. Pair this contract with the mechanical real-human E2E pipeline in [e2e-human-structural-gate.md](e2e-human-structural-gate.md).

## Mandatory isolation rules

1. **Never touch personal Chrome (`:9222`) or port `8799`.** Do not attach, read tabs, navigate, or copy cookies from `:9222`.
2. **Attach only to the isolated E2E Chrome instance on `:9223`.**
   - CDP endpoint is `http://127.0.0.1:9223`.
   - Profile directory is `/home/liz/.e2e/chrome-profile`.
   - Check liveness with `scripts/env-truth-probe --repo . --json` or `curl -s http://127.0.0.1:9223/json/version`.
   - Launch command when not running:
     ```bash
     nohup google-chrome-stable \
       --remote-debugging-port=9223 \
       --user-data-dir=/home/liz/.e2e/chrome-profile \
       --no-first-run --no-default-browser-check >/dev/null 2>&1 &
     ```
   - Never kill the `:9223` browser process at the end of a run. Close only the tabs your test opened and remove your temporary `/tmp` scripts.
3. **Keep test accounts and session titles clean.**
   - Use only whitelisted accounts listed in `~/.agents/secrets/npd-e2e-accounts.md` (`liz041218888@gmail.com` and `20041218liz@gmail.com`). Never create ad-hoc accounts and never print passwords, cookies, or tokens into logs, transcripts, or ledger records.
   - **Structural secret guard:** never `cat`, `grep`, `sed`, or otherwise read the secrets file into the agent transcript. Run browser login/automation through `npd-e2e-secret-env -- <command>`; the wrapper parses the local `0600` file, injects `NPD_E2E_EMAIL` and `NPD_E2E_PASSWORD` into the child process, redacts exact values and password fragments in child output, refuses secrets on command lines, and preserves the child exit code. Use `npd-e2e-secret-env --check` only for redacted availability verification.
   - Put `[AI-TEST ...]` at the end of every test session title (product category, style, and date first). `scripts/e2e-human-guard validate` enforces this title format mechanically.
   - Never edit or delete existing human sessions, `[演示]` demos, onboarding records, or shared template libraries.

## Why `:9223` replaces `:9222`

Chrome 144 and newer show an un-automatable native remote-debugging consent modal on every attach when `DevToolsActivePort` runs on the default user profile. Launching with explicit `--remote-debugging-port=9223 --user-data-dir=/home/liz/.e2e/chrome-profile` avoids the consent modal and keeps test login cookies separate from Liz's daily browser.
