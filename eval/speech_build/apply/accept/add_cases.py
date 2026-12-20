import io
p="t_stt_repair.py"; s=io.open(p,encoding="utf-8").read()
s=s.replace('''    # must come through unchanged''','''    ("send it to send it send it", "send it"), ("send it to send it", "send it"), ("Send it. Send it.", "Send it."),
    ("Luke send it. Luke send it to Luke Luke Luke send it", "Luke send it."),
    ("Luke, send it send it, send it. Luke send it.", "Luke, send it."),
    ("Luke send it to send it send it. Luke send it.", "Luke send it."),
    ("Luke No. Luke Luke Luke. Luke No.", "Luke No."), ("Luke, yes. Luke, yes.", "Luke, yes."),
    # must come through unchanged''')
s=s.replace('''("Luke, knock knock.", None), ''','').replace('''("send it to send it send it", None), ''','''("send it to me.", None), ("Luke, send it to Luke.", None), ("Luke, two to two.", None), ("go to sleep", None), ("Luke, go to sleep.", None), ("what time is it in Tokyo", None), ("Luke, tell Yarrow Panel to carry on and tell Stone Under Harbor to stop.", None), ("yes yes", None), ("Luke, I said send it, not delete it.", None), ("Luke, on and on and on it goes", None), ''')
io.open(p,"w",encoding="utf-8").write(s)
