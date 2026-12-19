# Multi-Device Profiles — Canonical QA Matrix

Used by the `mobile-refine` Paseo profile and any UI/input change that claims to be "dynamic" or "device-aware". The same matrix applies to web apps, Three.js shells, and WeChat H5 builds.

Companion skills (hidden in `~/.agents/skills/`, read by explicit path):
- `/home/liz/.agents/skills/mobile-native/SKILL.md` — native-feeling phone fixes (sticky hover, tap highlight, 100dvh, safe areas, tap latency, touch-action, real-hardware caveat).
- `/home/liz/.agents/skills/frontend-visual-qa/SKILL.md` — rendered UI audit via real-browser journeys + Playwright sweep.

## 1. Viewport / physical device profiles

| Profile id | Viewport (CSS px) | DPR | Pointer / touch | What it catches |
|---|---|---|---|---|
| `phone-compact` | `375×667` | 2 | coarse, touch | smallest common portrait phone; dock/header collision, touch targets < 48px |
| `phone-tall` | `390×844` | 3 | coarse, touch | notch/safe-area insets, bottom sheet, HUD safe insets |
| `phone-landscape` | `844×390` | 3 | coarse, touch | short `max-height` layouts, landscape camera/HUD fit |
| `tablet-portrait` | `768×1024` | 2 | coarse, touch | iPad-ish spacing, enlarged hint sizes, split safe areas |
| `small-window` | `800×600` | 1 | fine, mouse | desktop window resize, no touch assumptions |
| `laptop` | `1440×900` | 2 | fine, mouse | standard desktop layout, hover states, keyboard shortcuts |
| `desktop-wide` | `1920×1080` | 1 | fine, mouse | wide framing, HUD pinned to edges, cap sizes |

Hardware reality check: emulation does **not** reproduce sticky hover, iOS tap delay, rubber-banding, real safe-area insets, or actual gyro/accelerometer streams. State clearly which cells were emulated and which were verified on a real device.

## 2. Capability / input-state profiles

Each viewport profile must be checked against the capability states relevant to the app:

| Capability profile | Pointer | Touch points | Gyro API / permission | Expected UI behavior |
|---|---|---|---|---|
| `desktop-mouse` | fine | 0 | unsupported | pointer/mouse hints, keyboard affordances visible, hover only under `(hover: hover) and (pointer: fine)` |
| `touch-gyro-off` | coarse | >0 | supported, prompt/granted but **off** | finger/touch hints; gyro toggle visible; no mouse hints |
| `touch-gyro-on` | coarse | >0 | enabled | **gyro-specific** hints (device rocking / wrist flick), never finger-on-track; input mode indicator lit |
| `touch-gyro-denied` | coarse | >0 | denied | immediately falls back to touch hints; no dead-end toast loop; permission message readable |
| `touch-gyro-unsupported` | coarse | >0 | no sensor API | stays touch mode; gyro toggle disabled or honest failure reason; touch hints shown |
| `hybrid-touch-laptop` | fine ↔ coarse | >0 | optional | modality switches dynamically when the last pointer type changes (touch vs mouse), no reload |
| `wechat-bridge` | coarse | >0 | `wx.startAccelerometer` | native accelerometer path; no Web-only permission requirement; capsule/safe-area respected |

## 3. Dynamic-switch checks

Run these as live transitions inside one page session (not only fresh loads):
1. Enter with `touch-gyro-off` → enable gyro → hint scene swaps **while visible** without reload.
2. Disable gyro → scene returns to finger hint immediately.
3. Resize/orient `phone-tall ↔ phone-landscape` and `phone ↔ small-window` → layout reflows without clipping; hint stays inside safe play area and re-renders if form factor changes.
4. Switch pointer type (tap then mouse on hybrid) → hint modality follows last input.
5. Deny gyro permission → touch fallback stays functional; permission state reflected in DOM/data attributes.

## 4. Layering & overlay checks

- World-space effects (oil film, grease, cracks, shake) may fade in/out but must stay **below** HUD, gesture hints (above FX), and all end-state overlays (scorecard, receipt/share, invoice/ticket animations).
- End-state menu/overlay is **topmost** and must remain readable and clickable while the biggest FX is active. Test with `elementFromPoint` at the end-state primary button, not only a screenshot.
- Effects must not obscure the whole screen: verify bounded coverage and that effects decay/disappear over time.

## 5. Browser isolation

- Use isolated headless Chromium with `playwright-core` or the dedicated `:9223` browser only.
- Never touch Liz's daily `:9222` Chrome or `:8799`.
- Capture screenshots per profile into a scratch folder (not committed) and read them before claiming pass.

## 6. Reporting

Keep the audit output compact (≤ 150 lines):
- List each profile × capability cell as PASS / FAIL / UNTESTED (emulation vs real device).
- For failures: exact file/line, measured rect/overflow/target size, screenshot reference.
- Score against the 6-element bar (min ≥ 9.0, P0 = 0) when acting as buyer/human QA.
