# The Settlement Gap design contract

The Settlement Gap has two complementary surfaces with one data contract:

- **The Settlement Gap** is an authored walkthrough that explains one SQL investigation and hands the reader to the workbench.
- **Settlement Operations Workbench** is a compact product surface for daily-close triage and payment tracing.

They share metric definitions, scenario IDs, dataset metadata, query IDs, status language, and deep links. They do not repeat each other's navigation or charts.

## The idea

Both surfaces are built on the **split tally stick**. A payment was notched into a stick, the stick was split, and the two halves were later fitted together to prove they agreed. The upper half (stock) is what the contract expects. The lower half (foil) is what was recorded. SQL decides whether they fit; the drawing only shows it.

| Outcome | What the drawing does |
|---|---|
| Matched | Halves close and the seam turns woad blue |
| Missing | The lower half is an empty dashed outline |
| Currency mismatch | The lower half is a darker wood |
| Amount or fee mismatch | The cuts in that zone don't line up and turn madder red |
| Late | The lower half sits past a dashed deadline |
| Disputed | A weld-yellow cord holds the halves apart |
| Not due yet (workbench) | A grey dashed outline, never a closed pair |

Cuts are the digits of real amounts: a deep cut is five, a shallow cut is one, amount on the left, fee on the right. Say that this simplifies the Exchequer's scale. Don't claim its cloth was chequered; historians dispute it, so the grid is only "ruled".

## Logo

A counting token split like a tally stick. Its notches don't line up, so the gap steps across it like an S. The upper half is bone and the lower half is hazel, `#CFA06A`, which is a material and never a status.

- It lands and parts once, in under a second. Hovering makes the halves try to fit. With reduced motion it is simply still.
- Leave clear space of a quarter of its width. Use `settlement-gap-tab.svg` below 24px: its gap and notches are wider and sit on whole pixels.
- Don't close the gap, line up the notches or recolour it with a dye.

## Shared foundations

- **Tokens** live in `site/src/app/globals.css` `:root`. The workbench mirrors them as `--wb-*`, and `tests/test_ui_integrity.py::test_token_blocks_match` fails on drift. Streamlit's own chrome is themed in `.streamlit/config.toml`.
- **Grounds:** blue-black wool `#14161D` for the story, raw fleece `#E3E5E1` for evidence. The workbench is all wool.
- **Dyes carry meaning and nothing else does:** woad `#7FB0EA` is matched, madder `#F47C66` is broken, weld `#EBCB52` needs attention (late, disputed). Fleece uses darker steps of each. Buttons and headings stay neutral. A word always sits beside a dye, and counters also carry a cut.
- **Type:** Faculty Glyphic for headings (one weight, so size sets the order), IBM Plex Sans for reading, IBM Plex Mono for code. All local, all open licence.
- **Images** are the stick halves, bone counters, a knife, wool and one still life, all in `site/public/art`. Notches, cords, charts and layouts are code, drawn from data. No video, WebGL, remote assets or fake screenshots.
- **The notch measurements** exist twice, in `tally.tsx` and `dashboard/components/tally.js`. A test keeps them equal.

## Motion

Movement copies what wood, counters and cord would do: halves slide and knock, a knife opens cuts, counters are lifted, turned and put down, a cord is wound on.

- A direct response takes 200 to 400ms. A counter layout may take 900ms, because the reader is following it.
- Ease out only. No bounce, no loops, no scroll hijacking.
- A drag follows the pointer, and lets go into a transition that can be interrupted.
- Scroll-linked motion sits inside `@supports (animation-timeline: view())`. Without it, without script, or with `prefers-reduced-motion`, the finished state is simply there.
- Write scroll animations with longhand `animation-*` properties, or name the keyframes inside the shorthand. The build drops `both` from a nameless shorthand, and the finished state is lost.
- `site/e2e/overlaps.ts` wheels through the page at every review size and fails if any text lands on other text. Keep it passing.
- Never count a figure up through values the data doesn't hold.

## Workbench

- The path is: read the close, narrow the exceptions, open one payment, see the broken rule, export the evidence.
- Stable views are `close`, `exceptions`, `trace` and `catalog`. The switch is a radio group underneath.
- Scenario and as-of date sit in the page, not in a sidebar, so phones see them. The date is limited to the range the snapshot can answer.
- A close is never called clean while payments are still awaiting settlement.
- Coloured counters open their payment. The rest are one plain pile, because the queue has no rows for them.
- Text wraps instead of being cut off. Tables that must scroll do so inside their own box.
- Review status and notes are marked as session-only and never imply a write.

## Copy and evidence

- Prefer payment, gross, expected fee, recorded fee, net settlement, due date, exception, and source snapshot.
- Write the way the author talks: first person for work the author did, contractions, short words, uneven sentences. No slogans.
- Plain wording for metrics, checks and models lives in `scripts/wording.py`, and both surfaces use it. The exact contract stays in `docs/metric_catalog.md`.
- The payments are generated, so never call them real.
- Never call mixed-currency totals revenue, gross spend customer lifetime value, or a random flag confirmed fraud.
- Always state “Synthetic demo snapshot,” dataset version, as-of date, runtime mode, and commit SHA.
- Never imply real-time operations, predictive fraud, compliance assurance, customer impact, or real incidents.

## Accessibility and quality bar

- WCAG AA contrast, visible focus, semantic heading order, ≥44px primary touch targets, reduced-motion support, and text/table alternatives for complex charts.
- Verify 1440, 1024, 768 and 390px widths, plus a short 1520 by 746 laptop window, keyboard-only use, empty filters, invalid deep links, long exception labels, and Streamlit wake states.
- Motion must explain hierarchy, feedback, or state change. No bounce or elastic easing.
- Preserve the existing Lighthouse budgets and reserve dimensions for images to avoid layout shift.
