import { OutcomeGlyph } from "@/components/tally";
import type { Scenario } from "@/lib/project-data";

const KIND_GLYPH: Record<string, string> = { late: "late", fee: "fee_mismatch", missing: "missing" };
const DAY = 86_400_000;
const monthFormat = new Intl.DateTimeFormat("en-IE", { month: "short", timeZone: "UTC" });
const dayFormat = new Intl.DateTimeFormat("en-IE", { day: "numeric", month: "short", timeZone: "UTC" });

const toTime = (value: string) => new Date(`${value}T00:00:00Z`).getTime();

/** The four scripted closes on one axis. Positions come from the manifest
 *  dates, so moving a close in data/scenarios.json moves its marker. */
export function ScenarioTimeline({
  scenarios,
  selectedId,
  disclosure,
}: {
  scenarios: Scenario[];
  selectedId: string;
  disclosure: string;
}) {
  const times = scenarios.map(({ date }) => toTime(date));
  const start = Math.min(...times) - 10 * DAY;
  const end = Math.max(...times) + 10 * DAY;
  const at = (time: number) => `${(((time - start) / (end - start)) * 100).toFixed(2)}%`;

  const months: { label: string; left: string }[] = [];
  const cursor = new Date(start);
  cursor.setUTCDate(1);
  cursor.setUTCMonth(cursor.getUTCMonth() + 1);
  while (cursor.getTime() < end) {
    months.push({ label: monthFormat.format(cursor), left: at(cursor.getTime()) });
    cursor.setUTCMonth(cursor.getUTCMonth() + 1);
  }

  return (
    <figure className="scenario-timeline" data-seen>
      <div className="scenario-timeline__axis" aria-hidden="true">
        {months.map((month) => (
          <span className="scenario-timeline__month" key={month.label} style={{ left: month.left }}>
            {month.label}
          </span>
        ))}
      </div>
      {/* A cord from each date down to its close. */}
      <svg className="scenario-timeline__cords" viewBox="0 0 100 100" preserveAspectRatio="none" aria-hidden="true" focusable="false">
        {scenarios.map((scenario, index) => {
          const from = parseFloat(at(toTime(scenario.date)));
          const to = (index * 100) / scenarios.length + 4;
          return <path key={scenario.id} pathLength={1} className={scenario.id === selectedId ? "is-selected" : undefined} style={{ "--i": index } as React.CSSProperties} d={`M${from} 0C${from} 60 ${to} 40 ${to} 100`} />;
        })}
      </svg>
      <ol className="scenario-timeline__list">
        {scenarios.map((scenario, index) => (
          <li
            className={scenario.id === selectedId ? "is-selected" : undefined}
            key={scenario.id}
            style={{ "--at": at(toTime(scenario.date)), "--i": index } as React.CSSProperties}
          >
            <span className="scenario-timeline__hang" aria-hidden="true" />
            <OutcomeGlyph outcome={KIND_GLYPH[scenario.kind.split(" ")[0]] ?? "matched"} />
            <time dateTime={scenario.date}>{dayFormat.format(new Date(`${scenario.date}T00:00:00Z`))}</time>
            <strong>{scenario.label}</strong>
            <p>{scenario.expectedSignal}</p>
            {scenario.id === selectedId ? <span className="scenario-timeline__tag">Followed below</span> : null}
          </li>
        ))}
      </ol>
      <figcaption>{disclosure}</figcaption>
    </figure>
  );
}
