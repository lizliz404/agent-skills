# RUNBOOK — reproduce an AI-native mihomo stack on any Linux box

Abstract steps; each ends in a checkable completion criterion. Gotchas are
placed where they bite, not in a separate pile. Machine-specific values from
the reference install are in `SKILL.md` § This machine's instantiation.

## 1. Acquire the core binary

- `mihomo` is absent from Arch's official repos (and many distros). Do **not**
  reuse a GUI client's bundled core: FlClash's `FlClashCore` is a modified
  build whose IPC runs over a unix socket — it panics standalone. Get the
  official release from `MetaCubeX/mihomo` (stable tag, `linux-amd64.gz`).
- Fetch via the download doctrine ladder (SKILL.md). `gunzip`, install to
  `~/.local/bin/mihomo`, `chmod +x`.

**Done when**: `<binary> -v` prints `Mihomo Meta vX.Y.Z` (real mihomo, not a
renamed GUI core).

## 2. Acquire a profile

An airport export ("Clash subscription download"), an existing `config.yaml`,
or a subscription URL (then use `proxy-providers` instead of inline
`proxies`). The profile supplies nodes, groups, rules, DNS — you supply the
patches.

"Any full yaml works" is too strong: what matters is that it actually carries
nodes. Identify the shape first (SKILL.md § Ingesting a new profile) — a
provider-only export, a JSON blob and an HTML login page all parse as
*something*, and none of them is a drop-in config. Note the trap:
a `proxy-providers:`-only file yields **zero** inline nodes until each provider
(`url:` / `path:`) is resolved — "take the nodes" does not apply to it
directly.

**Done when**: the file parses and yields a non-empty node list through one of
the known shapes (inline `proxies` / resolved `proxy-providers` / top-level
proxy array) — and you can say which shape it was.

## 3. Patch security + append TUN

- `external-controller: 127.0.0.1:9090`, `secret: <openssl rand -hex 12>`
  (see Security doctrine — assume the profile ships LAN-open defaults).
- Append (start disabled; enable in step 7 after caps exist):

```yaml
tun:
  enable: false
  stack: gvisor        # pure userspace; `mixed` has dead-TCP failure modes
  auto-route: true
  auto-detect-interface: true
  dns-hijack:
    - any:53
```

**Done when**: `grep -E 'external-controller|secret|stack' config.yaml` shows
localhost + non-empty secret + gvisor.

## 4. Geo data (skip the first-start download stall)

Core boot blocks on `GeoIP/GeoSite` fetch if missing. Reuse any existing clash
install's files (`~/.local/share/com.follow.clash/` for FlClash,
`~/.local/share/io.github.clash-verge-rev*` for Verge) — copy as
`GeoIP.dat` / `GeoSite.dat` beside the config (both case variants is cheap
insurance). Profiles set `geo-auto-update: false` usually; the jsdelivr
`geox-url` in the profile covers later manual updates.

**Done when**: `ls ~/.config/mihomo/*.dat` shows both files.

## 5. Validate config

`mihomo -t -f ~/.config/mihomo/config.yaml -d ~/.config/mihomo`

**Done when**: `configuration file ... test is successful`.

## 6. Rootless service

`~/.config/systemd/user/mihomo.service`:

```ini
[Unit]
Description=Mihomo (Clash Meta) user service
After=network-online.target

[Service]
ExecStart=%h/.local/bin/mihomo -d %h/.config/mihomo
Restart=on-failure
RestartSec=3

[Install]
WantedBy=default.target
```

`systemctl --user daemon-reload && systemctl --user enable --now mihomo`

**Done when**: `systemctl --user is-active mihomo` = active AND
`curl -H "Authorization: Bearer $SECRET" 127.0.0.1:9090/version` returns JSON.

## 7. Verify the proxy path (pre-TUN)

`curl -x http://127.0.0.1:7890 https://www.gstatic.com/generate_204` → 204,
then exit-IP check (`curl -x ... https://ipinfo.io/json`) to confirm a real
airport node answered. Verify **before** TUN so failures are attributable to
the profile, not the TUN layer.

**Done when**: 204 + plausible foreign exit IP.

## 8. TUN (system-wide)

1. One-time privilege grant (Privilege doctrine):
   `pkexec setcap cap_net_admin,cap_net_bind_service=ep ~/.local/bin/mihomo`
   — user types the password in the native dialog. `getcap` confirms.
2. Flip `tun.enable: true`, `systemctl --user restart mihomo`.
3. `ip link` shows the TUN device (`Meta`); plain `curl
   https://www.gstatic.com/generate_204` (no `-x`) → 204.

**Done when**: un-proxied curl hits 204. Everything on the machine now routes
through the core; agents need zero per-app proxy config.

## 9. If TUN blacks out

Work the TUN debugging playbook (SKILL.md) top to bottom — DNS, inbound,
routes, outbound escape — then apply the known fixes (gvisor, interface
binding). Retry once before digging: auto-select health-checks cause transient
`000`s on freshly started stacks.

**Done when**: the decisive test for each layer passes in order.

## 10. Ingest a new profile (staged, never in-place)

Ongoing operation, not a build step. The default is **extract nodes and merge
into the existing known-good shell** — never adopt the incoming file wholesale.

1. Identify the shape (SKILL.md table): full config / provider-only /
   proxy list / subscription URL / reject. Provider-only has two modes:
   **preserve** (`proxy-providers:` + groups with `use:`/filters, stays
   renewable) or **materialize** (inline snapshot for strict merging) —
   never silently flatten a renewable provider into a stale snapshot.
2. Timestamp a backup of the working config *before* touching anything:
   `cp config.yaml config.yaml.bak-$(date +%Y%m%d-%H%M%S)`.
   All writes under `umask 077`; dirs `0700`, files `0600`; candidates,
   sources and backups are credential-bearing — git-ignored and never
   world-readable.
3. Extract nodes. **Keep local `dns:` / `tun:` / `rules:` /
   `external-controller` / `secret` exactly as they are** — a subscription
   must not get to rewrite security or policy.
4. Merge deterministically: classify every node via the policy alias table,
   report per-region **plus unclassified** counts, and hold unclassified
   nodes out of active groups. Same name + same definition dedupes; same
   name + different definition renames (`<name> (2)`, region prefix kept)
   or is rejected with the conflict listed. Never silently overwrite.
   Sort stably, hash inputs, skip the write if unchanged.
5. Write a **candidate** file next to the live config (same dir, so the
   `PUT /configs` path stays inside the core's `-d` / `SAFE_PATHS`).
6. Validate in a **private isolated snapshot**, not `mktemp -d` alone: copy
   or symlink every local dependency the candidate references (Geo `.dat`,
   `rule-providers`, `proxy-provider` path files, certs, other relative
   assets), then `mihomo -t -f <candidate> -d <snapshot>`. If the snapshot
   cannot be assembled completely, either validate in the real data dir
   while explicitly accepting and reporting the `cache.db` contention, or
   stop and ask rather than claim isolation — prefer stopping for
   high-risk changes. Reject on any error or a zero-node result.
7. Atomic promote: backup already retained (step 2); write temp on the
   **same filesystem** + `rename` over the live file (`fsync` optional).
   Then reload by workflow — inline proxies: `PUT /configs?force=true`
   **with a JSON body naming the absolute path**
   (`-d '{"path":"/abs/path/config.yaml"}'` — an empty body returns
   `400 Body invalid`); `proxy-provider` setups:
   `PUT /providers/proxies/<name>` with **no** full reload.
8. Runtime post-check through the running core (a file that passes `mihomo -t`
   is not a loaded config): `/proxies` shows the new nodes, a real 204 flows,
   and — if TUN is enabled — the TUN device is still up. On a
   `device or resource busy` line after a hot reload, preserve/rollback
   first where possible; a clean `systemctl --user restart mihomo` is a
   disruptive fallback — announce it per blast radius before restarting,
   then re-check before calling it a failure.
9. Rollback on any failed check: copy the timestamped backup back, reload the
   same way, re-verify. Never leave a failed candidate live.

**Done when**: change summary held (node count, per-region + unclassified
counts, renamed conflicts, exclusions), timestamped backup exists, the
running core serves the new nodes (204), and the rollback command plus its
precondition (backup path, reload method) is verified — a healthy production
activation is **not** rolled back just to prove it.

## 11. Verify policy routing (TUN) before believing it works

`auto-route` does **not** install a default route in the main table, so
checking `ip route` alone yields the false conclusion "TUN never took over":

```bash
ip rule show                  # expect a rule pointing at a dedicated table (this machine: 2022)
ip route show table 2022      # expect `default via <tun-ip> dev Meta`
ip link show Meta             # device up
curl -s -o /dev/null -w '%{http_code}' https://www.gstatic.com/generate_204   # NO -x → expect 204
```

When reading `ss`/logs for port `5353`, check *which* socket: mihomo's own DNS
listener versus the mDNS multicast address `224.0.0.251:5353`. Seeing both is
normal — a bare port grep is not evidence of a conflict. Same for
`configure tun interface: device or resource busy` on a **hot reload**: that is
usually the previous TUN not yet released, so re-check after a clean restart
before calling it a real failure.

**Done when**: the rule exists, the dedicated table holds the default via the
TUN device, and an un-proxied curl returns 204.

## 12. Failover acceptance test

This proves the automation, not your typing. Run it once per exit-selection
change.

1. Back up first, and write the blast radius down: "this machine loses internet
   until the selector acts; worst case is one timer interval".
2. Make the current exit fail (e.g. point the in-use node at a black-hole
   address in a *candidate* config) and apply it.
3. **Touch nothing.** Watch `/proxies` `now` plus an un-proxied `curl` on a
   loop until the exit moves on its own.
4. Restore the good config and confirm the exit comes back.

**Done when**: the exit moved with no human action and the logs show the
decision line (`SWITCH ... — <reason>`). For the recovery half, state whether
the cooldown expired naturally or you cleared the state file — a cleared
cooldown is a bypassed mechanism, not a natural recovery.

### 12b. Verify gate and per-group ownership (2026-12-12)

A node that passes a 204 but cannot open the service is the failure mode this
script exists for. Proven with a real broken node rather than a synthetic one:

```bash
systemctl --user stop mihomo-auto-select.timer        # quiet the timer
S=$(sed -n 's/^secret: *//p' ~/.config/mihomo/config.yaml | tr -d "'\"")
curl -s -X PUT -H "Authorization: Bearer $S" -H 'Content-Type: application/json' \
  -d '{"name":"美国｜USA｜01"}' http://127.0.0.1:9090/proxies/AI%E4%B8%93%E7%BA%BF   # a latency-green / service-dead node
python3 - ~/.local/state/mihomo-auto-select.json <<'EOF'
import json, sys
p = sys.argv[1]; d = json.load(open(p)); d["groups"]["AI专线"].pop("verify_ok_at", None)
json.dump(d, open(p, "w"))
EOF
python3 ~/.config/mihomo/auto-select.py --group AI专线       # watch it heal
systemctl --user start mihomo-auto-select.timer
```

**Done when** the log shows all three beats, in order: `VERIFY ... 真连失败` for the
current exit, then `REJECT <candidate> ... 延迟达标但真连失败` for at least one
latency-green candidate, then `SWITCH ... （真连验收通过）`. Then confirm the
quarantine landed in the right bucket only:

```bash
jq '.groups | map_values(.avoid)' ~/.local/state/mihomo-auto-select.json
```

The rejected node must appear under that group only, and must still be usable by
the other group. `--dry-run` shows the decision without touching the selector,
and `--group <name>` scopes a run while you are poking at one group.

## Gotchas that bite regardless of machine

- **`pkill -f` self-match**: a `pkill -f <pattern>` whose pattern appears in
  your own command line kills your own shell. `pgrep -x` / exact names first.
- **Caps evaporate on binary replacement**: update = re-run setcap.
- **Mirror resets mid-stream**: pair every mirror fetch with `curl -C -` and a
  retry loop; two failures → human-phone relay.
- **Subscription refresh vs config replacement are different operations**:
  inline-profile workflows replace the file + `PUT /configs?force=true`
  **with a JSON body naming the absolute path**
  (`-d '{"path":"/abs/path/config.yaml"}'` — an empty body returns
  `400 Body invalid`, and a path outside the core's `-d` dir needs
  `SAFE_PATHS`); `proxy-provider` workflows only
  `PUT /providers/proxies/<name>` with no full reload. After either, confirm
  through the running core (`/proxies` + a real 204), not just `mihomo -t`.
- **A file that passes `mihomo -t` is not a loaded config.** Validate the
  candidate on disk, then reload, then confirm through the running core
  (`/proxies` group membership plus a real 204). "The file is correct" and "the
  core is serving it" are different claims.
- **A hot reload can kill the TUN and never retry** (`Start TUN listening
  error: configure tun interface: device or resource busy`). The box then runs
  half-proxied: `:7890` still works but global capture is dead and unproxied
  traffic leaks the real egress. After every config change: `ip link | grep
  Meta` + a no-`-x` `curl ipinfo.io`. Missing device → `systemctl --user
  restart mihomo`. Case file:
  `references/2026-11-21-hot-reload-tun-death-google-region.md`.
