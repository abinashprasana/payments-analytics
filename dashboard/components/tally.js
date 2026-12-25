// One payment as a split tally. Same drawing as site/src/components/tally.tsx:
// notches are the digits of the amounts, a deep cut is five and a shallow one is one.
const WIDTH = 1400;
const HEIGHT = 139;
const AMOUNT_ZONE = { x: 96, slot: 156, places: 5, five: 26, one: 14, pitch: 24 };
const FEE_ZONE = { x: 962, slot: 98, places: 4, five: 16, one: 9, pitch: 16 };
const MARKED = { amount_mismatch: "amount", fee_mismatch: "fee" };

function cuts(minorUnits, zone) {
  const digits = String(minorUnits).padStart(zone.places, "0");
  const slot = (zone.slot * zone.places) / digits.length;
  const squeeze = slot / zone.slot;
  return [...digits].flatMap((digit, place) => {
    const value = Number(digit);
    let x = zone.x + place * slot;
    const grow = 1 + (digits.length - 1 - place) * 0.09;
    const found = [];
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

const cutPath = (seamAtTop) => ({ x, width, depth }) => {
  const [seam, floor] = seamAtTop ? [-1, depth] : [HEIGHT + 1, HEIGHT - depth];
  const lean = Math.min(3, width / 5);
  return `M${x} ${seam}L${x + lean} ${floor}H${x + width - lean}L${x + width} ${seam}Z`;
};

function half(side, wood, seamAtTop, marked, id) {
  const zones = { amount: cuts(side.grossMinorUnits, AMOUNT_ZONE), fee: cuts(side.feeMinorUnits, FEE_ZONE) };
  const path = (list) => list.map(cutPath(seamAtTop)).join("");
  const art = new URL(`app/static/art/${wood}.webp`, document.baseURI).href;
  return `<svg class="half ${seamAtTop ? "foil" : "stock"}" viewBox="0 0 ${WIDTH} ${HEIGHT}" preserveAspectRatio="none" aria-hidden="true">
    <mask id="${id}"><rect width="${WIDTH}" height="${HEIGHT}" fill="#fff"/><path d="${path([...zones.amount, ...zones.fee])}" fill="#000"/></mask>
    <image href="${art}" width="${WIDTH}" height="${HEIGHT}" preserveAspectRatio="none" mask="url(#${id})"/>
    ${marked ? `<path class="broken" d="${path(zones[marked])}"/>` : ""}</svg>`;
}

export default function (component) {
  const { data, parentElement } = component;
  const root = parentElement.querySelector(".tally");
  const button = parentElement.querySelector("button");
  const { outcome, stock, foil } = data;
  // Streamlit calls this again on every rerun. Redraw only for a new payment.
  const signature = JSON.stringify(data);
  if (root.dataset.signature === signature) return undefined;
  root.dataset.signature = signature;
  root.dataset.outcome = outcome;
  root.innerHTML =
    half(stock, "stock", false, null, "cut-stock") +
    (foil
      ? half(foil, outcome === "currency_mismatch" ? "foil-oak" : "foil", true, MARKED[outcome], "cut-foil")
      : '<span class="half foil absent"></span>') +
    (outcome === "matched" ? '<i class="seam"></i>' : "") +
    (outcome === "late" ? '<i class="deadline"></i>' : "") +
    (outcome === "disputed"
      ? `<svg class="cord" viewBox="0 0 90 330" aria-hidden="true">${[18, 34, 50]
          .map((x) => { const d = `M${x} 10C${x + 7} 14 ${x + 8} 22 ${x + 8} 34L${x + 15} 296C${x + 15} 308 ${x + 14} 315 ${x + 9} 320`; return `<path class="edge" d="${d}"/><path class="face" d="${d}"/>`; })
          .join("")}</svg>`
      : "");
  const fit = (fitted) => {
    root.dataset.state = fitted ? "fitted" : "apart";
    button.textContent = fitted ? "Pull the halves apart" : "Fit the halves";
  };
  button.onclick = () => fit(root.dataset.state !== "fitted");
  const still = matchMedia("(prefers-reduced-motion: reduce)").matches;
  fit(still);
  const timer = still ? 0 : setTimeout(() => fit(true), 550);
  return () => clearTimeout(timer);
}
