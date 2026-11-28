"""Give every new post (content/new/<category>/NN-*.md) its publish date: about 3 posts a day, categories mixed,
starting 30 Nov 2026 (Google prefers steady publishing over 80 posts on one day).
Post number k (01..10) of category c (order below) gets slot n = (k-1)*8 + c -> day n//3, time 09:00/14:00/19:00."""
import datetime as dt
import os
import re

ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "content", "new")
ORDER = ["ai-tech", "business", "food", "health-fitness", "style", "love-life", "social-media", "travel"]
START = dt.datetime(2026, 11, 30)
TIMES = ["09:00", "14:00", "19:00"]

for c, folder in enumerate(ORDER):
    d = os.path.join(ROOT, folder)
    if not os.path.isdir(d):
        continue
    for f in sorted(os.listdir(d)):
        m = re.match(r"(\d\d)-.*\.md$", f)
        if not m:
            continue
        n = (int(m.group(1)) - 1) * 8 + c
        day = START + dt.timedelta(days=n // 3)
        stamp = f"{day:%Y-%m-%d}T{TIMES[n % 3]}:00"
        p = os.path.join(d, f)
        text = open(p, encoding="utf-8").read()
        if not re.search(r"(?m)^date:\s*auto\s*$", text):
            continue  # already dated (e.g. published) - never move it
        text = re.sub(r"(?m)^date:.*$", f"date: {stamp}", text, count=1)
        open(p, "w", encoding="utf-8", newline="\n").write(text)
        print(folder, f, stamp)
