// ---------------------------------------------------------------- Page errors go to Luke's own log (2026-12-18)
// Loaded first, so even an error during start-up is seen. Each distinct error is sent once to /client_error on this
// PC (never anywhere else) and written to logs/luke-server.log, so a window that misbehaves can be diagnosed without
// its developer tools. At most 20 a page load.
(function(){ const seen=new Set(); let n=0;
  function send(kind, msg, src, line, col, stack){ try{
    const key=kind+'|'+msg+'|'+src+'|'+line; if(seen.has(key)||n>=20) return; seen.add(key); n++;
    fetch('/client_error',{method:'POST',headers:{'Content-Type':'application/json'},keepalive:true,
      body:JSON.stringify({kind, msg:String(msg||'').slice(0,400), src:String(src||'').slice(-80), line:line|0, col:col|0, stack:String(stack||'').slice(0,1200)})}).catch(()=>{});
  }catch(_){} }
  window.addEventListener('error', e=>send('error', e.message, e.filename, e.lineno, e.colno, e.error&&e.error.stack));
  window.addEventListener('unhandledrejection', e=>{ const r=e.reason||{}; send('promise', r.message||String(r), '', 0, 0, r.stack); });
})();
