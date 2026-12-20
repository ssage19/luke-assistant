import io,sys
s=io.open(r"D:\LUKE\interface\ui\index.html",encoding="utf-8",newline="").read()
i=s.index("<script>",20000)+8; j=s.rindex("</script>")
io.open(sys.argv[1],"w",encoding="utf-8",newline="").write(s[i:j])
