# Map-story collage (adjacent wheel for talkcut)

**Verdict:** keep as an **opt-in explanatory path** when a geography/history story must *move across a map*. Do **not** fold it into the talking-head ASR/cut default. Copy **structure and craft rules**, not Alaska jokes or the demo story.

Provenance (Asia/Shanghai): Bruce [@Bruceisrich](https://x.com/Bruceisrich) post [`2129928851094388986`](https://x.com/Bruceisrich/status/2129928851094388986) (2026-12-07 21:19 UTC+8). Kit: https://bruce-map-animation.pages.dev · vendor snapshot: [`../vendor/map-story-collage/`](../vendor/map-story-collage/) · demo keyframes: [`keyframes/`](keyframes/) (no MP4 in git).

## What the skill actually delivers vs "10 minutes"

Marketing says Claude made the Alaska reel in ~10 minutes. The shipped skill is a **complete code-drawn renderer** (~2k LOC Python: numpy/OpenCV/Pillow + FFmpeg), not a one-shot prompt:

| Piece | Role |
|---|---|
| `timing.py` | VO speech spans → word frames (`timing.json`); syllable spread when whisper blocked |
| `atlas.py` | Engraved Natural Earth map once, 4 mip levels, Pacific-aware wrap / 180° seam |
| `figures.py` | Code-drawn props (king, bag, flag, derrick…) → halftone cut-outs |
| `lib.py` | Palette, paper, ink, ransom letters, slap/boil |
| `scene.py` | `cue(beat, word, ±frames)`, sheets, tags, clippings |
| `mapscene.py` | Camera keys + every beat element (this is the story) |
| `sheet.py` | Contact-sheet QC **before** full render |
| `render.py` | 2-worker frame render, synth/CC0 SFX mix @ ~0.32× VO peak, mux |

Honest timing (also echoed by sibling guides such as guipaulino.app/vox): first story is an **afternoon** of engine + beat wiring; later stories reuse the engine and mostly swap VO + `mapscene` / atlas window. The demo is 44 s / 1920×1080 / 30 fps, animate-on-twos.

## When to use this vs the ASS composition kit

| Need | Path |
|---|---|
| Talking-head retake cut, captions, navbar | Default talkcut pipeline (`SKILL.md`) |
| Sparse relation diagram over **existing** footage (dispatch / handoff / stack) | [`explanatory-compositions.md`](../explanatory-compositions.md) + [`composition-kit.md`](../composition-kit.md) (ASS / light SVG) |
| Story that **moves across geography** (purchase, voyage, border, war route) with one surprising true number | **This wheel** — load vendor `SKILL.md`, copy `scripts/` structure into a working folder, adapt |

Independent switch (same idea as `component-triggers.md`): map-story does not replace ASR/cut; cut footage does not imply a map reel.

## Demo beat map (Alaska purchase — structure only)

Keyframe stills in `keyframes/` (18 webp @ 960w). Visual arc matches the skill's prescribed shape:

1. **HOOK** (`kf-00`–`01`) — home region zoom ~0.6; Alaska paints yellow; year in ransom letters (`FIG. 01`).
2. **PULL OUT** (`kf-02`–`03`) — wide Pacific map; dashed distance arc St. Petersburg → Alaska; seller cut-out + period labels (RUSSIAN EMPIRE).
3. **CAUSES** (`kf-04`–`05`) — arrows + dated tags + props (Crimean War / Britain fear).
4. **EVENT** (`kf-06`–`09`) — city zoom Washington; clock/treaty; big true number `$7,200,000` ransom; "two cents an acre".
5. **REACTION** (`kf-10`) — newspaper clippings ("Seward's Icebox"), marker joke notes.
6. **NEXT PLACE** (`kf-11`) — Sitka flag-down; document riding the map.
7. **CONSEQUENCES** (`kf-12`–`14`) — ink X marks + place/year tags (Juneau / Nome / Prudhoe) + gold pan / derrick.
8. **PAYOFF** (`kf-15`–`17`) — final wide; "DEAL OF THE CENTURY" ransom; loser's sad cut-out; hold ~1.3 s after last word.

Title card owns top-left every beat; action sits centre/right. One accent yellow `#EDBD2E` on board `#EFEBE3` / ink `#1D1C20`.

## Principles worth keeping toward 9/10

1. **VO-driven cues** — every land/paint/ink/ransom is `cue(beat, "word", ±frames)` (optional `nth=`). Beats start 6 frames before first word. Prefer faster-whisper; if blocked, `silencedetect` + syllable spread (`timing.py`). Same discipline as talkcut's speech-synced ASS reveals.
2. **Contact sheet before full render** — `sheet.py` on 10–12 frames; fix overlaps, off-frame text, empty stretches, blank map edges; re-check fixed frames. Mirrors talkcut's "low-cost production frame before burn".
3. **Palette + ban list** — only board/ink/beige/one yellow; no dark BG, photos/likenesses, logos, burned-in subs, invented facts, or a frame where nothing moves. Real people → generic named cartoons.
4. **Story arc HOOK→PAYOFF** — one short sentence per beat; one surprising **true** number; titles that hide the ending; long form = same arc in chapters with new FIG numbers, no padding.
5. **Period geography** — only borders that existed then; period names; centre projection on the story (not Greenwich); featured region yellow sweep on the naming word.
6. **Natural Earth gotchas** — 180° seam fake coasts (`SEAM`); Pacific wrap vs Europe/Africa raw lon (`wrap()` must match); draw ≥25° beyond widest shot; keep atlas under ~50 MP; at city zoom space with **pixel offsets**, not degrees; every element needs `until`.
7. **Motion grammar** — animate on twos; boil ±1.5 px / ±0.4° every 8 frames; slap in (1.1→0.98→1.0), never fade; long pans via zoomed-out midpoint keyframe; ink in screen space, constant weight, revealed 8–15 frames.
8. **SFX budget** — ~0.32× VO peak; merge near-simultaneous hits; prefer user/CC0 packs over tin-can synth (reply critique: synth SFX reads as slop). Optional music ~14 dB under VO with credit.
9. **Facts first** — web-check every number/date/place; hedge disputes; great-circle distances computed, never guessed; say coastlines are simplified on delivery.
10. **Copy structure, not story** — Alaska purchase is the worked example only.

## X / Exa due diligence (volatile metrics)

Post metrics ~2026-12-08 Asia/Shanghai: ~402k impressions, ~5.0k likes, ~212 reposts, ~8.4k bookmarks, 66 replies, 8 quotes (volatile).

High-signal replies/quotes (sample):

- **Synth SFX / "claudeslop"** — tin-can slap/marker tracks give the AI tell away (`@dingchilling` quote; others: SFX too loud).
- **Fern IP / style ethics** — ask Claude not to rip independent animators (Fern) without permission (`@cjjacobs_39`). Fern's own critique of AI clone channels: style imitation ≠ machine clone of scenes/thumbnails.
- **Useful asks** — TTS + faceless pipelines; Codex/ChatGPT portability; more drops from Bruce.
- **Polarization** — "awesome / production bar dropped" vs "tasteless AI slop / ugly".

Prior art worth remembering (not affiliation):

- Vox Atlas / Sam Ellis — napkin-test topics; weeks of AE + reporting; map + archive cadence ([Storybench](https://www.storybench.org/vox-atlas-producer-sam-ellis-on-his-map-animations/)).
- Sibling code wheels — Hasib105/vox-studio (JSON story → paper collage), guipaulino 9:16 prompt guide, amproducedit vox-map-explainer skill (same look rules). Prefer **absorbing principles** over collecting every fork.

## Corrections / optimizations / unknown unknowns

**Corrections to marketing**

- "~10 min" is a second-video myth for an already-built engine + ready VO; first ship needs research, beat table OK, timing, atlas window, props, contact-sheet loops, then ~2 min render on 2 cores for 45 s.
- "Vox-style" is a look label; not affiliated with Vox Media. Do not ship Vox/Fern branding or stolen archive.

**Optimizations for talkcut agents**

- Gate: only pitch this wheel when the viewer question is geographic motion; otherwise stay on ASS composition kit.
- Keep recipes portable (no absolute user paths). Working folder = copy of vendor `scripts/` + `vo.mp3` + fetched fonts/geo.
- Reuse talkcut habits: show beat table and wait; production-frame QC; localhost delivery of MP4 + contact sheet; never invent facts.
- Soften default SFX or require a real pack before publish if the VO is soft.
- For Chinese VO: syllable table and fonts need CJK work — **not solved in upstream** (Latin example only).

**Unknown unknowns / open gaps**

- No LICENSE in the zip — commercial redistrib needs an explicit grant (see vendor `ATTRIBUTION.md`).
- No first-class TTS/faceless path in the skill (Bruce replied that faceless is "cash flow"; not engineered here).
- Codex/non-Claude runners untested; skill assumes an agent that can edit Python and run ffmpeg.
- 9:16 rules exist in prose; example is 16:9 only.
- No automated freezedetect / cue-alignment CI in the kit (sibling skills mention it).
- How this composes with talkcut `cut.json` (e.g. map B-roll under a talking head) is undefined — treat as a **separate render**, then optional package join.
- Aesthetic saturation risk: paper-collage map explainers are flooding; long-term 9/10 needs stronger research + original props/jokes, not palette cloning alone.

## Agent load order

1. Confirm the story *moves on a map* and has one true reveal number.
2. Read this README + vendor [`SKILL.md`](../vendor/map-story-collage/SKILL.md).
3. Copy vendor `scripts/` → working folder; do not rewrite from scratch.
4. Pitch / script / wait for VO; then timing → atlas/figures/mapscene → `sheet.py` → `render.py`.
5. Deliver MP4 + contact sheet + sources; credit Natural Earth; keep demo MP4 out of git.
