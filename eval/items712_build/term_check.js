
// One session of Luke's in a window of its own (POP OUT in his session pane). Same key, same WebSocket, same rules.
const id=(new URLSearchParams(location.search).get('id')||'').replace(/[^0-9a-f]/g,'').slice(0,12);
const theme={background:'#070b10', foreground:'#d9e6ee', cursor:'#45e0f5', cursorAccent:'#05080c', selectionBackground:'rgba(69,224,245,.30)',
  black:'#0d1520', red:'#ff5c6c', green:'#4fd69c', yellow:'#ffb347', blue:'#5aa2ff', magenta:'#b9a6ff', cyan:'#45e0f5', white:'#c9d6de',
  brightBlack:'#587a96', brightRed:'#ff8590', brightGreen:'#7ee8b8', brightYellow:'#ffc977', brightBlue:'#8cbfff', brightMagenta:'#d3c7ff', brightCyan:'#8af0ff', brightWhite:'#f1f7fa'};
const xt=new Terminal({fontFamily:"'IBM Plex Mono', Consolas, monospace", fontSize:13, lineHeight:1.12, scrollback:4000, theme, windowsPty:{backend:'conpty', buildNumber:26200}, smoothScrollDuration:0});
const fit=new FitAddon.FitAddon(); xt.loadAddon(fit); xt.open(document.getElementById('t')); fit.fit();
xt.attachCustomKeyEventHandler(e=>{ if(e.type==='keydown'&&e.ctrlKey&&!e.shiftKey&&(e.key==='c'||e.key==='C')&&xt.hasSelection()){ navigator.clipboard.writeText(xt.getSelection()).catch(()=>{}); xt.clearSelection(); return false; } return true; });
let key='', ws=null, retry=0;
const st=t=>{ document.getElementById('st').textContent=t; };
async function getKey(){ try{ key=(await (await fetch('/term/key',{cache:'no-store'})).json()).key||''; }catch(_){ key=''; } }
let folder='';
async function info(){ try{ const d=await (await fetch('/term/state',{headers:{'X-Luke-Key':key}, cache:'no-store'})).json(); const r=(d.sessions||[]).find(x=>x.id===id);
  if(r){ document.getElementById('nm').textContent=r.name; document.getElementById('fd').textContent=r.folder; document.title='LUKE · '+r.name; folder=r.folder; } return r; }catch(_){ return null; } }
// Luke's window knows this one is out here (it says so every two seconds), and where it sits on which screen, so a
// reload of Luke's window keeps it out here and the next pop-out of this project opens in the same place.
let bc=null; try{ bc=new BroadcastChannel('luke-term-pop'); }catch(_){}
const here=()=>{ if(bc&&id) bc.postMessage({t:'here', id}); };
const norm=f=>String(f||'').toLowerCase().replace(/\//g,'\\').replace(/\\+$/,'');      // as normPath() in Luke's page
let geoK='';
function saveGeo(){ if(!id) return; const g={x:screenX, y:screenY, w:outerWidth, h:outerHeight}; const k=JSON.stringify(g); if(k===geoK) return; geoK=k;
  try{ const all=JSON.parse(localStorage.getItem('luke.popGeo')||'{}')||{}; all.byId=all.byId||{}; all.byFolder=all.byFolder||{};
    all.byId[id]=g; if(folder) all.byFolder[norm(folder)]=g; const ids=Object.keys(all.byId); if(ids.length>30) delete all.byId[ids[0]];
    localStorage.setItem('luke.popGeo',JSON.stringify(all)); }catch(_){} }
function dock(){ saveGeo(); if(bc) bc.postMessage({t:'dock-me', id}); window.close(); }
if(bc) bc.onmessage=e=>{ const m=e.data||{}; if(m.t==='who') here(); else if(m.id===id&&m.t==='dock'){ saveGeo(); window.close(); } else if(m.id===id&&m.t==='raise'){ try{ window.focus(); }catch(_){} } };
document.getElementById('dock').onclick=dock;
document.getElementById('dock').onkeydown=e=>{ if(e.key==='Enter'||e.key===' '){ e.preventDefault(); dock(); } };
addEventListener('beforeunload',()=>{ saveGeo(); if(bc) bc.postMessage({t:'gone', id}); });
setInterval(()=>{ here(); saveGeo(); },2000); here();
async function connect(){ if(!key) await getKey(); const r=await info(); if(!r||!r.alive){ st('ENDED'); return; }
  ws=new WebSocket(`ws://${location.host}/term/ws`);
  ws.onopen=()=>{ ws.send(JSON.stringify({k:key, id, cols:xt.cols, rows:xt.rows})); st('LIVE'); };
  ws.onmessage=e=>{ let m; try{ m=JSON.parse(e.data); }catch(_){ return; }
    if(m.t==='o') xt.write(m.d); else if(m.t==='snap'){ retry=0; xt.reset(); xt.write(m.d||'',()=>fit.fit()); } else if(m.t==='x'){ st('ENDED'); } else if(m.t==='err'&&m.error==='key') key=''; };
  ws.onclose=()=>{ ws=null; st('RECONNECTING'); retry=Math.min(retry+1,6); setTimeout(connect, 400*Math.pow(2,retry-1)); }; }
xt.onData(d=>{ if(ws&&ws.readyState===1) ws.send(JSON.stringify({t:'i',d})); });
xt.onResize(s=>{ if(ws&&ws.readyState===1) ws.send(JSON.stringify({t:'r',c:s.cols,r:s.rows})); });
let rt=null; addEventListener('resize',()=>{ clearTimeout(rt); rt=setTimeout(()=>{ try{ fit.fit(); }catch(_){} },80); });
if(id) connect(); else st('NO SESSION');
xt.focus();
