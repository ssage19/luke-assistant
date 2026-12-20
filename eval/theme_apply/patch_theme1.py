p=r'D:\LUKE\eval\theme_apply\work\theme.css'; s=open(p,encoding='utf-8').read()
R=[
# graft 3: violet for Claude
(".seg div.cloud.on{background:var(--ink); box-shadow:inset 0 calc(-1 * var(--w-bar)) 0 var(--warn)}     /* ice, not cyan: these words are made away from this PC */",
 ".seg div.cloud.on{color:var(--on-cloud); background:var(--cloud)}     /* violet, not cyan: these words are made away from this PC */"),
# status plate: wait state + focus tag
(".status:has(.dot.on){--st:var(--glow)} .status:has(.dot.off){--st:var(--crit)}",
 ".status:has(.dot.on){--st:var(--glow)} .status:has(.dot.off){--st:var(--crit)} .status:has(.dot.wait){--st:var(--warn)}"),
(".dot.off{background:var(--crit); clip-path:var(--sh-cross); width:9px; height:9px}",
 ".dot.off{background:var(--crit); clip-path:var(--sh-cross); width:9px; height:9px}\n.dot.wait{background:var(--warn); clip-path:var(--sh-diamond); width:9px; height:9px}                       /* waiting on your yes: your move */\n.focustag{color:var(--glow); margin-left:-2px; overflow:hidden; text-overflow:ellipsis; max-width:24ch} .focustag[hidden]{display:none}"),
# graft 7: latest reply wash (C)
(".msg.assistant .body{border-left-color:var(--glow)}",
 ".msg.assistant .body{border-left-color:var(--glow); background:linear-gradient(90deg, rgba(69,224,245,.10), rgba(69,224,245,0) 40px)}      /* the latest reply holds the light */"),
(".log > .msg:not(:nth-last-child(-n+2)) .body{color:var(--ink-2); border-left-color:var(--line-2)}",
 ".log > .msg:not(:nth-last-child(-n+2)) .body{color:var(--ink-2); border-left-color:var(--line-2); background:none}"),
# defect 6: inline code moves as one box; only a code longer than the line wraps inside it
(".msg .body code{font:400 .8em var(--mono); background:var(--bg-2); padding:2px 6px; color:var(--glow); border:var(--w-hair) solid var(--line-2); -webkit-box-decoration-break:clone; box-decoration-break:clone}",
 ".msg .body code{display:inline-block; max-width:100%; font:400 .8em/1.45 var(--mono); background:var(--bg-2); padding:1px 6px; color:var(--glow); border:var(--w-hair) solid var(--line-2); white-space:pre-wrap; overflow-wrap:anywhere; vertical-align:baseline}"),
(".msg .body pre code{background:none; border:none; padding:0; color:var(--ink); font-size:1em}",
 ".msg .body pre code{display:inline; background:none; border:none; padding:0; color:var(--ink); font-size:1em; white-space:pre}"),
# defect 4: spent buttons: flat, no hatch through the label
(".askrow.done .askbtn{--bd:var(--line-2); --fill:var(--bg-1); --tex:var(--hatch-faint); color:var(--ink-3); font-weight:600; pointer-events:none}      /* spent: hatched out */",
 ".askrow.done .askbtn{--bd:var(--line-2); --fill:var(--bg-1); color:var(--ink-3); font-weight:600; pointer-events:none}      /* spent: flat and quiet */\n.askrow.done .askbtn.yes{--bd:var(--line-2); --fill:var(--bg-1); color:var(--ink-3)}"),
# defect 2 + 9: a fixed fade under the strip; a short conversation sits on the composer (chips right under the greeting)
(".conv{grid-column:1; display:flex; flex-direction:column; min-height:0; position:relative}",
 ".conv{grid-column:1; display:flex; flex-direction:column; min-height:0; position:relative}\n.conv::before{content:\"\"; position:absolute; top:0; left:0; right:10px; height:var(--s5); z-index:3; pointer-events:none; background:linear-gradient(var(--bg-0), rgba(5,8,12,0))}\n.log > :first-child{margin-top:auto}"),
# defect 8: the heard line is grey with an amber marker only
(".heard{font:400 var(--t-ui)/20px var(--body); color:var(--warn); min-height:20px; margin-bottom:var(--s2)}          /* your voice, as he heard it: hot */",
 ".heard{font:400 var(--t-ui)/20px var(--body); color:var(--ink-2); min-height:20px; margin-bottom:var(--s2)}          /* your voice, as he heard it: grey, the marker hot */\n.heard::first-letter{color:var(--warn)}"),
# the status line (replaces the old key-hint line)
(".hint{margin-top:var(--s2); font:400 var(--t-label)/22px var(--body); color:var(--ink-3); text-wrap:balance}\n.hint b{display:inline-block; font:500 var(--t-micro)/15px var(--mono); color:var(--ink-2); padding:0 5px; margin-right:1px; border:var(--w-hair) solid var(--line-2); background:var(--bg-1); vertical-align:1px}",
 ".hint{margin-top:var(--s2); font:400 var(--t-label)/22px var(--body); color:var(--ink-3)}\n/* the live status line under the input: what he is doing, in one line; amber with a diamond when it waits on you */\n.hint#statusLine{display:flex; align-items:center; gap:var(--s2); min-height:22px; font:600 var(--t-micro)/22px var(--display); letter-spacing:var(--track); text-transform:uppercase; color:var(--ink-3); white-space:nowrap; overflow:hidden; text-overflow:ellipsis}\n.hint#statusLine::before{content:\"\"; flex:none; width:6px; height:6px; border:1.5px solid currentColor}\n.hint#statusLine:empty::before{display:none}\n.hint#statusLine.live{color:var(--ink-2)} .hint#statusLine.live::before{border:0; background:var(--warn)}\n.hint#statusLine.wait{color:var(--warn)} .hint#statusLine.wait::before{border:0; width:9px; height:9px; background:currentColor; clip-path:var(--sh-diamond)}"),
]
for a,b in R:
    assert s.count(a)==1,a[:90]; s=s.replace(a,b)
open(p,'w',encoding='utf-8',newline='\n').write(s)
print('ok')
