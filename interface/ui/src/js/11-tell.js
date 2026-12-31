// ---------- passing your words to a Claude session ----------
// "Luke, tell Yarrow Panel to go ahead with option two." The model is not involved: the HUD takes the words after the
// session's name exactly as you said them, shows them back to you, and sends only when you say so.
const TELL_RE=/^(?:please\s+)?(?:tell|message|ask|answer|reply to|respond to|say to|send (?:a message |this |word )?to|send)\s+(.+)$/i;
// Sending is the one step that leaves this PC for a session, so only a plain confirmation counts: "ok never mind" or "yeah, what did it say" is not one.
const SEND_YES=/^(?=.*\b(?:yes|yeah|yep|yup|ok|okay|sure|send|go ahead|do it|confirm|confirmed|correct|that[’']?s right)\b)(?:(?:yes|yeah|yep|yup|ok(?:ay)?|sure thing|sure|please|send(?: it| that)?(?: now| on| over)?|go ahead|do it|confirm(?:ed)?|correct|that[’']?s right|luke|thanks|thank you)[\s,.!]*){1,4}$/i;
// A "no" in any of its forms, heard before any "yes"; what follows it is read by saysNo (25-ux8.js).
const CANCEL_FIRM=/\b(?:cancel|don[’']?t|do not|never ?mind|scrap|forget (?:it|that)|leave it|wait|hold on|hang on|stop)\b/i;
const ASK_OFF_RE=/^(?:please\s+)?(?:you\s+)?(?:(?:don[’']?t|do not|no need to|stop)\s+(?:need to\s+|have to\s+)?ask(?:ing)?(?:\s+me)?\b(?=.*\b(?:send|sending|sent|pass|passing|sessions?|messages?)\b)|(?:just\s+)?send\s+(?:them|things|messages|everything|my messages)\s+(?:straight(?:\s+away)?|right\s+away|directly|without\s+asking)|send\s+(?:\w+\s+)?without\s+(?:asking|(?:my\s+)?confirm\w*))[^?]{0,70}$/i;
const ASK_ON_RE=/^(?:please\s+)?(?:always\s+)?(?:ask|check with|confirm with)(?:\s+me)?\s+(?:before|first)\b(?=.*\b(?:send|sending|sent|pass|passing|sessions?|messages?)\b)[^?]{0,80}$/i;
const CANCEL_RE=/^[\s"“'(]*(?:(?:ok(?:ay)?|yeah|yep|yes|sure|oh|h?m+|um+|uh+|actually|well|sorry|please|luke|(?:al)?right|fine)[\s,.!…–—-]+)*(?<no>no(?!\s+(?:problem|worries|doubt|objections?)\b)|nope|nah|not (?:now|yet|today|tonight)|don[’']?t|do not|never ?mind|cancel|wait|hold on|hang on|stop|(?:leave|skip|drop|scrap|scratch|forget) (?:it|that|them|this|those))\b/i;
const NEG_RE=/\b(?:no|nope|not|don[’']?t|never ?mind|cancel|wait|stop|hold on|hang on|what|who|which|how)\b|\?\s*$/i;
const says=(re,t)=>re.test(t)&&!NEG_RE.test(t.replace(/\bwhy not\b/ig,''));
// After he has raised a project's question on his own: does this read as a reply to it?
const REPLY_RE=/^(?:yes|yeah|yep|yup|no|nope|ok(?:ay)?|sure|go ahead|go for it|go with|do it|do that|don[’']?t|do not|please do|proceed|approved?|confirm(?:ed)?|agreed|correct|right|fine|sounds good|that[’']?s (?:fine|right|correct|good)|option\s+\w+|number\s+\w+|the\s+(?:first|second|third|fourth|last|former|latter)\b|the\s+\w+\s+one\b|first|second|third|both|neither|either|use|pick|choose|(?:tell|answer|reply to|say to|message)\s+(?:it|them|that|the session|the project))\b/i;
let channels=[], pendingSend=null, tellHint=null;      // tellHint: the board row whose TELL… you pressed
let pendingPick=null;                                  // "which one?": answered by a button, or by saying which
let opening=null;                                      // the window he is opening right now: {tag, name, folder, mode, t, msg, confirmed, straight, more, done}
let pendingAskOff=null, lastSent=null;                 // his one offer to stop asking "Send it?"; the last message that went without that question
// HOW YOUR WORDS REACHED HIM THIS TURN. Decides whether a message may go to a session without "Send it?" when you
// have switched that question off: never when the recogniser's text was mended or corrected, never for words said
// over his own voice, and by voice only when you said his name with it (or held the talk key). send() keeps its own
// copy for the actions that follow the model's reply, so a later turn can never lend its record to an earlier one.
let turnInfo={voice:false, fixed:false, barge:false, named:true, t:0}, overHim=false, heardNamed=false, keyTurn=false;
const closeRows=()=>document.querySelectorAll('.askrow').forEach(r=>r.classList.add('done'));
const nap=ms=>new Promise(r=>setTimeout(r,ms));
const quote=m=>{ m=String(m); return m.length>220?m.slice(0,200).replace(/\s+\S*$/,'')+'…':m; };
const postJSON=async(url,body)=>(await fetch(url,{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify(body)})).json();
const cleanTurn=t=>!!t && Date.now()-t.t<120000 && !t.barge;      // his name, and mended words, are fine (2026-12-16)
const YES_LEAD=/^(?:(?:yes|yeah|yep|yup|ok(?:ay)?|sure|please|go ahead|do it|send it|send that)[\s,.!]*)+([\s\S]*)$/i;
const NOT_YES=/\b(?:no|not|don[’']?t|never|cancel|wait|hold|stop|instead|but|change|actually|rather|also|and)\b/i;
// Anything that begins like a yes: only to hold it back when it was said over his voice (transcribeUtterance). What is
// a yes to the question that is open is askAnswer (25-ux8.js).
const wideYes=(text, ps)=>sendYes(text, ps);
function sendYes(text, ps){ const t=String(text||'').trim(); if(SEND_YES.test(t)) return true;
  const m=t.match(YES_LEAD); if(m){ const rest=m[1].trim(); if(!rest) return true;
    return !NOT_YES.test(rest) && !/\?\s*$/.test(rest) && rest.split(/\s+/).filter(Boolean).length<=4; }
  return !!ps && squash(t).length>=4 && squash(t)===squash(ps.text||''); }
