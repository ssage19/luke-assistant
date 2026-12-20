"""Acceptance check, 2026-12-14: four small page fixes, each seen in the browser test (see "Acceptance check of the speech changes" in D:\LUKE\CLAUDE.md).
1. After a noise he carries on, but the line under the conversation kept saying "go ahead - I'm listening". It is put back.
2. His own voice coming back is cut off when he pauses, so its transcript often ends in half a word ("The f"). That half
   word counted as someone else's and stopped him. A cut-off last word now matches the word he was saying.
3. "I was still talking - go ahead" (a yes said over him) was written and overwritten within 40 ms; it now stays 6 s.
4. "Wook" (the recogniser's spelling of "Luke" from one stock voice) joins the accepted first words, beside "wuk".
"""
import sys as _retired; _retired.exit("Retired 2026-12-16: Luke's page is built from interface\\ui\\src by interface\\ui\\build_page.py. This patch script is kept as history only.")  # noqa: E702
import io
p = r"D:\LUKE\interface\ui\index.html"
s = io.open(p, encoding="utf-8", newline="").read()
n0 = len(s)


def rep(old, new, count=1):
    global s
    assert s.count(old) == count, (s.count(old), old[:70])
    s = s.replace(old, new)


# 1. the line under the conversation is restored when he carries on
rep("function ttsHold(){ if(ttsHeld) return; ttsHeld=true; try{ audioEl&&audioEl.pause(); }catch(_){} setState('LISTENING','on'); $('heard').textContent='● go ahead — I’m listening'; }",
    "function ttsHold(){ if(ttsHeld) return; ttsHeld=true; try{ audioEl&&audioEl.pause(); }catch(_){} setState('LISTENING','on'); heldLine=$('heard').textContent; $('heard').textContent='● go ahead — I’m listening'; }")
rep("  if(speaking && audioEl && audioEl.paused && audioEl.src){ audioEl.play().catch(()=>{}); setState('SPEAKING','on'); } updateMic(); }",
    "  if(speaking && audioEl && audioEl.paused && audioEl.src){ audioEl.play().catch(()=>{}); setState('SPEAKING','on');\n"
    "    if($('heard').textContent==='● go ahead — I’m listening') $('heard').textContent=heldLine; }          // he carries on: the line no longer says he is listening\n"
    "  updateMic(); }")

# 2. a cut-off last word
rep("function longestRun(W,E){ let best=0; for(let i=0;i<W.length;i++) for(let j=0;j<E.length;j++){ let k=0; while(i+k<W.length && j+k<E.length && W[i+k]===E[j+k]) k++; if(k>best) best=k; } return best; }",
    "// The last word heard may be cut off (his voice stops the moment he is paused, so the transcript ends in \"the f\" for \"the first\"):\n"
    "// after at least one whole word, a last word that is the beginning of his next word counts as that word.\n"
    "function longestRun(W,E){ let best=0; for(let i=0;i<W.length;i++) for(let j=0;j<E.length;j++){ let k=0; while(i+k<W.length && j+k<E.length && W[i+k]===E[j+k]) k++;\n"
    "    if(k>0 && i+k===W.length-1 && j+k<E.length && E[j+k].startsWith(W[i+k])) k++;\n"
    "    if(k>best) best=k; } return best; }")

# 3. the note after a yes said over him stays readable
rep("  if(!speaking && !ttsHeld) $('heard').textContent = on ? ((armed||Date.now()<followUntil)?'● Listening — go ahead':'Listening for “Luke”') : ''; }",
    "  if(!speaking && !ttsHeld) $('heard').textContent = on ? (Date.now()<noteUntil?heardNote:(armed||Date.now()<followUntil)?'● Listening — go ahead':'Listening for “Luke”') : ''; }")
# the new variables sit at the top of the script, so nothing can reach them before they exist
rep("let S=loadSettings();",
    "let heldLine='', heardNote='', noteUntil=0;     // the line under the conversation: what it said before he paused; a note that stays readable a few seconds\nlet S=loadSettings();")
rep("if(yes) $('heard').textContent='● I was still talking — go ahead'; else offerCarryOn(); return; }",
    "if(yes){ heardNote='● I was still talking — go ahead'; noteUntil=Date.now()+6000; setTimeout(updateMic,6100); $('heard').textContent=heardNote; } else offerCarryOn(); return; }")
rep("  if(!micActive && !talk){ if(barge) ttsRelease(); return; }\n  if(talk && talkUntil) talkUntil=1;",
    "  if(!micActive && !talk){ if(barge) ttsRelease(); return; }\n  noteUntil=0;\n  if(talk && talkUntil) talkUntil=1;") if "  if(!micActive && !talk){ if(barge) ttsRelease(); return; }\n  if(talk && talkUntil) talkUntil=1;" in s else rep(
    "  if(!micActive && !talk){ if(barge) ttsRelease(); return; }\r\n  if(talk && talkUntil) talkUntil=1;",
    "  if(!micActive && !talk){ if(barge) ttsRelease(); return; }\r\n  noteUntil=0;\r\n  if(talk && talkUntil) talkUntil=1;")

# 4. one more spelling of his name
rep("const WAKE=['luke','look','luc','lukes','lucas','lube','duke','dook','kook','looke','wuk','luk'];",
    "const WAKE=['luke','look','luc','lukes','lucas','lube','duke','dook','kook','looke','wuk','luk','wook'];")

if "\r\n" in s:
    s = s.replace("\r\n", "\n").replace("\n", "\r\n")
io.open(p, "w", encoding="utf-8", newline="").write(s)
print("patched", p, n0, "->", len(s))
