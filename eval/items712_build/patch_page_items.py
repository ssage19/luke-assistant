"""Patch ui/index.html for items 7-12 (palette, presets, activity, diffs, usage, pop-out) and the keyboard pass.
Always applied to the backup taken before this build (backups/index.html.before-items712), so it can be re-run while
iterating:  python patch_page_items.py [install]"""
import sys as _retired; _retired.exit("Retired 2026-12-16: Luke's page is built from interface\\ui\\src by interface\\ui\\build_page.py. This patch script is kept as history only.")  # noqa: E702
import re
import shutil
import subprocess
import sys
from pathlib import Path

B = Path(r"D:\LUKE\eval\items712_build")
SRC = B / "backups" / "index.html.before-items712"
OUT = B / "index.html.items712"
LIVE = Path(r"D:\LUKE\interface\ui\index.html")
s = SRC.read_text(encoding="utf-8")


def rep(old, new, count=1):
    global s
    n = s.count(old)
    if n != count:
        sys.exit(f"expected {count} of {old[:80]!r}, found {n}")
    s = s.replace(old, new)


css = (B / "page_items.css").read_text(encoding="utf-8")
js = (B / "page_block_items.js").read_text(encoding="utf-8")

# 1. styles, after the theme's
i = s.find("</style>")
s = s[:i] + css + s[i:]

# 2. the legacy line, worded for windows
rep("else localReply(yesText,`It goes the moment ${st.name} links.`);", "else localReply(yesText,`It goes as soon as ${st.name} is ready for it.`);")
rep("Both go the moment it links, the earlier one first.", "Both go as soon as it’s ready, the earlier one first.")
rep("It goes the moment it links.`", "It goes as soon as it’s ready.`")

# 3. keys in Settings
rep("<b>/</b> write to him · ", "<b>/</b> write to him · <b>Ctrl+K</b> everything he can do · ")

# 4. the board row: a panel (activity · changes · preset) when it is open; clicks inside it stay inside it
rep("function toggleRow(id){ boardOpen=(boardOpen===id)?'':id; boardRows.forEach((el,k)=>el.classList.toggle('open',k===boardOpen)); }",
    "function toggleRow(id){ boardOpen=(boardOpen===id)?'':id; boardRows.forEach((el,k)=>el.classList.toggle('open',k===boardOpen)); try{ rowExt(id); }catch(e){ console.warn('LUKE row panel:',e); } }   // i712")
rep("  el.onclick=e=>{ const b=e.target.closest('.pbtn');",
    "  el.onclick=e=>{ if(e.target.closest('.pext')) return; const b=e.target.closest('.pbtn');")
rep("try{ termAlerts(); }catch(e){} }", "try{ termAlerts(); }catch(e){} try{ fillRowPreset(); usageCheck(); }catch(e){} }")

# 5. voice: what happened today, pop out, bring back (after the session commands)
rep("if(await termVoice(text, tidy)) return true;",
    "if(await termVoice(text, tidy)) return true;\n  if(await itemsVoice(text, tidy)) return true;                  // i712: what happened today in X, pop X out, bring X back")

# 6. the session pane: the changes tab, usage marks, pop-outs that are remembered
rep("TERM.rows.map(r=>r.id+termMark(r)+r.name).join('|')", "TERM.rows.map(r=>r.id+termMark(r)+r.name+(r.usage?r.usage.kind:'')).join('|')+diffKey()")
rep("b.className='ttab'+(r.id===TERM.active?' on':'')+' '+m;", "b.className='ttab'+(r.id===TERM.active&&!DIFF.show?' on':'')+' '+m+(r.alive&&r.usage?' limit':'');")
rep("b.setAttribute('aria-selected', r.id===TERM.active?'true':'false');",
    "b.setAttribute('aria-selected', r.id===TERM.active&&!DIFF.show?'true':'false'); if(r.alive&&r.usage) b.title+='\\nClaude Code says: '+r.usage.line; if(TERM.tabs.get(r.id)&&TERM.tabs.get(r.id).popped) b.title+='\\nIn its own window';")
rep("d.className='rtab '+m+(r.id===TERM.active?' on':'');", "d.className='rtab '+m+(r.id===TERM.active&&!DIFF.show?' on':'');")
rep("rail.appendChild(d); } }", "rail.appendChild(d); } diffTab(host); }")
rep("app.classList.toggle('withterm', TERM.tabs.size>0); app.classList.toggle('tfold', TERM.fold && TERM.tabs.size>0);",
    "app.classList.toggle('withterm', TERM.tabs.size>0||DIFF.open); app.classList.toggle('tfold', TERM.fold && (TERM.tabs.size>0||DIFF.open));")
rep("termTabs(); termCards(); termFoot(); termAlerts();", "termTabs(); termCards(); termFoot(); termAlerts(); try{ usageCheck(); }catch(e){}")
rep("$('app').classList.add('withterm'); termTabs(); termCards(); termFoot();", "$('app').classList.add('withterm'); termTabs(); termCards(); termFoot(); try{ usageStrip(); }catch(e){}")
rep("const prev=TERM.active; if(prev && prev!==id)", "if(DIFF.show&&(opt.focus||opt.voice)) diffShow(false,true);\n  const prev=TERM.active; if(prev && prev!==id)")
rep("TERM.tabs.set(r.id, tab); return tab; }", "TERM.tabs.set(r.id, tab); try{ popRestore(tab); }catch(_){} return tab; }")
rep("const k=[r.id,r.state,r.conv,r.alive,r.lost].join('|');", "const k=[r.id,r.state,r.conv,r.alive,r.lost,r.usage?r.usage.kind+r.usage.line:''].join('|');")
rep("  f.append(c,a,b);\n", "  f.append(c,a,b); if(r.alive&&r.usage){ const u=document.createElement('span'); u.className='tfu'; u.textContent=r.usage.kind==='hit'?'USAGE LIMIT':'NEAR THE LIMIT'; u.title='Claude Code says: '+r.usage.line; f.insertBefore(u,a); }\n")
rep(":`${d.name} is open here, on a new conversation.`);", ":`${d.name} is open here, on a new conversation.`+(d.preset?` Its preset: ${d.preset.replace(/ · /g,', ')}.`:''));")
# the pop-out functions are replaced by the remembered ones in the block below
m = re.search(r"function termPop\(\)\{.*?\n(?=function termSplitInit\()", s, re.S)
if not m:
    sys.exit("termPop/termUnpop not found")
s = s[:m.start()] + s[m.end():]
rep("$('termPop').onclick=termPop;", "$('termPop').onclick=()=>termPop();")

# 7. the module, before boot(), after the sessions module
js_start = "\ntermInit();"
i = s.find(js_start)
if i < 0 or s.count(js_start) != 1:
    sys.exit("termInit() not found once")
s = s[:i] + "\n" + js + js_start + "\nitemsInit();" + s[i + len(js_start):]      # declared before termInit() runs

OUT.write_text(s, encoding="utf-8")
mm = list(re.finditer(r"<script>(.*?)</script>", s, re.S))
main = max(mm, key=lambda x: len(x.group(1))).group(1)
(B / "page_check.js").write_text(main, encoding="utf-8")
r = subprocess.run(["node", "--check", str(B / "page_check.js")], capture_output=True, text=True)
print("node --check:", "ok" if r.returncode == 0 else r.stderr[:2000])
if r.returncode == 0 and "install" in sys.argv:
    shutil.copyfile(OUT, LIVE)
    print("installed", LIVE)
