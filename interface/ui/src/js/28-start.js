// ---------- start ----------
function itemsInit(){ a11yInit(); popInit(); if(termOn()) presetsLoad().then(fillRowPreset);
  addEventListener('keydown',e=>{ if(!(e.ctrlKey||e.metaKey)||e.altKey||(e.key||'').toLowerCase()!=='k') return;
    // Ctrl+K opens this everywhere, a session's terminal included (there it would only have cut the rest of its input line)
    e.preventDefault(); e.stopPropagation(); PAL.open?palClose():palOpen(); },true);
  setInterval(()=>{ if(PAL.open&&!PAL.form&&!$('palIn').value) palRender(); },5000); }

