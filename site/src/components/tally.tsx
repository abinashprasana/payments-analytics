import { assetUrl } from "@/lib/config";
import type { Outcome, Tally as TallyData, TallySide } from "@/lib/project-data";

/** One payment drawn as a split tally stick. The upper half (stock) carries what
 *  the contract expects, the lower half (foil) what was recorded. Notches are the
 *  digits of the amounts: a deep cut is five, a shallow cut is one, and bigger
 *  places get wider cuts. It borrows the idea of the Exchequer's tallies and
 *  simplifies their scale. */

export const WIDTH = 1400;
export const HEIGHT = 139;

const AMOUNT_ZONE = { x: 96, slot: 156, places: 5, five: 26, one: 14, pitch: 24 };
const FEE_ZONE = { x: 962, slot: 98, places: 4, five: 16, one: 9, pitch: 16 };

type Zone = typeof AMOUNT_ZONE;
interface Cut { x: number; width: number; depth: number }

function cuts(minorUnits: number, zone: Zone): Cut[] {
  const digits = String(minorUnits).padStart(zone.places, "0");
  const slot = (zone.slot * zone.places) / digits.length;
  const squeeze = slot / zone.slot;
  return [...digits].flatMap((digit, place) => {
    const value = Number(digit);
    let x = zone.x + place * slot;
    // Higher places are cut a little wider, as on a real tally.
    const grow = 1 + (digits.length - 1 - place) * 0.09;
    const found: Cut[] = [];
    if (value >= 5) {
      found.push({ x, width: zone.five * squeeze, depth: 86 });
      x += (zone.five + 8) * squeeze;
    }
    for (let index = 0; index < value % 5; index += 1) {
      found.push({ x, width: zone.one * grow * squeeze, depth: 50 });
      x += zone.pitch * grow * squeeze;
    }
    return found;
  });
}

const cutPath = ({ x, width, depth }: Cut, seamAtTop: boolean) => {
  const [seam, floor] = seamAtTop ? [-1, depth] : [HEIGHT + 1, HEIGHT - depth];
  const lean = Math.min(3, width / 5);
  return `M${x.toFixed(1)} ${seam}L${(x + lean).toFixed(1)} ${floor}H${(x + width - lean).toFixed(1)}L${(x + width).toFixed(1)} ${seam}Z`;
};

function Half({
  side,
  id,
  wood,
  seamAtTop,
  marked,
}: {
  side: TallySide;
  id: string;
  wood: "stock" | "foil" | "foil-oak";
  seamAtTop: boolean;
  marked: "amount" | "fee" | null;
}) {
  const zones = [
    { name: "amount" as const, found: cuts(side.grossMinorUnits, AMOUNT_ZONE) },
    { name: "fee" as const, found: cuts(side.feeMinorUnits, FEE_ZONE) },
  ];
  const all = zones.flatMap(({ found }) => found);
  return (
    <svg
      className={`tally__half ${seamAtTop ? "tally__foil" : "tally__stock"}`}
      viewBox={`0 0 ${WIDTH} ${HEIGHT}`}
      preserveAspectRatio="none"
      aria-hidden="true"
      focusable="false"
    >
      <mask id={id}>
        <rect width={WIDTH} height={HEIGHT} fill="#fff" />
        <path d={all.map((cut) => cutPath(cut, seamAtTop)).join("")} fill="#000" />
        {/* Covers the cuts, then slides off so they open from left to right. */}
        <rect className="tally__uncut" width={WIDTH} height={HEIGHT} fill="#fff" transform={`translate(${WIDTH} 0)`} />
      </mask>
      <image
        href={assetUrl(`/art/${wood}.webp`)}
        width={WIDTH}
        height={HEIGHT}
        preserveAspectRatio="none"
        mask={`url(#${id})`}
      />
      {/* Light falls from the upper left: the right wall of a cut catches it. */}
      <path
        className="tally__lit"
        d={all.map(({ x, width, depth }) => {
          const [seam, floor] = seamAtTop ? [0, depth] : [HEIGHT, HEIGHT - depth];
          return `M${(x + width).toFixed(1)} ${seam}L${(x + width - Math.min(3, width / 5)).toFixed(1)} ${floor}`;
        }).join("")}
      />
      {zones.map(({ name, found }) => marked === name ? (
        <path
          className="tally__broken"
          d={found.map((cut) => cutPath(cut, seamAtTop)).join("")}
          key={name}
        />
      ) : null)}
    </svg>
  );
}

const MARKED: Partial<Record<Outcome, "amount" | "fee">> = {
  amount_mismatch: "amount",
  fee_mismatch: "fee",
};

export function Tally({ tally, idPrefix }: { tally: TallyData; idPrefix: string }) {
  const key = `${idPrefix}-${tally.paymentId}`;
  return (
    <div className="tally" data-outcome={tally.outcome}>
      <Half side={tally.stock} id={`${key}-stock`} wood="stock" seamAtTop={false} marked={null} />
      <span className="tally__seam" aria-hidden="true" />
      {tally.foil ? (
        <Half
          side={tally.foil}
          id={`${key}-foil`}
          wood={tally.outcome === "currency_mismatch" ? "foil-oak" : "foil"}
          seamAtTop
          marked={MARKED[tally.outcome] ?? null}
        />
      ) : (
        <span className="tally__half tally__foil tally__absent" aria-hidden="true" />
      )}
      {tally.outcome === "disputed" ? (
        <svg className="tally__cord" viewBox="0 0 90 330" aria-hidden="true" focusable="false">
          {[18, 34, 50].map((x) => {
            const wrap = `M${x} 10C${x + 7} 14 ${x + 8} 22 ${x + 8} 34L${x + 15} 296C${x + 15} 308 ${x + 14} 315 ${x + 9} 320`;
            return <g key={x}><path className="cord__edge" d={wrap} pathLength={1} /><path className="cord__face" d={wrap} pathLength={1} /><path className="cord__twist" d={wrap} /></g>;
          })}
        </svg>
      ) : null}
      {tally.outcome === "late" ? <span className="tally__deadline" aria-hidden="true" /> : null}
    </div>
  );
}

/** The same seven outcomes as a small sign, for lists and legends. Shape carries
 *  the meaning; colour only repeats it. */
export function OutcomeGlyph({ outcome }: { outcome: string }) {
  const foil = {
    matched: <path d="M2 13h40v7H2z" className="glyph__solid" />,
    missing: <path d="M3 14h38v6H3z" className="glyph__absent" />,
    currency_mismatch: <path d="M2 13h40v7H2z" className="glyph__solid glyph__other" />,
    amount_mismatch: <path d="M2 13h6v3h4v-3h30v7H2z" className="glyph__solid" />,
    fee_mismatch: <path d="M2 13h16v3h4v-3h10v3h2v-3h8v7H2z" className="glyph__solid" />,
    late: <path d="M10 13h40v7H10z" className="glyph__solid" />,
    disputed: <><path d="M2 16h40v7H2z" className="glyph__solid" /><path d="M20 1c6 8-4 14 2 22" className="glyph__cord" /></>,
  }[outcome as Outcome];
  return (
    <svg className="glyph" data-outcome={outcome} viewBox="0 0 52 24" aria-hidden="true" focusable="false">
      <path d="M2 4h40v7H22V8h-4v3H2z" className="glyph__solid" />
      {foil}
    </svg>
  );
}
