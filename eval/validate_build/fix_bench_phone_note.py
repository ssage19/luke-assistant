"""2026-12-21: bench.py's copy of PHONE_NOTE is read from luke_phone_chat.py itself (it had drifted once already)."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
from fixlib import sub  # noqa: E402

ROOT = Path(__file__).resolve().parents[2]
sub(str(ROOT / "eval" / "brain_build" / "bench.py"), [
    ('''# a turn from the phone (luke_phone_chat.PHONE_NOTE as of 1.3)
PHONE_NOTE = ("[THIS TURN COMES FROM THE USER'S PHONE, not the PC.] From the phone you cannot read files or look inside "
              "project folders, so there is no FILE CONTENTS or PROJECT FILES here; go, sleep, voice, clear, carry_on and length "
              "do nothing from the phone. Everything else works as on the PC: tell, answer, open, start, interrupt, end, away, "
              "remember, forget and alias are carried out at once.")''',
     '''# a turn from the phone: luke_phone_chat.PHONE_NOTE, read from its source (importing it would load the phone server)
def _phone_note():
    import ast
    src = (Path(__file__).resolve().parents[2] / "interface" / "luke_phone_chat.py").read_text(encoding="utf-8")
    for node in ast.parse(src).body:
        if isinstance(node, ast.Assign) and any(getattr(t, "id", "") == "PHONE_NOTE" for t in node.targets):
            return ast.literal_eval(node.value)
    raise RuntimeError("PHONE_NOTE not found in luke_phone_chat.py")


PHONE_NOTE = _phone_note()'''),
])
print("applied")
