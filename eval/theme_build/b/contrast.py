import sys
def lum(h):
    h=h.lstrip('#'); r,g,b=[int(h[i:i+2],16)/255 for i in (0,2,4)]
    f=lambda c: c/12.92 if c<=.03928 else ((c+.055)/1.055)**2.4
    return .2126*f(r)+.7152*f(g)+.0722*f(b)
def cr(a,b):
    la,lb=lum(a),lum(b); return (max(la,lb)+.05)/(min(la,lb)+.05)
bg={'bg0':'#05080c','bg1':'#0a1017','bg2':'#101923','bg3':'#172433'}
fg={'ink':'#e8f1f5','ink2':'#b6c5cf','ink3':'#8a9dac','ink4':'#4d6072','cold':'#45e0f5','hot':'#ffa630','crit':'#ff5c6c','line':'#1b2a38','line2':'#2e4558','line3':'#4a6a84'}
for f,fc in fg.items():
    print(f.ljust(6),fc,' '.join(f"{b}:{cr(fc,bc):5.2f}" for b,bc in bg.items()))
for a,b in [('#05080c','#45e0f5'),('#1a0e00','#ffa630'),('#05080c','#e8f1f5'),('#ffffff','#0d2f63'),('#e8f1f5','#0d2f63'),('#12040a','#ff5c6c'),('#45e0f5','#0d2f63')]:
    print(a,'on',b,round(cr(a,b),2))
