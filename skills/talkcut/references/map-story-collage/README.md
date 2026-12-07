# Paper-sticker collage + year/number reveal (from Bruce map-story)

**Verdict (主要矛盾):** what is worth folding into talkcut is the **surface craft** — paper-like stickers that slap onto the frame, and the **under-layer year/number reveal** (scrap-by-scrap ransom digits over a region/accent that paints underneath). The engraved flying map is optional scaffolding for geography stories, **not** the reusable core. Do not treat "make a map video" as the product.

talkcut already has static paper strips via `scripts/paper_cover.py` / [series-covers.md](../series-covers.md). Bruce's reusable win for **in-timeline** overlays is: sticker slap + per-glyph scrap reveal + one-accent highlight synced to VO. Keep that adjacent to ASS compositions; do not bloat the ASR/cut default path.

Provenance (Asia/Shanghai): Bruce [@Bruceisrich](https://x.com/Bruceisrich) post [`2129928851094388986`](https://x.com/Bruceisrich/status/2129928851094388986) (2026-12-07 21:19 UTC+8). Kit: https://bruce-map-animation.pages.dev · vendor: [`../vendor/map-story-collage/`](../vendor/map-story-collage/) · stills: [`keyframes/`](keyframes/) (no MP4 in git).

## Lead craft 1 — paper-sticker collage language

Layer stack (bottom → top), every beat:

| Layer | What | How (code) |
|---|---|---|
| Backdrop | Board / engraved hatch (or any plate) | `atlas` or plain board — replaceable |
| Under paint | One accent yellow region or highlighter stroke | multiply paint sweep / `ink` highlight |
| Beige FIG sheet | Top-left title card | `sheet()` deckle + soft shadow; `card()` |
| Yellow FIG. 0N tab | Series index chip | `fig_tag()` = yellow mini-sheet + Special Elite |
| Typed title | Serif on the beige sheet, 1 letter/frame | `draw_text(..., n=cps)` |
| Props | Halftone cut-outs | `cutout()`: 45° halftone → ~7 px white scissor edge → soft shadow |
| Marker notes | Casual all-caps marginalia (`SOLD!`, `DIBS?`, `OOPS.`) | Permanent Marker, type-on fast |
| Ransom scraps | Big year / price / punch line | one torn sheet **per glyph** |

**Landing grammar (never fade):**

- `slap(t)` scale: frame 0 → 1.1, frame 2 → 0.98, else 1.0 (on twos).
- `boil(key, f)` ±1.5 px / ±0.4° every 8 frames so stickers feel paper-alive.
- Every element needs `until`, or tags pile into the next beat.
- Palette only: board `#EFEBE3`, ink `#1D1C20`, beige sheets `#F1EDE4`, **one** accent yellow `#EDBD2E`.

Evidence stills: `bruce-f_000_5` (year partial), `bruce-f_002_5` (full 1867 scraps), `bruce-f_003_5` (SOLD! + yellow Alaska under stickers); also `reveal-*` and `kf-*` series.

## Lead craft 2 — year / number under-layer reveal

Digits are **not** one fading string. Mechanism in `lib.ransom` + beat wiring in `mapscene.build`:

1. **Under-layer first or concurrent:** featured region paints yellow (south→north sweep on the naming word) **under** the stickers — map hatch stays visible through multiply; stickers sit on top.
2. **Per-glyph scraps:** `ransom_char` builds each digit on its own `sheet()` with alternating styles (`serifb` ink-on-beige, `anton` beige-on-ink, yellow-on-ink, elite…). Slight random size/angle/dy.
3. **Scrap-by-scrap slap:** `ransom(..., every=3|4)` places glyph *i* at `start + i * every` frames with `slap()` — order reads `1 → 18 → 186 → 1867` (or `$` → `$7` → … → `$7,200,000`).
4. **Accent on the payoff glyph:** last / punch digit often yellow-on-black scrap; optional yellow highlighter ink under the finished number.
5. **VO cue lock:** `cue(beat, "1867", -4)` / `cue(beat, "seven", -2)` — reveal starts a few frames before the spoken word, same discipline as talkcut speech-synced ASS.

Same pattern for punch lines (`DEAL OF THE CENTURY`, `POCKET CHANGE`): ransom or beige bottom sheet + type-on, not burned subtitles.

## What talkcut should absorb vs leave

| Absorb into talkcut explanatory overlays | Leave optional / do not make default |
|---|---|
| Slap landings (no fade) for paper chips | Full Natural Earth flying-camera engine |
| Per-glyph scrap reveal for years, prices, big numbers | Alaska jokes / demo story copy |
| FIG sheet + yellow index tab language | Synth tin-can SFX as shipped |
| One-accent highlight under/behind stickers | Dark UI glass cards from composition-kit mixed into this look |
| Contact-sheet QC before full burn | Rewriting `paper_cover.py` static covers (already good for posters) |
| Marker marginalia for one-word reactions | Claiming Vox/Fern affiliation |

Bridge: extend **in-timeline** overlays (ASS composition kit / future sticker layer) with slap + scrap-reveal; keep `paper_cover.py` for **static** episode covers. Map camera only when the viewer question is geographic motion.

## When to load the full vendor skill

Load [`../vendor/map-story-collage/SKILL.md`](../vendor/map-story-collage/SKILL.md) and copy `scripts/` only if you need the whole code-drawn map story. For stickers on talking-head / screen footage, steal the **mechanisms above**, not the atlas.

| Need | Path |
|---|---|
| Talking-head cut / captions / navbar | Default talkcut |
| Sparse relation diagram over footage | [explanatory-compositions.md](../explanatory-compositions.md) + [composition-kit.md](../composition-kit.md) |
| In-timeline paper stickers + year/number scrap reveal | **This doc** (principles) → implement lightly on ASS/Pillow; or vendor `lib.py` helpers |
| Full map-moving geography reel | Vendor skill (map = scaffolding) |
| Static series / portrait covers | [series-covers.md](../series-covers.md) + `paper_cover.py` |

## Mechanism cheat-sheet (vendor)

| File | Sticker / reveal role |
|---|---|
| `lib.py` | `cutout`, `sheet`, `paint_block`, `fig` via tags, `ransom`/`ransom_char`, `slap`, `boil`, `draw_text(n=)`, `ink` |
| `scene.py` | `piece_from`, `fig_tag`, `plain_sheet`, `clipping`, element `until` |
| `mapscene.py` | `card()` order: sheet → FIG tab (+2f) → typed lines → notes; ransom + yellow paint cues |
| `timing.py` | VO spans → word frames; syllable fallback without whisper |
| `sheet.py` | Contact sheet before `render.py` |
| `atlas.py` / camera | Secondary — only for geography motion |

Honest timing: marketing "~10 min" assumes a ready engine + VO. First ship is research + beat table + sticker cues + QC loops; map window is extra cost only if needed.

## Demo evidence (structure, not story)

Watch / keyframe arc (44 s Alaska example — copy structure only):

| t (approx) | Surface | Under-layer |
|---|---|---|
| 0.0–0.5 | FIG. 01 beige sheet lands | engraved Alaska |
| 0.5–2.5 | ransom `1…1867` scrap-by-scrap; `SOLD!` marker | yellow paint sweep on Alaska |
| 3–13 | seller/causes stickers + dashed arc | wide map pan (scaffolding) |
| 14–24 | clock/treaty props; `$7,200,000` scrap reveal; `2¢` undercut; clipping | city zoom |
| 25–36 | flag / gold / oil stickers + place-year tags | region still yellow |
| 37–44 | `DEAL OF THE CENTURY` ransom vs `POCKET CHANGE` sheet; `OOPS.` | final wide hold ~1.3 s |

Weak spots to fix when reusing: newspaper clippings read as modern grey cards (not newsprint); coins are flat grey discs; camera ease is mechanical — prefer smoother ease if you keep the map scaffold. Synth SFX at 0.32× VO still reads "claudeslop" in replies — prefer real/CC0 packs.

## X / Exa notes (volatile)

~402k impressions / ~5k likes (2026-12-08 Asia/Shanghai, volatile). Critiques: tin-can SFX; Fern-style IP ethics (imitation ≠ clone). Asks: TTS+faceless, Codex. Prior art: Vox Atlas (weeks of AE — napkin-test topics); sibling code wheels exist — absorb principles, don't fork-collect.

## Unknown unknowns

- No LICENSE in upstream zip — see vendor `ATTRIBUTION.md` before commercial redistrib.
- CJK ransom / syllable tables not in upstream (Latin demo only).
- How scrap-reveal composes with talkcut `cut.json` timeline is undefined — treat sticker pass as a **separate overlay render** on the clean cut unless a dedicated tool exists.
- Aesthetic saturation: paper-collage explainers are flooding; 9/10 needs real facts + original props, not palette cloning alone.

## Agent load order

1. Decide: static cover (`paper_cover.py`) vs in-timeline sticker/reveal vs full map reel.
2. If stickers/reveal: read this README; steal slap + ransom + FIG-sheet rules; sync to VO cues; contact-sheet QC.
3. If full map: also load vendor `SKILL.md`, copy `scripts/`, adapt structure not story.
4. Never invent years/numbers; never fade stickers; never skip `until`.
