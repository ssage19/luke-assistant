"""2026-12-21 validation fix: the phone's "continue this on my PC" in words ([[do: handoff | project]])."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
from fixlib import sub  # noqa: E402

ROOT = Path(__file__).resolve().parents[2]
sub(str(ROOT / "interface" / "luke_phone_chat.py"), [
    ('''"do nothing from the phone. Everything else works as on the PC: tell, answer, open, start, interrupt, end, away, "
              "remember, forget and alias are carried out at once.")''',
     '''"do nothing from the phone. Everything else works as on the PC: tell, answer, open, start, interrupt, end, away, "
              "remember, forget and alias are carried out at once. When they want to carry on with a project's session at "
              "the PC (\\"continue this on my PC\\", \\"I'll pick it up at my desk\\"), write [[do: handoff | project]]: its "
              "session is put on the PC's screen for them. The project is the one this conversation is about when they "
              "do not name it.")'''),
    ('''        if other:
            shown = (shown + "\\n" if shown else "") + "That one is done at the PC."''',
     '''        ho = next((a for a in acts if a["verb"] == "handoff" and a["args"]), None)
        if ho and not cinfo.get("sources"):                  # 2026-12-21: "continue this on my PC" in words, as the button
            line = _handoff_words(did, rows, ho["args"][0])
            shown = (shown + "\\n" if shown else "") + line
            acted = acted or line.startswith("Done")
        if other:
            shown = (shown + "\\n" if shown else "") + "That one is done at the PC."'''),
    ('''def _about(p):''',
     '''def _handoff_words(did, rows, name):
    """The phone's Continue on PC button, asked for in words. -> the line to show."""
    hit = _find_rows(rows, name)
    if len(hit) != 1:
        return f"I couldn’t find one project called {name}."
    code, body = P.handoff_from_phone({"device_id": did}, {"to": "pc", "project_id": hit[0].get("id")})
    if code == 200:
        return f"Done. {hit[0].get('name')} is waiting for you on the PC."
    return (body or {}).get("message") or "That didn't reach the PC."


def _about(p):'''),
])
print("applied")
