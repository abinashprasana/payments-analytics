/** Authored behaviour for the two interactive pieces, shipped inline because the
 *  static export strips the framework runtime. Every number it shows comes from
 *  the payload; it moves and reveals what SQL decided and computes no rule. */
const SCRIPT = `
(() => {
  const still = window.matchMedia('(prefers-reduced-motion: reduce)').matches;

  // Splinters thrown off where two pieces of wood knock together.
  const splinters = (host, y, from, to) => {
    if (still) return;
    const box = host.getBoundingClientRect();
    const canvas = document.createElement('canvas');
    canvas.className = 'splinters';
    canvas.setAttribute('aria-hidden', 'true');
    canvas.width = box.width; canvas.height = box.height;
    host.append(canvas);
    const context = canvas.getContext('2d');
    const woods = ['#e6c594', '#cfa06a', '#b98750', '#f0dfbf'];
    const bits = Array.from({ length: Math.min(56, Math.round((to - from) / 16)) }, (_, i) => ({
      x: from + Math.random() * (to - from), y, vx: (Math.random() - 0.5) * 120, vy: -30 - Math.random() * 130,
      turn: Math.random() * 6, spin: (Math.random() - 0.5) * 14, long: 2 + Math.random() * 6, life: 0.5 + Math.random() * 0.45, wood: woods[i % 4],
    }));
    let before = performance.now(), age = 0;
    const step = (now) => {
      const dt = Math.min(0.04, (now - before) / 1000);
      before = now; age += dt;
      context.clearRect(0, 0, canvas.width, canvas.height);
      bits.forEach((b) => {
        if (age > b.life) return;
        b.vy += 520 * dt; b.x += b.vx * dt; b.y += b.vy * dt; b.turn += b.spin * dt;
        context.save();
        context.globalAlpha = Math.min(1, (b.life - age) * 5);
        context.translate(b.x, b.y); context.rotate(b.turn);
        context.fillStyle = b.wood; context.fillRect(-b.long / 2, -0.7, b.long, 1.4);
        context.restore();
      });
      if (age < 1) requestAnimationFrame(step); else canvas.remove();
    };
    requestAnimationFrame(step);
  };

  const onSight = (element, act, threshold) => {
    const watch = new IntersectionObserver((entries) => {
      if (!entries.some((entry) => entry.isIntersecting)) return;
      watch.disconnect(); act();
    }, { threshold });
    watch.observe(element);
  };

  const bindHero = () => {
    const hero = document.querySelector('.hero');
    const stage = hero && hero.querySelector('.hero__stage');
    if (!stage) return;
    const copy = hero.querySelector('.hero__copy');
    const measure = () => hero.style.setProperty('--copy-h', copy.offsetHeight + 'px');
    measure();
    new ResizeObserver(measure).observe(copy);
    if (still) return;
    if (window.matchMedia('(hover: hover) and (pointer: fine)').matches) {
      stage.addEventListener('pointermove', (event) => {
        const box = stage.getBoundingClientRect();
        stage.style.setProperty('--lx', ((event.clientX - box.left) / box.width - 0.5).toFixed(3));
        stage.style.setProperty('--ly', ((event.clientY - box.top) / box.height - 0.5).toFixed(3));
      }, { passive: true });
    }
    if (!CSS.supports('animation-timeline: view()')) return;
    // The halves meet 68% of the way through the hero's scroll.
    let met = false;
    window.addEventListener('scroll', () => {
      const room = hero.offsetHeight - stage.offsetHeight;
      if (room < 40) return;
      const now = window.scrollY / room >= 0.675;
      if (now && !met && window.scrollY < room * 1.1) splinters(stage, stage.clientHeight * 0.4, stage.clientWidth * 0.03, stage.clientWidth * 0.97);
      met = now;
    }, { passive: true });
  };

  const bindSeen = () => {
    document.documentElement.classList.add('has-motion');
    document.querySelectorAll('[data-seen]').forEach((element) => onSight(element, () => element.classList.add('is-seen'), 0.35));
  };

  const bindFit = () => {
    const root = document.querySelector('[data-fit]');
    if (!root) return;
    const cases = [...root.querySelectorAll('[data-fit-case]')];
    const picks = [...root.querySelectorAll('[data-fit-pick]')];
    const controls = root.querySelector('[data-fit-controls]');
    const toggle = root.querySelector('[data-fit-toggle]');
    const status = root.querySelector('[data-fit-status]');
    const progress = root.querySelector('[data-fit-progress]');
    let current = 0;
    let contact = 0;

    // Wood meets wood: the upper half gives a little and sheds splinters.
    const knock = (item) => {
      const tally = item.querySelector('.tally');
      if (still || ['missing', 'disputed'].includes(tally.dataset.outcome)) return;
      const stock = tally.querySelector('.tally__stock');
      const bed = item.querySelector('.fit__bed');
      stock.animate([{ transform: 'none' }, { transform: 'translateY(-4px)' }, { transform: 'none' }], { duration: 200, easing: 'cubic-bezier(0.2, 0.8, 0.2, 1)' });
      splinters(bed, stock.getBoundingClientRect().height, 10, bed.clientWidth - 10);
    };
    const carve = (item) => {
      if (still) return;
      item.dataset.uncut = '';
      item.getBoundingClientRect();
      requestAnimationFrame(() => { delete item.dataset.uncut; });
    };
    const setFitted = (fitted, announce) => {
      const item = cases[current];
      item.dataset.state = fitted ? 'fitted' : 'apart';
      clearTimeout(contact);
      if (fitted) contact = setTimeout(() => knock(item), 210);
      item.style.removeProperty('--pull');
      toggle.textContent = fitted ? 'Pull them apart' : 'Fit the halves';
      if (fitted) {
        picks[current].dataset.outcome = item.querySelector('.tally').dataset.outcome;
        picks[current].querySelector('.fit__category').textContent = item.dataset.label;
        const solved = picks.filter((pick) => pick.dataset.outcome).length;
        progress.textContent = solved === picks.length ? progress.dataset.done : solved + ' of ' + picks.length + ' fitted';
      }
      if (announce) {
        status.textContent = fitted
          ? item.querySelector('.fit__verdict').textContent.trim().replace(/\\s+/g, ' ')
          : 'Halves apart.';
      }
    };
    const show = (index) => {
      current = (index + cases.length) % cases.length;
      cases.forEach((item, i) => { item.hidden = i !== current; });
      picks.forEach((pick, i) => pick.setAttribute('aria-pressed', String(i === current)));
      setFitted(false, false);
      carve(cases[current]);
    };

    root.classList.add('is-live');
    root.querySelector('[data-fit-picker]').hidden = false;
    controls.hidden = false;
    picks.forEach((pick, i) => pick.addEventListener('click', () => show(i)));
    toggle.addEventListener('click', () => setFitted(cases[current].dataset.state !== 'fitted', true));
    root.querySelector('[data-fit-next]').addEventListener('click', () => show(current + 1));

    cases.forEach((item) => {
      const foil = item.querySelector('.tally__foil');
      const tally = item.querySelector('.tally');
      let from = null;
      foil.addEventListener('pointerdown', (event) => {
        if (item.dataset.state === 'fitted') return;
        from = event.clientY;
        foil.setPointerCapture(event.pointerId);
        item.dataset.state = 'dragging';
      });
      foil.addEventListener('pointermove', (event) => {
        if (from === null) return;
        const gap = parseFloat(getComputedStyle(tally).getPropertyValue('--gap-px')) || 90;
        item.style.setProperty('--pull', Math.min(1, Math.max(0, (from - event.clientY) / gap)).toFixed(3));
      });
      const release = () => {
        if (from === null) return;
        from = null;
        setFitted(Number(item.style.getPropertyValue('--pull')) > 0.55, true);
      };
      foil.addEventListener('pointerup', release);
      foil.addEventListener('pointercancel', release);
    });
    show(1);
    onSight(root.querySelector('.fit__tray'), () => carve(cases[current]), 0.3);
  };

  // A link to a closed definition opens it on the way.
  const bindTargets = () => {
    const reveal = () => {
      const target = location.hash.length > 1 && document.getElementById(decodeURIComponent(location.hash.slice(1)));
      if (target instanceof HTMLDetailsElement) target.open = true;
    };
    window.addEventListener('hashchange', reveal);
    reveal();
  };

  const bindDays = () => {
    const figure = document.querySelector('[data-days]');
    if (!figure) return;
    const readout = figure.querySelector('output');
    const read = (event) => {
      const day = event.target.closest('[data-note]');
      if (day) readout.textContent = day.dataset.note;
    };
    figure.addEventListener('pointerover', read);
    figure.addEventListener('pointerdown', read);
  };

  const bindCloth = () => {
    const figure = document.querySelector('[data-cloth]');
    const source = document.getElementById('cloth-data');
    if (!figure || !source) return;
    const data = JSON.parse(source.textContent);
    const canvas = figure.querySelector('canvas');
    const context = canvas.getContext('2d');
    const labels = figure.querySelector('.cloth__labels');
    const readout = figure.querySelector('[data-cloth-readout]');
    const steps = [...document.querySelectorAll('[data-cloth-step]')];
    if (!context || !steps.length) return;
    figure.hidden = false;
    document.documentElement.classList.add('has-cloth');

    const attention = new Set(['late', 'disputed']);
    const counters = data.payments.map(([id, category, reason, matched]) => ({
      id, category, matched: matched === 1,
      reason: data.reasons[reason].id, reasonIndex: reason,
      tone: data.reasons[reason].id === 'matched' ? 'plain' : attention.has(data.reasons[reason].id) ? 'attention' : 'broken',
      traced: String(id) === data.traced, x: 0, y: 0, fx: 0, fy: 0, tx: 0, ty: 0, glow: 0, fg: 0, tg: 0, size: 1, fs: 1, ts: 1, was: 'plain', now: 'plain', up: 0, reach: 0, wait: 0,
    }));
    const faces = ['plain', 'broken', 'attention', 'matched'];
    // The photographed counters, halved step by step so small ones stay crisp.
    const sheets = [];
    const art = new Image();
    art.onload = () => {
      let from = art;
      for (let edge = 256; edge >= 16; edge /= 2) {
        const sheet = document.createElement('canvas');
        sheet.width = edge * 4; sheet.height = edge;
        const ink = sheet.getContext('2d');
        ink.imageSmoothingQuality = 'high';
        ink.drawImage(from, 0, 0, sheet.width, edge);
        sheets.push({ edge, sheet }); from = sheet;
      }
      if (!frame && step >= 0) frame = requestAnimationFrame(draw);
    };
    onSight(document.getElementById('baseline'), () => { art.src = figure.dataset.counters; }, 0);
    let width = 0, height = 0, radius = 5, step = -1, started = 0, frame = 0, held = null;

    const grid = (list, left, top, columns, pitch) => list.forEach((c, i) => {
      c.tx = left + (i % columns) * pitch + pitch / 2;
      c.ty = top + Math.floor(i / columns) * pitch + pitch / 2;
    });
    const write = (items) => {
      labels.replaceChildren(...items.map(({ text, x, y, strong }) => {
        const label = document.createElement('span');
        label.textContent = text;
        label.style.left = x + 'px';
        label.style.top = y + 'px';
        if (strong) label.className = 'is-strong';
        return label;
      }));
    };

    // Each layout says where every counter lies and which ones stand out.
    const layout = (name) => {
      const pad = 14, w = width - pad * 2, h = height - pad * 2;
      const whole = () => {
        const pitch = Math.min(Math.sqrt((w * h) / counters.length) * 0.96, 34);
        const columns = Math.floor(w / pitch);
        const rows = Math.ceil(counters.length / columns);
        grid(counters, pad + (w - columns * pitch) / 2, pad + Math.max(0, (h - rows * pitch) / 2), columns, pitch);
        radius = pitch * 0.4;
      };
      counters.forEach((c) => { c.ts = 1; });
      if (name === 'laid') { whole(); counters.forEach((c) => { c.tg = 0.92; }); write([]); }
      if (name === 'coverage') { whole(); counters.forEach((c) => { c.tg = c.matched ? 0.6 : 1; c.ts = c.matched ? 1 : 1.18; }); write([]); }
      if (name === 'exceptions') { whole(); counters.forEach((c) => { c.tg = c.tone === 'plain' ? 0.2 : 1; c.ts = c.tone === 'plain' ? 0.92 : 1.12; }); write([]); }
      if (name === 'category' || name === 'reason') {
        const names = name === 'category' ? data.categories : data.reasons.map((r) => r.label);
        const groups = names.map((label, i) => ({
          label,
          list: counters.filter((c) => (name === 'category' ? c.category : c.reasonIndex) === i)
            .sort((a, b) => (a.tone === 'plain') - (b.tone === 'plain') || a.reasonIndex - b.reasonIndex || a.id - b.id),
        })).sort((a, b) => name === 'category'
          ? b.list.filter((c) => c.tone !== 'plain').length - a.list.filter((c) => c.tone !== 'plain').length
          : (a.list[0].tone === 'plain') - (b.list[0].tone === 'plain') || b.list.length - a.list.length);
        const caption = height < 340 ? 16 : 20, between = height < 340 ? 1 : 6;
        // Find the largest spacing at which every group's rows still fit.
        let pitch = 30, plan;
        do {
          pitch -= 0.5;
          const columns = Math.floor(w / pitch);
          plan = groups.map((g) => Math.ceil(g.list.length / columns));
          plan.total = plan.reduce((sum, rows) => sum + rows * pitch + caption + between, 0);
          plan.columns = columns;
        } while (plan.total > h && pitch > 5);
        radius = pitch * 0.4;
        let top = pad + Math.max(0, (h - plan.total) / 2);
        const texts = [];
        groups.forEach((g, i) => {
          const hit = g.list.filter((c) => c.tone !== 'plain').length;
          texts.push({
            text: name === 'category' ? g.label + ' · ' + hit + ' of ' + g.list.length : g.label + ' · ' + g.list.length,
            x: pad, y: top, strong: name === 'reason' && i === 0,
          });
          grid(g.list, pad, top + caption, plan.columns, pitch);
          top += plan[i] * pitch + caption + between;
        });
        counters.forEach((c) => { c.tg = c.tone === 'plain' ? 0.22 : 1; });
        write(texts);
      }
      if (name === 'lifted') {
        whole();
        const chosen = counters.find((c) => c.traced);
        counters.forEach((c) => { c.tg = 0.1; });
        chosen.tx = width / 2; chosen.ty = height / 2; chosen.tg = 1; chosen.ts = 5;
        write([{ text: 'Payment ' + chosen.id, x: width / 2, y: height / 2 + radius * 6 + 12, strong: true }]);
        labels.firstChild.classList.add('is-centred');
      }
    };

    const draw = (now) => {
      const ratio = Math.min(window.devicePixelRatio || 1, 2);
      context.setTransform(ratio, 0, 0, ratio, 0, 0);
      context.clearRect(0, 0, width, height);
      let moving = false;
      const ordered = [...counters].sort((a, b) => a.size + a.up - b.size - b.up);
      ordered.forEach((c) => {
        const t = still ? 1 : Math.min(1, Math.max(0, (now - started - c.wait) / 640));
        const e = 1 - Math.pow(1 - t, 3);
        if (t < 1) moving = true;
        c.x = c.fx + (c.tx - c.fx) * e; c.y = c.fy + (c.ty - c.fy) * e;
        c.glow = c.fg + (c.tg - c.fg) * e; c.size = c.fs + (c.ts - c.fs) * e;
        // Picked up, carried and put down: higher the further it travels.
        c.up = Math.sin(Math.PI * e) * c.reach;
        const turning = c.was !== c.now;
        const face = turning && e < 0.5 ? c.was : c.now;
        const squash = turning ? Math.max(0.06, Math.abs(Math.cos(Math.PI * e))) : 1;
        const r = Math.max(1.8, radius * c.size * (1 + c.up * 0.35));
        const resting = Math.max(0.6, r * 0.12), drop = resting + c.up * r * 1.5;
        const y = c.y - c.up * r * 0.9;
        context.globalAlpha = c.glow * (0.5 - c.up * 0.25);
        context.fillStyle = '#05060a';
        context.beginPath(); context.ellipse(c.x + drop * 0.6, c.y + drop, r * squash, r, 0, 0, Math.PI * 2); context.fill();
        context.globalAlpha = c.glow;
        const wanted = r * 2 * ratio;
        const best = sheets.reduce((found, next) => (next.edge >= wanted ? next : found), sheets[0]);
        if (best) context.drawImage(best.sheet, faces.indexOf(face) * best.edge, 0, best.edge, best.edge, c.x - r * squash, y - r, r * 2 * squash, r * 2);
        if (r < 13 && (face === 'broken' || face === 'attention')) {
          // Small counters get a bolder cut, so the difference never rests on colour.
          context.strokeStyle = '#14161d'; context.lineWidth = Math.max(1, r * 0.24);
          context.beginPath();
          if (face === 'broken') { context.moveTo(c.x - r * 0.62 * squash, y + r * 0.62); context.lineTo(c.x + r * 0.62 * squash, y - r * 0.62); }
          else { context.moveTo(c.x - r * 0.62 * squash, y); context.lineTo(c.x + r * 0.62 * squash, y); }
          context.stroke();
        }
        if (c === held) {
          context.globalAlpha = 1; context.strokeStyle = '#ecede9'; context.lineWidth = 2;
          context.beginPath(); context.arc(c.x, y, r + 3, 0, Math.PI * 2); context.stroke();
        }
      });
      context.globalAlpha = 1;
      frame = moving ? requestAnimationFrame(draw) : 0;
    };
    const go = (next, force) => {
      if (next === step && !force) return;
      step = next;
      counters.forEach((c) => { c.fx = c.x; c.fy = c.y; c.fg = c.glow; c.fs = c.size; });
      const name = steps[step].dataset.clothStep;
      layout(name);
      counters.forEach((c) => {
        c.was = c.now;
        c.now = name === 'laid' ? 'plain' : name === 'coverage' ? (c.matched ? 'matched' : 'broken') : c.tone;
        c.reach = Math.min(1, Math.hypot(c.tx - c.fx, c.ty - c.fy) / 160 + (c.was !== c.now ? 0.3 : 0));
        // They move in a sweep from the left, as a hand would take them.
        c.wait = still ? 0 : (c.tx / Math.max(1, width)) * 200 + ((c.id * 7) % 11) * 9;
      });
      figure.dataset.step = steps[step].dataset.clothStep;
      steps.forEach((el, i) => el.classList.toggle('is-active', i === step));
      started = performance.now();
      if (frame) cancelAnimationFrame(frame);
      frame = requestAnimationFrame(draw);
    };
    const size = () => {
      const box = figure.querySelector('.cloth__stage').getBoundingClientRect();
      if (!box.width || (box.width === width && box.height === height)) return;
      const first = !width;
      width = box.width; height = box.height;
      const ratio = Math.min(window.devicePixelRatio || 1, 2);
      canvas.width = Math.round(width * ratio); canvas.height = Math.round(height * ratio);
      if (first) counters.forEach((c, i) => { c.x = width / 2 + Math.cos(i) * width * 0.4; c.y = -40 - (i % 9) * 18; });
      go(Math.max(step, 0), true);
    };
    new ResizeObserver(size).observe(figure.querySelector('.cloth__stage'));

    const choose = () => {
      const line = window.innerHeight * (window.innerWidth < 900 ? 0.72 : 0.55);
      let next = 0;
      steps.forEach((el, i) => { if (el.getBoundingClientRect().top < line) next = i; });
      if (width) go(next);
    };
    let ticking = false;
    window.addEventListener('scroll', () => {
      if (ticking) return;
      ticking = true;
      requestAnimationFrame(() => { ticking = false; choose(); });
    }, { passive: true });

    const point = (event) => {
      const box = canvas.getBoundingClientRect();
      const x = event.clientX - box.left, y = event.clientY - box.top;
      const near = counters.reduce((best, c) => {
        const d = Math.hypot(c.x - x, c.y - y);
        return d < best.d ? { c, d } : best;
      }, { c: null, d: Math.max(12, radius * 2) });
      if (near.c) readout.textContent = near.c.id + ' · ' + data.categories[near.c.category] + ' · ' + data.reasons[near.c.reasonIndex].label;
      if (held !== near.c) { held = near.c; if (!frame) frame = requestAnimationFrame(draw); }
    };
    canvas.addEventListener('pointermove', point);
    canvas.addEventListener('pointerdown', point);
    canvas.addEventListener('pointerleave', () => { held = null; if (!frame) frame = requestAnimationFrame(draw); });
  };

  const init = () => { bindSeen(); bindHero(); bindFit(); bindTargets(); bindDays(); bindCloth(); };
  if (document.readyState === 'loading') document.addEventListener('DOMContentLoaded', init, { once: true });
  else init();
})();
`;

export function Interactions() {
  return <script data-static-behavior="interactions" dangerouslySetInnerHTML={{ __html: SCRIPT }} />;
}
