import sys
def lum(h):
    h=h.lstrip('#'); r,g,b=[int(h[i:i+2],16)/255 for i in (0,2,4)]
    f=lambda c: c/12.92 if c<=.03928 else ((c+.055)/1.055)**2.4
    return .2126*f(r)+.7152*f(g)+.0722*f(b)
def cr(a,b):
    la,lb=lum(a),lum(b); 
    if la<lb: la,lb=lb,la
    return (la+.05)/(lb+.05)
def mix(fg,bg,a):
    fg=fg.lstrip('#'); bg=bg.lstrip('#')
    return '#'+''.join('%02x'%round(int(fg[i:i+2],16)*a+int(bg[i:i+2],16)*(1-a)) for i in (0,2,4))
S={'s0':'#05080f','s1':'#0a111d','s2':'#101a2b','s3':'#18263c'}
FG={'ink':'#eaf2f9','ink2':'#b4c4d6','ink3':'#8a9db3','signal':'#62d8ff','live':'#5df2b6','warm':'#ffb25a','hot':'#ff5c6e','hot-text':'#ff7483','cloud':'#b7a1ff','edge-ctl':'#4f6682','edge-1':mix('#7eaadc','#0a111d',.16),'ink4(decor)':'#52647a'}
print('%-12s'%''+''.join('%8s'%k for k in S))
for n,c in FG.items():
    print('%-12s'%n+''.join('%8.2f'%cr(c,v) for v in S.values()),c)
for bg in ('#62d8ff','#ffb25a','#b7a1ff','#5df2b6','#ff5c6e'):
    print('on',bg,'%.2f'%cr('#03101a',bg))
print('plate', '%.2f'%cr('#ffffff','#173f78'), '%.2f'%cr('#ffffff','#0b2148'))
print('warm wash', mix('#ffb25a','#0a111d',.07), '%.2f'%cr('#eaf2f9',mix('#ffb25a','#0a111d',.07)))
print('sig 12% on s2', mix('#62d8ff','#101a2b',.12), '%.2f'%cr('#62d8ff',mix('#62d8ff','#101a2b',.12)))
print('live 12% on s2', mix('#5df2b6','#101a2b',.12), '%.2f'%cr('#5df2b6',mix('#5df2b6','#101a2b',.12)))
print('hot 10% on s2', mix('#ff5c6e','#101a2b',.10), '%.2f'%cr('#ff7483',mix('#ff5c6e','#101a2b',.10)))
