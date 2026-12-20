"""Make the offline suites find Luke's code from wherever the repository is (CI checks it out elsewhere than D:\\LUKE).
    python portable_tests.py [--write]"""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
OLD = 'sys.path.insert(0, r"D:\\LUKE\\interface")'
NEW = ('IFACE = next(p for p in __import__("pathlib").Path(__file__).resolve().parents if (p / "interface" / "luke_server.py").exists()) / "interface"\n'
       'sys.path.insert(0, str(IFACE))')
FILES = ["eval/brain_build/t_brain_unit.py", "eval/sessions_build/tests/t_screen.py", "eval/phone_build/tests/t_phone_unit.py",
         "eval/phone_open_build/t_phone_open.py", "eval/takecharge_build/t_phone_allow.py", "eval/takecharge_build/t_remote.py",
         "eval/speech_build/apply/accept/t_stt_repair.py", "eval/handsfree_build/t_sessions.py", "eval/ux8_build/tests/t_classify.py",
         "eval/voice_build/t_tune.py", "eval/stt_names/common.py", "eval/brain_build/bench.py"]
for rel in FILES:
    f = ROOT / rel
    t = f.read_text(encoding="utf-8")
    n = t.count(OLD)
    print(f"{rel}: {n}")
    if n == 1 and "--write" in sys.argv:
        f.write_text(t.replace(OLD, NEW), encoding="utf-8", newline="")
