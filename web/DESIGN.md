# Undercut design

How the web front end looks and why. The values live in `app/globals.css` and the components; this page
explains them. Change both together.

## Idea

**Race control at night.** Undercut answers "was that a penalty?", so the page looks like the screen in the
stewards' room: a near-black timing screen, condensed italic headlines, monospace for refs and numbers, one
signal-red action, flag yellow for anything race control says. It should look worth sharing, but the
answer and its citations always come first.

Generic motorsport visuals only: kerbs, start lights, timing screens. **No F1 or FIA marks, logos, team
liveries or the F1 typeface.** Dark only (`color-scheme: dark`); there is no light theme.

## Colour

| Token | Value | Used for |
|---|---|---|
| `--bg` | `#08090b` | page canvas |
| `--card` | `#111317` | the ask box, the answer card |
| `--subtle` | `#171a1f` | panels inside the card (case cards, rows, decision list) |
| `--chip` | `#1f2329` | article chips, hover fills |
| `--fg` | `#f2f3f5` | headings, the verdict, bold text |
| `--muted` | `#9aa1ab` | body text that supports, labels |
| `--faint` | `#5d646e` | hints, footer, placeholder |
| `--line` / `--line-soft` | `#262a31` / `#1b1e23` | borders / row dividers |
| `--primary` | `#ff2d2d` | **the** action (Ask, Post on X), start lights, kerb, replay buttons |
| `--accent` / `--accent-tint` | `#ff5a4f` / `#3a1414` | decision chips (text / fill), links |
| `--flag` | `#ffd21f` | race-control text: "Ask the stewards", "Stewards' verdict", session tags, replay captions |
| `--green` | `#2bd97c` | the "2026 season" live dot, throttle bars |
| `--danger` | `#ff6b6b` | error messages |
| `--series-1..3` | `#38c6ff` `#ff8a1f` `#c77dff` | the cars in replays and charts (never red: red means action) |

Red is spent on actions and on decisions you can open; don't use it for decoration. Yellow is spent on what
the stewards or race control say. shadcn's token names are mapped onto these in the `@theme inline` block.

## Type

| Font | Variable / class | For |
|---|---|---|
| Barlow Condensed 600–800, italic | `font-display` | the hero headline, the question title, the Ask button, the wordmark |
| JetBrains Mono | `font-mono` | labels (uppercase, `tracking-widest`, `text-xs`), refs, chips, numbers, telemetry |
| Inter | `font-sans` (default) | everything you read: the verdict, cases, explanations |

Labels look like `ASK THE STEWARDS`: mono, uppercase, wide tracking, small, often with a 4 × 12 px yellow bar
in front.

## Atmosphere

- **Kerb stripe** (`.kerb`): 6 px of red/white diagonal stripes, at the top of the page and of the answer card.
  It's the signature; use it nowhere else.
- **Telemetry grid**: a 48 px grid on `body::before`, masked to fade out from the top centre, plus a red glow
  above the hero. Keep it faint (white at 4.5 %).
- **Start lights** (`.lights`, `components/start-lights.tsx`): five reds light one by one while an answer
  loads, with status lines underneath. They replace any spinner.
- **Track map** (`components/track-canvas.tsx`, landing only): ten cars lapping the British GP outline (a real
  outline from `track_outlines`, baked in) on a canvas. The pointer pushes cars off line and they turn flag
  yellow until they settle back. Three cars in the replay series colours, the rest `--muted`; never red. A
  still frame under `prefers-reduced-motion`.
- **Motion**: answers and the loader `rise` in (0.5 s). Both turn off under `prefers-reduced-motion`.

## Logo

**The mark** (`components/logo-mark.tsx`, `app/icon.svg`): on a `--card` tile with 7/32 rounded corners, a
white bar (the car ahead) and a red arrow under it that comes out further ahead: the undercut. Both lean
12° like the italic display type. Original drawing: no letters, no speed lines, nothing from a series or
team mark.

- Colours are fixed: `#f2f3f5` bar, `#ff2d2d` arrow, `#111317` tile. Don't recolour it or put it on red.
- It must read at 16 × 16: two shapes only, no outline, no extra detail.
- **Lockup**: the mark, then the "Under**cut**" wordmark in Barlow Condensed 800 italic, the mark about the
  cap height plus a bit (28 px next to `text-2xl`), a 10 px gap. In the header the tile gets a 1 px `--line`
  ring so it doesn't sink into the canvas.
- Files (App Router metadata conventions, `app/`): `icon.svg` (browsers), `favicon.ico` (16/32/48 PNGs,
  older browsers), `apple-icon.png` (180 px, full-bleed square, iOS rounds it). The two PNG files are
  rendered from `icon.svg` with sharp; redraw all three and the component together.
- The link preview shows the lockup at 52 px, centred.

## Page

1. Logo lockup (mark + "Under**cut**", the second half red) and the "2026 season" live dot.
2. Hero: "WAS THAT A **PENALTY?**" and one sentence on what the site does.
3. Ask box, with three example questions under it ("Try").
4. On the landing only (no question asked, no `?q=`, `data-landing` on `AskPanel`):
   - **Track panel** (`components/track-panel.tsx`): the track map in a tall rounded panel, beside the hero from
     `lg`, under the ask box on phones. Over it, a frosted race-control message about a real decision on that
     circuit (British GP 71) with an outlined "Ask about it" link: outlined, because the Ask button is the one
     solid red action.
   - **How it works** (`components/how-it-works.tsx`): three rows (Precedents, Penalties, Replays), each a
     heading and a line beside an example exchange: the question as a right-hand bubble, a shortened
     "Stewards' verdict" with real decision chips linked to the FIA PDFs, and "Ask this for real". The
     examples are real 2026 decisions; check them against the database when you change them. Replays are
     named here on purpose: nothing else on the landing says they exist.
5. Start lights while waiting, then the answer card.
6. Footer: the model may be wrong, guidelines are not regulations, not affiliated, data sources.

**Wide screens.** Before a question, from `lg` the landing is 1240 px wide: hero and ask box on the left, the
track panel on the right, "How it works" under both. Without the landing (a phone, or a shared link loading)
it is one 760 px column. Once a question is asked (`data-split` on
`AskPanel`), from `lg` (1024 px) the page widens to 1600 px and splits into panes so the answer is on screen
without scrolling past the hero: a sticky 22 rem left pane (smaller headline, explainer hidden, ask box and
examples) and the answer on the right. From `2xl` (1536 px) the answer card splits again: answer text on the
left, the opening replay and "All sources" in a 26 rem column on the right. Narrower screens keep the one
column, in the same order.

## Answer card

The model writes plain lines; `lib/blocks.ts` turns them into a layout (no backend change). Top to bottom:

1. **Kerb, "STEWARDS' VERDICT", the question** as the card's title, so a shared screenshot explains itself.
2. **Opening replay** only when the answer cites **1–2 decisions** (`FEW`): the question is about one
   incident. For broader questions a single replay would show a random crash first.
3. **Verdict**: the first paragraph, larger and bright. A paragraph with **more than 3 citations**
   (`INLINE_REFS`) shows the sentence clean and folds the chips into "▸ N sources".
4. **Section labels**: lines ending in ":" become mono labels.
5. **Cases**: each list line.
   - **Card** (lists of up to 4): yellow session tag (or `01`, `02` for numbered lists), who and where in
     bold, what happened, its sources, "▶ Replay the incident".
   - **Row** (lists longer than 4, `COMPACT`): one line like a timing table; the decision chip and a
     "▶ Replay" button on the right (under the text on phones); the replay opens under its row.
   - **Total** (a line citing **more than 2 decisions**, `SINGLE`): "19 penalised collisions…" is a count, not
     an incident. The sentence gets the full width; its decisions fold into "▸ N decisions", each with its
     title and its own ▶ Replay. Never give a total one replay button.
   - An article cited right after "under" stays in the sentence as plain mono text ("under B1.8.5"); other
     citations move to the sources row.
6. **All sources**, folded (open when there are 3 or fewer decisions): every decision with its replay and
   race chart, then every article.
7. **Share**: "Disagree with the stewards? Share it", Copy link, Post on X (red).

## Chips

- **Decision**: red text on `--accent-tint`, `Canadian GP · 98 ↗`, links to the FIA PDF, full ref in the
  tooltip. Turns solid red on hover.
- **Article**: grey (`--chip`), `B1.8.5`, `ISC App L Ch IV 2d`, no link.
- **Replay button**: red outline, `▶ Replay`, solid red when open.

## Link preview

`app/og/route.tsx` draws the X / Open Graph card (1200 × 630): canvas `#08090b`, kerb on top, then centred: the
logo lockup, the question in quotes, a short yellow rule and the tagline. It uses the default font (no bundled
Barlow).

- **Everything sits in a centred 560 px column.** X shows the whole card, but chat apps (iMessage, WhatsApp,
  Signal) crop it to about a square around the centre: anything outside the middle 630 px is cut off.
- The question shrinks with its length (56 / 46 / 38 px) and is cut at 120 characters with "…"; the page title
  under the card still has all of it.

## When changing the design

- Keep the answer readable first: citations, refs and the "may contain mistakes" footer are not optional.
- Check a broad question ("all collision penalties in 2026") and a single-incident one, on desktop and at
  375 px wide.
- Lint, typecheck, `npm test` (`lib/blocks.test.mjs` covers the answer layout rules) and `npm run build`.
