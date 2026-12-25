import { Fragment } from "react";

import { formatDate, formatNumber } from "@/lib/format";
import type { DayHistory, ModelDefinition, SourceEntity, SourceRelationship } from "@/lib/project-data";

const FOIL_TABLES = new Set(["settlements", "fraud_flags"]);

/** The source tables grouped by the half they cut: the contract side and the
 *  recorded side, which only meet at the reconciliation join. */
export function TwoSides({
  entities,
  relationships,
}: {
  entities: SourceEntity[];
  relationships: SourceRelationship[];
}) {
  const side = (title: string, note: string, list: SourceEntity[]) => (
    <div className="two-sides__half">
      <h3>{title}</h3>
      <p>{note}</p>
      <ul>
        {list.map((entity) => (
          <li key={entity.name}>
            <code>{entity.name}</code>
            <span>{entity.role}</span>
            <small>{entity.grain}</small>
          </li>
        ))}
      </ul>
    </div>
  );
  return (
    <figure className="two-sides">
      <div className="two-sides__map">
        {side("What should arrive", "The payment, and the contract in force that day", entities.filter(({ name }) => !FOIL_TABLES.has(name)))}
        <p className="two-sides__join"><span>joined on</span><code>transaction_id</code></p>
        {side("What was recorded", "The money that came, and any review of it", entities.filter(({ name }) => FOIL_TABLES.has(name)))}
      </div>
      <details className="reveal-details">
        <summary>Show how the tables connect</summary>
        <ul className="relationship-list" aria-label="Source relationships">
          {relationships.map((relationship) => (
            <li key={`${relationship.from}-${relationship.to}`}>
              <span><code>{relationship.from}</code> to <code>{relationship.to}</code></span>
              <strong>{relationship.cardinality}</strong>
              <span>{relationship.note}</span>
            </li>
          ))}
        </ul>
      </details>
    </figure>
  );
}

/** The SQL chain as one stick, cut a stage at a time in the order it runs. */
export function ModelStick({ models }: { models: ModelDefinition[] }) {
  return (
    <div className="carving">
      <span className="carving__knife" aria-hidden="true"><i /></span>
      <ol className="model-stick">
      {models.map((model, index) => (
        <li key={model.name} style={{ "--i": index } as React.CSSProperties}>
          <code>{model.name.split("_").map((part, position) => <Fragment key={part}>{position ? <>_<wbr /></> : null}{part}</Fragment>)}</code>
          <span>{model.purpose}</span>
          <small>One row per {model.grain.toLowerCase()}</small>
        </li>
      ))}
      </ol>
    </div>
  );
}

const share = (basisPoints: number) => `${(basisPoints / 100).toFixed(1)}%`;

/** One cut for each day around the close. Its depth is the share of payments that
 *  broke a rule, so the day the fix landed shows as the cuts turning shallow. */
export function DayStick({ history, closeDate }: { history: DayHistory; closeDate: string }) {
  const { days, incidentEnd } = history;
  const last = days.findIndex(({ date }) => date === incidentEnd);
  const [before, after] = [days[last], days[last + 1]];
  const deepest = Math.max(...days.flatMap(({ exceptionRateBps, limitBps }) => [exceptionRateBps, limitBps]));
  const depth = (basisPoints: number) => `${((basisPoints / deepest) * 82).toFixed(1)}%`;
  return (
    <figure className="days" data-days data-seen>
      <h3>What happened when the fee table was fixed</h3>
      <p className="days__lede">
        Each cut is one day, and the deeper it goes, the more payments broke a rule. On {formatDate(before.date)} it was {share(before.exceptionRateBps)}. The new rates went in overnight and the next day it was {share(after.exceptionRateBps)}.
      </p>
      <ol className="days__stick" aria-hidden="true">
        {days.map((day, index) => (
          <li
            key={day.date}
            className={day.date === closeDate ? "is-close" : day.date === after.date ? "is-fixed" : undefined}
            data-over={day.overLimit}
            data-note={`${formatDate(day.date)}: ${formatNumber(day.exceptionCount)} of ${formatNumber(day.eligibleCount)} payments, ${share(day.exceptionRateBps)}`}
            style={{ "--i": index, "--depth": depth(day.exceptionRateBps), "--limit": depth(day.limitBps) } as React.CSSProperties}
          >
            <i />
            {day.date === closeDate ? <span>This close</span> : day.date === after.date ? <span>Fixed</span> : null}
          </li>
        ))}
      </ol>
      <p className="days__ends" aria-hidden="true"><span>{formatDate(days[0].date)}</span><output>Pick a day to read it.</output><span>{formatDate(days[days.length - 1].date)}</span></p>
      <figcaption>The dashed line is the most an ordinary day should reach, judging by the 120 days before it. Red cuts went past it.</figcaption>
      <details className="reveal-details">
        <summary>Show every day</summary>
        <div className="table-scroll" tabIndex={0} role="region" aria-label="Scrollable daily exception table">
          <table>
            <thead><tr><th scope="col">Day</th><th scope="col">Broke a rule</th><th scope="col">Share</th><th scope="col">Limit</th></tr></thead>
            <tbody>
              {days.map((day) => (
                <tr key={day.date}>
                  <td>{formatDate(day.date)}</td>
                  <td>{formatNumber(day.exceptionCount)} of {formatNumber(day.eligibleCount)}</td>
                  <td>{share(day.exceptionRateBps)}</td>
                  <td>{share(day.limitBps)}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </details>
    </figure>
  );
}
