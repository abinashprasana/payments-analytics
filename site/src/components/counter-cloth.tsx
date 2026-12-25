import { assetUrl } from "@/lib/config";
import { outcomeLabel } from "@/lib/format";
import type { ClosePayment } from "@/lib/project-data";

/** Every payment on the close as one counter on a ruled cloth. The canvas is
 *  drawn by the inline script in interactions.ts; the figures beside each step
 *  carry the same numbers as text. */
export function CounterCloth({
  payments,
  categories,
  reasons,
  tracedId,
  description,
}: {
  payments: ClosePayment[];
  categories: string[];
  reasons: string[];
  tracedId: string;
  description: string;
}) {
  const packed = JSON.stringify({
    categories,
    reasons: reasons.map((id) => ({ id, label: outcomeLabel(id) })),
    traced: tracedId,
    // [id, category, reason, matched]
    payments: payments.map((p) => [Number(p.id), categories.indexOf(p.category), reasons.indexOf(p.reason), Number(p.matched)]),
  }).replace(/</g, "\\u003c");
  return (
    <figure className="cloth" data-cloth data-counters={assetUrl("/art/counters.webp")} hidden>
      <div className="cloth__stage">
        <canvas role="img" aria-label={description} />
        <div className="cloth__labels" aria-hidden="true" />
      </div>
      <figcaption>
        <span className="cloth__key"><i data-tone="plain" /> matched</span>
        <span className="cloth__key"><i data-tone="broken" /> broken</span>
        <span className="cloth__key"><i data-tone="attention" /> needs attention</span>
        <output data-cloth-readout>Pick a counter to see its payment.</output>
      </figcaption>
      <script type="application/json" id="cloth-data" dangerouslySetInnerHTML={{ __html: packed }} />
    </figure>
  );
}
