p=r'D:\LUKE\eval\theme_apply\work\theme.css'; s=open(p,encoding='utf-8').read()
R=[
# graft 2: the state rail on every row; solid amber NEEDS YOU / PERMISSION tag; the project in focus gets the cyan rail
(""".prow.needs_you{box-shadow:inset var(--w-rule) 0 0 var(--warn)}
.prow.needs_you:focus-visible{box-shadow:inset 0 0 0 2px var(--glow)}
.prow.open{background:var(--bg-2); box-shadow:inset var(--w-rule) 0 0 var(--glow)}
.prow.open.needs_you{box-shadow:inset var(--w-rule) 0 0 var(--warn)}""",
""".prow::before{content:""; position:absolute; left:0; top:-1px; bottom:0; width:var(--w-rule); background:transparent; pointer-events:none}      /* the state rail */
.prow:first-child::before{top:0}
.prow.needs_you::before{background:var(--warn)} .prow.running::before{background:rgba(69,224,245,.45)} .prow.stalled::before{background:rgba(255,92,108,.55)}
.prow.open{background:var(--bg-2)}
/* the project in focus: a brighter, wider cyan rail and a lifted name */
.prow.focus::before{width:var(--w-bar); background:var(--glow); box-shadow:var(--glow-1) var(--glow-soft)}
.prow.focus .pname{color:var(--glow)}"""),
(".prow.needs_you .ptag{color:var(--warn)} .prow.needs_you .ptag::before{border:0; width:9px; height:9px; background:currentColor; clip-path:var(--sh-diamond)}",
 ".prow.needs_you .ptag{color:var(--on-hot); background:var(--warn); padding:3px 7px 2px 6px; font-weight:700; gap:6px}          /* the one filled tag: your move */\n.prow.needs_you .ptag::before{border:0; width:8px; height:8px; background:currentColor; clip-path:var(--sh-diamond)}"),
# compact rows (5+ projects): one line each
(".prow .ppurp:empty,.prow .pstand:empty,.prow .pq:empty{display:none}",
 """.prow .ppurp:empty,.prow .pstand:empty,.prow .pq:empty{display:none}
/* five or more projects: the quiet ones fold to one line (tag, name, how long ago) */
.prow.compact{display:flex; align-items:center; gap:var(--s3); padding:7px var(--s4) 8px}
.prow.compact .pmeta{display:contents}
.prow.compact .ptag{order:1; flex:none; min-width:88px}
.prow.compact .pname{order:2; flex:1 1 auto; min-width:0; margin-top:0; font:500 var(--t-ui)/20px var(--body)}
.prow.compact .pright{order:3; flex:none}
.prow.compact .ppurp,.prow.compact .pstand,.prow.compact .pq,.prow.compact .pwant,.prow.compact .pacts,.prow.compact .plive{display:none}"""),
# graft 4 + defect 7: sleeping / other window: the page dimmed behind one cut panel; WAKE HIM is the solid primary
(".standby{position:fixed; inset:0; z-index:200; display:none; place-items:center; background:repeating-linear-gradient(135deg, var(--line) 0 1px, transparent 1px 14px), var(--bg-0); text-align:center}",
 ".standby{position:fixed; inset:0; z-index:200; display:none; place-items:center; background:rgba(5,8,12,.86); text-align:center}"),
(".standby .askbtn{display:inline-flex}",
 ".standby .askbtn{display:inline-flex; height:var(--h-lg); padding:0 var(--s5); color:var(--on-hot); --fill:var(--warn); --bd:var(--warn); font-weight:700}\n.standby .askbtn:hover{color:var(--on-hot); --fill:#ffc063; --bd:#ffc063}"),
# defect 1: the toast drops below the strip, centred on the conversation, solid, never over the date or the signal line
(".toast{--bd:var(--line-3); --fill:var(--bg-2); --k:var(--ink-2); position:fixed; top:calc(var(--top-h) + 4px); left:204px; transform:translate(0,-8px); z-index:30; max-width:min(560px,calc(100vw - 228px));",
 ".toast{--bd:var(--line-3); --fill:var(--bg-2); --k:var(--ink-2); position:fixed; top:calc(var(--top-h) + var(--strip-h) + 2px + var(--s3)); left:calc((100vw - var(--desk-w)) / 2); transform:translate(-50%,-8px); z-index:30; width:max-content; max-width:min(640px, calc(100vw - var(--desk-w) - 48px));"),
(".toast.show{opacity:1; transform:none}", ".toast.show{opacity:1; transform:translate(-50%,0)}"),
(".toast.crit{--k:var(--crit); --bd:var(--crit)}", ".toast.warn{--bd:var(--warn)} .toast.crit{--k:var(--crit); --bd:var(--crit)}"),
("  .toast{top:calc(var(--top-h) + var(--strip-h) + var(--s2)); left:var(--s4); max-width:calc(100vw - 32px)}\n", ""),
# graft 9: one step of glow on a lit switch
(".toggle.on::after{left:25px; background:var(--glow)}", ".toggle.on::after{left:25px; background:var(--glow); box-shadow:var(--glow-1) var(--glow-soft)}"),
# Settings > Keys: the old hint line, now a reference row; key caps never split from their name (graft 6)
(".rangeends{display:flex; justify-content:space-between; font:400 var(--t-micro)/14px var(--mono); letter-spacing:.06em; text-transform:uppercase; color:var(--ink-3); margin-top:6px}",
 """.rangeends{display:flex; justify-content:space-between; font:400 var(--t-micro)/14px var(--mono); letter-spacing:.06em; text-transform:uppercase; color:var(--ink-3); margin-top:6px}
#keysSet .rangeends{display:block; margin-top:0; font:400 var(--t-small)/26px var(--body); letter-spacing:0; text-transform:none; color:var(--ink-3)}
#keysSet .rangeends b{display:inline-block; white-space:nowrap; height:18px; padding:0 6px; margin-right:4px; font:500 var(--t-micro)/16px var(--mono); letter-spacing:.04em; color:var(--ink); border:var(--w-hair) solid var(--line-3); background:var(--bg-2); vertical-align:1px}"""),
# narrow: the desk never takes more than 40% of the height; closed rows drop their purpose line
("  .card.work{flex:1 1 0; min-width:0; padding-bottom:var(--s3)}",
 "  .desk{max-height:40vh}\n  .prow:not(.open) .ppurp{display:none}\n  .card.work{flex:1 1 0; min-width:0; padding-bottom:var(--s3)}"),
# graft 1 (defect 3) and graft 5: board fades at the fold; a short window folds the machine to label + number
("@media (max-width:1240px){",
 """@media (min-width:981px){
  .card.work .sess{padding-bottom:var(--s5); -webkit-mask:linear-gradient(#000 calc(100% - 28px), transparent); mask:linear-gradient(#000 calc(100% - 28px), transparent)}   /* there is more below */
}
@media (min-width:981px) and (max-height:780px){
  .card.machine:not(.open){display:grid; grid-template-columns:1fr 1fr; column-gap:var(--s5)}
  .card.machine:not(.open) .mhead,.card.machine:not(.open) .reasons{grid-column:1 / -1}
  .card.machine:not(.open) .metric{grid-template-columns:40px minmax(0,1fr); height:20px}
  .card.machine:not(.open) .track{display:none}
}
@media (max-width:1240px){"""),
]
for a,b in R:
    assert s.count(a)==1,a[:90]; s=s.replace(a,b)
open(p,'w',encoding='utf-8',newline='\n').write(s)
print('ok')
