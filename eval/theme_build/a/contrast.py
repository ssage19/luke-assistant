"""Contrast ratios (WCAG 2.x) for the theme's colour roles. python contrast.py"""
def lum(h):
    h=h.lstrip('#'); r,g,b=[int(h[i:i+2],16)/255 for i in (0,2,4)]
    f=lambda c: c/12.92 if c<=.03928 else ((c+.055)/1.055)**2.4
    return .2126*f(r)+.7152*f(g)+.0722*f(b)
def cr(a,b):
    la,lb=sorted((lum(a),lum(b)),reverse=True); return (la+.05)/(lb+.05)
S={'bg':'#06090d','s1':'#0a0f15','s2':'#0f151d','s3':'#172029'}
T={'ink':'#e9eff5','silver':'#b3c0cd','steel':'#8fa0b2','mute':'#7c8ea1','cyan':'#5cd3f2','signal':'#f5e04a','good':'#58e0a6','crit':'#ff6b78','cloud':'#b9a6ff','focus':'#c4f1ff'}
print('%-8s'%''+''.join('%-9s'%k for k in S))
for k,v in T.items(): print('%-8s'%k+''.join('%-9.2f'%cr(v,s) for s in S.values()))
P=[('signal-ink on signal','#141200','#f5e04a'),('ink-on-cyan on cyan','#03161c','#5cd3f2'),('on cloud','#0d0824','#b9a6ff'),('on crit','#1a0306','#ff6b78'),('on good','#03180f','#58e0a6'),
   ('plate letter on plate','#f2f8ff','#0f2c57'),('cyan on cyan-deep','#5cd3f2','#0b2731'),('good on good-deep','#58e0a6','#0b2a20'),('crit on crit-deep','#ff6b78','#2c0d12'),('signal on signal-deep','#f5e04a','#2a2608'),
   ('edge (button outline) on s1','#33475a','#0a0f15'),('edge-in (input outline) on s1','#5d7286','#0a0f15'),('edge-in on bg','#5d7286','#06090d'),('cyan-dim edge on s1','#1f6e86','#0a0f15'),('spent button text (mute) on bg','#7c8ea1','#06090d'),('white caps on s1','#ffffff','#0a0f15')]
for n,a,b in P: print('%-28s %.2f'%(n,cr(a,b)))
