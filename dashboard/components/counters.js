// Every payment on the close as a counter. Exceptions are buttons that open their
// trace; the rest are drawn as one plain pile, because the queue has no rows for them.
const describe = (event, readout) => {
  const { id, note } = event.target.dataset;
  if (id) readout.textContent = `${id}, ${note}`;
};

export default function (component) {
  const { data, parentElement, setTriggerValue } = component;
  const root = parentElement.querySelector(".cloth");
  const readout = parentElement.querySelector("output");
  const signature = JSON.stringify(data);
  if (root.dataset.signature !== signature) {
    if (!root.dataset.signature) root.addEventListener("focusin", (event) => describe(event, readout));
    root.dataset.signature = signature;
    const sheet = new URL("app/static/art/counters.webp", document.baseURI).href;
    root.style.setProperty("--sheet", `url("${sheet}")`);
    root.style.setProperty("--wool", `url("${new URL("app/static/art/wool.webp", document.baseURI).href}")`);
    let order = 0;
    root.replaceChildren(...data.piles.map((pile) => {
      const row = document.createElement("div");
      row.className = "pile";
      const name = document.createElement("p");
      const count = document.createElement("b");
      count.textContent = pile.count.toLocaleString("en-IE");
      name.append(pile.label + " ", count);
      const set = document.createElement("div");
      set.className = "set";
      set.dataset.tone = pile.tone;
      if (pile.items) { set.setAttribute("role", "group"); set.setAttribute("aria-label", pile.label); }
      for (let index = 0; index < pile.count; index += 1) {
        const item = pile.items && pile.items[index];
        const counter = document.createElement(item ? "button" : "i");
        counter.style.setProperty("--wait", `${Math.min(order * 5, 700)}ms`);
        order += 1;
        if (item) {
          counter.type = "button";
          counter.tabIndex = index === 0 ? 0 : -1;
          counter.dataset.id = item.id;
          counter.dataset.note = item.note;
          counter.setAttribute("aria-label", `Trace payment ${item.id}, ${item.note}`);
        }
        set.append(counter);
      }
      row.append(name, set);
      return row;
    }));
  }
  root.onpointerover = (event) => describe(event, readout);
  root.onclick = (event) => { if (event.target.dataset.id) setTriggerValue("open", event.target.dataset.id); };
  // One tab stop for each pile; the arrow keys move inside it.
  root.onkeydown = (event) => {
    const step = { ArrowRight: 1, ArrowLeft: -1 }[event.key];
    const next = step && (step > 0 ? event.target.nextElementSibling : event.target.previousElementSibling);
    if (!next) return;
    event.preventDefault();
    event.target.tabIndex = -1; next.tabIndex = 0; next.focus();
  };
}
