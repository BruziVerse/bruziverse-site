"""Export every post and page of bruziblog.wordpress.com via the public WordPress.com REST API
into content/posts.json and content/pages.json (title, slug, date, HTML content, categories, tags, featured image).
Also lists every image URL used, with sizes (HEAD), into content/images.json - nothing is downloaded here."""
import json
import os
import re
import sys
import urllib.request

SITE = "bruziblog.wordpress.com"
API = f"https://public-api.wordpress.com/rest/v1.1/sites/{SITE}/posts"
HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, "..", "content")
UA = {"User-Agent": "Mozilla/5.0 (site-export)"}
FIELDS = "ID,title,slug,date,modified,content,excerpt,categories,tags,featured_image,URL,type"


def get(url):
    with urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=60) as r:
        return json.load(r)


def fetch(kind):
    items, page = [], 1
    while True:
        d = get(f"{API}?type={kind}&number=100&page={page}&fields={FIELDS}&order=DESC")
        items += d["posts"]
        if len(items) >= d["found"] or not d["posts"]:
            return items
        page += 1


def slim(p):
    return {"id": p["ID"], "title": p["title"], "slug": p["slug"], "date": p["date"], "modified": p["modified"],
            "content": p["content"], "excerpt": p["excerpt"], "url": p["URL"],
            "categories": sorted(p.get("categories", {}).keys()), "tags": sorted(p.get("tags", {}).keys()),
            "featured_image": p.get("featured_image") or ""}


def head_size(url):
    try:
        req = urllib.request.Request(url, headers=UA, method="HEAD")
        with urllib.request.urlopen(req, timeout=30) as r:
            return int(r.headers.get("Content-Length") or 0)
    except Exception:
        return -1


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    os.makedirs(OUT, exist_ok=True)
    posts = [slim(p) for p in fetch("post")]
    pages = [slim(p) for p in fetch("page")]
    json.dump(posts, open(os.path.join(OUT, "posts.json"), "w", encoding="utf-8"), indent=1, ensure_ascii=False)
    json.dump(pages, open(os.path.join(OUT, "pages.json"), "w", encoding="utf-8"), indent=1, ensure_ascii=False)
    imgs = set()
    for p in posts + pages:
        if p["featured_image"]:
            imgs.add(p["featured_image"].split("?")[0])
        for u in re.findall(r'<img[^>]+src="([^"]+)"', p["content"]):
            imgs.add(u.split("?")[0])
    imgs = sorted(imgs)
    sizes = {u: head_size(u) for u in imgs}
    json.dump(sizes, open(os.path.join(OUT, "images.json"), "w", encoding="utf-8"), indent=1)
    ok = [s for s in sizes.values() if s > 0]
    print(f"{len(posts)} posts, {len(pages)} pages, {len(imgs)} images, {sum(ok) / 1e6:.1f} MB "
          f"({len(imgs) - len(ok)} unknown size)")
    cats = {}
    for p in posts:
        for c in p["categories"]:
            cats[c] = cats.get(c, 0) + 1
    print("categories:", dict(sorted(cats.items(), key=lambda x: -x[1])))
    print("years:", sorted({p["date"][:4] for p in posts}))
