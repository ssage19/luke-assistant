"""The phone uses the shared brain (luke_brain.context / act), 2026-12-16. Applied to interface\\luke_phone.py in place;
the original is eval\\takecharge_build\\backups\\luke_phone.py.before-brain."""
from pathlib import Path

p = Path(r"D:\LUKE\interface\luke_phone.py")
raw = p.read_bytes().decode("utf-8")
crlf = "\r\n" in raw
s = raw.replace("\r\n", "\n")


def rep(a, b, n=1):
    global s
    assert s.count(a) == n, (a[:70], s.count(a))
    s = s.replace(a, b)


# 1. a short phone note: the rest is the shared prompt and context
start = s.index('PHONE_NOTE = ("[THIS TURN COMES FROM THE USER\'S PHONE, not the PC.]')
end = s.index('\n\n\ndef _persona(claude):')
s = s[:start] + '''PHONE_NOTE = ("[THIS TURN COMES FROM THE USER'S PHONE, not the PC.] From the phone you cannot read files or look inside "
              "project folders, so there is no FILE CONTENTS or PROJECT FILES here; go, sleep, voice, clear, carry_on and length "
              "do nothing from the phone. Everything else works as on the PC: tell, answer, open, start, interrupt, end, away, "
              "remember, forget and alias are carried out at once.")''' + s[end:]

# 2. the shared picture of the work, plus what only the phone knows (the project this conversation is about)
rep('''        ctx = _context(text, did) + "\\n" + PHONE_NOTE''',
    '''        import luke_brain
        ctx = luke_brain.context("phone", text) + _about_block(text, did) + "\\n" + PHONE_NOTE''')

# 3. the same actions as the PC
rep('''        tell = next((a for a in acts if a["verb"] in ("tell", "answer", "reply") and len(a["args"]) >= 2), None)
        opn = next((a for a in acts if a["verb"] in OPEN_VERBS and a["args"]), None)
        stops = [a for a in acts if a["verb"] == "interrupt" and a["args"]]
        other = [a for a in acts if a["verb"] not in ("tell", "answer", "reply", "interrupt") + OPEN_VERBS]''',
    '''        tell = next((a for a in acts if a["verb"] in ("tell", "reply") and len(a["args"]) >= 2), None)
        opn = next((a for a in acts if a["verb"] in OPEN_VERBS and a["args"]), None)
        hands = [a for a in acts if a["verb"] in ("answer", "interrupt", "end", "away", "alias", "remember", "forget")]
        other = [a for a in acts if a["verb"] in ("sleep", "voice", "clear", "brief")]''')
rep('''        if stops:
            import luke_remote
            shown = luke_remote.interrupt_project(stops[0]["args"][0])
            acted = True
        if other:
            shown = (shown + "\\n" if shown else "") + "That has to be done at the PC."''',
    '''        for a in hands[:2]:                                   # carried out on this PC, exactly as for the page (luke_brain.act)
            if a["verb"] == "remember" and a["args"]:
                ok, line = bool(SRV.add_note(" | ".join(a["args"]))), "Noted."
            elif a["verb"] == "forget" and a["args"]:
                gone = SRV.forget_note(match=a["args"][0])[0]
                ok, line = bool(gone), ("Forgotten." if gone else "I had no note like that.")
            else:
                ok, line = luke_brain.act(a["verb"], a["args"], "phone", did)
            if line:
                shown = (shown + "\\n" if shown else "") + line
            acted = acted or ok
        if other:
            shown = (shown + "\\n" if shown else "") + "That one is done at the PC."''')
rep('''        log(f"{did} turn {tid}: {kind}, {len(text)} in, {len(shown)} out{', offer' if offer else ', acted' if acted else ''}"''',
    '''        luke_brain.log_turn({"origin": "phone", "said": text, "reply": shown, "actions": acts, "voice": bool(t.get("voice"))})
        log(f"{did} turn {tid}: {kind}, {len(text)} in, {len(shown)} out{', offer' if offer else ', acted' if acted else ''}"''')
p.write_bytes((s.replace("\n", "\r\n") if crlf else s).encode("utf-8"))
print("patched", p)
