"""Summarise a py-spy raw (collapsed) file: samples per thread, per frame anywhere on the stack, and full top stacks.
Usage: pyspy_top.py <file>"""
import collections
import sys

stacks = collections.Counter()
for line in open(sys.argv[1], encoding="utf-8", errors="replace"):
    line = line.rstrip()
    if not line:
        continue
    st, _, n = line.rpartition(" ")
    stacks[st] += int(n)
total = sum(stacks.values())
print("total active samples:", total)
by_thread = collections.Counter()
frames = collections.Counter()
for st, n in stacks.items():
    parts = st.split(";")
    by_thread[parts[0]] += n
    for f in set(parts[1:]):
        frames[f] += n
print("\nby thread:")
for k, v in by_thread.most_common(15):
    print(f"{v:6d}  {k}")
print("\nframes (inclusive):")
for k, v in frames.most_common(40):
    print(f"{v:6d}  {k}")
print("\ntop stacks:")
for st, n in stacks.most_common(6):
    print(f"--- {n}\n   " + "\n   ".join(st.split(";")[-12:]))
