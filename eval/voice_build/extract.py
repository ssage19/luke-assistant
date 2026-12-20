import sys
s=open(r'D:/LUKE/interface/ui/index.html',encoding='utf-8').read()
a=s.index('<script>')+8; b=s.rindex('</script>')
open(sys.argv[1],'w',encoding='utf-8').write(s[a:b])
