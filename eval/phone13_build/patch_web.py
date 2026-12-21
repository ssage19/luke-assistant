"""1.3 on the web phone app: Today, your list and reminders, results, scheduled work, the record, connections and
hand-off. Applies exact replacements to interface/phone_web/app.js (each must match once) and adds the new block.

    python eval/phone13_build/patch_web.py
"""
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
APP = ROOT / "interface" / "phone_web" / "app.js"
s = APP.read_text(encoding="utf-8")
if "1.3 (2026-12-21)" in s:
    raise SystemExit("already applied")


def rep(old, new):
    global s
    n = s.count(old)
    assert n == 1, (n, old[:80])
    s = s.replace(old, new, 1)


# ---------------------------------------------------------------- icons
rep("""    plus: [['path', { d: 'M5 12h14' }], ['path', { d: 'M12 5v14' }]],
  };""", """    plus: [['path', { d: 'M5 12h14' }], ['path', { d: 'M12 5v14' }]],
    'calendar-days': [['path', { d: 'M8 2v4' }], ['path', { d: 'M16 2v4' }], ['rect', { width: 18, height: 18, x: 3, y: 4, rx: 2 }], ['path', { d: 'M3 10h18' }],
      ['path', { d: 'M8 14h.01' }], ['path', { d: 'M12 14h.01' }], ['path', { d: 'M16 14h.01' }], ['path', { d: 'M8 18h.01' }], ['path', { d: 'M12 18h.01' }], ['path', { d: 'M16 18h.01' }]],
    'monitor-up': [['path', { d: 'm9 10 3-3 3 3' }], ['path', { d: 'M12 13V7' }], ['rect', { width: 20, height: 14, x: 2, y: 3, rx: 2 }], ['path', { d: 'M12 17v4' }], ['path', { d: 'M8 21h8' }]],
  };""")

# ---------------------------------------------------------------- state
rep("""    status: null, pressed: new Map(), cardEls: new Map(), cardGone: new Map(), cardFirst: {}, earlier: false, pairing: '',
  };""", """    status: null, pressed: new Map(), cardEls: new Map(), cardGone: new Map(), cardFirst: {}, earlier: false, pairing: '',
    // 1.3 (2026-12-21): Today, the list, workbench jobs, scheduled work, connections, the record
    today: null, tasks: null, wb: null, sched: null, conns: null, ledger: null, taskBusy: new Map(), tdLine: null, tdDraft: '',
  };""")

# ---------------------------------------------------------------- tabs: Today is the second; Record sits under Settings
rep("""    const i = names.indexOf(tab === 'session' ? 'sessions' : tab);""",
    """    const i = names.indexOf(tab === 'session' ? 'sessions' : tab === 'record' ? 'settings' : tab);""")
rep("""      const cur = b.dataset.tab === tab || (tab === 'session' && b.dataset.tab === 'sessions');""",
    """      const cur = b.dataset.tab === tab || (tab === 'session' && b.dataset.tab === 'sessions') || (tab === 'record' && b.dataset.tab === 'settings');""")
rep("""    if (tab === 'settings') reveal('settings', [...$('v-settings').children].filter((e) => e.tagName !== 'H2'));""",
    """    if (tab === 'settings') { reveal('settings', [...$('v-settings').children].filter((e) => e.tagName !== 'H2')); loadConns(); refreshSchedule(); }""")
rep("""    else if (S.tab === 'settings') renderSettings();
  }""", """    else if (S.tab === 'settings') renderSettings();
    else if (S.tab === 'today') renderToday();
    else if (S.tab === 'record') renderRecord();
  }""")
rep("""    if (was !== c && (S.tab === 'luke' || S.tab === 'settings' || S.tab === 'board' || S.tab === 'sessions')) render();""",
    """    if (was !== c && (S.tab === 'luke' || S.tab === 'settings' || S.tab === 'board' || S.tab === 'sessions' || S.tab === 'today')) render();""")

# ---------------------------------------------------------------- the feed: 1.3 events
rep("""    if (events) { refreshBoard(); refreshSessions(); }""",
    """    if (events) { refreshBoard(); refreshSessions(); }
    const ev = (re) => items.some((i) => i.kind === 'event' && re.test(i.event || ''));
    if (ev(/^(?:reminder|missed|task)$/)) refreshTasks();           // a reminder's card comes from the list itself
    if (ev(/^result$/)) { refreshWorkbench(); refreshSchedule(); }""")
rep("""    away: ['Away mode', 'hot'], opened: ['Opened', 'cloud'], waiting: ['Waiting at the PC', 'hot'], answered: ['Answered', 'cloud'],
  };""", """    away: ['Away mode', 'hot'], opened: ['Opened', 'cloud'], waiting: ['Waiting at the PC', 'hot'], answered: ['Answered', 'cloud'],
    missed: ['Missed', 'hot'], task: ['', ''], connection: ['', ''], schedule: ['', ''],
  };""")
rep("""  const COVERED = new Set(['needs_you', 'permission', 'asking', 'limit']);""",
    """  const COVERED = new Set(['needs_you', 'permission', 'asking', 'limit', 'reminder']);
  // 1.3: a workbench result is a card (until dismissed or copied back); a brief, a hand-off and a scheduled run's
  // result are Luke's own lines
  const covered = (i) => i.kind === 'event' && (COVERED.has(i.event) || (i.event === 'result' && !!i.job_id));
  const LUKE_EVENTS = new Set(['brief', 'handoff', 'result']);""")
rep("""      && !(heard && i.kind === 'you' && i.text === heard) && !(i.kind === 'event' && COVERED.has(i.event)))""",
    """      && !(heard && i.kind === 'you' && i.text === heard) && !covered(i))""")
rep("""    if (x.q) return quietEl(x.q.text, x.q.t / 1000);""", """    if (x.q) return quietEl(x.q.text, x.q.t / 1000, '', x.q);""")
rep("""    } else if (it.event === 'learned' && it.memory_id) {""",
    """    } else if (it.kind === 'event' && LUKE_EVENTS.has(it.event)) {
      // 1.3: the brief, "Continue X on your phone" and a scheduled run's result: Luke's lines, with Open Session
      node = h('div', { class: 'msg luke', 'data-seq': it.seq, 'data-raw': it.text || '' }, h('div', { class: 'who' }, h('span', { class: 'wn', text: 'Luke' }), when),
        h('div', { class: 'text', text: it.text || '' }));
      const sid = it.event === 'handoff' ? it.session_id : it.event === 'result' && it.run_id ? runSession(it.run_id) : '';
      if (sid) node.append(actRow('Open Session', () => openSession(sid)));
      else if (it.event === 'handoff' && it.project_id) node.append(actRow('Show Project', () => openProject(it.project_id)));
    } else if (it.event === 'learned' && it.memory_id) {""")
rep("""  function quietEl(text, t, label) {
    const tx = h('span', { class: 'qtx' });
    setLong(tx, label ? label + ' · ' + text : text, { max: 90 });
    return h('div', { class: 'qline', 'data-t': t ? String(Math.round(t)) : '' }, tx, t ? h('time', { text: clock(t) }) : null);
  }""", """  function quietEl(text, t, label, q) {
    const tx = h('span', { class: 'qtx' });
    setLong(tx, label ? label + ' · ' + text : text, { max: 90 });
    // 1.3: a change to your list (a snooze) can be taken back from its line
    const b = q && q.change && !q.gone ? h('button', { class: 'qundo', type: 'button', text: 'Undo', 'aria-label': 'Undo this change to your list' }) : null;
    if (b) quietUndo(q, tx, b);
    return h('div', { class: 'qline' + (b ? ' qmem' : ''), 'data-t': t ? String(Math.round(t)) : '' }, tx, b, t ? h('time', { text: clock(t) }) : null);
  }""")
rep("""  function addQuiet(text, t) {""", """  function addQuiet(text, t, extra) {""")
rep("""    a.push({ t, text: String(text).slice(0, 300) });""", """    a.push(Object.assign({ t, text: String(text).slice(0, 300) }, extra || {}));""")

# ---------------------------------------------------------------- live cards: reminders and workbench results
rep("""  const CARD_ORDER = { perm: 0, ask: 1, prompt: 2, question: 3, window: 4, usage: 5, done: 6 };""",
    """  const CARD_ORDER = { perm: 0, ask: 1, reminder: 2, prompt: 3, question: 4, window: 5, result: 6, usage: 7, done: 8 };     // the PC's order (1.3)
  const RESULT_MS = 12 * 3600000;""")
rep("""    // 3. the account's usage: Claude Code's own line, once for every session that shows it (3 hours)""",
    """    // 1.3: a reminder that has come due (from your list: it goes when it is done or snoozed, wherever that was done)
    for (const t of (S.tasks && S.tasks.tasks) || []) {
      if (t.state !== 'open' || !t.fired_t) continue;
      const k = 'r:' + t.id;
      out.set(k, { key: k, kind: 'reminder', name: t.text, title: t.text, task: t, resolves: true, goneWhat: 'cleared',
        text: t.every && t.every.label ? cap(t.every.label) : (t.due_label || '') });
    }
    // 1.3: a workbench job's result, until it is dismissed, copied back at the PC or started again
    const jobs = new Map(((S.wb && S.wb.jobs) || []).map((j) => [j.id, j]));
    for (const i of S.feed) {
      if (i.kind !== 'event' || i.event !== 'result' || !i.job_id || now - (i.t || 0) * 1000 > RESULT_MS) continue;
      const k = 'w:' + i.job_id, j = jobs.get(i.job_id);
      if (dismissed().has(k) || (j && j.state !== 'done' && j.state !== 'failed')) continue;
      const name = i.name || (j && j.name) || 'A job', res = (j && j.result) || {};
      const sid = j && j.session_id && S.sessions.some((x) => x.id === j.session_id) ? j.session_id : '';
      out.set(k, { key: k, dk: k, kind: 'result', name, dismiss: true, sid, open: !!sid,
        title: name + (j && j.state === 'failed' ? ' didn’t finish' : ' is done'), text: (j && (j.summary || j.line)) || i.text || '',
        note: (res.new || []).length || (res.changed || []).length ? 'Copy back at the PC.' : '' });
    }
    // 3. the account's usage: Claude Code's own line, once for every session that shows it (3 hours)""")
rep("""      if (c && c.resolves) addQuiet(`${c.name} — ${pr && pr.what ? pr.what : c.kind === 'perm' ? 'permission answered' : 'answered'}`);""",
    """      if (pr && pr.noLine) { /* its own line (with Undo) is already there */ }
      else if (c && c.kind === 'reminder') addQuiet(`${c.name} — ${pr && pr.what ? pr.what : c.goneWhat}`);
      else if (c && c.resolves) addQuiet(`${c.name} — ${pr && pr.what ? pr.what : c.kind === 'perm' ? 'permission answered' : 'answered'}`);""")
rep("""    el.setAttribute('role', 'group'); el.setAttribute('aria-label', c.title);""",
    """    el.setAttribute('role', 'group'); el.setAttribute('aria-label', (c.kind === 'reminder' ? 'Reminder: ' : '') + c.title);""")
rep("""    const head = h('div', { class: 'lch' }, h('span', { class: 'lctitle', text: c.title + (pr ? ' · Answered' : '') }));""",
    """    const head = h('div', { class: 'lch' }, h('span', { class: 'lctitle', text: c.title + (pr ? ' · ' + (pr.label || 'Answered') : '') }));""")
rep("""    if (c.open && c.sid) btn('Open', 'plain', () => openSession(c.sid), 'Open ' + c.name + '’s session');""",
    """    if (c.kind === 'reminder') {
      btn('Done', 'prominent', () => taskPress(c, 'done', {}), `Mark “${c.title}” done`);
      btn('Snooze 10 min', '', () => taskPress(c, 'snooze', { minutes: 10 }), 'Remind me again in ten minutes');
      const later = btn('Later…', '', () => taskLater(c, el, row, later), 'Choose a later time');
      later.setAttribute('aria-haspopup', 'true'); later.setAttribute('aria-expanded', 'false');
    }
    if (c.open && c.sid) btn(c.kind === 'result' ? 'Open Session' : 'Open', 'plain', () => openSession(c.sid), 'Open ' + c.name + '’s session');""")

# ---------------------------------------------------------------- hand-off: Continue on PC
rep("""    if (s) inner.append(h('div', { class: 'act-row' }, h('button', { class: 'btn plain', type: 'button', 'data-key': 'o:' + p.id, onclick: (e) => openSession(s.id, e.currentTarget.closest('.prow')) }, 'Open Session', icon('chevron-right'))));""",
    """    if (s) inner.append(h('div', { class: 'act-row' }, h('button', { class: 'btn plain', type: 'button', 'data-key': 'o:' + p.id, onclick: (e) => openSession(s.id, e.currentTarget.closest('.prow')) }, 'Open Session', icon('chevron-right'))));
    inner.append(h('div', { class: 'act-row' }, h('button', { class: 'btn plain', type: 'button', 'data-key': 'h:' + p.id, onclick: () => handOff({ project_id: p.id }) },
      icon('monitor-up'), 'Continue on PC')));""")
rep("""    $('sessStop').hidden = st !== 'working';""",
    """    $('sessStop').hidden = st !== 'working';
    $('sessHand').hidden = st === 'gone' || !(String(S.sessionId || '').startsWith('host:') || (v && v.project_id) || row.project_id);""")

# ---------------------------------------------------------------- Settings: more kinds of notification
rep("""  const PREFS = [['needs_you', 'A project needs you'], ['permission', 'A permission or question is waiting'], ['finished', 'A long run has finished'], ['luke', 'Luke says something while the PC page is closed']];""",
    """  const PREFS = [['needs_you', 'A project needs you'], ['permission', 'A permission or question is waiting'], ['finished', 'A long run has finished'], ['luke', 'Luke says something while the PC page is closed'],
    ['reminder', 'Reminders'], ['brief', 'Morning and evening brief'], ['handoff', 'Hand-off from the PC'], ['result', 'Results']];     // 1.3""")
rep("""    const st = await pushState(), btn = $('pushBtn'), note = $('pushNote');""",
    """    renderConns(); renderSched();
    const st = await pushState(), btn = $('pushBtn'), note = $('pushNote');""")

# ---------------------------------------------------------------- loops and links
rep("""    clearInterval(S.timers.board); clearInterval(S.timers.sess); clearInterval(S.timers.one); clearInterval(S.timers.status);""",
    """    clearInterval(S.timers.board); clearInterval(S.timers.sess); clearInterval(S.timers.one); clearInterval(S.timers.status);
    clearInterval(S.timers.tasks); clearInterval(S.timers.today); clearInterval(S.timers.tdTick);""")
rep("""    if (S.tab === 'session') S.timers.one = setInterval(loadSession, 2500);
  }""", """    if (S.tab === 'session') S.timers.one = setInterval(loadSession, 2500);
    // 1.3: the list (a reminder's card), and Today while it is on screen
    refreshTasks();
    if (!S.wb) refreshWorkbench();
    S.timers.tasks = setInterval(refreshTasks, S.tab === 'luke' || S.tab === 'today' ? 15000 : 60000);
    if (S.tab === 'today') {
      if (!S.today || Date.now() - TD.fetched > 60000) refreshToday(false);
      S.timers.today = setInterval(() => refreshToday(false), 60000);
      S.timers.tdTick = setInterval(tdTick, 30000);
    }
  }""")
rep("""    if (!S.token) { show('pair'); return; }
    if (q.has('session')) {""", """    if (!S.token) { show('pair'); return; }
    if (q.has('task')) {
      // a reminder notification's Done / Snooze (1.3): carried out here (the service worker holds no token), only while
      // that reminder is still open on the PC
      const id = q.get('task'), op = q.get('op');
      history.replaceState(null, '', '#luke');
      show('luke');
      if (op === 'done' || op === 'snooze') await taskFromLink(id, op);
      return;
    }
    if (q.has('record')) { openRecord(); return; }
    if (q.has('session')) {""")
rep("""    for (const t of ['luke', 'board', 'sessions', 'settings']) if (q.has(t)) { show(t, { keepHash: true }); return; }""",
    """    for (const t of ['luke', 'today', 'board', 'sessions', 'settings']) if (q.has(t)) { show(t, { keepHash: true }); return; }""")
rep("""    $('sessStop').addEventListener('click', stopSession);""",
    """    $('sessStop').addEventListener('click', stopSession);
    $('sessHand').addEventListener('click', () => {
      const id = String(S.sessionId || ''), row = S.sessions.find((x) => x.id === id) || {}, draft = $('sessText').value.slice(0, 2000);
      handOff(id.startsWith('host:') ? { session_id: id, draft } : { project_id: (S.session && S.session.project_id) || row.project_id, draft });
    });
    $('recordBtn').addEventListener('click', openRecord);
    $('recBack').addEventListener('click', () => show('settings'));
    for (const b of document.querySelectorAll('[data-rectab]')) b.addEventListener('click', () => { S.ledger.tab = b.dataset.rectab; loadLedger(); });
    for (const b of document.querySelectorAll('[data-recdays]')) b.addEventListener('click', () => { S.ledger.days = +b.dataset.recdays; loadLedger(); });
    pullInit();""")

# ---------------------------------------------------------------- the new block (before the loops)
BLOCK = r"""
  // ================================================================ 1.3 (2026-12-21): Today, your list and reminders,
  // workbench results, scheduled work, the record, connections and hand-off. Every time, count and line is worked out
  // on the PC; the phone draws it and counts down to the next event from the PC's own clock (doc.t).
  const TD = { fetched: 0, fresh: 0, brief: false };
  const cap = (s) => { s = String(s || ''); return s ? s.charAt(0).toUpperCase() + s.slice(1) : s; };
  const errText = (e, d) => (e && e.body && e.body.text) || (e && e.message) || d;
  async function refreshTasks() {
    try { S.tasks = await api('GET', 'tasks'); } catch (e) { failed(e, true); return; }
    if (S.tab === 'luke') renderCards();
    if (S.tab === 'today') renderToday();
  }
  async function refreshWorkbench() {
    try { S.wb = await api('GET', 'workbench'); } catch (e) { failed(e, true); return; }
    if (S.tab === 'luke') renderCards();
    if (S.tab === 'today') renderToday();
  }
  async function refreshSchedule() {
    try { S.sched = await api('GET', 'schedule'); } catch (e) { failed(e, true); return; }
    if (S.tab === 'today') renderToday();
    if (S.tab === 'settings') renderSched();
  }
  /** a scheduled run's session, while it is open */
  function runSession(rid) {
    const r = ((S.sched && S.sched.runs) || []).find((x) => x.id === rid);
    return r && r.alive && r.session_id ? r.session_id : '';
  }
  async function refreshToday(fresh) {
    const now = Date.now();
    if (fresh && now - TD.fresh < 15000) fresh = false;            // pull to refresh: at most every 15 s
    if (fresh) TD.fresh = now;
    let d = null;
    await Promise.all([
      api('GET', 'today' + (fresh ? '?fresh=1' : '')).then((r) => { d = r; }, (e) => failed(e, true)),
      refreshTasks(), refreshWorkbench(), refreshSchedule()]);
    if (d) { S.today = d; TD.fetched = Date.now(); setConn('on'); }
    if (S.tab === 'today') renderToday();
  }
  /** "in 25 min": from the PC's clock at fetch time plus the time since, so a phone clock that is off does not matter */
  function nextIn(n) {
    if (!n || !S.today) return '';
    if (n.now) return 'Now';
    const base = S.today.t && n.start ? n.start - S.today.t : (n.in_s || 0);
    const left = Math.round(base - (Date.now() - TD.fetched) / 1000);
    if (left <= 60) return left > -600 ? 'Starting now' : '';
    const m = Math.round(left / 60);
    if (m < 60) return 'in ' + m + ' min';
    return 'in ' + Math.floor(m / 60) + ' h' + (m % 60 ? ' ' + (m % 60) + ' min' : '');
  }
  function tdTick() { const e = $('tdIn'); if (e && S.today) e.textContent = nextIn(S.today.next); }
  const hm = (e) => (e.all_day ? 'All day' : (e.start_hm || '') + (e.end_hm ? '–' + e.end_hm : ''));
  function group(title, rows, after) {
    rows = [rows].flat().filter(Boolean);
    if (!rows.length) return null;
    return [h('h3', { class: 'group-title', text: title }), h('div', { class: 'list' }, rows), ...[after].flat().filter(Boolean)];
  }
  function renderToday() {
    if (S.tab !== 'today') return;
    if (heldForReveal('today', renderToday)) return;
    const box = $('todayBody'), d = S.today, add = $('tdAdd');
    const focused = !!add && document.activeElement === add;
    if (add) S.tdDraft = add.value;
    $('todayDay').textContent = d ? (d.day_label || '') : '';
    keepFocus(() => {
      box.replaceChildren();
      if (!d) {
        if (S.conn === 'off') box.append(offlineCard());
        else box.append(h('div', { class: 'list' }, skeleton(3)), h('span', { class: 'sr', role: 'status', text: 'Reading your day.' }));
        return;
      }
      for (const g of [tdBrief(d), tdNext(d), tdCalendar(d), tdList(d), tdMail(d), tdNeeds(d), tdOvernight(d), tdResults(d)]) if (g) box.append(...g);
      box.append(...tdFoot(d));
    });
    const a2 = $('tdAdd'); if (a2) { a2.value = S.tdDraft; if (focused) a2.focus({ preventScroll: true }); }
    if (d) reveal('today', [...box.children]);
  }
  function tdBrief(d) {
    const plain = d.brief && d.brief.plain;
    if (!plain) return null;
    // no voice for arbitrary text on the phone (only a reply of Luke's can be spoken): the brief is shown instead
    const b = h('button', { class: 'btn plain', type: 'button', id: 'tdBriefBtn', 'aria-expanded': TD.brief ? 'true' : 'false', 'aria-controls': 'tdBrief',
      text: TD.brief ? 'Hide Brief' : 'Show Brief' });
    const text = h('div', { class: 'brief', id: 'tdBrief', text: plain });
    text.hidden = !TD.brief;
    b.addEventListener('click', () => {
      const on = !TD.brief;
      glide(text, (v) => { TD.brief = v; text.hidden = !v; }, on);
      b.setAttribute('aria-expanded', on ? 'true' : 'false'); b.textContent = on ? 'Hide Brief' : 'Show Brief';
    });
    return [h('div', { class: 'act-row' }, b), text];
  }
  function tdNext(d) {
    const n = d.next;
    if (!n) return null;
    return group('Next', h('div', { class: 'cell stack td-next' }, h('span', { class: 't', text: n.title || '' }),
      h('div', { class: 'td-when' }, h('span', { text: hm(n) }), h('span', { class: 'td-in', id: 'tdIn', text: nextIn(n) }), n.where ? h('span', { text: n.where }) : null)));
  }
  function tdCalendar(d) {
    const c = d.calendar || {}, items = c.items || [], byId = new Map(items.map((e) => [e.id, e]));
    const rows = items.map((e) => {
      const ov = (e.overlaps || []).map((id) => (byId.get(id) || {}).title).filter(Boolean);
      return h('div', { class: 'cell td-row' + (e.past ? ' past' : '') }, h('span', { class: 'td-time', text: hm(e) }),
        h('span', { class: 'td-main' }, h('span', { class: 't', text: e.title || '' }), e.where ? h('span', { class: 's', text: e.where }) : null,
          ov.length ? h('span', { class: 'td-warn', text: 'Overlaps ' + ov.join(', ') }) : null),
        e.now ? h('span', { class: 'td-now', text: 'Now' }) : null);
    });
    const hasCal = (d.sources || []).some((x) => x.kind === 'calendar');
    if (!rows.length && hasCal) rows.push(h('div', { class: 'cell' }, h('span', { class: 'cell-sub', text: 'Nothing on the calendar today.' })));
    for (const n of c.errors || []) rows.push(h('div', { class: 'cell' }, h('span', { class: 'cell-sub td-bad', text: 'Couldn’t read ' + n + '.' })));
    return group('Calendar', rows);
  }
  function tdMail(d) {
    const m = d.mail || {}, c = m.counts || {};
    const rows = (m.items || []).map((x) => h('div', { class: 'cell td-row' },
      h('span', { class: 'td-main' }, h('span', { class: 't', text: [x.from_name || x.from_addr || '', x.subject || ''].filter(Boolean).join(' · ') })),
      h('span', { class: 'td-t2', text: x.date_hm || '' })));
    for (const n of m.errors || []) rows.push(h('div', { class: 'cell' }, h('span', { class: 'cell-sub td-bad', text: 'Couldn’t read ' + n + '.' })));
    const more = [c.cc ? c.cc + ' more in CC' : '', c.fyi ? c.fyi + (c.fyi === 1 ? ' newsletter' : ' newsletters') : ''].filter(Boolean).join(' · ');
    if (!rows.length && !more) return null;
    if (!rows.length) rows.push(h('div', { class: 'cell' }, h('span', { class: 'cell-sub', text: 'Nothing from people today.' })));
    return group('Mail', rows, more ? h('p', { class: 'footnote', id: 'tdMailMore', text: more }) : null);
  }
  function tdList(d) {
    const fromDoc = [...((d.tasks && d.tasks.overdue) || []), ...((d.tasks && d.tasks.today) || [])];
    const all = S.tasks ? (S.tasks.tasks || []) : fromDoc, open = all.filter((t) => t.state === 'open');
    open.sort((a, b) => (a.due || 9e12) - (b.due || 9e12));
    const rows = open.slice(0, 30).map(taskRow);
    const inp = h('input', { id: 'tdAdd', type: 'text', placeholder: ' ', maxlength: 600, enterkeyhint: 'done', autocomplete: 'off', 'aria-describedby': 'tdAddHint' });
    const form = h('form', { class: 'tdadd', autocomplete: 'off' }, h('label', { class: 'fl' }, inp, h('span', { class: 'fl-l', text: 'Add to your list' })),
      h('button', { class: 'btn small prominent', type: 'submit', text: 'Add' }));
    form.addEventListener('submit', (e) => { e.preventDefault(); addTask(); });
    rows.push(h('div', { class: 'cell stack' }, form));
    const done = S.tasks ? all.filter((t) => t.state === 'done').length : (d.tasks && d.tasks.done_today) || 0;
    const after = [];
    if (S.tdLine) {
      const l = S.tdLine, u = l.change ? h('button', { class: 'qundo', type: 'button', text: 'Undo', 'aria-label': 'Undo: ' + l.text }) : null;
      if (u) u.addEventListener('click', async () => {
        u.disabled = true;
        try { const r = await api('POST', 'task', { op: 'undo', id: l.change }); S.tdLine = { text: r.text || 'Undone.' }; }
        catch (e) { u.disabled = false; if (!failed(e, true)) toast(errText(e, 'That couldn’t be undone.'), true); return; }
        refreshTasks();
      });
      after.push(h('div', { class: 'tdline', role: 'status' }, h('span', { text: l.text }), u));
    }
    after.push(h('p', { class: 'footnote', id: 'tdAddHint', text: 'Say when in the words, like “call the garage at five”.' + (done ? ' Done today: ' + done + '.' : '') }));
    return group('Your list', rows, after);
  }
  function taskRow(t) {
    const busy = S.taskBusy.get(t.id), sub = t.every && t.every.label ? cap(t.every.label) : (t.due_label || '');
    return h('div', { class: 'cell tk' + (t.overdue ? ' overdue' : '') + (busy === 'done' ? ' done' : ''), 'data-flip': 't:' + t.id },
      h('button', { class: 'check', type: 'button', 'aria-pressed': busy === 'done' ? 'true' : 'false', 'aria-label': 'Mark “' + t.text + '” done',
        'data-key': 'tc:' + t.id, onclick: () => taskOp(t, 'done') }),
      h('span', { class: 'td-main' }, h('span', { class: 't', text: t.text }), sub ? h('span', { class: 's', text: (t.overdue ? 'Overdue · ' : '') + sub }) : null),
      h('button', { class: 'tkx', type: 'button', text: '✕', title: 'Drop', 'aria-label': 'Drop “' + t.text + '”', 'data-key': 'tx:' + t.id, onclick: () => taskOp(t, 'drop') }));
  }
  /** a tap on your list is your own action: no question. Optimistic: crossed out at once, back if Luke refuses. */
  async function taskOp(t, op) {
    if (S.taskBusy.has(t.id)) return;
    S.taskBusy.set(t.id, op); renderToday();
    let r = null;
    try { r = await api('POST', 'task', { op, id: t.id }); } catch (e) {
      S.taskBusy.delete(t.id); renderToday();
      if (!failed(e, true)) toast(errText(e, 'That didn’t change.'), true);
      return;
    }
    S.taskBusy.delete(t.id);
    S.tdLine = { text: r.text || 'Done.', change: r.change || '' };
    await refreshTasks();
  }
  async function addTask() {
    const inp = $('tdAdd'), text = inp ? inp.value.trim() : '';
    if (!text) return;
    try {
      const r = await api('POST', 'task', { op: 'add', text, when: text });
      S.tdDraft = ''; if (inp) inp.value = '';
      S.tdLine = { text: r.text || 'Added.', change: r.change || '' };
    } catch (e) { if (!failed(e, true)) S.tdLine = { text: errText(e, 'That couldn’t be added.') }; }
    await refreshTasks();
    renderToday();
  }
  function tdNeeds(d) {
    const ps = (d.projects && d.projects.needs_you) || [];
    return group('Needs you', ps.map((p) => h('button', { class: 'cell td-row', type: 'button', 'data-key': 'tn:' + p.id, onclick: () => openProject(p.id) },
      h('span', { class: 'td-main' }, h('span', { class: 't', text: p.name || '' }),
        h('span', { class: 's', text: p.wait === 'permission' ? 'Waiting for permission' : ((p.questions || []).find(isQuestion) || 'Needs you') })),
      h('span', { class: 'chev' }, icon('chevron-right')))));
  }
  function tdOvernight(d) {
    const ps = (d.projects && d.projects.overnight) || [];
    return group('While you were away', ps.map((p) => h('div', { class: 'cell td-row' },
      h('span', { class: 'td-main' }, h('span', { class: 't', text: p.name || '' }), p.did ? setLong(h('span', { class: 's' }), p.did, { max: 140 }) : null))));
  }
  const WB_WORD = { open: ['Starting', ''], working: ['Working', 'run'], done: ['Done', 'run'], copied_back: ['Copied back', ''], failed: ['Failed', 'bad'] };
  const RUN_CLS = { running: 'run', needs_you: 'hot', finished: 'run', stopped: 'bad', missed: 'bad', failed: 'bad' };
  function resultRow(o) {
    const open = !!o.sid && S.sessions.some((s) => s.id === o.sid);
    return h('div', { class: 'cell stack' },
      h('div', { class: 'td-row' }, h('span', { class: 'td-main' }, h('span', { class: 't', text: o.name }),
        o.line ? h('span', { class: 's', text: o.line }) : null, o.note ? h('span', { class: 's', text: o.note }) : null),
      h('span', { class: 'word ' + (o.cls || ''), text: o.word })),
      open ? h('div', { class: 'act-row' }, h('button', { class: 'btn plain', type: 'button', onclick: () => openSession(o.sid) }, 'Open Session', icon('chevron-right'))) : null);
  }
  function tdResults(d) {
    const rows = [], now = Date.now() / 1000;
    if (S.wb) {
      for (const j of (S.wb.jobs || []).filter((x) => x.state === 'working' || x.state === 'open' || now - (x.created || 0) < 3 * 86400).slice(0, 6)) {
        const [word, cls] = WB_WORD[j.state] || [cap(j.state), ''], res = j.result || {};
        rows.push(resultRow({ name: j.name || 'A job', word, cls, line: j.summary || j.line || '', sid: j.session_id,
          note: j.state === 'done' && ((res.new || []).length || (res.changed || []).length) ? 'Copy back at the PC.' : '' }));
      }
    } else {
      for (const r of (d.results || []).filter((x) => x.kind === 'workbench')) rows.push(resultRow({ name: r.name, word: 'Done', cls: 'run', line: r.line, note: (r.actions || []).includes('copy_back') ? 'Copy back at the PC.' : '' }));
    }
    for (const r of (d.results || []).filter((x) => x.kind === 'schedule')) {
      rows.push(resultRow({ name: r.name || 'A scheduled run', word: r.state_word || cap(r.state), cls: RUN_CLS[r.state] || '', line: r.line,
        sid: r.alive && r.term ? 'host:' + r.term : '' }));
    }
    return group('Results', rows);
  }
  function tdFoot(d) {
    const out = [];
    if (d.privacy) out.push(h('p', { class: 'footnote', text: d.privacy }));
    out.push(h('div', { class: 'tdfoot' }, h('span', { text: 'Updated ' + clock(d.t || TD.fetched / 1000) }),
      h('button', { class: 'btn plain', type: 'button', id: 'tdRefresh', text: 'Refresh', onclick: () => refreshToday(true) })));
    return out;
  }
  // pull to refresh on Today (a fresh read, at most every 15 s)
  function pullInit() {
    let y0 = null, armed = false;
    const note = () => $('todayPull');
    window.addEventListener('touchstart', (e) => { y0 = S.tab === 'today' && window.scrollY <= 0 && e.touches.length === 1 ? e.touches[0].clientY : null; armed = false; }, { passive: true });
    window.addEventListener('touchmove', (e) => {
      if (y0 == null) return;
      const on = e.touches[0].clientY - y0 > 70;
      if (on !== armed) { armed = on; note().hidden = !on; }
    }, { passive: true });
    window.addEventListener('touchend', () => { if (armed) { note().hidden = true; refreshToday(true); } y0 = null; armed = false; }, { passive: true });
  }

  // ---------------------------------------------------------------- reminder cards: Done / Snooze 10 min / Later…
  const TASK_LATER = [['In 1 hour', 'in 1 hour'], ['This evening', 'this evening'], ['Tomorrow morning', 'tomorrow morning']];
  function taskLater(c, el, row, opener) {
    const old = el.querySelector('.lcmenu');
    if (old) { old.remove(); opener.setAttribute('aria-expanded', 'false'); return; }
    const m = h('div', { class: 'lcmenu', role: 'group', 'aria-label': 'Remind me later' });
    for (const [label, when] of TASK_LATER) {
      m.append(h('button', { class: 'btn small', type: 'button', text: label, onclick: () => { m.remove(); taskPress(c, 'snooze', { when }); },
        onkeydown: (e) => { if (e.key === 'Escape') { m.remove(); opener.focus(); } } }));
    }
    el.insertBefore(m, row.nextSibling); opener.setAttribute('aria-expanded', 'true'); m.firstChild.focus();
  }
  async function taskPress(c, op, extra) {
    const t = c.task;
    if (!t) return null;
    S.pressed.set(c.key, { what: op === 'done' ? 'done' : 'snoozed', label: op === 'done' ? 'Done' : 'Snoozed', noLine: op === 'snooze', t: Date.now() });
    const el = S.cardEls.get(c.key);
    if (el) { el._sig = ''; cardFill(el, c); pulse(el); }
    let r = null;
    try { r = await api('POST', 'task', Object.assign({ op, id: t.id }, extra || {})); } catch (e) {
      S.pressed.delete(c.key);
      if (el) { el._sig = ''; cardFill(el, c); }
      if (!failed(e, true)) toast(errText(e, 'That didn’t change just now.'), true);
      return null;
    }
    if (op === 'snooze') addQuiet(r.text || 'Snoozed.', Date.now(), { change: r.change || '' });
    await refreshTasks();
    return r;
  }
  async function taskFromLink(id, op) {
    await refreshTasks();
    const t = ((S.tasks && S.tasks.tasks) || []).find((x) => x.id === id && x.state === 'open');
    if (!t) { toast('That reminder has already been dealt with.'); return; }
    const r = await taskPress({ key: 'r:' + t.id, kind: 'reminder', name: t.text, title: t.text, task: t }, op, op === 'snooze' ? { minutes: 10 } : {});
    if (r) toast(r.text || (op === 'done' ? 'Done.' : 'Snoozed.'));
  }
  function quietUndo(q, tx, b) {
    b.addEventListener('click', async () => {
      b.disabled = true;
      try {
        const r = await api('POST', 'task', { op: 'undo', id: q.change });
        const a = quietLoad();
        for (const x of a) if (x.t === q.t && x.change === q.change) { x.gone = 1; x.text = String(r.text || 'Undone.').slice(0, 300); }
        store.set('quietLines', JSON.stringify(a));
        setLong(tx, r.text || 'Undone.', { max: 90 }); b.remove();
        refreshTasks();
      } catch (e) { b.disabled = false; if (!failed(e, true)) toast(errText(e, 'That couldn’t be undone.'), true); }
    });
  }

  // ---------------------------------------------------------------- hand-off: Continue on PC
  async function handOff(body) {
    try { await api('POST', 'handoff', Object.assign({ to: 'pc' }, body)); toast('It opens when you’re at your desk.'); return true; } catch (e) {
      if (!failed(e, true)) toast(e.status === 404 ? 'That isn’t open on the PC any more.' : errText(e, 'That couldn’t be handed over.'), true);
      return false;
    }
  }

  // ---------------------------------------------------------------- Settings › More: connections and scheduled work
  const CONN_KIND = { mail: 'Email', calendar: 'Calendar', notes: 'Notes', mcp: 'MCP' };
  async function loadConns() {
    try { S.conns = (await api('GET', 'connections')).connections || []; } catch (e) { if (e.status !== 404) failed(e, true); S.conns = S.conns || []; }
    renderConns();
  }
  function renderConns() {
    const wrap = $('connWrap'), list = $('connList'), cs = S.conns || [];
    wrap.hidden = !cs.length;
    keepFocus(() => {
      list.replaceChildren();
      for (const c of cs) {
        const last = c.last || {}, bad = last.ok === false;
        const lastTxt = bad ? 'couldn’t read' : last.ok && last.t ? 'read ' + ago(Date.now() / 1000 - last.t) : '';
        const sw = h('button', { class: 'switch', type: 'button', role: 'switch', 'aria-checked': c.on ? 'true' : 'false', 'aria-labelledby': 'cn-' + c.id, 'data-key': 'cn:' + c.id });
        sw.addEventListener('click', () => toggleConn(c, sw));
        list.append(h('div', { class: 'cell' }, h('span', { class: 'cell-main' }, h('span', { class: 'cell-title', id: 'cn-' + c.id, text: c.name }),
          h('span', { class: 'cell-sub' }, CONN_KIND[c.kind] || 'Connection', lastTxt ? ' · ' : '', lastTxt ? h('span', { class: 'conn-last' + (bad ? ' bad' : ''), text: lastTxt }) : null)), sw));
      }
    });
  }
  async function toggleConn(c, sw) {
    const want = !c.on;
    c.on = want; sw.setAttribute('aria-checked', want ? 'true' : 'false'); pulse(sw);       // live, optimistic
    try { const r = await api('POST', 'connections/toggle', { id: c.id, on: want }); c.on = typeof r.on === 'boolean' ? r.on : want; } catch (e) {
      c.on = !want;
      if (!failed(e, true)) toast(c.name + ' didn’t change: ' + errText(e, 'Luke did not answer.'), true);
    }
    renderConns();
  }
  function renderSched() {
    const wrap = $('schedWrap'), list = $('schedList'), ts = (S.sched && S.sched.timed) || [];
    wrap.hidden = !ts.length;
    keepFocus(() => {
      list.replaceChildren();
      for (const t of ts) {
        const x = h('button', { class: 'tkx', type: 'button', text: '✕', title: 'Cancel', 'aria-label': 'Cancel: ' + (t.line || ''), 'data-key': 'sd:' + t.id });
        x.addEventListener('click', () => dropSched(t, x));
        list.append(h('div', { class: 'cell' }, h('span', { class: 'cell-main' }, setLong(h('span', { class: 'cell-title' }), t.line || '', { max: 90 }),
          t.next_label ? h('span', { class: 'cell-sub', text: 'Next: ' + t.next_label }) : null), x));
      }
    });
  }
  async function dropSched(t, x) {
    x.disabled = true;
    const keep = S.sched.timed.slice();
    S.sched.timed = keep.filter((y) => y.id !== t.id); renderSched();
    try { const r = await api('POST', 'schedule/drop', { id: t.id }); toast(r.text || 'Done. I’ve dropped that.'); } catch (e) {
      S.sched.timed = keep; renderSched();
      if (!failed(e, true)) toast(errText(e, 'That couldn’t be cancelled.'), true);
    }
    refreshSchedule();
  }

  // ---------------------------------------------------------------- the record (read only: Undo is at the PC)
  const PURPOSE = { reply: 'A reply', phone_reply: 'A reply on the phone', brief: 'The brief', tools: 'Reading a connection', board_summary: 'A project summary',
    learn: 'Learning from what you said', condition: 'Checking a condition', gist: 'A session’s answer', summary: 'A summary', schedule_summary: 'A scheduled run’s summary' };
  const WHO = { pc: 'at the PC', phone: 'from your phone', settings: 'in Settings', trigger: 'by an instruction', schedule: 'on a schedule', system: 'by Luke' };
  const RESULT = { failed: ['Failed', 'bad'], asked: ['Asked you first', 'hot'], refused: ['Refused', 'bad'] };
  function openRecord() {
    S.ledger = S.ledger || { tab: 'actions', days: 1, data: null, err: '', loading: '' };
    show('record');
    loadLedger();
  }
  async function loadLedger() {
    const L = S.ledger, key = L.tab + ':' + L.days;
    L.loading = key; L.err = ''; renderRecord();
    try { const r = await api('GET', 'ledger?tab=' + L.tab + '&days=' + L.days + '&limit=200'); if (L.loading === key) L.data = r; } catch (e) {
      if (L.loading === key) L.err = e.message;
      failed(e, true);
    }
    if (L.loading === key) L.loading = '';
    renderRecord();
  }
  function recSentence(t) {
    if (!t) return '';
    const n = t.actions | 0, k = t.sent | 0;
    const a = n ? `Today Luke did ${numWord(n)} ${n === 1 ? 'thing' : 'things'} for you` : 'Luke has done nothing for you today';
    const b = k ? `${numWord(k)} ${k === 1 ? 'request' : 'requests'} left this PC${t.since_hm ? ', the first at ' + t.since_hm : ''}` : 'nothing left this PC';
    return a + '; ' + b + '.';
  }
  function renderRecord() {
    if (S.tab !== 'record' || !S.ledger) return;
    const L = S.ledger, d = L.data;
    for (const b of document.querySelectorAll('[data-rectab]')) b.setAttribute('aria-selected', b.dataset.rectab === L.tab ? 'true' : 'false');
    for (const b of document.querySelectorAll('[data-recdays]')) b.setAttribute('aria-checked', +b.dataset.recdays === L.days ? 'true' : 'false');
    $('recSum').textContent = d && d.today ? recSentence(d.today) : '';
    const list = $('recList');
    list.setAttribute('aria-labelledby', L.tab === 'sent' ? 'recTabSent' : 'recTabActions');
    list.replaceChildren();
    if (!d || d.tab !== L.tab || +d.days !== L.days) {
      list.append(...(L.err && !L.loading ? [h('div', { class: 'empty', text: L.err })] : skeleton(3)));
      return;
    }
    const items = d.items || [];
    if (!items.length) { list.append(h('div', { class: 'empty', text: L.tab === 'sent' ? 'Nothing left this PC in that time.' : 'Luke did nothing for you in that time.' })); return; }
    for (const it of items) list.append(L.tab === 'sent' ? recSent(it, L.days) : recAct(it, L.days));
  }
  function recAct(it, days) {
    const [res, cls] = RESULT[it.result] || ['', ''];
    return h('div', { class: 'cell rec-row' + (it.undone ? ' undone' : '') },
      h('div', { class: 'top' }, h('span', { class: 'when', text: days === 1 ? (it.t_hm || clock(it.t)) : (it.t_label || it.t_hm || '') }), h('span', { class: 'l', text: it.line || '' }),
        it.undone ? h('span', { class: 'word', text: 'Undone' }) : res ? h('span', { class: 'word ' + cls, text: res }) : null),
      it.said ? h('span', { class: 's', text: 'Your words: “' + it.said + '”' }) : null,
      h('span', { class: 's', text: cap([WHO[it.who] || '', it.name || ''].filter(Boolean).join(' · ')) }));
  }
  function recSent(it, days) {
    const src = (it.sources || []).join(', '), wh = it.withheld || [];
    return h('div', { class: 'cell rec-row' },
      h('div', { class: 'top' }, h('span', { class: 'when', text: days === 1 ? (it.t_hm || clock(it.t)) : (it.t_label || it.t_hm || '') }),
        h('span', { class: 'l', text: PURPOSE[it.purpose] || cap(String(it.purpose || 'A request').replace(/_/g, ' ')) }),
        it.profile ? h('span', { class: 'word hot', text: 'Profile shared' }) : null),
      h('span', { class: 's', text: [it.provider, it.model].filter(Boolean).concat([(it.chars | 0).toLocaleString() + ' characters']).join(' · ') }),
      src ? h('span', { class: 's', text: 'From ' + src }) : null,
      wh.length ? h('span', { class: 's', text: 'Held back: ' + wh.join(', ') }) : null);
  }

  // ---------------------------------------------------------------- loops (only while on screen)"""
rep("""
  // ---------------------------------------------------------------- loops (only while on screen)""", BLOCK)

APP.write_text(s, encoding="utf-8", newline="")
print("patched", APP)
