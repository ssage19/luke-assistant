import re,sys
s=open(sys.argv[1],'rb').read().decode('utf-8')
m=re.search(r'<script>(.*?)</script>',s,re.S)
open(sys.argv[2],'w',encoding='utf-8',newline='').write(m.group(1))
