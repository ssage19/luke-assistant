"""Add Settings > Phones and the phone conversation hooks to ui/index.html. Built from the backup each time:
    python patch_page.py            -> writes out/index.html (check it with node --check on the extracted script)
    python patch_page.py install    -> also copies it over interface/ui/index.html
"""
import sys as _retired; _retired.exit("Retired 2026-12-16: Luke's page is built from interface\\ui\\src by interface\\ui\\build_page.py. This patch script is kept as history only.")  # noqa: E702
import re
import shutil
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
SRC = HERE / "backups" / "index.html.before-phone"
DST = Path(r"D:\LUKE\interface\ui\index.html")
OUT = HERE / "out" / "index.html"
raw = SRC.read_bytes().decode("utf-8")
crlf = "\r\n" in raw
s = raw.replace("\r\n", "\n")


def rep(old, new):
    global s
    assert s.count(old) == 1, (old[:80], s.count(old))
    s = s.replace(old, new)


# 1. Settings row, after "Tune to my voice"
rep("""<div class="tunedef" id="tuneDef" style="display:none">undo the voice check’s settings</div></div>
""", """<div class="tunedef" id="tuneDef" style="display:none">undo the voice check’s settings</div></div>
  <div class="set" id="phoneSet"><label>Phones <span class="prev" id="phonePair" role="button" tabindex="0">▶ PAIR A PHONE</span></label><div id="phoneCode" class="phcode" style="display:none"></div><div class="rangeends"><span id="phoneState">…</span></div><div id="phoneList"></div><select id="s-phonepush"><option value="full">Notifications show the line (passes through Google)</option><option value="ping">Notifications show no text (the phone fetches it)</option></select><div class="rangeends"><span id="phonePushNote"></span></div></div>
""")
# 2. Styles
rep("</style>", """#phoneSet .phcode{margin:var(--s2) 0; padding:var(--s2) var(--s3); border:1px solid var(--glow)}
#phoneSet .phdigits{font-family:'IBM Plex Mono',monospace; font-size:34px; letter-spacing:.18em; color:var(--glow); line-height:1.2}
#phoneSet .phdone{color:var(--glow); font-size:var(--t-label)}
#phoneSet .phrow{display:flex; gap:var(--s3); align-items:baseline; margin-top:var(--s2); font-size:var(--t-label)}
#phoneSet .phname{color:var(--ink-1, #fff)} #phoneSet .phmeta{color:var(--ink-2); font-size:var(--t-micro); flex:1}
#phoneSet .phrm{margin:0} #phoneSet select{margin-top:var(--s2); width:100%}
.msg.fromphone .meta{opacity:.75}
</style>""")
# 3. A reply built from a file or a project look is marked, so its text never goes to the phone
rep("resolveAlert('reply'); history.push({role:'assistant',content:acc,t:Date.now()}); saveHistory();",
    "resolveAlert('reply'); history.push({role:'assistant',content:acc,t:Date.now(), ...((readName||lookName)?{fx:1}:{})}); saveHistory();")
# 4. Hooks: every saved line is offered to the phone feed; settings reach the server; /stats carries the phone's seq
rep("localStorage.setItem(HIST_KEY,JSON.stringify(h)); }catch(e){} }",
    "localStorage.setItem(HIST_KEY,JSON.stringify(h)); }catch(e){} try{ phoneLines(); }catch(e){} }")
rep("function saveSettings(){ try{localStorage.setItem('luke.settings',JSON.stringify(S))}catch(e){} }",
    "function saveSettings(){ try{localStorage.setItem('luke.settings',JSON.stringify(S))}catch(e){} try{ phonePrefs(); }catch(e){} }")
rep("try{ termSeen(s.term); }catch(e){ console.warn('LUKE sessions:',e); }",
    "try{ termSeen(s.term); }catch(e){ console.warn('LUKE sessions:',e); }\n    try{ phoneSeen(s.phone); }catch(e){ console.warn('LUKE phone:',e); }")
# 5. The block, and its start
block = (HERE / "page_block_phone.js").read_text(encoding="utf-8")
rep("\ntermInit();\nitemsInit();\nboot();\n</script>", block + "\ntermInit();\nitemsInit();\ntry{ phoneInit(); }catch(e){ console.warn('LUKE phone:',e); }\nboot();\n</script>")

out = s.replace("\n", "\r\n") if crlf else s
OUT.parent.mkdir(exist_ok=True)
OUT.write_bytes(out.encode("utf-8"))
m = re.findall(r"<script>(.*?)</script>", s, re.S)
(HERE / "out" / "page_script.js").write_text(max(m, key=len), encoding="utf-8")
print("built", OUT, len(out))
if len(sys.argv) > 1 and sys.argv[1] == "install":
    shutil.copyfile(OUT, DST)
    print("installed")
