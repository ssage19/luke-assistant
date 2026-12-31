// ---------- "Add my calendar", "connect my email": guided by voice like the phone (1.3.1, roadmap item 33) ----------
// [[do: guide | calendar]] and [[do: guide | email]] open Settings › Connections' Add panel at that kind, ready to type
// (connAddKind, 46-mail-calendar-setup.js); [[do: guide | phone]] stays 52-phone-connect.js's flow. Only a panel
// opens: nothing is saved, sent or read until he presses Save & Test. The words of his own turn must name the thing
// (GUIDE_WORDS), so a session's report or a file the model read can never open one by itself. For 30 minutes after,
// Luke says the next step in one short line when the page sees it happen (the mail server found or not, the pasted
// calendar link read or not, the connection saved), each line once.
const GUIDE={kind:'', t:0, said:new Set()};
const GUIDE_WORDS={phone:/\b(phones?|mobile|iphone|android|tailscale)\b/i,
  calendar:/\b(calendars?|diary|schedule|ical|caldav|icloud|outlook)\b/i,
  email:/\b(e-?mails?|mail|inbox|gmail|outlook|imap|icloud|proton)\b/i};
const GUIDE_KIND={phone:'phone', mobile:'phone', calendar:'calendar', email:'email', mail:'email', 'e-mail':'email'};
const GUIDE_SAY={
  mail_found:'I found your mail server. Now type an app password and press Save & Test.',
  mail_warn:'I found your mail server, but it needs one thing first: the note under the address says what.',
  mail_bad:'I couldn’t find your mail server. Fill it in under the address.',
  cal_ok:'That calendar reads. Press Save & Test to keep it.',
  cal_bad:'That link didn’t work. Show Me Where has the right one.',
  saved_calendar:'Your calendar is connected.',
  saved_email:'Your email is connected.',
  save_bad:'That didn’t work. The note above the button says why.'};
const GUIDE_MS=30*60000;
function guideKind(what){ return GUIDE_KIND[String(what||'').toLowerCase().trim()]||''; }
function guiding(kind){ return !!GUIDE.kind && GUIDE.kind===kind && Date.now()-GUIDE.t<GUIDE_MS; }
async function guideSay(key){ if(GUIDE.said.has(key) || !GUIDE_SAY[key]) return; GUIDE.said.add(key);
  await whenQuiet(8000); localReply('', GUIDE_SAY[key], true); }

{ const basePhone=guideOpen;          // 52-phone-connect.js
  guideOpen=async function(what, said){ const k=guideKind(what); if(!k) return false;
    if(said!==undefined && !GUIDE_WORDS[k].test(String(said||''))) return false;          // his own words name it
    if(k==='phone') return basePhone('phone');
    GUIDE.kind=k; GUIDE.t=Date.now(); GUIDE.said=new Set();
    connAddKind(k==='email'?'mail':'calendar'); return true; }; }

// After the address is looked up (46-mail-calendar-setup.js connDiscover): found, found with a warning, or not found.
function guideAfterDiscover(){ if(!guiding('email')) return; const box=$('cnFound'), i=$('cn-addr');
  if(!box || box.hidden || box.getAttribute('aria-busy') || !i || !ADDR_RE.test(i.value.trim())) return;
  const st=box.querySelector('.cnfoundst'); if(!st) return;
  if(st.classList.contains('ok')) guideSay('mail_found'); else if(st.classList.contains('warn')) guideSay('mail_warn'); else if(st.classList.contains('bad')) guideSay('mail_bad'); }
// After a pasted calendar link is read (connCalCheck).
function guideAfterCal(){ if(!guiding('calendar')) return; const res=$('cnCalFound'); if(!res || res.hidden || res.getAttribute('aria-busy')) return;
  const st=res.querySelector('.cnfoundst'); if(!st) return;
  if(st.classList.contains('ok')) guideSay('cal_ok'); else if(st.classList.contains('bad')) guideSay('cal_bad'); }
// After Save & Test (connSave): connected ends the guidance; a failure points at the note.
function guideAfterSave(kind){ const k=kind==='mail'?'email':kind; if(!guiding(k)) return; const n=$('cnNote');
  if(n && n.classList.contains('bad')){ guideSay('save_bad'); return; }
  if(CONN.busy) return;
  guideSay(k==='email'?'saved_email':'saved_calendar'); GUIDE.kind=''; }
{ const d=connDiscover, c=connCalCheck, s=connSave;
  connDiscover=async function(){ const r=await d.apply(this, arguments); try{ guideAfterDiscover(); }catch(e){ console.warn('LUKE guide:',e); } return r; };
  connCalCheck=async function(){ const r=await c.apply(this, arguments); try{ guideAfterCal(); }catch(e){ console.warn('LUKE guide:',e); } return r; };
  connSave=async function(){ const k=CONN.kind, busy=CONN.busy; const r=await s.apply(this, arguments); try{ if(!busy) guideAfterSave(k); }catch(e){ console.warn('LUKE guide:',e); } return r; }; }
