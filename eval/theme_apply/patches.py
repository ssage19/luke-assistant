"""Script patches for the CUT / RULE theme, shared by the offline build (build.py) and the live install (install.py).
Each (old, new) pair must match exactly once in the page."""

SCRIPT_PATCHES = [
    # 1. the moving line (canvas#viz): critical red, listening = HOT amber, speaking via Claude = violet, default = cold cyan;
    #    plus the idle check: with no audio data and not thinking, the frame is only redrawn when colour or size changes.
    ("const rgb=loadState==='critical'?'255,92,110':(li&&!sp&&data?'93,242,182':(sp&&inClaude()?'183,161,255':'98,216,255'));",
     "const rgb=loadState==='critical'?'255,92,108':(li&&!sp&&data?'255,166,48':(sp&&inClaude()?'185,166,255':'69,224,245'));"
     " const idleKey=(!data&&!th)?rgb+'|'+w+'|'+h+'|'+cv.width:''; if(idleKey&&idleKey===draw._k)return; draw._k=idleKey; ctx.clearRect(0,0,w,h);"),
    # 2. the clear moves below that check
    ("if(!w)return; ctx.clearRect(0,0,w,h);", "if(!w)return;"),
    # 3. a resize always repaints
    ("cv.height=r.height*dpr;ctx.setTransform(dpr,0,0,dpr,0,0)}", "cv.height=r.height*dpr;ctx.setTransform(dpr,0,0,dpr,0,0);draw._k=''}"),
    # 4. while live (his voice, yours, thinking) the line is a little heavier and its fill a little brighter
    ("ctx.strokeStyle=`rgba(${rgb},${live?1:0.7})`; ctx.lineWidth=1.6;", "ctx.strokeStyle=`rgba(${rgb},${live?1:0.7})`; ctx.lineWidth=live?2.4:1.6;"),
    ("fill.addColorStop(0,`rgba(${rgb},.22)`)", "fill.addColorStop(0,`rgba(${rgb},.34)`)"),
    # 5. the load chart (canvas#spark): grid, memory, CPU (hot), GPU (cold)
    ("g.strokeStyle='rgba(110,200,255,.10)'; g.lineWidth=1;", "g.strokeStyle='rgba(74,106,132,.35)'; g.lineWidth=1;"),
    ("line(ramH,'rgba(163,184,204,.6)',1); line(cpuH,'#ffb25a',1.3); line(gpuH,'#62d8ff',1.6);",
     "line(ramH,'rgba(138,157,172,.8)',1); line(cpuH,'#ffa630',1.3); line(gpuH,'#45e0f5',1.6);"),
]


def apply(page):
    for old, new in SCRIPT_PATCHES:
        n = page.count(old)
        if n != 1:
            raise SystemExit(f"patch target found {n} times (need 1): {old[:80]}")
        page = page.replace(old, new)
    return page
