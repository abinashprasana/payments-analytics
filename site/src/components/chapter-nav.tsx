import type { NavigationItem } from "@/lib/project-data";

const CHAPTER_NAV_SCRIPT = `
(() => {
  const bindNavigation = () => {
    const navigation = document.querySelector('[data-case-navigation]');
    if (!navigation || navigation.dataset.bound === 'true') return;

    const links = [...navigation.querySelectorAll('a[href^="#"]')];
    const sections = links
      .map((link) => document.querySelector(link.getAttribute('href')))
      .filter(Boolean);
    if (!sections.length) return;

    navigation.dataset.bound = 'true';
    const list = navigation.querySelector('ol');
    let current = '';
    const select = (id) => {
      if (id === current) return;
      current = id;
      links.forEach((link) => {
        if (link.hash !== '#' + id) { link.removeAttribute('aria-current'); return; }
        link.setAttribute('aria-current', 'location');
        // On a phone the row is wider than the screen, so bring the chapter into it.
        const row = list.getBoundingClientRect(), box = link.getBoundingClientRect();
        if (box.left < row.left || box.right > row.right) {
          list.scrollLeft += box.left - row.left - (row.width - box.width) / 2;
        }
      });
    };
    // The chapter being read is the last one to pass the upper middle of the window.
    const follow = () => {
      const line = window.innerHeight * 0.45;
      const passed = sections.filter((section) => section.getBoundingClientRect().top <= line);
      select((passed.at(-1) || sections[0]).id);
    };
    let waiting = false;
    const queue = () => {
      if (waiting) return;
      waiting = true;
      requestAnimationFrame(() => { waiting = false; follow(); });
    };
    window.addEventListener('scroll', queue, { passive: true });
    window.addEventListener('resize', queue);
    follow();
  };

  // Copy buttons ship hidden: without script or clipboard access the endpoint
  // stays a select-all field and no dead control is shown.
  const bindCopy = () => {
    if (!navigator.clipboard) return;
    const status = document.querySelector('[data-copy-status]');
    document.querySelectorAll('[data-copy]').forEach((button) => {
      const source = document.getElementById(button.dataset.copy);
      if (!source) return;
      button.hidden = false;
      button.addEventListener('click', async () => {
        try {
          await navigator.clipboard.writeText(source.textContent.trim());
          button.textContent = 'Copied';
          if (status) status.textContent = 'Endpoint copied to the clipboard.';
        } catch {
          if (status) status.textContent = 'Copy failed; select the address instead.';
        }
        window.setTimeout(() => {
          button.textContent = 'Copy';
          if (status) status.textContent = '';
        }, 1800);
      });
    });
  };

  const init = () => {
    bindNavigation();
    bindCopy();
  };

  if (document.readyState === 'loading') {
    document.addEventListener('DOMContentLoaded', init, { once: true });
  } else {
    init();
  }
})();
`;

export function ChapterNav({ items }: { items: NavigationItem[] }) {
  return (
    <>
      <nav className="chapter-nav" aria-label="Investigation chapters" data-case-navigation>
        <div className="chapter-nav__inner">
          <ol className="chapter-nav__list">
            {items.map((item) => (
              <li key={item.id}>
                <a href={`#${item.id}`}>{item.label}</a>
              </li>
            ))}
          </ol>
        </div>
      </nav>
      <script
        id="case-study-navigation"
        data-static-behavior="chapter-navigation"
        dangerouslySetInnerHTML={{ __html: CHAPTER_NAV_SCRIPT }}
      />
    </>
  );
}
