/** Runs in the page. Returns pairs of readable text that sit on top of each other
 *  right now. The sticky bars and the pinned cloth are opaque and cover on purpose. */
export function findOverlaps(): string[] {
  const covers = ".site-header, .chapter-nav, .cloth, .skip-link";
  const top = Math.max(
    0,
    ...[...document.querySelectorAll(".site-header, .chapter-nav")]
      .map((bar) => bar.getBoundingClientRect())
      .filter((box) => box.top < 90)
      .map((box) => box.bottom),
  );
  const seen: { text: string; element: Element; box: DOMRect }[] = [];
  const walker = document.createTreeWalker(document.body, NodeFilter.SHOW_TEXT);
  const range = document.createRange();
  while (walker.nextNode()) {
    const element = walker.currentNode.parentElement!;
    const text = walker.currentNode.textContent!.trim();
    if (!text || element.closest(`${covers}, script, style, .visually-hidden`)) continue;
    // Most text is off screen, so find where it is before asking how it looks.
    range.selectNodeContents(walker.currentNode);
    const boxes = [...range.getClientRects()].filter((box) => box.width > 2 && box.bottom > top && box.top < innerHeight);
    if (!boxes.length) continue;
    let opacity = 1;
    for (let at: Element | null = element; at; at = at.parentElement) opacity *= Number(getComputedStyle(at).opacity);
    if (opacity < 0.12 || !element.checkVisibility({ visibilityProperty: true })) continue;
    for (const box of boxes) seen.push({ text, element, box });
  }
  const pinned = document.querySelector(".cloth");
  const cloth = pinned && innerWidth <= 900 ? pinned.getBoundingClientRect() : null;
  const found = new Set<string>();
  seen.forEach((a, index) => {
    if (cloth && a.box.bottom > cloth.top && a.box.top < cloth.bottom) return;
    seen.slice(index + 1).forEach((b) => {
      if (a.element === b.element || a.element.contains(b.element) || b.element.contains(a.element)) return;
      const wide = Math.min(a.box.right, b.box.right) - Math.max(a.box.left, b.box.left);
      const high = Math.min(a.box.bottom, b.box.bottom) - Math.max(a.box.top, b.box.top);
      if (wide > 3 && high > Math.min(a.box.height, b.box.height) * 0.4) found.add(`"${a.text.slice(0, 40)}" on "${b.text.slice(0, 40)}"`);
    });
  });
  const copy = document.querySelector(".hero__copy");
  if (copy && Number(getComputedStyle(copy).opacity) > 0.12) {
    const words = copy.getBoundingClientRect();
    document.querySelectorAll(".hero .tally__half").forEach((half) => {
      const wood = half.getBoundingClientRect();
      if (wood.bottom > words.top + 1 && wood.top < words.bottom - 1) found.add("hero words on the wood");
    });
  }
  return [...found];
}
