import sys
from pathlib import Path
s = Path(r"D:\LUKE\interface\ui\index.html").read_text(encoding="utf-8")
a = s.index("<script>") + 8
b = s.rindex("</script>")
Path(r"D:\LUKE\eval\feature_build\page_script.js").write_text(s[a:b], encoding="utf-8")
print(len(s[a:b]))
