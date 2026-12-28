import { ChapterNav } from "@/components/chapter-nav";
import { CounterCloth } from "@/components/counter-cloth";
import { FitTheHalves } from "@/components/fit-the-halves";
import { Interactions } from "@/components/interactions";
import { Logo } from "@/components/logo";
import { McpFlow } from "@/components/mcp-flow";
import { McpSession } from "@/components/mcp-session";
import { ScenarioTimeline } from "@/components/scenario-timeline";
import { DayStick, ModelStick, TwoSides } from "@/components/stick-diagrams";
import { OutcomeGlyph, Tally } from "@/components/tally";
import { assetUrl, publicConfig } from "@/lib/config";
import { countWord, formatDate, formatMoney, formatNumber, formatPercent, outcomeLabel } from "@/lib/format";
import { projectData } from "@/lib/project-data";

const {
  dailyClose, segmentFindings, exceptionSummary, investigationSteps, trace, tallies,
  closePayments, recommendation, validation, evaluation, dataset, ask,
} = projectData;

const selectedScenario = projectData.scenarios.find(({ id }) => id === projectData.selectedScenarioId)!;
const stepById = Object.fromEntries(investigationSteps.map((step) => [step.id, step]));
const successMetric = projectData.metricDefinitions.find(({ id }) => id === recommendation.successMetricId)!;
const finalClose = dailyClose[dailyClose.length - 1];
const unmatched = finalClose.eligibleCount - finalClose.matchedCount;
const exceptionTotal = segmentFindings.reduce((sum, { exceptionCount }) => sum + exceptionCount, 0);
const feeMismatches = exceptionSummary.find(({ id }) => id === "fee_mismatch")!;
const worstSegment = [...segmentFindings].sort((a, b) => b.exceptionCount - a.exceptionCount)[0];
const calmestSegment = [...segmentFindings].sort((a, b) => a.exceptionCount - b.exceptionCount)[0];
const heroTally = tallies.find(({ paymentId }) => paymentId === trace.paymentId)!;
const matchedTally = tallies.find(({ outcome }) => outcome === "matched")!;
const qualityPassed = validation.qualityResults.filter(({ status }) => status === "pass").length;
const reasons = [...projectData.primaryLabelPrecedence, "matched"];

const { mcpUrl } = publicConfig;
const localMcpCommand = "claude mcp add settlement-gap -- uv --directory ./mcp_server run settlement-gap-mcp";

const workbenchUrl = (() => {
  const params = new URLSearchParams({
    view: "trace",
    scenario: trace.scenarioId,
    payment_id: trace.paymentId,
  });
  return `${publicConfig.workbenchUrl}/?${params.toString()}`;
})();

const structuredData = JSON.stringify({
  "@context": "https://schema.org",
  "@graph": [
    {
      "@type": "Article",
      headline: "The Settlement Gap",
      description: projectData.question.conciseAnswer,
      url: publicConfig.siteUrl,
      author: { "@type": "Person", name: "Abinash Prasana" },
      about: ["SQL", "payment settlement reconciliation", "data analytics"],
    },
    {
      "@type": "Dataset",
      name: dataset.label,
      version: dataset.version,
      temporalCoverage: `${dataset.window.firstTransactionDate}/${dataset.window.lastTransactionDate}`,
      description: selectedScenario.disclosure,
      distribution: {
        "@type": "DataDownload",
        encodingFormat: "text/csv",
        contentUrl: `${publicConfig.repositoryUrl}/tree/main/data/raw`,
      },
    },
  ],
}).replace(/</g, "\\u003c");

function QueryHeader({ queryId, model }: { queryId: string; model: string }) {
  return (
    <p className="query-header">
      <span>Query <code>{queryId}</code></span>
      <span>Model <code>{model}</code></span>
    </p>
  );
}

function SqlDetails({ sql, label }: { sql: string; label: string }) {
  return (
    <details className="reveal-details">
      <summary>Show the SQL</summary>
      <pre className="sql-block" aria-label={label} tabIndex={0}><code>{sql}</code></pre>
    </details>
  );
}

function SectionHeading({ id, title, children }: { id: string; title: string; children: React.ReactNode }) {
  return (
    <div className="section-heading">
      <h2 id={id}>{title}</h2>
      <p>{children}</p>
    </div>
  );
}

function ClothStep({
  layout,
  id,
  title,
  children,
}: {
  layout: string;
  id?: string;
  title: string;
  children: React.ReactNode;
}) {
  return (
    <article className="cloth-step" data-cloth-step={layout} id={id}>
      <h3>{title}</h3>
      {children}
    </article>
  );
}

export default function Home() {
  return (
    <>
      <script type="application/ld+json" dangerouslySetInnerHTML={{ __html: structuredData }} />
      <div className="scroll-progress" aria-hidden="true" />

      <header className="site-header">
        <a className="brand" href="#question" aria-label="The Settlement Gap, back to the top">
          <Logo />
          <span><strong>The Settlement Gap</strong><small>A reconciliation case study</small></span>
        </a>
        <nav className="site-header__nav" aria-label="Primary navigation">
          <a className="text-link site-header__workbench" href={publicConfig.workbenchUrl} target="_blank" rel="noreferrer">
            Workbench <span aria-hidden="true">↗</span>
          </a>
          <a className="text-link" href={publicConfig.repositoryUrl} target="_blank" rel="noreferrer">
            Source <span aria-hidden="true">↗</span>
          </a>
        </nav>
      </header>

      <main id="main-content">
        <section id="question" aria-labelledby="hero-title">
          <div className="hero">
            <div className="hero__stage">
              <div className="hero__copy">
                <h1 id="hero-title">The Settlement Gap</h1>
                <p className="hero__lede">Every payment has two halves: the money that should arrive, and the money that does. I went looking for the ones that don&apos;t fit.</p>
                <div className="hero__actions">
                  <a className="button button--primary" href="#fit">Fit the halves</a>
                  <a className="button button--quiet" href="#ask">Try it live</a>
                </div>
              </div>
              <div className="hero__tally" role="img" aria-label={`Payment ${trace.paymentId} drawn as a split tally stick. The halves agree on the amount but not on the fee.`}>
                <Tally tally={heroTally} idPrefix="hero" />
              </div>
              <p className="hero__finding">
                <strong>They almost match.</strong> {heroTally.sentence}
              </p>
            </div>
          </div>

          <div className="answer">
            <div className="section-shell answer__grid">
              <div>
                <h2>{projectData.question.stakeholder}</h2>
                <p>{projectData.question.conciseAnswer}</p>
              </div>
              <dl aria-label="Dataset identity">
                <div><dt>Data</dt><dd>{dataset.label}</dd><dd className="quiet">{dataset.version}</dd></div>
                <div><dt>Period</dt><dd>{formatDate(dataset.window.firstTransactionDate)} to {formatDate(dataset.window.lastTransactionDate)}</dd><dd className="quiet">Read as of {formatDate(dataset.asOfDate)}</dd></div>
                <div><dt>Purchases checked</dt><dd>{formatNumber(dataset.recordCounts.eligiblePurchases)}</dd></div>
              </dl>
            </div>
          </div>
        </section>

        <ChapterNav items={projectData.navigation} />

        <section className="case-section fleece" id="contract" aria-labelledby="contract-title">
          <div className="section-shell">
            <SectionHeading id="contract-title" title="What makes two halves match">
              For centuries the English Exchequer recorded a payment by cutting notches into a stick and splitting it lengthways. Each side kept a half. To settle up, they put the two back together and checked that the cuts lined up. I do the same job in SQL. Here are {countWord(tallies.length)} payments from one day, so have a go.
            </SectionHeading>

            <FitTheHalves tallies={tallies} />

            <h3 className="ledger-title">Four numbers to check every day</h3>
            <div className="metric-ledger">
              {projectData.metricDefinitions.map((metric) => (
                <details id={`metric-${metric.id}`} key={metric.id}>
                  <summary>
                    <strong>{metric.label}</strong>
                    <span>{metric.definition}</span>
                  </summary>
                  <dl>
                    <div><dt>Counts</dt><dd>{metric.population}</dd></div>
                    <div><dt>One row per</dt><dd>{metric.grain}</dd></div>
                    <div><dt>Currency</dt><dd>{metric.currencyBoundary}</dd></div>
                    <div><dt>Where it lives</dt><dd><code>{metric.queryId}</code> <code>{metric.model}</code></dd></div>
                    {metric.toleranceMinorUnits === undefined ? null : (
                      <div><dt>Match tolerance</dt><dd>{formatMoney({ currency: selectedScenario.currency, minorUnits: metric.toleranceMinorUnits })}</dd></div>
                    )}
                  </dl>
                </details>
              ))}
            </div>
          </div>
        </section>

        <section className="case-section wool" id="model" aria-labelledby="model-title">
          <div className="section-shell">
            <SectionHeading id="model-title" title="Each half is cut from different tables">
              One side knows what a payment should cost. The other knows what it did cost. They only meet in one join, and a payment with no settlement stays in the results with an empty half.
            </SectionHeading>
            <TwoSides entities={projectData.sourceModel.entities} relationships={projectData.sourceModel.relationships} />

            <div className="scenario-heading">
              <h3>One ordinary day and three bad ones</h3>
              <p>Each bad day has a cause, and it hits whichever merchants that cause touches. The rest of this page follows the third one.</p>
            </div>
            <ScenarioTimeline scenarios={projectData.scenarios} selectedId={selectedScenario.id} disclosure={selectedScenario.disclosure} />
          </div>
        </section>

        <section className="case-section wool wool--deep" id="baseline" aria-labelledby="baseline-chapter-title">
          <div className="section-shell">
            <SectionHeading id="baseline-chapter-title" title={`${formatNumber(finalClose.eligibleCount)} payments on the cloth`}>
              The Exchequer did its sums by pushing counters around a ruled cloth. Here is every {selectedScenario.currency} purchase from {formatDate(selectedScenario.date)}, one counter each.
            </SectionHeading>

            <div className="investigation">
              <CounterCloth
                payments={closePayments}
                categories={segmentFindings.map(({ merchantCategory }) => merchantCategory)}
                reasons={reasons}
                tracedId={trace.paymentId}
                description={`${finalClose.eligibleCount} payments as counters. ${unmatched} did not settle for the right amount, ${exceptionTotal} carry an exception, and ${feeMismatches.count} of those are fee mismatches.`}
              />
              <div className="cloth-steps">
                <ClothStep layout="laid" title="Start with one day">
                  <p>Every customer paid, so a status report would call all {formatNumber(finalClose.eligibleCount)} complete. Nothing looks wrong yet.</p>
                </ClothStep>

                <ClothStep layout="coverage" title="The headline number looks fine">
                  <p>{formatNumber(finalClose.matchedCount)} payments settled for the right amount in the right currency, and {formatNumber(unmatched)} didn&apos;t. That&apos;s {formatPercent(finalClose.coverageBps)} coverage. It would be easy to stop here.</p>
                  <QueryHeader queryId={stepById.baseline.queryId} model={stepById.baseline.model} />
                  <details className="reveal-details">
                    <summary>Show how it settled day by day</summary>
                    <div className="table-scroll" tabIndex={0} role="region" aria-label="Scrollable daily close result table">
                      <table>
                        <thead><tr><th scope="col">Read on</th><th scope="col">Matched</th><th scope="col">Coverage</th><th scope="col">Overdue</th><th scope="col">Fee delta</th></tr></thead>
                        <tbody>
                          {dailyClose.map((row) => (
                            <tr key={row.analysisAsOfDate}>
                              <td>{formatDate(row.analysisAsOfDate)}</td>
                              <td>{formatNumber(row.matchedCount)} of {formatNumber(row.eligibleCount)}</td>
                              <td>{formatPercent(row.coverageBps)}</td>
                              <td>{formatMoney(row.overdueValue)}</td>
                              <td>{formatMoney(row.feeDelta)}</td>
                            </tr>
                          ))}
                        </tbody>
                      </table>
                    </div>
                  </details>
                  <SqlDetails sql={stepById.baseline.sql} label="Daily close SQL" />
                </ClothStep>

                <ClothStep layout="exceptions" title={`${formatNumber(exceptionTotal)} payments say otherwise`}>
                  <p>Now check the fee, the deadline and any disputes. Another {formatNumber(exceptionTotal - unmatched)} turn up. Coverage misses them because it only looks at the amount and the currency.</p>
                </ClothStep>

                <ClothStep layout="category" id="isolation" title="No one category is to blame">
                  <p>Sort them by type of merchant and every row has some. {worstSegment.merchantCategory} has the most, {formatNumber(worstSegment.exceptionCount)} of {formatNumber(worstSegment.eligibleCount)}, and even {calmestSegment.merchantCategory} has {formatNumber(calmestSegment.exceptionCount)}. So it isn&apos;t a few bad merchants.</p>
                  <QueryHeader queryId={stepById.isolation.queryId} model={stepById.isolation.model} />
                  <details className="reveal-details">
                    <summary>Show every category</summary>
                    <ul className="count-list">
                      {segmentFindings.map((row) => (
                        <li key={row.merchantCategory}>
                          <span>{row.merchantCategory}</span>
                          <i style={{ "--share": row.exceptionRateBps / 10_000 } as React.CSSProperties} aria-hidden="true" />
                          <strong>{formatNumber(row.exceptionCount)} of {formatNumber(row.eligibleCount)}</strong>
                        </li>
                      ))}
                    </ul>
                  </details>
                  <SqlDetails sql={stepById.isolation.sql} label="Segment isolation SQL" />
                </ClothStep>

                <ClothStep layout="reason" id="classification" title={`${formatNumber(feeMismatches.count)} share one reason`}>
                  <p>Sort them by what went wrong and one pile is far bigger than the others. The fee on record doesn&apos;t match the contract. The small piles are what any ordinary day looks like.</p>
                  <QueryHeader queryId={stepById.classification.queryId} model={stepById.classification.model} />
                  <details className="reveal-details" open>
                    <summary>Show every reason and the money behind it</summary>
                    <ul className="count-list count-list--reasons">
                      {exceptionSummary.map((reason) => (
                        <li key={reason.id}>
                          <OutcomeGlyph outcome={reason.id} />
                          <span>{outcomeLabel(reason.id)}</span>
                          <strong>{formatNumber(reason.count)}</strong>
                          <small>{formatMoney(reason.affectedValue)}</small>
                        </li>
                      ))}
                    </ul>
                    <p className="figure-note">A payment can break several rules, so these can add up to more than {formatNumber(exceptionTotal)}. The order only decides where it sits in the queue.</p>
                  </details>
                  <SqlDetails sql={stepById.classification.sql} label="Exception classification SQL" />
                </ClothStep>

                <ClothStep layout="lifted" title="Pick one up">
                  <p>Payment <code>{trace.paymentId}</code> is a {formatMoney(trace.gross)} {trace.merchantCategory.toLowerCase()} purchase. It settled on time and for the right amount. Only the fee is wrong.</p>
                </ClothStep>
              </div>
            </div>

            <article className="trace-card" aria-labelledby="trace-title">
              <header>
                <h3 id="trace-title">Payment <code>{trace.paymentId}</code></h3>
                <p className="trace-card__flags">{trace.flags.map((flag) => <span className="flag" key={flag}><OutcomeGlyph outcome={flag} /> {outcomeLabel(flag)}</span>)}</p>
              </header>
              <Tally tally={heroTally} idPrefix="trace" />
              <dl className="trace-grid">
                <div><dt>Paid</dt><dd>{formatDate(trace.transactionDate)}</dd><dd className="quiet">{formatMoney(trace.gross)}, {trace.merchantCategory}</dd></div>
                <div><dt>Contract in force</dt><dd>{formatPercent(trace.applicableTerm.feeRateBps)} fee</dd><dd className="quiet">Since {formatDate(trace.applicableTerm.validFrom)}</dd></div>
                <div><dt>Fee expected</dt><dd>{formatMoney(trace.expectedFee)}</dd></div>
                <div className="is-broken"><dt>Fee recorded</dt><dd>{formatMoney(trace.recordedFee)}</dd></div>
                <div><dt>Due</dt><dd>{formatDate(trace.expectedSettlementDate)}</dd><dd className="quiet">{formatNumber(trace.applicableTerm.settlementSlaDays)}-day deadline</dd></div>
                <div><dt>Settled</dt><dd>{trace.recordedSettlementDate ? formatDate(trace.recordedSettlementDate) : "Not recorded"}</dd></div>
              </dl>
              <p className="trace-card__why">{trace.whyFlagged}</p>
              <QueryHeader queryId={trace.queryId} model={trace.model} />
            </article>
          </div>
        </section>

        <section className="case-section fleece" id="validation" aria-labelledby="validation-title">
          <div className="section-shell">
            <SectionHeading id="validation-title" title="Fix the fee table, then watch the fee">
              {projectData.question.operationalDecision}
            </SectionHeading>

            <div className="recommendation">
              <article><h3>What happened</h3><p>{recommendation.finding}</p></article>
              <article><h3>What to do</h3><p>{recommendation.action}</p></article>
              <dl>
                <div><dt>Who owns it</dt><dd>{recommendation.owner}</dd></div>
                <div><dt>What to watch</dt><dd><a href={`#metric-${successMetric.id}`}>{successMetric.label}</a></dd></div>
              </dl>
            </div>

            <DayStick history={projectData.dayHistory} closeDate={selectedScenario.date} />

            <div className="proof-heading">
              <h3>Why you can trust the numbers</h3>
              <p>The same SQL runs on {projectData.reproduction.compatibilityEngines.join(" and ")}. This page, the workbench and the Claude server only show what it returns.</p>
            </div>
            <ModelStick models={projectData.models} />

            <div className="proof-grid">
              <div>
                <h4>{qualityPassed} of {validation.qualityResults.length} quality checks pass</h4>
                <div className="check-stick" aria-hidden="true" data-seen>
                  {validation.qualityResults.map(({ checkId, status }, index) => <i data-status={status} style={{ "--i": index } as React.CSSProperties} key={checkId} />)}
                </div>
                <details className="reveal-details">
                  <summary>Show every check</summary>
                  <ul className="quality-list">
                    {validation.qualityResults.map((result) => (
                      <li key={result.checkId}><span>{result.label}</span><strong>{result.status}</strong></li>
                    ))}
                  </ul>
                </details>
                <details className="reveal-details">
                  <summary>Show the query behind the queue</summary>
                  <QueryHeader queryId={validation.explainQueryId} model={validation.explainModel} />
                  <pre className="sql-block" aria-label="EXPLAIN ANALYZE example" tabIndex={0}><code>{validation.explainSql}</code></pre>
                  <ol className="plain-list">{validation.plan.map((step) => <li key={step}>{step}</li>)}</ol>
                </details>
              </div>
              <div>
                <h4>Run it yourself</h4>
                <ol className="command-list">
                  {projectData.reproduction.commands.map((command) => <li key={command}><code>{command}</code></li>)}
                </ol>
              </div>
              <div>
                <h4>What it can&apos;t tell you</h4>
                <ul className="plain-list">
                  {projectData.limitations.map((limitation) => <li key={limitation}>{limitation}</li>)}
                </ul>
              </div>
            </div>
          </div>
        </section>

        <section className="case-section wool" id="ask" aria-labelledby="ask-title">
          <div className="section-shell">
            <SectionHeading id="ask-title" title="Trace it yourself, or ask Claude">
              Everything you&apos;ve just read came from one set of queries. The workbench runs them live and Claude can call them too, so you can check any payment from the four days yourself.
            </SectionHeading>

            <div className="use-grid">
              <div className="use-panel" id="workbench">
                <h3>Open payment <code>{trace.paymentId}</code> in the workbench</h3>
                <p>Filter the queue, fit a payment&apos;s halves and see which rule it broke. Any notes you make are session-only and never touch the data.</p>
                <a className="button button--primary" href={workbenchUrl} target="_blank" rel="noreferrer">Trace this payment <span aria-hidden="true">↗</span></a>
                <small>{projectData.workbench.sleepDisclosure}</small>
              </div>

              <div className="use-panel">
                <h3>Ask Claude in plain English</h3>
                <p>Three read-only tools: {ask.tools.map((tool, index) => (
                  <span key={tool.name}>{index ? ", " : ""}<code>{tool.name}</code></span>
                ))}. None of them takes SQL.</p>
                <div className="mcp-endpoint">
                  <code id="mcp-connect">{mcpUrl || localMcpCommand}</code>
                  <button type="button" className="mcp-copy" data-copy="mcp-connect" hidden>Copy</button>
                </div>
                <p className="mcp-endpoint__status" aria-live="polite" data-copy-status />
                <small>{mcpUrl
                  ? "This runs on a free server that sleeps when nobody uses it, so the first call can take up to a minute. If connecting fails, open the address in your browser, wait for the page to load, then connect again."
                  : <>It runs on your own machine. Clone the <a href={publicConfig.repositoryUrl} target="_blank" rel="noreferrer">repository</a>, install <a href="https://docs.astral.sh/uv/" target="_blank" rel="noreferrer">uv</a>, then run this from the project folder.</>}</small>
                <details className="reveal-details">
                  <summary>{mcpUrl ? "How to connect" : "Using Claude Desktop instead"}</summary>
                  <dl className="mcp-clients">
                    {mcpUrl ? (
                      <>
                        <div><dt>Claude.ai and Claude Desktop</dt><dd>Settings, Connectors, Add custom connector, then paste the address.</dd></div>
                        <div><dt>Claude Code</dt><dd><code>claude mcp add --transport http settlement-gap {mcpUrl}</code></dd></div>
                        <div><dt>On your own machine</dt><dd><code>{localMcpCommand}</code></dd></div>
                      </>
                    ) : (
                      <div><dt>Claude Desktop</dt><dd>Add the server to its config file. The <a href={`${publicConfig.repositoryUrl}#-ask-claude-mcp`} target="_blank" rel="noreferrer">README</a> has the lines to paste.</dd></div>
                    )}
                  </dl>
                </details>
              </div>
            </div>

            {evaluation ? (
              <figure className="versus" data-seen>
                <h3>Can&apos;t a model just write its own SQL?</h3>
                {[
                  { label: "Using these queries", ...evaluation.toolPath },
                  { label: "Writing its own SQL", ...evaluation.ownSql },
                ].map((path) => (
                  <div className="versus__row" key={path.label}>
                    <span>{path.label}</span>
                    <span className="versus__stick" aria-hidden="true">
                      {Array.from({ length: path.total }, (_, index) => <i data-cut={index < path.correct} style={{ "--i": index } as React.CSSProperties} key={index} />)}
                    </span>
                    <strong>{path.correct} of {path.total}</strong>
                  </div>
                ))}
                <figcaption>
                  I asked <code>{evaluation.model}</code> the same {evaluation.toolPath.total} questions both ways. That was on the previous dataset, {evaluation.datasetVersion}, and I haven&apos;t rerun it on the current one.{" "}
                  <a href={`${publicConfig.repositoryUrl}#-mcp-evaluation`} target="_blank" rel="noreferrer">How I measured it <span aria-hidden="true">↗</span></a>
                </figcaption>
              </figure>
            ) : null}

            <McpSession ask={ask} />
            <McpFlow />
          </div>
        </section>
      </main>

      <footer className="site-footer wool wool--deep">
        <picture>
          <source media="(max-width: 700px)" srcSet={assetUrl("/art/bundle-sm.webp")} />
          <img className="site-footer__art" src={assetUrl("/art/bundle.webp")} width={1800} height={1013} alt="" loading="lazy" decoding="async" />
        </picture>
        <div className="section-shell">
          <div className="site-footer__fit">
            <Tally tally={matchedTally} idPrefix="end" />
            <p><strong>Payment {matchedTally.paymentId}.</strong> {matchedTally.sentence}</p>
          </div>
          <Logo className="site-footer__logo" />
          <p className="site-footer__name">The Settlement Gap</p>
          <p>Designed and built by Abinash Prasana Selvanathan. All data is synthetic.</p>
          <p className="site-footer__build">
            <span>{dataset.label}</span>
            <span>{dataset.version}</span>
            <span>As of {formatDate(dataset.asOfDate)}</span>
            <span>Build <code>{projectData.build.commitSha}</code></span>
          </p>
          <p className="site-footer__links">
            <a href={publicConfig.repositoryUrl} target="_blank" rel="noreferrer">Source on GitHub <span aria-hidden="true">↗</span></a>
            <a href="#question">Back to top <span aria-hidden="true">↑</span></a>
          </p>
        </div>
      </footer>
      <Interactions />
    </>
  );
}
