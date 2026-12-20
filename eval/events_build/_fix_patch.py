from pathlib import Path
p = Path(r"D:\LUKE\eval\events_build\patch_server.py")
s = p.read_bytes().decode("utf-8")
a = s.index('assert s.count("')
b = s.index("if \"session_event\" in s:")
s = s[:a] + 'assert s.count("\\r\\n") == s.count("\\n")\ns = s.replace("\\r\\n", "\\n")\n' + s[b:]
a = s.index("P.write_bytes(")
b = s.index('print("patched"')
s = s[:a] + 'P.write_bytes(s.replace("\\n", "\\r\\n").encode("utf-8"))\n' + s[b:]
p.write_bytes(s.encode("utf-8"))
