# DESIGN.md, ensemblitz

Status: Direction A (Field Telemetry / Swiss Press) is locked by Jesús as the Step 0 visual direction on 22 Dec 2026 and is implemented in `src/ensemblitz/site/`. Cool-white paper, IBM Plex Sans for prose, Paper Mono for figures, 2px structural borders, and cobalt versus slate to separate Model from Market. Any further change of visual direction requires Jesús's approval (antislop R-37). Agent rules live in `AGENTS.md` and `.cursor/rules/antislop.mdc`.

## 0. Step 0 decisions (22 Dec 2026) and PR 1b refinement (23 Dec 2026)

Locked-in product and visual direction. Direction A is live on the site.

- **Visual Direction A: Field Telemetry / Swiss Press.** Games first, figures in monospace, prose in a clean sans.
- **Sportsbooks and betting operators:** Jesús confirmed on 22 Dec 2026, as a deliberate Step 0 product decision, that the exclusion stays. This is a confirmed product choice, not a silent omission. No sportsbook recommendations, no betting-operator recommendations, no individual bookmaker prices, and no expected value. The only market figure is the consensus.
- **Hard floor vs cosmetic defaults (23 Dec 2026):** Direction A's hard floor stays non-negotiable: data truth, WCAG AA contrast, `>= 13px` everywhere, `<= 2` font families (`IBM Plex Sans` and `Paper Mono`), zero official NFL logos, zero CC BY-SA assets, zero sportsbooks/EV, zero lookahead, `375px` non-overflow, zero-JS readable core, explicit model/market labeling, and visible source/date/coverage/denominators. Rigid cosmetic defaults (such as uniform `2px` radii or banning franchise colors on team marks) may be relaxed where choices genuinely improve UX without generic AI slop.

## 1. Design direction

An NFL forecast sheet read as a printed telemetry panel: games first, figures in monospace, prose in a clean sans. Dial: **ENERGY 3 / RHYTHM 3 / MOTION 1**.

- **Hard rules (enforced in CI by `scripts/check_site.py`):**
  - **Max 2 font families:** `IBM Plex Sans` (headlines, UI, prose) and `Paper Mono` (numbers, probabilities, EPA deltas, team codes, timestamps, tables, micro-labels). No `Doto`, no `Arial`, no third family. Body paragraphs never use monospace.
  - **Max 3 body text sizes:** `13px` (metadata, table cells, captions, chart labels), `15px` (body copy, controls, facts, navigation), `17px` (hero lede and subheads). Display headlines (`34px` to `72px`) and featured data readouts (`32px` to `44px` in `Paper Mono`) are documented separately as display/readout roles.
  - **Minimum 13 px everywhere:** zero visible text below `13px`, including table sort indicators, tags, mobile labels, and chart labels.
  - **Border radius:** `2px` (`--r-s`) remains the default for cards, buttons, inputs, and tags (no capsule-pill clutter). Circular radii (`10px` / `50%`) are allowed only on explicitly allowlisted chart mark selectors (currently `.radar-dot`). Legacy `.chipf` remains forbidden.
  - **No eyebrow kickers:** no `<small>` kicker stacked above `<h1>`. Context such as season or week sits naturally in the lead copy below `<h1>`.
  - **No nested cards:** game rows sit on 1px hairlines; flagged games lift onto `--surface` with a `4px` left vertical `--model` bar rather than boxes inside boxes.
  - **No beige and no purple on base UI tokens:** cool-white paper (`#F4F6F8`) and slate dark mode (`#0C1016`). Curated 32-team franchise accents (`[data-team="XXX"]`) are exempt from this base-palette rule.
  - **No official NFL logos or derivatives.**
  - **Zero JavaScript on the reading path:** every page reads in full as static HTML and CSS. Optional `app.js` and `theme.js` add filters, theme, copy-link, chart tooltips, and the browser SHA-256 checker. GoatCounter remains off unless `ENSEMBLITZ_GOATCOUNTER_CODE` is set.

## 2. Typography (self-hosted SIL OFL 1.1 woff2, no CDN)

If a webfont file is missing, the stacks fall back to `system-ui, sans-serif` and `ui-monospace, monospace`. Offline builds never depend on a CDN.

| Role | Font | Sizes | Use |
|---|---|---|---|
| Display headlines | **IBM Plex Sans** (`wght 700`) | `34px`, `40px`, `clamp(40px..72px)` | Hero `<h1>`, day/section `<h2>`, card matchup `<h3>` |
| Body and UI | **IBM Plex Sans** (`wght 400-700`) | `13px`, `15px`, `17px` | Metadata/captions (`13px`), prose/controls (`15px`), lede (`17px`) |
| Featured readouts | **Paper Mono** (`wght 600`, tabular) | `32px`, `36px`, `44px` | Hero summary counters and card win probability |
| Inline figures | **Paper Mono** (`wght 400-700`, tabular) | `13px`, `15px`, `17px` | Team codes (`KC @ LA` / `KC en LA`), kickoff times, points, ranges, margins, totals, EPA, table cells, dates |

## 3. Colour (cool paper + cobalt model + slate market + franchise accents)

WCAG 2.x contrast is enforced in CI by `scripts/check_site.py`. Every registered pair meets AA.

| Token | Light | Dark | Use |
|---|---|---|---|
| `--paper` | `#F4F6F8` | `#0C1016` | Page background (cool white / slate) |
| `--surface` | `#FFFFFF` | `#141A22` | Top bar, hero band, flagged game row, table highlight |
| `--ink` | `#10141A` | `#F4F6F8` | Primary text, headlines, 2px structural rules |
| `--ink-2` | `#3A4452` | `#B7C0CC` | Secondary text, ledes, captions, table headers |
| `--ink-3` | `#4A5564` | `#9AA6B4` | Metadata, 1px inner hairlines |
| `--rule` | `#C5CDD6` | `#2A3340` | Hairline borders, chart gridlines |
| `--cell-off` | `#D5DCE3` | `#2C3542` | Probability bar track (decorative) |
| `--bar-other` | `#6E7A88` | `#5A6574` | Non-picked histogram bars |
| `--model` | `#0B3D91` | `#7BA4E8` | Model figures, EPA bars to the right of `0.00`, disagreement mark |
| `--mkt` | `#4A5568` | `#A8B3C2` | Market figures and EPA bars to the left of `0.00` |
| `--flag` | `#0B3D91` | `#7BA4E8` | Same cobalt as `--model`; left signal on flagged rows |
| `--on-flag` | `#FFFFFF` | `#0C1016` | Ink on the cobalt mark |
| `--hit` | `#1B5E3B` | `#5FBF8A` | Graded hit |
| `--miss` | `#9B1C1C` | `#EE7C84` | Graded miss |
| `--warn` | `#8A4B08` | `#D98E1F` | Discrepancy icon, always with text |

### Curated 32-team franchise accents (`--tm`, `--tm-ink`)

Defined outside the base `:root` blocks using `[data-team="XXX"]` selectors for all 32 exact keys in `src/ensemblitz/site/names.py` (`ARI` through `WAS`, using `LA`, `JAX`, `WAS`), with separate light, explicit dark (`:root[data-theme="dark"]`), and system dark (`@media (prefers-color-scheme: dark)`) rules. Explicit and system dark values must match identically.

- **Utilities:** `.tm-mark` (`26px x 26px` inline-grid centered `Paper Mono` `13px` bold text monogram, `--tm` background, `--tm-ink` text, `2px` radius) and `.tm-bar` (`4px` accent bar/border in `--tm`). Zero official NFL logos or derivatives.
- **CI contrast gates (`check_team_colors`):** `--tm-ink` on `--tm` `>= 4.5:1`, `--tm` on `--paper` `>= 3.0:1`, and `--tm` on `--surface` `>= 3.0:1` in both light and dark modes.
- **Anti-beige / anti-purple exemption:** Applies strictly to base UI tokens. Curated franchise accents (such as `BAL` purple or `MIN` purple) are allowed inside `[data-team]`.

Rules:
- Model and Market are never distinguished by colour alone: each figure keeps its label.
- Cobalt `--model` and slate `--mkt` remain reserved exclusively for Model vs Market in Week Radar and probability readouts.
- No semantic green or red for EPA sign: the printed sign and the bar direction carry the meaning.
- Forbidden on base UI surfaces: gradients, glow, glassmorphism, beige, purple, or a second decorative accent.

## 4. Layout, hero and components

- **Container:** `1240px` max width, `24px` gutter (`16px` at `<= 640px`). Zero horizontal overflow at `375px`.
- **Hero (`.hero-band`):** `--surface` with a bottom `2px` `--ink` rule. Homepage order above the fold: compact 2026 live record, this week's games, then the Top-3 playoff leverage spotlight.
- **Borders:** `2px` structural borders on the top bar, hero, tables, and alerts; `1px` inner hairlines between rows.
- **Spacing scale (px):** `4, 8, 12, 16, 24, 32, 48, 64`.
- **Game row:** time | team codes in `Paper Mono` with full names | winner, probability, bar, market | expected points | margin | total. Flagged rows (`>= 10` points from market on the warning copy; the row mark still uses `FLAG_PP`) carry a `4px` left `--model` rule.
- **Matchup Card:** pure-CSS diverging EPA bars centred at `0.00` (`0,00` on `/es/`). Positive EPA grows right in `--model`; negative EPA grows left in `--mkt`.
- **Week radar:** full-width horizontal HTML/CSS dumbbell track (`.radar-track`, not SVG) above the day list. Axis is printed home-win probability `0%` to `100%`, with centered `50%` label (`.radar-scale-mid`). Hollow `--mkt` ring is the market; filled `--model` dot is the model (`.radar-dot` allowlisted for circular radius). Flagged rows keep the `4px` left `--flag` rule. Labels sit in HTML (`>= 13px`). Rows sort by `(-abs(home_gap), id)` using the difference of the printed home-win percentages (not favourite-gap).
- **LightGBM waterfall:** horizontal full-width HTML/CSS tracks (`.shap-track`, not SVG) for `explanation.lgbm_shap` only (LightGBM baseline, groups by `|contribution|`, prediction), omitted cleanly if non-finite or `abs(residue) > 0.005`. Positive bars use `--model`, negative bars use `--mkt`; the printed sign carries the meaning. The Stack Blend section under it uses diverging HTML/CSS bars (`.blend-track`) with explicit `Peso`/`Aporte` (`Weight`/`Contrib.`) headers.
- **Chart tooltip:** optional `app.js` surface (`#chart-tip-live`), `--surface` with a `2px` `--ink` border, `2px` radius, no blur, WCAG 2.2 SC 1.4.13 hoverable/dismissible with `aria-describedby` and `Escape`.
- **Metric explanations:** Layer 1 inline cues (`menor = mejor` / `lower = better`); Layer 2 native `<details>` (`? Cómo leer estas métricas` / `? How to read these metrics`); Layer 3 glossary anchors on `/metodo` and `/en/method`: `#spread`, `#epa`, `#log-loss`, `#brier`, `#consenso`.
- **Mobile tables (`<= 640px`):** zero horizontal scroll site-wide. Narrow tables fit (`table.fit`); wide tables stack into `data-label` blocks (`table.stack`).
- **Breakpoints:** `1100px`, `900px`, `640px`. Minimum touch target `44px`.

## 5. Motion (dial 1)

Honours `prefers-reduced-motion`. Hover and focus only. No loops, pulses, parallax, or script-driven indicators.

## 6. Copy and data conventions on screen

- No em dashes anywhere in text or generated assets.
- Team names are the official English names in both languages.
- Margin: always the predicted favourite with a positive winning margin (`HOU +8,7` / `HOU +8.7`). The negative spread sign (`HOU −12,5`) is reserved for the market handicap line, never for the model margin.
- Market gap: integer difference computed from the two displayed percentages.
- Times: `Europe/Madrid` (24-hour clock) on `/es/`, `America/New_York` (12-hour AM/PM ET) on `/en/`.
- Empty states: plain human text, zero repository paths, zero bookmaker prices or EV.
- **Sportsbooks and betting operators:** Jesús confirmed on 22 Dec 2026, as a deliberate Step 0 product decision, that the exclusion stays. This is a confirmed product choice, not a silent omission. The site never names a sportsbook or an exchange, never shows an individual price, and never shows expected value. No sportsbook recommendations and no betting-operator recommendations. The only market figure is the consensus. `scripts/check_site.py` rejects bookmaker and exchange names.
- Shrinkage constants, DecayedMean versus Kalman caveats, and provenance disclaimers sit in `<details>` or on `/metodo`, not on the primary game cards.

## 7. Delivery gate

`scripts/check_site.py` (contrast of every registered base pair and all 32 team accents in light and dark mode, `<= 2` font families, zero `< 13px`, allowlisted circular radii on chart marks only, no beige/purple on base UI tokens, em dashes, language parity, ET on `/en/`, glossary anchors, `<details>` metric cards, pure-CSS EPA bars, 375px overflow guards, unique RSS guids and season/week pairs, no bookmaker names) plus the bilingual HTML build.

## 8. Chart and geometry defaults (review guidance)

Review guidance only (not enforced as CI gates in `scripts/check_site.py`):

- **Curves:** straight segments or monotone interpolation between measured points; never use splines that overshoot or invent peaks/troughs outside the data.
- **Bars:** start at zero (or at the `0.00` center for diverging bars); no truncated axes.
- **Labels and focus:** prefer direct labels on marks over separate legends; highlight one focal series and mute the rest; use a table when there are too many categories for a clean chart.
- **Concentric radii:** nested containers use `innerRadius = max(0, outerRadius - padding)`.
- **Column alignment:** icons, labels, and figures in repeated rows share fixed vertical columns.
- **Card metric baselines:** in a row of cards or readouts, the key figure shares one horizontal baseline or top edge; reserve label height (or use CSS `subgrid`) when labels wrap to different lengths.
- **Tooltips and overlays:** keep tooltips inside the viewport without covering the pointed-at mark or chart extremes (especially for future 2D team maps).
- **Segmented SVG arcs:** if rounded-cap segmented arcs are ever used, trim `stroke-width / 2` off each arc end so gaps stay visible.
- **Future self-hosted fonts:** any future self-hosted font must include full Spanish glyphs (`á é í ó ú ü ñ ¿ ¡`, `−`, `–`) and tabular figures (`tabular-nums`). This does not relax the `<= 2` font-family hard floor.
