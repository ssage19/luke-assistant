import sys as _retired; _retired.exit("Retired 2026-12-16: Luke's page is built from interface\\ui\\src by interface\\ui\\build_page.py. This patch script is kept as history only.")  # noqa: E702
# Second page patch, from what the browser tests showed:
#  - a sentence cut in two by a pause: the second half often BEGINS before the first half's turn has started (the pause
#    is only just longer than the wait), so it is not a barge-in and was dropped for want of his name. It is now joined.
#  - the recogniser wrote "Wuk" for "Luke" at the start of a long sentence (stock voice, with the old and the new lead-in).
import io, sys

P = r"D:\LUKE\interface\ui\index.html"
s = io.open(P, encoding="utf-8", newline="").read()
R = []


def rep(old, new, count=1):
    R.append((old, new, count))


rep(r"""const WAKE=['luke','look','luc','lukes','lucas','lube','duke','dook','kook','looke'];""",
    r"""const WAKE=['luke','look','luc','lukes','lucas','lube','duke','dook','kook','looke','wuk','luk'];""")

rep(r"""      vad.barge=speaking||ttsBusy||busy; vad.talk=Date.now()<talkUntil;""",
    r"""      vad.barge=speaking||ttsBusy||busy; vad.talk=Date.now()<talkUntil; vad.t0=Date.now();""")

rep(r"""const utt=vad.utt, voiced=vad.voiced, barge=vad.barge, talk=!!vad.talk||Date.now()<talkUntil; vad.utt=null;""",
    r"""const utt=vad.utt, voiced=vad.voiced, barge=vad.barge, talk=!!vad.talk||Date.now()<talkUntil, began=vad.t0||0; vad.utt=null;""")

rep(r"""sttQueue=sttQueue.then(()=>transcribeUtterance(utt,barge,voiced,talk)).catch(()=>{});""",
    r"""sttQueue=sttQueue.then(()=>transcribeUtterance(utt,barge,voiced,talk,began)).catch(()=>{});""")

rep(r"""async function transcribeUtterance(utt, barge, voicedBlocks, talk){
  if(!micActive && !talk){ if(barge) ttsRelease(); return; }
  if(talk && talkUntil) talkUntil=1;                         // the talk key's window took its one sentence
  const open=barge || armed || talk || Date.now()<followUntil;     // no name needed: you interrupted him, or you are answering him""",
    r"""async function transcribeUtterance(utt, barge, voicedBlocks, talk, began){
  if(!micActive && !talk){ if(barge) ttsRelease(); return; }
  if(talk && talkUntil) talkUntil=1;                         // the talk key's window took its one sentence
  // You paused in mid-sentence, the first half was sent, and you had already carried on before he began on it: this is
  // the rest of that request (it began too early to count as talking over him). handleHeard joins the two.
  const carried=!barge && !!began && !!lastTurn && !!lastTurn.voice && began<=lastTurn.t && (busy||speaking||ttsBusy) && Date.now()-lastTurn.t<((speaking||ttsBusy)?7000:12000);
  const open=barge || armed || talk || Date.now()<followUntil || carried;     // no name needed: you interrupted him, or you are answering him""")

rep(r"""    if(open || startsWithWake(text)) handleHeard(text, open);
    else {""",
    r"""    if(open || startsWithWake(text)) handleHeard(text, open, carried && afterName(text,true)!==null);
    else {""")

bad = [(o[:70], s.count(o)) for o, n, c in R if s.count(o) != c]
if bad:
    print("NOT APPLIED; these did not match exactly once:")
    for b in bad:
        print("  ", b)
    sys.exit(1)
for o, n, c in R:
    s = s.replace(o, n)
io.open(P, "w", encoding="utf-8", newline="").write(s)
print("applied", len(R), "replacements;", len(s), "characters")
