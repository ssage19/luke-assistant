"""Page half of session events (ui\\index.html): the board is looked at again as soon as a session reports something,
a permission wait has its own label and line and no ANSWER, and a long piece of work that ends is said once.
Run once; refuses to run twice."""
import sys as _retired; _retired.exit("Retired 2026-12-16: Luke's page is built from interface\\ui\\src by interface\\ui\\build_page.py. This patch script is kept as history only.")  # noqa: E702
import sys
from pathlib import Path

P = Path(r"D:\LUKE\interface\ui\index.html")
s = P.read_bytes().decode("utf-8")
assert "\r" not in s
if "function evSeen" in s:
    sys.exit("already patched")


def rep(old, new, count=1):
    global s
    if s.count(old) != count:
        sys.exit(f"expected {count} of {old[:90]!r}, found {s.count(old)}")
    s = s.replace(old, new)


# ---- styles
rep('''  .pago{font:400 10px var(--mono); color:var(--steel)}
''', '''  .pago{font:400 10px var(--mono); color:var(--steel)}
  .plive{font:600 8.5px var(--display); letter-spacing:.2em; color:var(--good); opacity:.85} .plive[hidden]{display:none}
  .pwant{font:400 10.5px/1.45 var(--mono); color:var(--steel); margin:4px 0 0 11px; white-space:nowrap; overflow:hidden; text-overflow:ellipsis}
  .pwant:empty{display:none} .prow.open .pwant{white-space:normal; overflow-wrap:anywhere}
''')

# ---- the poll: a session has reported something
rep('''    talkSeen(s.talk);                                           // the talk key was pressed
''', '''    talkSeen(s.talk);                                           // the talk key was pressed
    evSeen(s.events);                                           // a session has reported something: look at the board now
''')

# ---- the row
rep('''<span class="pright"><span class="plink" title="Linked: I can pass it a message">LINKED</span>''',
    '''<span class="pright"><span class="plive" title="Reported by the session itself" hidden>LIVE</span><span class="plink" title="Linked: I can pass it a message">LINKED</span>''')
rep('''<div class="pq"></div><div class="pacts"></div>';''', '''<div class="pq"></div><div class="pwant"></div><div class="pacts"></div>';''')
rep('''  const a=[]; if(p.state==='needs_you') a.push('answer'); a.push('ask','look');''',
    '''  const a=[]; if(p.state==='needs_you' && !p.wait) a.push('answer'); a.push('ask','look');      // a permission prompt is answered in its own window, never by me''')
rep('''  const cls='prow '+p.state+(q?' hasq':'')+(p.id===boardOpen?' open':''); if(el.className!==cls) el.className=cls;
  el._p=p;
  setText(el.querySelector('.ptag'), BOARD_LAB[p.state]||String(p.state||'').toUpperCase());''',
    '''  const perm=p.state==='needs_you' && p.wait==='permission';
  const cls='prow '+p.state+(perm?' perm':'')+(q?' hasq':'')+(p.id===boardOpen?' open':''); if(el.className!==cls) el.className=cls;
  el._p=p;
  setText(el.querySelector('.ptag'), perm?'PERMISSION':(BOARD_LAB[p.state]||String(p.state||'').toUpperCase()));
  const lv=el.querySelector('.plive'); if(lv && lv.hidden!==!p.live) lv.hidden=!p.live;
  const pw=el.querySelector('.pwant'); if(pw) setText(pw, perm?String(p.wants||''):'');''')

# ---- refresh: also look for finished work
rep('''  boardBusy=false; try{ renderBoard(); checkNeedsYou(); }catch(e){ console.error('board',e); } }''',
    '''  boardBusy=false; try{ renderBoard(); checkNeedsYou(); checkFinished(); }catch(e){ console.error('board',e); } }
// SESSION EVENTS. Claude Code sessions tell his server what they are doing (a permission prompt, a turn over, a window
// closed). The server counts those reports in /stats; when the count moves the board is read again at once.
let evSeq=null, evTimer=null;
function evSeen(e){ if(!e||typeof e.seq!=='number') return;
  if(evSeq===null||e.seq<evSeq){ evSeq=e.seq; return; }           // the first reading, or his server restarted
  if(e.seq===evSeq) return; evSeq=e.seq;
  if(asleepPage||standby) return;
  clearTimeout(evTimer); const go=()=>{ if(boardBusy){ evTimer=setTimeout(go,700); return; } refreshBoard(); }; evTimer=setTimeout(go,150); }''')

# ---- needs you: a wait that only its window can answer
rep('''function answerPrompt(p){ if(standby||asleepPage) return;
''', '''function answerPrompt(p){ if(standby||asleepPage) return;
  if(p&&p.wait){ localReply('',`${p.name} has to be answered in its own window.`); return; }
''')
rep('''const nyKey=p=>p.id+'|'+(p.ask_id?'r:'+p.ask_id:squash(qsOf(p)[0]||'').slice(0,160));''',
    '''const nyKey=p=>p.id+'|'+(p.ask_id?'r:'+p.ask_id:squash(qsOf(p)[0]||'').slice(0,160));
// A wait only its own window can end (a permission prompt, a tool's form). One short line, once; nothing to send, so no ANSWER.
const PERM_SAY_S=8;                                               // you may be at that window answering it: give it this long first
const waitedS=p=>(p.wait_s||0)+(Date.now()-boardAt)/1000;
function waitLine(ps){ const perm=ps.every(p=>p.wait==='permission');
  if(ps.length>1) return `${NUM_WORD[ps.length]||ps.length} projects are waiting ${perm?'for your permission':'on you'} in their windows.`;
  return `${ps[0].name} is waiting ${perm?'for your permission':'on you'} in its window.`; }
const sayBusy=()=>!!(busy||speaking||ttsBusy||pendingSend||pendingStart||pendingAccess||pendingAnswer||queuedTell||$('in').value.trim()||Date.now()-pageT0<5000||(!welcomed&&Date.now()-pageT0<15000));''')
rep('''function askedBefore(p){ const a=nyAsked[p.id], qs=qsOf(p); return !!(a && ''',
    '''function askedBefore(p){ if(p.wait) return false; const a=nyAsked[p.id], qs=qsOf(p); return !!(a && ''')
rep('''  const mark=ps=>{ ps.forEach(p=>{ nySeen[nyKey(p)]=Date.now(); nyAsked[p.id]={''',
    '''  const mark=ps=>{ ps.forEach(p=>{ nySeen[nyKey(p)]=Date.now(); if(p.wait) return; nyAsked[p.id]={''')
rep('''  const old=first?fresh.filter(p=>p.age_s>900):[];''',
    '''  const old=first?fresh.filter(p=>(p.wait?(p.wait_s||0):p.age_s)>900):[];''')
rep('''  const tell=fresh.filter(p=>!quiet.includes(p)); if(!tell.length) return;
''', '''  const tell=fresh.filter(p=>!quiet.includes(p)); if(!tell.length) return;
  const waits=tell.filter(p=>p.wait);
  if(waits.length){ const rest=tell.filter(p=>!p.wait), due=waits.filter(p=>p.wait!=='permission'||waitedS(p)>=PERM_SAY_S);
    if(due.length){
      if(sayBusy()){ nyRetry=setTimeout(checkNeedsYou,4000); return; }
      mark(due); localReply('',waitLine(due),true);
      if(rest.length||due.length<waits.length) nyRetry=setTimeout(checkNeedsYou,8000);
      return; }
    nyRetry=setTimeout(refreshBoard,3000);                         // still inside those first seconds: look again shortly
    if(!rest.length) return;
    tell.splice(0,tell.length,...rest); }
''')

# ---- a long piece of work has ended
rep('''function answerRow(bodyEl,p){''', '''// A LONG PIECE OF WORK HAS ENDED (the session said so itself). One short line, once, only with "watch" on, only when
// it ran for some minutes, never for something that ended before this window was looking, never for a helper.
const FIN_MIN_S=180, FIN_LATE_S=300;
let finSeen={}, finFirst=true, finRetry=null;
try{ const o=JSON.parse(localStorage.getItem('luke.finSeen')||'{}'); if(o&&typeof o==='object'&&!Array.isArray(o)) finSeen=o; }catch(e){}
function saveFin(){ const o={}; Object.keys(finSeen).sort((a,b)=>finSeen[b]-finSeen[a]).slice(0,60).forEach(k=>o[k]=finSeen[k]); finSeen=o;
  try{ localStorage.setItem('luke.finSeen',JSON.stringify(o)); }catch(e){} }
function checkFinished(){ clearTimeout(finRetry); if(!board||standby||asleepPage) return;
  const first=finFirst; finFirst=false;
  const done=board.projects.filter(p=>p.state==='done' && p.finished && p.finished.id && !(p.finished.id in finSeen));
  if(!done.length) return;
  const age=p=>(p.finished.age_s||0)+(Date.now()-boardAt)/1000, markF=ps=>{ ps.forEach(p=>{ finSeen[p.finished.id]=Date.now(); }); saveFin(); };
  const quiet=done.filter(p=>first||!S.watch||!((p.finished.ran_s||0)>=FIN_MIN_S)||age(p)>FIN_LATE_S); if(quiet.length) markF(quiet);
  const tell=done.filter(p=>!quiet.includes(p)); if(!tell.length) return;
  if(tell.some(p=>age(p)<4)){ finRetry=setTimeout(refreshBoard,4000); return; }       // its last words may hold a question: let the board settle
  if(sayBusy()){ finRetry=setTimeout(checkFinished,4000); return; }
  markF(tell);
  localReply('',tell.length>1?`${NUM_WORD[tell.length]||tell.length} projects have finished.`:`${tell[0].name} has finished.`,true); }
function answerRow(bodyEl,p){''')

P.write_bytes(s.encode("utf-8"))
print("patched", P)
