// ---------- long replies fold once they are no longer the newest (2026-12-18, the user's request) ----------
// Luke's newest reply is always shown whole. An older one longer than about eight lines is cut to its first lines with a
// fade and "Show all"; once opened it stays open. Judged by the text, not by measuring, so replies inside the hidden
// "Show earlier" block are folded too.
const REPLY_FOLD={chars:520, lines:8};
function replyLong(el){ const t=String(el.dataset.raw||(el.querySelector('.body')||{}).textContent||''); return t.length>REPLY_FOLD.chars || t.split('\n').length>REPLY_FOLD.lines; }
function foldReplies(){ const all=[...document.querySelectorAll('#log .msg.assistant')], newest=all[all.length-1];
  all.forEach(el=>{ if(el===newest){ setReplyFold(el,false,true); return; }
    if(el.dataset.opened==='1' || !replyLong(el)) return;
    setReplyFold(el,true); }); }
function setReplyFold(el,folded,newest){ let b=el.querySelector(':scope > .rfold');
  if(newest && !el.classList.contains('clamped')){ if(b) b.remove(); return; }
  el.classList.toggle('clamped',folded);
  if(!b){ b=document.createElement('button'); b.type='button'; b.className='rfold';
    b.onclick=()=>{ const open=el.classList.contains('clamped'); el.dataset.opened=open?'1':''; growRows([el.querySelector('.body')||el], ()=>setReplyFold(el,!open)); };
    el.appendChild(b); }
  b.textContent=folded?'Show all':'Show less'; b.setAttribute('aria-expanded',folded?'false':'true'); }
