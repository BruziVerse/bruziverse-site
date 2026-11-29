"""Progress + word counts for the 300-post plan (content/plan300.tsv). Usage: python tools/check300.py [--all]"""
import os, sys
root = os.path.join(os.path.dirname(__file__), "..", "content")
rows = [l.rstrip("\n").split("\t") for l in open(os.path.join(root, "plan300.tsv"), encoding="utf-8")][1:]
done, short, nxt = 0, [], None
for n, date, folder, cat, fn, slug, title in rows:
    p = os.path.join(root, "new", folder, fn)
    if not os.path.exists(p):
        nxt = nxt or (n, date, f"{folder}/{fn}")
        continue
    done += 1
    body = open(p, encoding="utf-8").read().split("---", 2)[2]
    w = len(body.split())
    if w < 1500 or "--all" in sys.argv:
        short.append((n, w, f"{folder}/{fn}"))
print(f"done {done}/300; next: {nxt}")
for s in short:
    print(("SHORT " if s[1] < 1500 else "      ") + f"#{s[0]} {s[1]} words {s[2]}")
