# The Settlement Gap — editorial case-study contract

This file governs the static Next.js case study in `site/`. The repository-level `../DESIGN.md` governs the relationship between the case study and the Settlement Operations Workbench.

## Product role

The case study is an authored SQL investigation for data-analytics and BI reviewers. It answers one question: why can completed merchant purchases fail to reconcile to recorded settlement value?

It is not a tour of application views. It explains the metric contract, follows evidence through the canonical SQL model chain, reaches an operational recommendation, and then hands one payment to the workbench. The workbench owns repeatable exploration and transaction-level triage.

## Narrative order

The route has six anchored chapters (reduced from ten on 2026-09-28 because the page read as crowded):

1. **Answer** (`#question`): the stakeholder question and the concise answer, shown once, under the hero tally.
2. **Contract** (`#contract`): fit the halves, then one ledger row per metric; population, currency, model and tolerance open on demand.
3. **Data** (`#model`): the two sides of the source model, then the four scripted closes on one date axis with a single synthetic disclosure.
4. **Investigation** (`#baseline`): six steps beside the counter cloth, resting on `close_summary`, `segment_isolation` (`#isolation`) and `exception_queue` (`#classification`); SQL and full result tables open on demand. One payment trace closes the chapter.
5. **Proof** (`#validation`): finding, action, decision and owner; the model chain; the quality-check count with the full list, the `EXPLAIN ANALYZE` target, reproduction commands and limits.
6. **Use it** (`#ask`): the workbench deep link (`#workbench`) beside the MCP endpoint, then the replayed `trace_payment` call and the request path. The replay is a typographic call log in the ledger language, never mock application chrome, and its result fields are checked against the live tool by `mcp_server/tests/test_payload_parity.py`.

Chapter navigation follows that argument. Do not add the workbench’s four views as parallel case-study chapters. Evidence that is useful but not needed to follow the argument (SQL, full tables, check lists, client setup) lives in a `<details>` disclosure, never in a new section.

## Evidence contract

`src/data/project-data.json` is generated from the canonical SQL marts and is typed as `CaseStudyDataV2` in `src/lib/project-data.ts`.

- Every displayed count, percentage, money value, table row, bar width, SQL excerpt, query ID, dataset version, as-of date, quality result, and build identifier must come from that payload.
- Money is represented as `{ currency, minorUnits }` and formatted only at presentation time.
- Query IDs must be registered engine IDs: `close_summary`, `segment_isolation`, `exception_queue`, and `payment_trace` where applicable.
- Scenario IDs must match `data/scenarios.json` exactly.
- Do not publish invented timings, benchmark language, parity results, or operational impact.
- Qualitative connective copy may live in the component, but it must not introduce unsupported facts or figures.
- The snapshot and all incidents must be labelled synthetic. They are never described as real customers, real incidents, real-time processing, predictive fraud, compliance, or business impact.
- Monetary findings remain within one currency. Never display a combined EUR/GBP/AUD/CAD total.

## Art direction

Colour, type, motion and the meaning of each drawing are set in `../DESIGN.md`. On this page:

- The hero is the tally of the traced payment. Its halves close as the reader scrolls, and the fee cuts turn red.
- Grounds alternate wool and fleece by chapter. Contract and Proof are fleece.
- The current chapter is a notch in the navigation rule.
- Prefer alignment and rules over card containers. The page itself never scrolls sideways.

## Components

### Metric ledger

Each public metric exposes its definition, population, grain, currency boundary, SQL model, and query ID. The displayed match tolerance is formatted from payload minor units.

### Fit the halves

Seven real payments from the walkthrough's close, one per outcome. It works by button, keyboard and drag. Without script all seven are shown closed, each with its sentence.

### Counter cloth

One canvas counter for each payment on the close. It stays in view while the steps scroll, and each step names its layout in `data-cloth-step`. The canvas only moves what `closePayments` says; every figure is also in the text beside it.

### Day stick

One cut for each day around the close, as deep as the share of payments that broke a rule, with the control limit dashed across. It shows the fix landing. `dayHistory` comes from `close_history`.

### Two sides and the model stick

Source tables are grouped by the half they cut and meet at `transaction_id`. The SQL chain is one stick with one cut for each model.

### SQL and results

Pair each query excerpt with its payload query ID and model. Keep code keyboard-scrollable. Result charts must have an adjacent table or equivalent exact labels; no charting library is necessary.

### Exception evidence

Show every true reason while explaining that primary-label precedence is only a stable queue sort. Never imply that the primary label erases secondary evidence.

### Workbench handoff

The workbench panel in the last chapter may reuse only payload evidence. Its single primary action opens a deep link in the form:

`?view=trace&scenario=<scenario_id>&payment_id=<id>`

Session review actions are described as session-only and non-mutating. The free-tier wake disclosure remains visible.

## Accessibility

- Preserve one `h1`, logical heading order, semantic landmarks, and the skip link.
- Keep visible focus for all controls and links.
- Navigation and buttons have at least a 44px target.
- Diagrams expose relationships through text, not colour or position alone.
- SQL and tables are keyboard-scrollable and labelled.
- Every status includes a word, not colour alone.
- Reduced-motion mode must remove smooth scrolling and transitions without hiding information.
- The page remains fully usable at 200% zoom.

## Responsive behaviour

The required review widths are 1440, 1024, 768, and 390 CSS pixels.

- Desktop may use asymmetric query/result pairings.
- Tablet collapses before evidence labels crowd.
- Mobile uses one reading column, a horizontally scrollable chapter nav, full-width actions, and contained table/code overflow.
- No evidence, limitation, query identity, or diagram description may be hidden at narrow widths.

## Performance and static delivery

- Next.js uses `output: "export"`, `images.unoptimized: true`, `trailingSlash: true`, and the `/payments-analytics` base path.
- The build artifact is `site/out` and includes `public/.nojekyll`.
- The route stays server-rendered with authored inline behaviour only. `scripts/strip-next-runtime.mjs` removes unused hydration code; introducing a client component requires revisiting that post-processing contract.
- Runtime response headers, server actions, API routes, middleware, and other server-only features are out of scope.
- Do not add Tailwind, a UI kit, analytics, a charting library, animation dependencies, or WebGL.
- Target mobile Lighthouse performance and accessibility scores of at least 90, LCP below 2.5 seconds, and CLS below 0.1 under the repository profile.

## Review checklist

Before the case-study UI is complete:

1. Generate or verify `CaseStudyDataV2` from the canonical SQL marts; do not hand-edit it.
2. Confirm all public query IDs and scenario IDs match the engine registry and manifest.
3. Run lint, type checking, static build, local Playwright tests, and Lighthouse.
4. Inspect 1440, 1024, 768, and 390px for overflow, hierarchy, code/table containment, and navigation.
5. Check keyboard focus, heading order, skip navigation, reduced motion, text-labelled statuses, and touch targets.
6. Confirm the case study does not mirror workbench navigation and contains at most one current application screenshot.
7. Confirm there are no Vercel URLs, external asset requests, invented metrics, fabricated timing, or mixed-currency totals.
8. Verify canonical Pages URLs, the payment-trace deep link, repository links, dataset version, and commit SHA.
