/* LUKE web phone app: the appearance, applied before the first paint (loaded without defer in <head>; the page's CSP
   allows no inline script). Dark is the default (the user's choice, 2026-12-18); Settings > Appearance may choose
   "system" or "light". app.js calls window.lukeAppearance(choice) when it changes. */
'use strict';
(function () {
  function apply(a) {
    if (a !== 'light' && a !== 'system') a = 'dark';
    var root = document.documentElement;
    root.setAttribute('data-theme', a);
    var light = a === 'light' || (a === 'system' && window.matchMedia && window.matchMedia('(prefers-color-scheme: light)').matches);
    var m = document.getElementById('themeColor');
    if (m) m.setAttribute('content', light ? '#f2f2f7' : '#000000');
    return a;
  }
  var a = 'dark';
  try { a = localStorage.getItem('luke.appearance') || 'dark'; } catch (_) { /* private mode */ }
  window.lukeAppearance = apply;
  apply(a);
  if (window.matchMedia) {
    var mq = window.matchMedia('(prefers-color-scheme: light)');
    var again = function () { apply(document.documentElement.getAttribute('data-theme')); };
    if (mq.addEventListener) mq.addEventListener('change', again);
  }
})();
