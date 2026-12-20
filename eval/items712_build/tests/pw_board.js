async (page) => {
  await page.addInitScript(() => {
    const S = 'D:' + String.fromCharCode(92) + 'LUKE' + String.fromCharCode(92) + 'eval' + String.fromCharCode(92) + 'items712_build' + String.fromCharCode(92) + 'scratch' + String.fromCharCode(92);
    const row = (n, st, extra) => Object.assign({ name: n, folder: S + n, id: n.slice(0,8).toLowerCase().replace(/ /g,''), sid: '', open: false, state: st, age_s: 600, purpose: 'Scratch project for the items 7-12 tests.', standing: 'Waiting for the next step.', question: '', questions: [], ask_id: '', turn: 't-' + n, live: false, wait: '', wants: '', linked: false, chans: 0 }, extra || {});
    window.__t.board = { projects: [row('Wren Ledger', 'done'), row('Kestrel Forge', 'idle'), row('Heron Pass', 'stalled', { stopped_by: 'rate_limit', standing: 'Stopped by the usage limit.' })] };
  });
  await page.goto('http://127.0.0.1:8750/');
  await page.waitForTimeout(4000);
  return await page.evaluate(() => ({ rows: document.querySelectorAll('.prow').length, log: [...document.querySelectorAll('.msg .body')].map(b => b.textContent).slice(-3) }));
}
