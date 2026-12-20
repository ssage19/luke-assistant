import io
p=r"D:\LUKE\interface\luke_stt.py"; s=io.open(p,encoding="utf-8",newline="").read()
a='body[j] in ("to", "luke") and'; assert s.count(a)==1
s=s.replace(a,'body[j] in (("to", "luke", "hey") if lead == 2 else ("to", "luke")) and')
io.open(p,"w",encoding="utf-8",newline="").write(s)
p="t_stt_repair.py"; s=io.open(p,encoding="utf-8").read()
a='("send it to send it send it", None),'; assert s.count(a)==1
s=s.replace(a,'("send it to me.", None), ("Luke, send it to Luke.", None), ("Luke, two to two.", None), ("go to sleep", None), ("what time is it in Tokyo", None), ("Luke, tell Yarrow Panel to carry on and tell Stone Under Harbor to stop.", None), ("yes yes", None), ("Luke, I said send it, not delete it.", None), ("Luke, on and on and on it goes", None), ("Hey Luke, hey, stop.", None),')
io.open(p,"w",encoding="utf-8").write(s)
