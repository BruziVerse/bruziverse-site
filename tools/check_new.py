import build, datetime as dt, re, os
real = dt.datetime.now
build.dt.datetime = type("D", (dt.datetime,), {"now": staticmethod(lambda: real() + dt.timedelta(days=60))})
ps = build.load_new()
print("all new posts if dates passed:", len(ps))
for p in ps:
    w = len(re.sub(r"<[^>]+>", " ", p["body"]).split())
    if w < 700: print("  short:", p["slug"], w)
print("words range:", min(len(re.sub(r"<[^>]+>", " ", p["body"]).split()) for p in ps), "-", max(len(re.sub(r"<[^>]+>", " ", p["body"]).split()) for p in ps))
