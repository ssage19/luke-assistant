"""Puts a file back to CRLF line ends throughout (sed -i in Git Bash writes LF). usage: crlf.py <file>"""
import sys

p = sys.argv[1]
b = open(p, "rb").read()
b = b.replace(b"\r\n", b"\n").replace(b"\n", b"\r\n")
open(p, "wb").write(b)
print(p, b.count(b"\r\n"), "lines, all CRLF")
