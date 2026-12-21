// Accessibility audit of one container in the live page, used by pc_a11y13.py and phone_a11y13.py.
// window.__a11y.controls(sel)   every visible control inside sel: name, size (with the hit-region exemptions a11y_check.py uses)
// window.__a11y.contrast(sel)   every visible text element inside sel: its colour composited over the real backgrounds behind it
// window.__a11y.motion(sel)     running animations and non-zero transitions inside sel
// window.__a11y.baseline(sel)   remembers each focusable element's outline/box-shadow before anything is focused
// window.__a11y.focusInfo()     the focused element: inside which container, a visible ring (vs its baseline), the ring's contrast
(() => {
  const A = {};
  const parse = (s) => {
    if (!s) return null;
    s = s.trim();
    let m = s.match(/^rgba?\(([^)]+)\)$/);
    if (m) { const p = m[1].split(/[\s,\/]+/).filter(Boolean).map(x => x.endsWith('%') ? parseFloat(x) / 100 : parseFloat(x));
      return [p[0], p[1], p[2], p.length > 3 ? p[3] : 1]; }
    m = s.match(/^color\(srgb\s+([^)]+)\)$/);
    if (m) { const p = m[1].split(/[\s\/]+/).filter(Boolean).map(parseFloat);
      return [p[0] * 255, p[1] * 255, p[2] * 255, p.length > 3 ? p[3] : 1]; }
    return null;                                            // oklch(), lab()…: unknown, reported as such
  };
  const pm = (c) => [c[0] * c[3], c[1] * c[3], c[2] * c[3], c[3]];
  const over = (s, d) => [s[0] + d[0] * (1 - s[3]), s[1] + d[1] * (1 - s[3]), s[2] + d[2] * (1 - s[3]), s[3] + d[3] * (1 - s[3])];
  const scale = (c, o) => c.map(v => v * o);
  const lum = (c) => { const f = v => { v /= 255; return v <= 0.03928 ? v / 12.92 : Math.pow((v + 0.055) / 1.055, 2.4); };
    return 0.2126 * f(c[0]) + 0.7152 * f(c[1]) + 0.0722 * f(c[2]); };
  const ratio = (a, b) => { const x = lum(a), y = lum(b); return (Math.max(x, y) + 0.05) / (Math.min(x, y) + 0.05); };
  const unpm = (c) => c[3] > 0 ? [c[0] / c[3], c[1] / c[3], c[2] / c[3], 1] : [255, 255, 255, 1];
  A.ratio = ratio;

  // the pixel of colour `fg` drawn as the top layer inside `el`, and the background pixel beside it
  A.pair = (el, fg) => {
    let txt = null, bg = [0, 0, 0, 0], unknown = '';
    for (let e = el; e && e.nodeType === 1; e = e.parentElement) {
      const cs = getComputedStyle(e);
      if (cs.backgroundImage && cs.backgroundImage !== 'none' && !/url\(/.test(cs.backgroundImage)) unknown = unknown || ('gradient on ' + e.tagName + '.' + String(e.className).slice(0, 30));
      const b = parse(cs.backgroundColor);
      if (!b) unknown = unknown || ('colour ' + cs.backgroundColor);
      const B = pm(b || [0, 0, 0, 0]);
      if (txt === null) { const f = parse(fg); if (!f) unknown = unknown || ('colour ' + fg); txt = over(pm(f || [0, 0, 0, 1]), B); }
      else txt = over(txt, B);
      bg = over(bg, B);
      const o = parseFloat(cs.opacity);
      if (o < 1) { txt = scale(txt, o); bg = scale(bg, o); }
    }
    const white = [255, 255, 255, 1];
    return { fg: unpm(over(txt, white)), bg: unpm(over(bg, white)), unknown };
  };

  const visible = (el) => {
    if (!el.getClientRects().length) return false;
    const cs = getComputedStyle(el);
    if (cs.visibility === 'hidden') return false;
    const r = el.getBoundingClientRect();
    if (r.width < 2 || r.height < 2) return false;                     // .sr (visually hidden) text
    if (el.closest('[inert]')) return false;                         // [hidden] is left to getClientRects: CSS may show it (Today at 390)
    return true;
  };
  A.visible = visible;
  const nameOf = (el) => {
    let n = (el.getAttribute('aria-label') || '').trim();
    if (!n && el.getAttribute('aria-labelledby')) n = el.getAttribute('aria-labelledby').split(/\s+/).map(i => (document.getElementById(i) || {}).textContent || '').join(' ').trim();
    if (!n) n = (el.textContent || '').replace(/\s+/g, ' ').trim();
    if (!n && el.id) { const l = document.querySelector('label[for="' + el.id + '"]'); if (l) n = l.textContent.trim(); }
    if (!n) { const l = el.closest('label'); if (l) n = l.textContent.trim(); }
    if (!n) n = (el.getAttribute('title') || '').trim();
    if (!n && el.placeholder) n = '(placeholder only) ' + el.placeholder;
    if (!n && el.value && el.tagName === 'INPUT' && /button|submit/.test(el.type)) n = el.value;
    return n;
  };
  A.name = nameOf;
  const CTRL = 'button,[role=button],[role=switch],[role=tab],[role=checkbox],[role=radio],[role=menuitem],a[href],select,input:not([type=hidden]),textarea,summary,[tabindex]:not([tabindex="-1"])';

  A.controls = (sel) => {
    const out = [];
    for (const root of document.querySelectorAll(sel)) for (const el of [root, ...root.querySelectorAll(CTRL)]) {
      if (!el.matches(CTRL) || !visible(el)) continue;
      if (el.closest('.xterm')) continue;
      const r = el.getBoundingClientRect();
      let w = r.width, h = r.height;
      if (el.classList.contains('toggle') || el.classList.contains('switch')) { w += 8; h += 14; }   // its ::before hit region (a11y_check.py; the phone's .switch: inset -7px -4px)
      if (el.classList.contains('pclose') || el.classList.contains('tx')) { w += 24; h += 24; }
      if (el.classList.contains('send')) { w += 12; h += 12; }
      const name = nameOf(el);
      out.push({ tag: el.tagName.toLowerCase(), id: el.id, cls: String(el.className || '').slice(0, 40), name: name.slice(0, 50),
        named: !!name && !name.startsWith('(placeholder only)'), w: Math.round(w), h: Math.round(h),
        disabled: !!el.disabled || el.getAttribute('aria-disabled') === 'true', role: el.getAttribute('role') || '' });
    }
    return out;
  };

  const ownText = (el) => [...el.childNodes].filter(n => n.nodeType === 3).map(n => n.textContent).join('').replace(/\s+/g, ' ').trim();
  A.contrast = (sel) => {
    const out = [];
    const seen = new Set();
    for (const root of document.querySelectorAll(sel)) for (const el of [root, ...root.querySelectorAll('*')]) {
      if (seen.has(el)) continue; seen.add(el);
      if (el.closest('.xterm,svg,canvas')) continue;
      const isField = el.matches('input:not([type=hidden]):not([type=checkbox]):not([type=radio]),textarea');
      let text = ownText(el), fg = null, what = 'text';
      const cs = getComputedStyle(el);
      if (isField) {
        if (el.value) { text = el.value; fg = cs.color; }
        else if (el.placeholder && el.placeholder.trim()) { text = el.placeholder; fg = getComputedStyle(el, '::placeholder').color; what = 'placeholder'; }
      } else if (text) fg = cs.color;
      if (!text || !fg || !visible(el)) continue;
      const p = A.pair(el, fg);
      const size = parseFloat(cs.fontSize), weight = parseInt(cs.fontWeight, 10) || 400;
      const large = size >= 24 || (size >= 18.66 && weight >= 700);
      const dis = !!(el.closest('button:disabled,[aria-disabled=true],input:disabled,textarea:disabled'));
      const r = +ratio(p.fg, p.bg).toFixed(2);
      out.push({ text: text.slice(0, 50), what, ratio: r, large, disabled: dis, unknown: p.unknown,
        el: el.tagName.toLowerCase() + (el.id ? '#' + el.id : '') + '.' + String(el.className || '').split(' ').slice(0, 2).join('.'),
        fg: p.fg.slice(0, 3).map(Math.round).join(','), bg: p.bg.slice(0, 3).map(Math.round).join(','), size });
    }
    return out;
  };

  A.motion = (sel) => {
    const roots = [...document.querySelectorAll(sel)];
    const inside = (n) => n && roots.some(r => r.contains(n));
    const anims = document.getAnimations().filter(a => a.playState === 'running' && a.effect && inside(a.effect.target))
      .map(a => ({ name: a.animationName || a.transitionProperty || a.constructor.name, target: a.effect.target.tagName + '.' + String(a.effect.target.className).slice(0, 30),
        dur: a.effect.getComputedTiming().duration }));
    const trans = [];
    for (const r of roots) for (const el of [r, ...r.querySelectorAll('*')]) {
      if (!visible(el)) continue;
      const cs = getComputedStyle(el);
      const d = cs.transitionDuration.split(',').map(x => parseFloat(x) * (x.includes('ms') ? 1 : 1000));
      const an = cs.animationName !== 'none' ? cs.animationName : '';
      const ad = cs.animationDuration.split(',').map(x => parseFloat(x) * (x.includes('ms') ? 1 : 1000));
      if (Math.max(...d) > 10 || (an && Math.max(...ad) > 10))
        trans.push({ el: el.tagName.toLowerCase() + '.' + String(el.className || '').split(' ').slice(0, 2).join('.'), transition: Math.max(...d), animation: an, animDur: Math.max(...ad) });
    }
    return { anims, trans };
  };

  A.baseline = (sel) => {
    let i = 0;
    for (const root of document.querySelectorAll(sel)) for (const el of [root, ...root.querySelectorAll('*')]) {
      const cs = getComputedStyle(el);
      el.dataset.a11yBase = cs.outlineStyle + '|' + cs.outlineWidth + '|' + cs.boxShadow + '|' + cs.backgroundColor + '|' + cs.borderColor;
      i++;
    }
    return i;
  };

  A.focusInfo = (sel) => {
    const el = document.activeElement;
    if (el && el.dataset) el.dataset.a11yVisited = '1';
    if (!el || el === document.body || el === document.documentElement) return null;
    const roots = [...document.querySelectorAll(sel)];
    const inside = roots.some(r => r.contains(el));
    // the composer's ring is drawn on its field (a11y_check.py); a toggle's ring is its own
    const host = el.id === 'in' ? el.closest('.field') : el;
    const cs = getComputedStyle(host);
    const outline = cs.outlineStyle !== 'none' && parseFloat(cs.outlineWidth) >= 2;
    const base = host.dataset.a11yBase || '';
    const now = cs.outlineStyle + '|' + cs.outlineWidth + '|' + cs.boxShadow + '|' + cs.backgroundColor + '|' + cs.borderColor;
    const shadowChanged = base ? base.split('|')[2] !== cs.boxShadow && cs.boxShadow !== 'none' : (cs.boxShadow && cs.boxShadow !== 'none');
    let ringRatio = null;
    if (outline) {
      const off = parseFloat(cs.outlineOffset) || 0;
      const behind = off < 0 ? host : (host.parentElement || host);
      const p = A.pair(behind, cs.outlineColor);
      ringRatio = +ratio(p.fg, p.bg).toFixed(2);
    }
    return { inside, ring: outline || shadowChanged, outline, ringRatio, fv: el.matches(':focus-visible'),
      what: el.tagName.toLowerCase() + (el.id ? '#' + el.id : '') + '.' + String(el.className || '').split(' ').slice(0, 2).join('.') + ' ' + nameOf(el).slice(0, 30) };
  };

  // things that look clickable (pointer cursor, or an onclick) but are no control: no role, not reached by Tab
  A.clickables = (sel) => {
    const out = [];
    for (const root of document.querySelectorAll(sel)) for (const el of root.querySelectorAll('*')) {
      if (el.matches(CTRL) || el.closest(CTRL) || el.closest('label') || !visible(el)) continue;
      if (el.closest('.xterm')) continue;
      const cs = getComputedStyle(el);
      if (typeof el.onclick === 'function' || (cs.cursor === 'pointer' && (!el.parentElement || getComputedStyle(el.parentElement).cursor !== 'pointer'))) {
        const r = el.getBoundingClientRect();
        out.push({ el: el.tagName.toLowerCase() + (el.id ? '#' + el.id : '') + '.' + String(el.className || '').split(' ').slice(0, 2).join('.'),
          text: (el.textContent || '').trim().slice(0, 30), w: Math.round(r.width), h: Math.round(r.height), onclick: typeof el.onclick === 'function' });
      }
    }
    return out;
  };

  A.focusables = (sel) => {
    const out = [];
    for (const root of document.querySelectorAll(sel)) for (const el of root.querySelectorAll(CTRL)) {
      if (!visible(el) || el.disabled || el.tabIndex < 0) continue;
      out.push(el);
    }
    return out;
  };
  window.__a11y = A;
})();
