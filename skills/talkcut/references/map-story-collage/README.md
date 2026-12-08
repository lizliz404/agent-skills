# Paper-sticker collage + year/number reveal (from Bruce map-story)

**Verdict (主要矛盾):** what is worth folding into talkcut is the **surface craft** — paper-like stickers that slap onto the frame, and the **under-layer year/number reveal** (scrap-by-scrap ransom digits over a region/accent that paints underneath). The engraved flying map is optional scaffolding for geography stories, **not** the reusable core. Do not treat "make a map video" as the product.

talkcut already has static paper strips via `scripts/paper_cover.py` / [series-covers.md](../series-covers.md). Bruce's reusable win for **in-timeline** overlays is: sticker slap + per-glyph scrap reveal + one-accent highlight synced to VO. Keep that adjacent to ASS compositions; do not bloat the ASR/cut default path.

Provenance (Asia/Shanghai): Bruce [@Bruceisrich](https://x.com/Bruceisrich) post [`2129928851094388986`](https://x.com/Bruceisrich/status/2129928851094388986) (2026-12-07 21:19 UTC+8). Kit: https://bruce-map-animation.pages.dev · vendor: [`../vendor/map-story-collage/`](../vendor/map-story-collage/) · stills: [`keyframes/`](keyframes/) (no MP4 in git).

## Lead craft 1 — paper-sticker collage language

Layer stack (bottom → top), every beat:

| Layer | What | How (code) |
|---|---|---|
| Backdrop | Board / engraved hatch (or any plate) | `atlas` or plain board — replaceable |
| Under paint | One accent yellow region fill on the backdrop | map-space polygon mask, south→north sweep, multiply 0.9 — **not** the word highlighter |
| Beige FIG sheet | Top-left title card | `sheet()` deckle + soft shadow; `card()` |
| Yellow FIG. 0N tab | Series index chip | `fig_tag()` = yellow mini-sheet + Special Elite |
| Typed title | Serif typed onto the beige sheet letter by letter (sheet lands blank) | `draw_text(..., n=int(t*cps)+1)`, default cps 1 |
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
4. **Accent on the payoff glyph:** last / punch digit often yellow-on-black scrap. A separate **post-reveal highlighter stroke** may then be drawn under the finished number (price / pocket-change beats) — see the FIG-card teardown below.
5. **VO cue lock:** `cue(beat, "1867", -4)` / `cue(beat, "seven", -2)` — reveal starts a few frames before the spoken word, same discipline as talkcut speech-synced ASS.

Same pattern for punch lines (`DEAL OF THE CENTURY`, `POCKET CHANGE`): ransom or beige bottom sheet + type-on, not burned subtitles.

## FIG card: type-on, then a drawn yellow highlighter (implementation teardown)

Liz (t240/t241): the FIG beige sheet is **not** pre-printed. Letters are typed onto the strip frame by frame; **after** the line is fully typed, a yellow highlighter stroke is **drawn** under the key word, like a person marking emphasis. This section reverse-engineers both from the vendored code and measures them frame by frame in the demo.

### Card assembly order (`mapscene.card()`)

```python
def card(b, lines, until, h=None, note=None, fig=None):
    s = STARTS[b]
    h = h or (90 + len(lines) * 78 + (100 if note else 0))
    els = [E("sheet", s, x=330, y=40 + h / 2, w=560, h=h, seed=80 + b, ang=-1.2, until=until),
           E("fig", s + 2, x=110, y=72, text=fig or f"FIG. {b + 1:02d}", until=until)]
    for i, (text, at) in enumerate(lines):
        els.append(E("title", at, x=78, y=100 + i * 78, text=text, size=68, until=until))
    if note:
        els.append(E("note", note[1], x=90, y=100 + len(lines) * 78 + 4, text=note[0], size=74, ang=-3, until=until))
    return els
```

1. **Beige `sheet`** slaps in at beat start `STARTS[b]` — blank, deckled edge, soft shadow, tilt −1.2°.
2. **Yellow `fig` tab** ("FIG. 0N") +2 frames.
3. **Each title line** starts at its own `at` and types **letter by letter**: `n = int(t * cps) + 1` (default `cps=1.0` → 1 char/frame), `draw_text(..., n=n)` renders only `text[:n]`. SFX `type` fires once at the line's `at`.
4. Optional marker **`note`** (Permanent Marker, 1.3 chars/frame).
5. **Separate beat wiring, later:** yellow `ink` with `style="highlight"` starts **after** the line is fully typed and draws along a hand path under the key word over `dur` frames. SFX `scribble` (vol 0.35, quieter than marker 0.45).

Beat 0 example:

```python
els += card(0, [("America buys", 4), ("Alaska.", cue(0, "alaska", -4))], e1)
els += [
    E("ransom", cue(0, "1867", -4), ll=(-150, 55.2), text="1867", size=130, seed=5, every=4, until=e1 + 8),
    E("ink", cue(0, "alaska", 14), pts=[(72, 250), (300, 245), (330, 252)], w=30, color=YEL, style="highlight", dur=8, until=e1),
    ...
]
```

### Measured timeline (demo, 30 fps, frame = seconds × 30; everything animated **on twos**)

| Frame | t | Event | Evidence |
|---|---|---|---|
| 4 | 0.13 s | FIG. 01 sheet lands (beat 0 start); "America buys" starts typing | — |
| 6 | 0.20 s | "Ame" | `figcard-01` |
| 12 | 0.40 s | "America b" | `figcard-02` |
| 18 | 0.60 s | "America buys" complete | `figcard-03` |
| 80 | 2.67 s | "Alaska." starts typing (4 frames before the spoken word, frame 84); region yellow paint on Alaska starts same frame | — |
| 84 | 2.80 s | "Alask" | `figcard-04` |
| 86 | 2.87 s | "Alaska." fully typed | — |
| 96–97 | 3.20 s | fully typed, **no** highlight yet | `figcard-05` |
| 98–99 | 3.27 s | highlight starts: small yellow blob under "A" | `figcard-06` |
| 100–101 | 3.33 s | stroke ~right edge x=183 | `figcard-07` |
| 102–103 | 3.40 s | x=247 | `figcard-08` |
| 104–105 | 3.47 s | x=303 | — |
| 106+ | 3.53 s | complete, x=333 (past the period) | `figcard-09` |

Pixel measurement of the yellow stroke's right edge in the card band: 113 → 183 → 247 → 303 → 333, in 2-frame steps. That is a **linear-in-arc-length** reveal with one step per "two".

Gap: "Alaska." finishes typing at frame 86; highlight starts at frame 98 → **12 frames (0.4 s) of fully typed text before the mark**. The offset `+14` is relative to the spoken word "Alaska" (frame 84), not to type completion.

### How the highlighter stroke is drawn (end to end)

**1. Element → dispatch** (`mapscene.draw_el`, ink branch):

```python
elif k == "ink":
    dur = el.get("dur", 12); frac = min(1.0, (t + 1) / dur)
    ...
    else:
        st = [spline(el["pts"], 20)]      # screen-space control points -> Catmull-Rom
    ink(cv, st, frac, f, weight=el.get("w", 5), key=key, color=el.get("color", INK),
        kind=el.get("style", "marker"), dashed=el.get("dashed", False))
```

- `t = f - at`; the renderer calls `draw_el(..., sf)` with `sf = (f // 2) * 2`, so `t` advances 0, 2, 4 … (on twos).
- `frac = min(1, (t + 1) / dur)`: the **first** visible step is already `1/dur` of the stroke (dur 8 → 12.5%), never a zero-length point. Complete at `t = dur − 1`.
- Path: control points are **screen coordinates** (`pts`), not lon/lat — so a FIG-card underline stays pinned to the card even if the camera moves. `spline(ctrl, 20)` = Catmull-Rom through the points; with 2 points it is a straight line; with 3 slightly offset y values it becomes a gentle hand arc (beat 0: y = 250, 245, 252 — a ~5–7 px sag/rise).

**2. Stroke raster** (`lib.ink`):

- `resample(pts, step=1.6)` → points every 1.6 px with cumulative arc length.
- `budget = frac * total_length`; points are stamped as filled circles up to that budget → left-to-right reveal along the path.
- Hand wobble: `jx/jy` = sum of two sines (amp 1.3 + 0.6 px), phase from `rng(key, stroke, seed)`, `seed = (f // 8) % 3` → the stroke "boils" between 3 variants every 8 frames.
- Width variation: `wv = weight * (0.85 + 0.15·sin + 0.08·sin)`; **end taper** via `ramp` over the first/last ~10 samples (factor 0.55 → 1.0), so both ends are thinner/rounded like a marker lift-off.
- Second "dry crayon" pass: offset copies at 0.32× width with random dropouts (`drop < 0.35` skipped) → broken, textured edges.

**3. Highlight compositing** (`kind == "highlight"`):

```python
m = cv2.GaussianBlur(m, (0, 0), 1.2)
tex = 0.78 + 0.22 * cv2.blur(rng(key, "t").normal(0, 1, m.shape).astype(np.float32), (15, 2))
a = np.clip(m * tex, 0, 1) * 0.85 * opacity
rgba = to_rgba(broadcast(YEL), a)
blend(canvas, rgba, x0, y0, mode="multiply")   # dst = dst*(1-a) + dst*(src/255)*a
```

- **Multiply** is the key: yellow darkens the paper but black serif letters stay black and readable where the stroke overlaps them. A normal-blend yellow would wash the glyphs out.
- Alpha ≤ 0.85, streaky horizontal texture (blur 15×2) → felt-tip look.
- Colour is the single accent `YEL = #EDBD2E`.

**4. Sound:** `sfx("scribble", at, 0.35)` for highlight vs `"marker"` 0.45 for other ink. The bundled scribble is synthesized (band-passed noise, ~0.55 s, 11 Hz AM) — replies called this synth SFX "tin can"; use a real/CC0 marker sound if available.

### The four yellows — do not conflate

| Yellow | Where | Mechanism | Timing |
|---|---|---|---|
| **Post-type word highlighter** (Liz's ask) | under finished words on the FIG sheet / bottom sheet / clipping | screen-space `ink` path, `style="highlight"`, multiply, linear arc-length reveal | **after** type/ransom complete |
| Region paint | Alaska landmass on the map backdrop | map-space polygon mask `YA`, south→north sweep over 16 frames, multiply 0.9 | with the naming word (`cue(0,"alaska",-4)`) |
| FIG. 0N tab | small chip on the card's top-left | `fig_tag()` = yellow mini `sheet` + Special Elite text, slap | +2 frames after sheet |
| Ransom glyph colour | individual digit scraps (e.g. "7" yellow-on-black) | `ransom_char` style table `(fg, bg)` | per glyph slap, `every` frames |

### Other highlight instances in the demo (same mechanism)

| Beat | Code | Starts (frame / s) | Target |
|---|---|---|---|
| 0 hook | `cue(0, "alaska", 14)`, `w=30`, `dur=8` | 98 / 3.27 s | "Alaska." on FIG. 01 card |
| 6 price | `cue(5, "dollars", 4)`, `pts=[(830,950),(1290,944),(1750,952)]`, `w=26`, `dur=10` | 578 / 19.27 s | under `$7,200,000` ransom on bottom sheet (`highlight-price-before/after`) |
| 8 papers | `cue(7, "folly", 2)`, path from headline bbox (`hx0, hy, hw`), `w=34`, `dur=8` | 719 / 23.97 s | "SEWARD'S FOLLY" headline on the clipping |
| 13 payoff | `cue(12, "change", 14)`, `pts=[(640,1010),(1020,1004),(1400,1012)]`, `w=24`, `dur=10` | 1283 / 42.77 s | under `POCKET CHANGE.` ransom (`highlight-pocket-before/after`) |

Pattern: highlight offset is `+2 … +14` frames after the cue word, always after the text it marks is fully shown. Stroke width 24–34 px ≈ 35–50% of the 60–68 px title size; the path sits just below the baseline and slightly overlaps descenders (fine because of multiply).

### Rebuild recipe for talkcut-adjacent overlays (Pillow/OpenCV; ASS/HyperFrames notes)

1. **Inputs:** final-cut time when the target text is fully shown (`type_done`), the target word's **ink bbox** on its paper (x0, x1, baseline), and the VO word frame if syncing to speech.
2. **Start:** `hl_start = type_done + gap`, gap ≈ 8–12 frames (demo: 12). If the VO says the word later, align to the spoken word instead.
3. **Path:** 3 screen points just below the baseline: `(x0 − 8, yb + 6)`, `((x0+x1)/2, yb + 1)`, `(x1 + 20, yb + 8)` — slight vertical offsets so it is a hand arc, **never** an axis-aligned rectangle. Extend ~10–30 px past the last glyph.
4. **Reveal:** `frac = min(1, (t_on_twos + 1) / dur)`, `dur` 8–10 frames, linear in arc length. Quantize `t` to even frames for the stop-motion feel.
5. **Look:** width ≈ 0.4 × font size; sine wobble ±1–2 px; taper ends; streak texture; **multiply** blend; alpha ≤ 0.85; colour only `#EDBD2E`.
6. **Order:** paper sheet → FIG tab → typed text → (later) highlighter. Draw the highlight after the text in the element list; multiply keeps glyphs legible.
7. **SFX:** one soft scribble at `hl_start`, ~0.35 relative; prefer recorded marker.
8. **QC:** contact sheet with typed-partial, typed-full-no-highlight, highlight-mid, highlight-done (see `figcard-01…09`).

Tool fit:
- **Pillow/OpenCV** (vendored `lib.ink`): faithful; reuse directly.
- **HyperFrames** (HTML/SVG): SVG `<path>` with `stroke-dasharray/stroke-dashoffset` animated linearly, `mix-blend-mode: multiply`, slight `feTurbulence`/`feDisplacementMap` for wobble; quantize with steps for on-twos.
- **ASS/libass:** weakest — `\clip` wipe over a `\p` thick line can fake the left-to-right reveal, but libass has no multiply blend and no textured stroke; use only if the overlay must stay in the ASS layer, and accept a flatter look.

Evidence stills: `keyframes/figcard-01…09-*.webp` (sequence sheet `figcard-sequence-sheet.webp`), `keyframes/highlight-price-{before,after}-*.webp`, `keyframes/highlight-pocket-{before,after}-*.webp`.

## What talkcut should absorb vs leave

| Absorb into talkcut explanatory overlays | Leave optional / do not make default |
|---|---|
| Slap landings (no fade) for paper chips | Full Natural Earth flying-camera engine |
| Per-glyph scrap reveal for years, prices, big numbers | Alaska jokes / demo story copy |
| FIG sheet + yellow index tab language | Synth tin-can SFX as shipped |
| Post-type yellow highlighter stroke drawn under finished words (see teardown below) | Dark UI glass cards from composition-kit mixed into this look |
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
