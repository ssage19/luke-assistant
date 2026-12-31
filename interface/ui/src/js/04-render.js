// ---------- rendering ----------
function mdLite(s){ s=esc(s);
  s=s.replace(/```([\s\S]*?)```/g,(_,c)=>'<pre>'+c.replace(/^\n/,'')+'</pre>');
  s=s.replace(/`([^`]+)`/g,'<code>$1</code>');
  s=s.replace(/\*\*([^*]+)\*\*/g,'<b>$1</b>');
  s=s.replace(/(^|\n)#{1,4}\s+(.+)/g,'$1<b>$2</b>');
  s=s.replace(/(?:^|\n)((?:\s*[-*•]\s+.+(?:\n|$))+)/g,m=>'\n<ul>'+m.trim().split('\n').filter(l=>l.trim()).map(l=>'<li>'+l.replace(/^\s*[-*•]\s+/,'')+'</li>').join('')+'</ul>');
  // 1.3.1: a numbered list of two or more (a lone "42." stays the answer it is)
  s=s.replace(/(?:^|\n)((?:[ \t]*\d{1,2}[.)][ \t]+.+(?:\n|$)){2,})/g,m=>'\n<ol>'+m.trim().split('\n').filter(l=>l.trim()).map(l=>'<li>'+l.replace(/^[ \t]*\d{1,2}[.)][ \t]+/,'')+'</li>').join('')+'</ol>');
  return s.replace(/<\/(ul|ol)>\n/g,'</$1>'); }
const lukeName=()=>{ const n=String((CFG&&CFG.name)||'LUKE'); return n.charAt(0)+n.slice(1).toLowerCase(); };     // "LUKE" in the wordmark, "Luke" everywhere else
function addMsg(role,text,opts={}){ const nm=lukeName();
  if(role==='assistant' && typeof text==='string' && !sir()) text=text.replace(/,\s+(?=[.!?])/g,'');   // no name yet
  const el=document.createElement('div'); el.className='msg '+role;
  el.innerHTML=`<div class="who"><span>${role==='user'?'You':esc(nm)}</span><span class="tm">${hm(new Date(opts.time||Date.now()))}</span>${role==='assistant'?'<span class="copy" title="Copy this reply">Copy</span>':''}</div><div class="body"></div>`;
  const body=el.querySelector('.body'); body.innerHTML=mdLite(text||''); el.dataset.raw=text||'';
  const cp=el.querySelector('.copy');
  if(cp) cp.onclick=()=>navigator.clipboard.writeText(el.dataset.raw||body.innerText).then(()=>{ cp.textContent='Copied'; setTimeout(()=>cp.textContent='Copy',1200); }).catch(()=>{});
  if(role==='user' && !opts.time && voiceTurn && voiceTurn.text===text) markVoice(el, text, voiceTurn.raw);   // said aloud: it can be corrected
  $('log').appendChild(el); if(role==='assistant'){ try{ foldReplies(); }catch(e){} } $('log').scrollTop=1e9; return body; }
function addDivider(label){ const d=document.createElement('div'); d.className='divider'; d.textContent=label; $('log').appendChild(d); }
const TITLE_END=/(?:^|[\s(“"])(?:Mr|Mrs|Ms|Dr|Prof|Sr|Jr|St|vs)\.\s*$/;
// What is handed to the voice. His server (luke_say.py) turns numbers, units, paths, names and symbols into words, so
// the page keeps only titles, code blocks, links and line ends, and leaves "5 > 3", "->" and the "_" of a file name for it.
// A server without that step gets the text cleaned the way it always was.
// "1." or "2)" at the start of a line is a list mark when the count runs on: 1 always, N when a line before it starts
// with N-1. A lone "42." is the answer and is said. whole = the reply so far, when t is only a piece of it.
function listMark(n, whole){ const at=k=>new RegExp('(?:^|\\n)[ \\t]*'+k+'[.)][ \\t]+\\S').test(whole); return at(n) && (n===1 || at(n-1)); }
function forSpeech(t, whole){ t=t.replace(/\bMr\.(?=\s)/g,'Mister').replace(/\bMrs\.(?=\s)/g,'Missus').replace(/\bDr\.(?=\s)/g,'Doctor').replace(/\bProf\.(?=\s)/g,'Professor').replace(/```[\s\S]*?```/g,' code block omitted. ').replace(/`([^`]+)`/g,'$1').replace(/\[(.*?)\]\(.*?\)/g,'$1');
  if(SPEECH.normaliser) t=t.replace(/^[ \t]*[-=_*|:][-=_*|: \t]{2,}$/gm,'').replace(/^\s*[-*•]\s+/gm,'').replace(/^(\s*)(\d{1,2})[.)][ \t]+(?=\S)/gm,(m,_g,n)=>listMark(+n,whole||t)?'':m).replace(/([^\s.,;:!?])[ \t]*\n+/g,'$1. ');   // a rule is not read; a list mark goes; a line end is a sentence end
  else t=t.replace(/[#*_>|]/g,' ').replace(/(^|\s)-+(\s|$)/g,'$1$2');
  return t.replace(/\s+/g,' ').trim().slice(0,1200); }

// ---------- activity chart + header telemetry ----------
const SPARK_N=60, cpuH=[], gpuH=[], ramH=[]; let lastTps=0;
function pushHist(a,v){ if(v==null) return; a.push(v); if(a.length>SPARK_N) a.shift(); }
function drawSpark(){ const c=$('spark'), r=c.getBoundingClientRect(); if(!r.width) return; const dpr=devicePixelRatio||1;
  c.width=r.width*dpr; c.height=r.height*dpr; const g=c.getContext('2d'); g.setTransform(dpr,0,0,dpr,0,0); g.clearRect(0,0,r.width,r.height);
  const C=themeColors(); g.strokeStyle=C.separator; g.lineWidth=1; [0.02,0.5,0.98].forEach(f=>{ g.beginPath(); g.moveTo(0,r.height*f); g.lineTo(r.width,r.height*f); g.stroke(); });
  const line=(arr,color,w)=>{ if(arr.length<2) return; g.beginPath();
    arr.forEach((v,i)=>{ const x=r.width*((SPARK_N-arr.length+i)/(SPARK_N-1)), y=r.height-2-(r.height-4)*Math.min(100,Math.max(0,v))/100; i?g.lineTo(x,y):g.moveTo(x,y); });
    g.strokeStyle=color; g.lineWidth=w; g.stroke(); };
  line(ramH,C.label2,1); line(cpuH,C.orange,1.3); line(gpuH,C.accent,1.6); }
function tick(){ const d=new Date();
  $('tele').textContent=d.toLocaleDateString([], {weekday:'short',day:'numeric',month:'short'})+' · '+hm(d)+(lastTps?' · '+lastTps+' tokens/s':''); }
setInterval(tick,10000);

