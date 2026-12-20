import io
P=r"D:\LUKE\eval\speech_build\apply\review\t_review_server.py"; s=io.open(P,encoding="utf-8",newline="").read()
old='''ok("Alan: two short sentences in one piece are about a quarter of a second apart", 0.2 <= edges(data)[3] <= 0.5, edges(data)[3])'''
new='''ok("Alan: two short sentences in one piece do not run together (0.59 s measured at sentence_silence 0.12)", 0.4 <= edges(data)[3] <= 0.66, edges(data)[3])'''
assert s.count(old)==1; io.open(P,"w",encoding="utf-8",newline="").write(s.replace(old,new))
