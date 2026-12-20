// ---------- visualizer ----------
const cv=$('viz'), ctx=cv.getContext('2d'); let vizW=0, vizH=0, vizRaf=0;
// The canvas is measured only when it changes size (a ResizeObserver), never per frame: a per-frame read of its size
// forced a layout on every frame (measured 2026-12-18: 8 % of a core at rest, 3,500 layouts a minute).
function sizeCanvas(){ const r=cv.getBoundingClientRect(), dpr=devicePixelRatio||1; vizW=r.width; vizH=r.height; cv.width=Math.round(r.width*dpr); cv.height=Math.round(r.height*dpr); ctx.setTransform(dpr,0,0,dpr,0,0); draw._k=''; vizKick(); }
try{ new ResizeObserver(()=>sizeCanvas()).observe(cv); }catch(e){ addEventListener('resize',sizeCanvas); }
// The line runs a frame loop only while it moves (thinking, or a live level while he listens or speaks). At rest it is
// drawn once and nothing runs; a change of his state (the classes on #app), a resize, the tab coming back, or the
// once-a-second look below (a microphone that has just opened, the machine's load) draws it again.
function vizKick(){ if(!vizRaf) vizRaf=requestAnimationFrame(draw); }
try{ new MutationObserver(vizKick).observe(app,{attributes:true, attributeFilter:['class']}); }catch(e){}
document.addEventListener('visibilitychange',vizKick); setInterval(vizKick,1000);
// HIS VOICE LINE, the page's signature: it fills the middle of the one-row header (2026-12-19), vertically centred,
// in its own cyan (--core, used by nothing else on the page). No ruler.
//   at rest   a calm thin line that breathes very softly (a faint glow in dark mode), redrawn 10 times a second at most
//   thinking  a single pulse travelling along it
//   listening your microphone level, in amber (--listen: your move)
//   speaking  his own voice, violet when the words come from Claude ("the frequency")
//   critical  red, when the machine is under heavy load
// Listening and speaking draw a fuller waveform about the centre: the trace above, its fainter reflection below, an
// echo at half height and a wash between them. It is the only continuous animation on the page. The breathing stops
// while the window is hidden, asleep or in standby; with reduced motion nothing moves and the state word carries it.
const reduceMotion=matchMedia('(prefers-reduced-motion: reduce)'); let vizIdleT=0;
function draw(){ vizRaf=0; const w=vizW, h=vizH; if(!w||document.hidden) return;
  const sp=app.classList.contains('speaking'), li=app.classList.contains('listening')&&!sp, th=app.classList.contains('thinking'), still=reduceMotion.matches, C=themeColors();
  let data=null, gain=1;
  if(!still){ if(analyser&&sp){ analyser.getByteFrequencyData(freq); data=freq; }                             // his voice
    else if(micAnalyser&&li){ micAnalyser.getByteFrequencyData(micFreq); data=micFreq; gain=1.5; } }        // yours
  const col=loadState==='critical'?C.red:sp?(inClaude()?C.purple:C.core):li?C.listen:C.core;
  const busyNow=(!!data||th)&&!still, rest=!busyNow&&!still&&!asleepPage&&!standby;
  const t=performance.now()/1000, breath=rest?Math.round((0.5+0.5*Math.sin(t*1.6))*10)/10:0.5;   // at rest: eleven steps of one breath, repainted only when the step changes
  const idleKey=busyNow?'':[col,sp,li,th,w,h,cv.width,still,C.coreGlow,breath].join('|');
  if(idleKey&&idleKey===draw._k){ if(rest && !vizIdleT) vizIdleT=setTimeout(()=>{ vizIdleT=0; vizKick(); },100); return; }
  draw._k=idleKey; ctx.clearRect(0,0,w,h);
  const y0=Math.round(h/2)+.5, room=h*0.46, N=Math.max(72,Math.floor(w/5)), glow=C.coreGlow;
  ctx.lineJoin='round'; ctx.lineCap='round'; ctx.shadowBlur=0;
  const fade=a=>{ const g=ctx.createLinearGradient(0,0,w,0); g.addColorStop(0,withAlpha(col,0)); g.addColorStop(.05,withAlpha(col,a)); g.addColorStop(.95,withAlpha(col,a)); g.addColorStop(1,withAlpha(col,0)); return g; };
  const flat=(lw,a)=>{ ctx.strokeStyle=fade(a); ctx.lineWidth=lw; ctx.beginPath(); ctx.moveTo(0,y0); ctx.lineTo(w,y0); ctx.stroke(); };
  if(!busyNow){                                                   // flat: a calm line at rest, held still otherwise
    const on=sp||li||th, b=breath;                                  // one breath about every four seconds
    if(glow) flat(6, on?.14:.06+.06*b);                             // dark mode: one wide faint stroke as the glow (a shadow blur cost a core's percent at rest)
    flat(on?2:1.25, on?1:.55+.25*b);
    if(rest && !vizIdleT) vizIdleT=setTimeout(()=>{ vizIdleT=0; vizKick(); },100);            // 10 frames a second at most, and none while hidden
    return; }
  const ys=new Float32Array(N+1);
  for(let i=0;i<=N;i++){ const f=i/N, c=Math.abs(f-0.5)*2; let v;          // c: 0 in the middle, 1 at the edges
    if(data){ v=Math.min(1,data[Math.floor(c*c*data.length*0.5)]/255*gain)*(1-c*0.6); v*=v*1.15; }
    else { const p=(t*0.5)%1.3-0.15; v=0.5*Math.exp(-Math.pow((f-p)/0.05,2)); }                    // thinking: the travelling pulse
    ys[i]=Math.min(1,v); }
  const path=k=>{ ctx.beginPath(); for(let i=0;i<=N;i++){ const x=i/N*w, y=y0-ys[i]*room*k; i?ctx.lineTo(x,y):ctx.moveTo(x,y); } };
  if(data){                                                       // a fuller waveform while he listens or speaks: a wash about the centre, a reflection, an echo
    path(1); for(let i=N;i>=0;i--) ctx.lineTo(i/N*w, y0+ys[i]*room*.6); ctx.closePath();
    const wash=ctx.createLinearGradient(0,y0-room,0,y0+room*.6); wash.addColorStop(0,withAlpha(col,glow?.3:.2)); wash.addColorStop(.62,withAlpha(col,glow?.12:.08)); wash.addColorStop(1,withAlpha(col,0));
    ctx.fillStyle=wash; ctx.fill();
    path(-.6); ctx.strokeStyle=withAlpha(col,.35); ctx.lineWidth=1.25; ctx.stroke();       // the reflection below the centre
    path(.5); ctx.strokeStyle=withAlpha(col,.45); ctx.lineWidth=1.25; ctx.stroke(); }      // the echo at half height
  else { flat(1.25,.4); path(-.4); ctx.strokeStyle=withAlpha(col,.3); ctx.lineWidth=1.25; ctx.stroke(); }   // thinking: the line stays, the pulse rides on it
  path(1);
  if(glow){ ctx.shadowColor=withAlpha(col,.85); ctx.shadowBlur=6; }       // dark mode only: a soft glow on the trace
  ctx.strokeStyle=col; ctx.lineWidth=2; ctx.stroke(); ctx.shadowBlur=0;
  vizRaf=requestAnimationFrame(draw); }                                       // still moving: the next frame
$('machineMore').onclick=()=>{ const c=$('machineCard'); c.classList.toggle('open'); $('machineMore').textContent=c.classList.contains('open')?'Less':'Details'; drawSpark(); };
sizeCanvas();

// ---------- quick prompts, input ----------
const CHIPS=["Brief me","Does anything need me right now?","How is the machine holding up?","Think through an idea with me"];
function renderChips(){ const h=$('chips'); h.innerHTML=''; CHIPS.forEach(c=>{ const b=document.createElement('span'); b.className='chip'; b.textContent=c; b.onclick=()=>send(c); h.appendChild(b); });
  h.style.display='none'; }      // ux8: no suggested phrasings; he is never shown what to say
function hideChips(){ $('chips').style.display='none'; }
function autoGrow(){ const t=$('in'); t.style.height='auto'; t.style.height=Math.min(160,Math.max(32,t.scrollHeight))+'px'; }
function exportChat(){ if(!history.length){ notify('Nothing to export yet.','info'); return; }
  const md='# Conversation with '+CFG.name+'\n\n'+history.map(m=>`**${m.role==='user'?'You':CFG.name}** (${m.t?new Date(m.t).toLocaleString():''})\n\n${m.content}\n`).join('\n---\n\n');
  const a=document.createElement('a'); a.href=URL.createObjectURL(new Blob([md],{type:'text/markdown'})); a.download='luke-conversation-'+new Date().toISOString().slice(0,10)+'.md'; a.click(); URL.revokeObjectURL(a.href); }

