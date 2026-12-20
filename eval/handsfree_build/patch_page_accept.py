"""Acceptance check of hands-free sessions (2026-12-14): three small page fixes. Applied by build_page.sh after
patch_page_review.py, to the copy.

1. A message kept after a failed open (queuedTell) was offered a second time ("X is linked. To X: ... Send it?")
   four seconds after the same message had been delivered through a new request ("try again"). Seen for real.
   Once a message has gone, a kept copy of the same words for the same project is let go.
2. A tell the model wrote opened a window at once when the user had merely NAMED the project in a question
   ("how is Heron Yard doing?"). Seen for real. A window is now opened without a question only when the user's own
   words also ask for something to be passed on or opened (TELL_WORDS, OPEN_WORDS); otherwise he asks "X isn't
   linked to me. Open it and send ...?" and nothing is opened until the yes.
3. The record line "X has been working since it took that message" was written whenever the session's transcript
   moved after the send, also for a session that answered in two seconds and stopped. It now says what was seen.
"""
import sys
sys.path.insert(0, r"D:\LUKE\eval\handsfree_build")
from patchlib import Patch

F = Patch(sys.argv[1], "function dropKept")
rep = F.rep

# 1
rep("""function holdTell(st){ const text=st?""",
    """// A kept message that has gone after all (you asked again and it was delivered) is not offered a second time.
function dropKept(name, text){ const q=queuedTell; if(!q) return; const a=squash(q.text), b=squash(text||'');
  if(squash(q.name)===squash(name||'') && a && b && (a===b || a.includes(b) || b.includes(a))) queuedTell=null; }
function holdTell(st){ const text=st?""")
rep("""  const ok=!!(d&&d.ok); let line=ok?`Sent to ${d.name}.`:""",
    """  const ok=!!(d&&d.ok); if(ok) dropKept(d.name||ps.name, ps.text); let line=ok?`Sent to ${d.name}.`:""")

#    ... and a new request that carries the same words takes over from the kept copy at once (if this window fails
#    too, holdTell keeps it again), so the kept copy cannot be offered in the moment between the link and the send.
rep("""  st.msg=o.msg||''; st.confirmed=!o.ask; st.straight=!o.ask; st.saidAt=Date.now(); saveOpening();
  const line=d.mode==='fork'?""",
    """  st.msg=o.msg||''; st.confirmed=!o.ask; st.straight=!o.ask; st.saidAt=Date.now(); saveOpening();
  if(st.msg) dropKept(d.name, st.msg);
  const line=d.mode==='fork'?""")

# 2
rep("""const OPEN_WORDS=/""",
    """// Your own words ask for something to be passed on. Naming a project while asking about it is not that.
const TELL_WORDS=/\\b(?:tell|ask|answer|reply|respond|send|resend|message|pass|relay|forward|again|retry|let\\s+(?!me\\b|us\\b)(?:\\S+\\s+){1,4}know)\\b/i;
const OPEN_WORDS=/""")
rep("""{confirm:!namedIt, fresh:wantsNew}))) localReply('',`I couldn’t find a project called""",
    """{confirm:!namedIt||!(TELL_WORDS.test(said||'')||OPEN_WORDS.test(said||'')), fresh:wantsNew}))) localReply('',`I couldn’t find a project called""")

# 3
rep("""logFact(`${name} has been working since it took that message.`);""",
    """logFact(`${name} reacted after it took that message: its conversation has moved on since.`);""")
# 4. "Luke, what time is it?" was answered "I can't tell the time from here" (seen for real, twice): the live
#    context carried the machine's readings but not its clock. One line, read from this PC when the question is sent.
rep("""  let c='[LIVE SYSTEM CONTEXT — read from this machine just now. Real data you can see and discuss.]\\n';""",
    """  let c='[LIVE SYSTEM CONTEXT — read from this machine just now. Real data you can see and discuss.]\\n';
  { const now=new Date(); c+=`Now: ${now.toLocaleDateString([], {weekday:'long',day:'numeric',month:'long',year:'numeric'})}, ${hm(now)} by this PC’s clock.\\n`; }""")
F.save()
