import { OutcomeGlyph, Tally } from "@/components/tally";
import { countWord, formatMoney, outcomeLabel } from "@/lib/format";
import type { Tally as TallyData } from "@/lib/project-data";

const amounts = (currency: string, gross: number, fee: number) => (
  <>
    <span>Paid <b>{formatMoney({ currency, minorUnits: gross })}</b></span>
    <span>Fee <b>{formatMoney({ currency, minorUnits: fee })}</b></span>
  </>
);

/** Seven real payments from one close. Without script every pair is shown joined
 *  with its explanation; with script it becomes a fit-them-yourself tray. */
export function FitTheHalves({ tallies }: { tallies: TallyData[] }) {
  const fits = tallies.filter(({ outcome }) => outcome === "matched").length;
  return (
    <div className="fit" id="fit" data-fit>
      <div className="fit__picker" role="group" aria-label="Choose a payment" hidden data-fit-picker>
        {tallies.map((tally, index) => (
          <button type="button" key={tally.paymentId} aria-pressed={index === 1} data-fit-pick={index}>
            <span className="fit__id">{tally.paymentId}</span>
            <span className="fit__category">{tally.merchantCategory}</span>
          </button>
        ))}
      </div>
      <div className="fit__tray">
        {tallies.map((tally, index) => (
          <article className="fit__case" key={tally.paymentId} data-fit-case={index} data-label={outcomeLabel(tally.outcome)} aria-labelledby={`fit-${tally.paymentId}`}>
            <h3 className="visually-hidden" id={`fit-${tally.paymentId}`}>Payment {tally.paymentId}, {tally.merchantCategory}</h3>
            <p className="fit__side"><strong>What should arrive</strong>{amounts(tally.stock.currency, tally.stock.grossMinorUnits, tally.stock.feeMinorUnits)}</p>
            <div className="fit__bed">
              <Tally tally={tally} idPrefix="fit" />
            <div className="fit__verdict">
                <p className="fit__label"><OutcomeGlyph outcome={tally.outcome} /> {outcomeLabel(tally.outcome)}</p>
                <p>{tally.sentence}</p>
              </div>
            </div>
            <p className="fit__side">
              <strong>What was recorded</strong>
              {tally.foil
                ? amounts(tally.foil.currency, tally.foil.grossMinorUnits, tally.foil.feeMinorUnits)
                : <span>Nothing on record</span>}
            </p>
          </article>
        ))}
        <div className="fit__controls" hidden data-fit-controls>
          <button type="button" className="button button--primary" data-fit-toggle>Fit the halves</button>
          <p data-fit-progress data-done={`That's all ${countWord(tallies.length)}. The halves fit on ${countWord(fits)}, and the other ${countWord(tallies.length - fits)} each broke a different rule.`}>Or drag the lower half up.</p>
          <button type="button" className="button button--quiet" data-fit-next>Next payment</button>
        </div>
        <p className="visually-hidden" aria-live="polite" data-fit-status />
      </div>
      <p className="fit__legend">
        The cuts are digits. A deep one is five and a shallow one is one, with the amount on the left and the fee on the right. The Exchequer&apos;s real scale was more complicated than mine.
      </p>
    </div>
  );
}
