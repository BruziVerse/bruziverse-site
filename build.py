"""BruziVerse website generator: content/*.json (exported from bruziblog.wordpress.com) -> site/ (static HTML).

python build.py            build everything into site/
python build.py --serve    build, then serve site/ on http://127.0.0.1:8770 for a preview

Posts listed in content/hidden.json are left out of the site (copied / risky posts the user chose to drop).
"""
import datetime as dt
import html
import json
import os
import re
import shutil
import sys
import urllib.parse
import urllib.request
from email.utils import format_datetime

from bs4 import BeautifulSoup, Comment
from PIL import Image

HERE = os.path.dirname(os.path.abspath(__file__))
CONTENT = os.path.join(HERE, "content")
SITE = os.path.join(HERE, "docs")  # GitHub Pages serves main:/docs (pushes to a gh-pages branch kept timing out)
CACHE = os.path.join(HERE, "cache", "images")
BRANDING = os.path.join(HERE, "..", "AI-Diet-Video", "claude_series", "output", "branding")

URL = "https://bruziverse.com"
NAME = "BruziVerse"
TAGLINE = "Life Outside the Wall"
EMAIL = "email@bruziverse.com"
YOUTUBE = "https://www.youtube.com/@BruziVerse"
INSTAGRAM = "https://www.instagram.com/bruziverse"
FACEBOOK = "https://www.facebook.com/profile.php?id=61596713894389"
OWN_HOSTS = ("bruziblog.files.wordpress.com", "bruziblog.wordpress.com")
UA = {"User-Agent": "Mozilla/5.0 (bruziverse-site-build)"}

# old WordPress categories -> new BruziVerse sections
CATS = {
    "fashion": "Style", "fashion tips": "Style",
    "food": "Food", "health": "Health & Fitness",
    "business": "Business", "Start-up ideas": "Business",
    "TechNology": "AI & Tech", "social": "Social Media",
    "love": "Love & Life", "travel": "Travel", "Uncategorized": "Life",
}
ICONS = {"Style": "👔", "Food": "🍛", "Health & Fitness": "💪", "Business": "🚀", "AI & Tech": "🤖",
         "Social Media": "📱", "Love & Life": "💜", "Travel": "🌴", "Life": "✨"}


# free add-ons (user 29-11: "Yes, add both")
# comments: giscus = GitHub Discussions of the site repo (readers sign in with GitHub to comment)
GISCUS = dict(repo="BruziVerse/bruziverse-site", repo_id="R_kgDOV_flTw",
              category="Announcements", category_id="DIC_kwDOV_flT84DMMrT")
# visitor stats: GoatCounter (free, no cookies). Dashboard: https://bruziverse.goatcounter.com
GOATCOUNTER = "bruziverse"

FOOT_CATS = ["AI & Tech", "Business", "Food", "Health & Fitness", "Style", "Love & Life", "Social Media", "Travel"]


# ---------------------------------------------------------------- helpers
def cat_slug(c):
    return re.sub(r"[^a-z0-9]+", "-", c.lower()).strip("-")


def esc(s):
    return html.escape(s, quote=True)


def nice_title(t):
    t = html.unescape(t).strip()
    letters = [c for c in t if c.isalpha()]
    if letters and sum(c.isupper() for c in letters) / len(letters) > 0.8:  # SHOUTING TITLE -> Title Case
        small = {"a", "an", "and", "as", "at", "but", "by", "for", "in", "of", "on", "or", "the", "to", "with", "is"}
        words = t.lower().split()
        t = " ".join(w if (i and w in small) else (w[:1].upper() + w[1:]) for i, w in enumerate(words))
        t = re.sub(r"\bai\b", "AI", t, flags=re.I)
        t = re.sub(r"\bigtv\b", "IGTV", t, flags=re.I)
    return t


def plain(htm, n=170):
    t = re.sub(r"\s+", " ", BeautifulSoup(htm or "", "html.parser").get_text(" ")).strip()
    t = html.unescape(t)
    return t if len(t) <= n else t[:n].rsplit(" ", 1)[0] + "…"


def is_own(u):
    return any(h in u for h in OWN_HOSTS)


def local_image(u):
    """download one of the user's own blog images once (cache/), copy into site/images/, return its site path"""
    clean = u.split("?")[0]
    name = re.sub(r"[^A-Za-z0-9._-]", "_", "/".join(clean.split("/")[-3:]))
    os.makedirs(CACHE, exist_ok=True)
    src = os.path.join(CACHE, name)
    if not os.path.exists(src):
        try:
            with urllib.request.urlopen(urllib.request.Request(clean, headers=UA), timeout=60) as r:
                data = r.read()
            with open(src, "wb") as f:
                f.write(data)
        except Exception as e:
            print("  image failed:", clean, e)
            return None
    out = os.path.join(SITE, "images", name)
    if not os.path.exists(out):
        os.makedirs(os.path.dirname(out), exist_ok=True)
        try:  # shrink very large photos for the web
            im = Image.open(src)
            if im.width > 1400 and im.format in ("JPEG", "PNG"):
                im.thumbnail((1400, 4000))
                im.save(out, quality=84, optimize=True)
            else:
                shutil.copyfile(src, out)
        except Exception:
            shutil.copyfile(src, out)
    return "/images/" + name


KEEP = {"p", "a", "h2", "h3", "h4", "ul", "ol", "li", "blockquote", "img", "figure", "figcaption", "strong", "b",
        "em", "i", "br", "hr", "table", "thead", "tbody", "tr", "td", "th", "iframe", "pre", "code"}
DROP_CLASS = re.compile(r"(share|sharedaddy|jp-relatedposts|adslot|IL_AD|ins_instory|related|social|subscribe|"
                        r"newsletter|comment|author-box|article-source|ad[-_]?(container|unit|slot|wrap))", re.I)


def clean(htm):
    soup = BeautifulSoup(htm, "html.parser")
    for c in soup.find_all(string=lambda s: isinstance(s, Comment)):
        c.extract()
    for t in soup.find_all(["script", "style", "noscript", "ins", "form", "button", "svg", "input", "select"]):
        t.decompose()
    for t in soup.find_all(True):
        if getattr(t, "decomposed", False):
            continue
        cls = " ".join(t.get("class", [])) + " " + (t.get("id") or "")
        if t.name in ("div", "section", "aside", "span", "p") and DROP_CLASS.search(cls):
            t.decompose()
    for h in soup.find_all("h1"):
        h.name = "h2"
    for h in soup.find_all(["h5", "h6"]):
        h.name = "h4"
    for t in soup.find_all(True):
        if getattr(t, "decomposed", False):
            continue
        if t.name == "iframe":
            src = t.get("src", "")
            if not re.search(r"(youtube\.com|youtube-nocookie\.com|player\.vimeo\.com)", src):
                t.decompose()
                continue
            t.attrs = {"src": src, "loading": "lazy", "allowfullscreen": "", "width": "720", "height": "405",
                       "title": "Embedded video"}
        elif t.name == "img":
            src = t.get("data-orig-file") or t.get("data-lazy-src") or t.get("data-src") or t.get("src") or ""
            if src.startswith("//"):
                src = "https:" + src
            if not src or src.startswith("data:"):
                t.decompose()
                continue
            alt = t.get("alt", "")
            if is_own(src):
                loc = local_image(src)
                if not loc:
                    t.decompose()
                    continue
                t.attrs = {"src": loc, "alt": alt, "loading": "lazy"}
            else:  # image that the old post took from another website: keep the original link, hide it if it is gone
                t.attrs = {"src": src.split("?")[0] if "wp.com" in src else src, "alt": alt, "loading": "lazy",
                           "referrerpolicy": "no-referrer", "onerror": "this.remove()"}
        elif t.name == "a":
            href = t.get("href", "")
            if is_own(href) and re.search(r"\.(jpe?g|png|gif|webp)(\?|$)", href, re.I):
                t.unwrap()  # link around an image to the image file itself
                continue
            href = re.sub(r"^https?://bruziblog\.wordpress\.com/\d{4}/\d{2}/\d{2}/([^/]+)/?", r"/blog/\1/", href)
            t.attrs = {"href": href} if href else {}
            if href.startswith("http") and "bruziverse.com" not in href:
                t.attrs.update({"target": "_blank", "rel": "noopener nofollow"})
        elif t.name in KEEP:
            t.attrs = {k: v for k, v in t.attrs.items() if t.name in ("td", "th") and k in ("colspan", "rowspan")}
        else:
            t.unwrap()
    out = str(soup)
    out = re.sub(r"<p>(\s|&nbsp;|\xa0|<br/?>)*</p>", "", out)
    out = re.sub(r"(<br/?>\s*){3,}", "<br/><br/>", out)
    return out.strip()


# ---------------------------------------------------------------- page shell
def shell(title, body, *, desc="", path="/", image=None, nav="", kind="website", extra_head=""):
    full = title if title == NAME else f"{title} | {NAME}"
    img = image or "/assets/og.jpg"
    img_abs = img if img.startswith("http") else URL + img
    navs = [("/", "Home"), ("/blog/", "Blog"), ("/about/", "About"), ("/contact/", "Contact")]
    nav_html = "".join(f'<a href="{h}" class="{"on" if nav == t else ""}">{t}</a>' for h, t in navs)
    year = dt.date.today().year
    return f"""<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{esc(full)}</title>
<meta name="description" content="{esc(desc or TAGLINE)}">
<link rel="canonical" href="{URL}{path}">
<meta property="og:site_name" content="{NAME}">
<meta property="og:type" content="{kind}">
<meta property="og:title" content="{esc(full)}">
<meta property="og:description" content="{esc(desc or TAGLINE)}">
<meta property="og:url" content="{URL}{path}">
<meta property="og:image" content="{esc(img_abs)}">
<meta name="twitter:card" content="summary_large_image">
<meta name="theme-color" content="#0b0716">
<link rel="icon" href="/assets/favicon.png">
<link rel="apple-touch-icon" href="/assets/icon-192.png">
<link rel="manifest" href="/site.webmanifest">
<meta name="twitter:image" content="{esc(img_abs)}">
<link rel="alternate" type="application/rss+xml" title="{NAME}" href="/feed.xml">
<link rel="preconnect" href="https://fonts.googleapis.com"><link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>
<link href="https://fonts.googleapis.com/css2?family=Inter:wght@400;500;600;700;800&display=swap" rel="stylesheet">
<link rel="stylesheet" href="/assets/style.css">
{f'<script data-goatcounter="https://{GOATCOUNTER}.goatcounter.com/count" async src="//gc.zgo.at/count.js"></script>' if GOATCOUNTER else ""}
{extra_head}</head>
<body>
<header class="site-head"><div class="wrap">
  <a class="brand" href="/"><img src="/assets/logo.jpg" alt="" width="40" height="40"><span>BRUZIVERSE</span></a>
  <button class="menu-btn" aria-label="Menu" onclick="document.querySelector('.nav').classList.toggle('open')">☰</button>
  <nav class="nav">{nav_html}</nav>
</div></header>
<main>
{body}
</main>
<footer class="site-foot"><div class="wrap">
  <div><a class="brand" href="/"><img src="/assets/logo.jpg" alt="" width="40" height="40"><span>BRUZIVERSE</span></a>
    <p style="color:var(--muted);margin:12px 0 0">{TAGLINE}. AI &amp; tech, food, fitness and everyday life, by Mohamed Fahim (Bruzi).</p></div>
  <div><h5>Topics</h5>{"".join(f'<a href="/category/{cat_slug(c)}/">{ICONS.get(c, "")} {esc(c)}</a>' for c in FOOT_CATS)}</div>
  <div><h5>Explore</h5><a href="/blog/">Blog</a><a href="/about/">About</a><a href="/contact/">Contact</a><a href="/feed.xml">RSS feed</a>
    <h5 style="margin-top:16px">Follow</h5><a href="{YOUTUBE}" target="_blank" rel="noopener">YouTube</a><a href="{INSTAGRAM}" target="_blank" rel="noopener">Instagram</a><a href="{FACEBOOK}" target="_blank" rel="noopener">Facebook</a><a href="mailto:{EMAIL}">{EMAIL}</a></div>
  <div class="copy">© {year} BruziVerse · Mohamed Fahim · <a href="/privacy/" style="display:inline">Privacy</a></div>
</div></footer>
<a href="#" class="to-top" aria-label="Back to top" onclick="scrollTo({{top:0,behavior:'smooth'}});return false">↑</a>
<script>const tt=document.querySelector('.to-top');addEventListener('scroll',()=>tt.classList.toggle('show',scrollY>700),{{passive:true}});</script>
</body>
</html>
"""


def card(p, big=False):
    # real <img loading="lazy"> so a picture only downloads when its card scrolls into view (fast pages)
    if p.get("anim"):  # animated topic thumbnail; the still one for people who turn off motion
        thumb = (f'<div class="thumb"><picture><source srcset="{esc(p["thumb"])}" media="(prefers-reduced-motion: reduce)">'
                 f'<img src="{esc(p["anim"])}" alt="" loading="lazy" decoding="async" width="800" height="450"></picture></div>')
    elif p["thumb"]:
        thumb = (f'<div class="thumb"><img src="{esc(p["thumb"])}" alt="" loading="lazy" decoding="async" '
                 f'referrerpolicy="no-referrer" onerror="this.parentNode.classList.add(\'noimg\');this.remove()"></div>')
    else:
        thumb = f'<div class="thumb noimg">{ICONS.get(p["cat"], "✨")}</div>'
    return (f'<a class="card{" big" if big else ""}" href="/blog/{p["slug"]}/" data-cat="{esc(p["cat"])}" '
            f'data-q="{esc((p["title"] + " " + p["excerpt"]).lower())}">{thumb}<div class="body">'
            f'<span class="cat">{esc(p["cat"])}</span><h3>{esc(p["title"])}</h3><p>{esc(p["excerpt"])}</p>'
            f'<span class="meta">{p["date_h"]} · {p["mins"]} min read</span></div></a>')


def social_block():
    return f"""<div class="socials">
  <a class="social" href="{YOUTUBE}" target="_blank" rel="noopener"><span class="dot" style="background:#ff0033">▶</span><span>YouTube<small>@BruziVerse</small></span></a>
  <a class="social" href="{INSTAGRAM}" target="_blank" rel="noopener"><span class="dot" style="background:linear-gradient(45deg,#f59e0b,#ec4899,#a855f7)">◎</span><span>Instagram<small>@bruziverse</small></span></a>
  <a class="social" href="{FACEBOOK}" target="_blank" rel="noopener"><span class="dot" style="background:#1877f2">f</span><span>Facebook<small>BruziVerse</small></span></a>
  <a class="social" href="mailto:{EMAIL}"><span class="dot" style="background:#3b2a63">✉</span><span>Email<small>{EMAIL}</small></span></a>
</div>"""


# ---------------------------------------------------------------- build
def write(rel, text):
    p = os.path.join(SITE, rel)
    os.makedirs(os.path.dirname(p), exist_ok=True)
    with open(p, "w", encoding="utf-8", newline="\n") as f:
        f.write(text)


def assets():
    a = os.path.join(SITE, "assets")
    os.makedirs(a, exist_ok=True)
    shutil.copyfile(os.path.join(HERE, "theme", "style.css"), os.path.join(a, "style.css"))
    pic = Image.open(os.path.join(BRANDING, "profile_picture.jpg")).convert("RGB")
    pic.resize((256, 256), Image.LANCZOS).save(os.path.join(a, "logo.jpg"), quality=88)
    pic.resize((96, 96), Image.LANCZOS).save(os.path.join(a, "favicon.png"))
    for s in (192, 512):
        pic.resize((s, s), Image.LANCZOS).save(os.path.join(a, f"icon-{s}.png"))
    ban = Image.open(os.path.join(BRANDING, "banner.jpg")).convert("RGB")
    ban.resize((1600, 900), Image.LANCZOS).save(os.path.join(a, "hero.jpg"), quality=82, optimize=True)
    w, h = ban.size
    ch = round(w * 630 / 1200)
    ban.crop((0, (h - ch) // 2, w, (h - ch) // 2 + ch)).resize((1200, 630), Image.LANCZOS).save(
        os.path.join(a, "og.jpg"), quality=85)


def load():
    posts = json.load(open(os.path.join(CONTENT, "posts.json"), encoding="utf-8"))
    hidden_p = os.path.join(CONTENT, "hidden.json")
    hidden = set(json.load(open(hidden_p, encoding="utf-8"))) if os.path.exists(hidden_p) else set()
    out = []
    for p in posts:
        if p["slug"] in hidden:
            continue
        d = dt.datetime.fromisoformat(p["date"])
        cat = next((CATS[c] for c in p["categories"] if c in CATS and c != "Uncategorized"), "Life")
        if cat == "Life":  # uncategorised posts: guess the section from the title
            tl = p["title"].lower()
            for words, c in ((("dish", "food", " eat", "restaurant", "biriyani", "street food"), "Food"),
                             (("beach", "goa", "trip", "travel"), "Travel"),
                             (("business", "startup", "entrepreneur", "salesforce", "venture"), "Business"),
                             (("ai,", " ai ", "machine learning", "pubg", "seedr", "igtv"), "AI & Tech"),
                             (("style", "fashion", "dress", "jeans", "beard", "undercut", "watches"), "Style")):
                if any(w in f" {tl} " for w in words):
                    cat = c
                    break
        body = clean(p["content"])
        words = len(BeautifulSoup(body, "html.parser").get_text(" ").split())
        fi = p["featured_image"]
        thumb = (local_image(fi) if fi and is_own(fi) else (fi.split("?")[0] if fi else None))
        if not thumb:
            m = re.search(r'<img src="([^"]+)"', body)
            thumb = m.group(1) if m else None
        out.append({"slug": p["slug"], "title": nice_title(p["title"]), "date": d, "date_h": d.strftime("%d %b %Y"),
                    "cat": cat, "body": body, "mins": max(1, round(words / 220)), "thumb": thumb,
                    "excerpt": plain(p["excerpt"] or body), "tags": [html.unescape(t) for t in p["tags"]][:8],
                    "old_url": p["url"]})
    out += load_new()
    out.sort(key=lambda x: x["date"], reverse=True)
    return out, hidden


NEW_CATS = {"AI & Tech", "Business", "Food", "Health & Fitness", "Style", "Love & Life", "Social Media", "Travel"}


def load_new():
    """new posts written for BruziVerse (content/new/<category>/<slug>.md, front matter between --- lines).
    A post whose date is still in the future is skipped, so it appears on the first publish run after that date."""
    import markdown
    root = os.path.join(CONTENT, "new")
    ist = dt.timezone(dt.timedelta(hours=5, minutes=30))  # WordPress dates carry a timezone; new posts are IST
    now = dt.datetime.now(ist)
    out = []
    for d, _, files in os.walk(root):
        for f in sorted(files):
            if not f.endswith(".md"):
                continue
            text = open(os.path.join(d, f), encoding="utf-8").read()
            m = re.match(r"^---\s*\n(.*?)\n---\s*\n(.*)$", text, re.S)
            if not m:
                print("  no front matter:", f)
                continue
            meta = {}
            for line in m.group(1).splitlines():
                if ":" in line:
                    k, v = line.split(":", 1)
                    meta[k.strip().lower()] = v.strip().strip('"')
            date = dt.datetime.fromisoformat(meta.get("date", "2000-01-01"))
            if date.tzinfo is None:
                date = date.replace(tzinfo=ist)
            if date > now:
                continue
            cat = meta.get("category", "Life")
            if cat not in NEW_CATS:
                print("  unknown category:", cat, f)
            body = markdown.markdown(m.group(2), extensions=["extra", "sane_lists"])
            body = re.sub(r"<h1>(.*?)</h1>", r"<h2>\1</h2>", body)
            words = len(m.group(2).split())
            out.append({"slug": meta.get("slug") or f[:-3], "title": meta.get("title", f[:-3]), "date": date,
                        "date_h": date.strftime("%d %b %Y"), "cat": cat, "body": body,
                        "mins": max(1, round(words / 220)), "thumb": None,
                        "excerpt": meta.get("excerpt") or plain(body),
                        "tags": [t.strip() for t in meta.get("tags", "").split(",") if t.strip()][:8], "old_url": ""})
    return out


def build():
    if os.path.exists(SITE):
        shutil.rmtree(SITE, ignore_errors=True)  # a folder held open (preview server, shell) just stays, emptied
    os.makedirs(SITE, exist_ok=True)
    assets()
    posts, hidden = load()
    # every post without its own picture gets a branded topic thumbnail (also used as hero + share image)
    import thumbs
    os.makedirs(os.path.join(SITE, "images", "thumbs"), exist_ok=True)
    n_gen = 0
    for p in posts:
        if not (p["thumb"] and p["thumb"].startswith("/images/")):
            for key, fn in (("thumb", thumbs.make), ("anim", thumbs.make_anim)):  # still JPG + animated WebP
                src = fn(p["slug"], p["title"], p["cat"])
                shutil.copyfile(src, os.path.join(SITE, "images", "thumbs", os.path.basename(src)))
                p[key] = "/images/thumbs/" + os.path.basename(src)
            n_gen += 1
    print(f"  {n_gen} topic thumbnails (still + animated)")
    cats = {}
    for p in posts:
        cats.setdefault(p["cat"], []).append(p)

    # home
    latest = posts[:5]  # big card + 1, then a row of 3
    # (icon, title, text, blog category it opens) - user 28-11: "add business, life, style to title like ai"
    topics = [("🤖", "AI & Tech", "Simple prompts, tools and tech hacks that save time.", "AI & Tech"),
              ("🚀", "Business", "Startup ideas, side hustles and growing online.", "Business"),
              ("🍛", "Food", "Honest reviews, tasty finds and easy meal ideas.", "Food"),
              ("💪", "Fitness", "Workouts, nutrition experiments and healthy habits.", "Health & Fitness"),
              ("👔", "Style", "Men's fashion, outfits and grooming that work.", "Style"),
              ("💜", "Life", "Love, friendship, stress and growing up.", "Love & Life"),
              ("🌿", "Lifestyle", "Daily routines, personal growth and vlogs.", "Life"),
              ("🎧", "ASMR Shorts", "Quick, relaxing and satisfying moments.", None)]

    def topic_card(i, t, d, c):
        inner = f'<div class="ico">{i}</div><h4>{t}</h4><p>{d}</p>'
        if c and c in cats:
            return f'<a class="topic" href="/blog/?c={urllib.parse.quote(c)}">{inner}</a>'
        if c is None:
            return f'<a class="topic" href="{YOUTUBE}/shorts" target="_blank" rel="noopener">{inner}</a>'
        return f'<div class="topic">{inner}</div>'
    home = f"""<section class="hero"><div class="hero-art" style="background-image:url('/assets/hero.jpg')"></div><div class="wrap"><div class="inner">
  <div class="eyebrow">Welcome to BruziVerse</div>
  <h1><span class="grad-text">{TAGLINE}.</span></h1>
  <p>I'm Mohamed Fahim, also known as Bruzi. Smart everyday living in one place: AI &amp; tech, business, food, fitness, style and life. Eat well. Work smart. Stay fit. Relax.</p>
  <div class="pills">{"".join(f'<span class="pill">{i} {t}</span>' for i, t, _, _ in topics)}</div>
  <div class="btns"><a class="btn primary" href="{YOUTUBE}" target="_blank" rel="noopener">▶ Watch on YouTube</a><a class="btn" href="/blog/">Read the blog →</a></div>
</div></div></section>
<section class="section"><div class="wrap">
  <div class="section-head"><div><h2>Latest from the blog</h2><p>Stories, guides and tips from the BruziVerse archive.</p></div><a class="btn" href="/blog/">All {len(posts)} posts →</a></div>
  <div class="grid">{card(latest[0], big=True)}{"".join(card(p) for p in latest[1:])}</div>
</div></section>
<section class="section" style="padding-top:0"><div class="wrap">
  <div class="section-head"><div><h2>What you'll find here</h2><p>The same worlds as the channel, in one place.</p></div></div>
  <div class="topics">{"".join(topic_card(*x) for x in topics)}</div>
</div></section>
<section class="section" style="padding-top:0"><div class="wrap"><div class="watch">
  <div><div class="eyebrow">New videos every day</div><h2>Watch BruziVerse</h2>
  <p>Daily AI tips, food, fitness and fun Shorts on YouTube, with Reels on Instagram and Facebook. Subscribe so you never miss one.</p>
  <a class="btn primary" href="{YOUTUBE}?sub_confirmation=1" target="_blank" rel="noopener">🔔 Subscribe on YouTube</a></div>
  {social_block()}
</div></div></section>"""
    write("index.html", shell(NAME, home, desc=f"{TAGLINE}. AI & tech, food, fitness and lifestyle by Mohamed Fahim (Bruzi).", nav="Home"))

    # blog index
    filt = "".join(f'<button data-c="{esc(c)}">{ICONS.get(c, "")} {esc(c)} <small>({len(v)})</small></button>'
                   for c, v in sorted(cats.items(), key=lambda x: -len(x[1])))
    blog = f"""<section class="section"><div class="wrap">
  <div class="section-head"><div><h2>The BruziVerse blog</h2><p>{len(posts)} posts on style, food, business, life and more.</p></div>
  <input class="search" type="search" placeholder="Search posts…" oninput="bvFilter()"></div>
  <div class="filters"><button class="on" data-c="">All</button>{filt}</div>
  <div class="grid" id="posts">{"".join(card(p) for p in posts)}</div>
  <p id="none" style="display:none;color:var(--muted)">No posts match that search.</p>
</div></section>
<script>
let cat = '';
document.querySelectorAll('.filters button').forEach(b => b.onclick = () => {{
  document.querySelectorAll('.filters button').forEach(x => x.classList.remove('on')); b.classList.add('on'); cat = b.dataset.c; bvFilter(); }});
function bvFilter() {{
  const q = document.querySelector('.search').value.trim().toLowerCase(); let n = 0;
  document.querySelectorAll('#posts .card').forEach(c => {{
    const ok = (!cat || c.dataset.cat === cat) && (!q || c.dataset.q.includes(q)); c.style.display = ok ? '' : 'none'; n += ok; }});
  document.getElementById('none').style.display = n ? 'none' : ''; }}
const want = new URLSearchParams(location.search).get('c');
if (want) document.querySelectorAll('.filters button').forEach(b => {{ if (b.dataset.c === want) b.click(); }});
</script>"""
    write("blog/index.html", shell("Blog", blog, desc="All BruziVerse blog posts.", path="/blog/", nav="Blog"))

    # one page per topic: /category/<slug>/
    others = "".join(f'<a class="pill" href="/category/{cat_slug(c)}/">{ICONS.get(c, "")} {esc(c)}</a>' for c in cats)
    for c, items in cats.items():
        cpage = f"""<section class="section"><div class="wrap">
  <nav class="crumbs"><a href="/">Home</a> › <a href="/blog/">Blog</a> › {esc(c)}</nav>
  <div class="section-head"><div><h2>{ICONS.get(c, "")} {esc(c)}</h2><p>{len(items)} posts</p></div></div>
  <div class="grid">{"".join(card(q) for q in items)}</div>
  <h3 style="margin:48px 0 14px">More topics</h3><div class="pills">{others}</div>
</div></section>"""
        write(f"category/{cat_slug(c)}/index.html", shell(c, cpage, desc=f"BruziVerse posts about {c}.",
                                                          path=f"/category/{cat_slug(c)}/", nav="Blog"))

    write("privacy/index.html", shell("Privacy", f"""<section class="section"><div class="wrap page-box"><div class="prose" style="margin:0">
  <h1>Privacy policy</h1><p>Last updated: {dt.date.today():%d %B %Y}</p>
  <p>BruziVerse (bruziverse.com) is a personal blog by Mohamed Fahim. This page explains what happens to your information when you visit.</p>
  <h2>What we collect</h2><p>This website does not ask you to log in, does not set cookies of its own and does not run advertising.
  The site is hosted on GitHub Pages, which may keep standard server logs (such as IP addresses) for security; see GitHub's privacy statement.
  Fonts are loaded from Google Fonts.</p>
  <h2>Visitor statistics</h2><p>We count page views with GoatCounter, a privacy-friendly analytics service that does not use cookies
  and does not track you across websites. It records things like the page visited, the referring site, browser type, screen size
  and country, in aggregate. See GoatCounter's privacy policy for details.</p>
  <h2>Comments</h2><p>Comments under posts use giscus, which stores them as GitHub Discussions. To comment you sign in with your
  GitHub account, and your comment and GitHub username are public. GitHub's privacy statement applies.</p>
  <h2>Links and sharing</h2><p>Share buttons are plain links. Nothing is sent to social networks unless you click one. Links to YouTube, Instagram,
  Facebook and other sites are covered by those sites' own privacy policies.</p>
  <h2>Contact</h2><p>Questions? Email <a href="mailto:{EMAIL}">{EMAIL}</a>.</p>
  <h2>Changes</h2><p>If we add features such as comments, analytics or ads, this page will be updated first.</p>
</div></div></section>""", desc="BruziVerse privacy policy.", path="/privacy/"))

    write("site.webmanifest", json.dumps({"name": "BruziVerse", "short_name": "BruziVerse", "start_url": "/",
                                          "display": "standalone", "background_color": "#0b0716", "theme_color": "#0b0716",
                                          "icons": [{"src": "/assets/icon-192.png", "sizes": "192x192", "type": "image/png"},
                                                    {"src": "/assets/icon-512.png", "sizes": "512x512", "type": "image/png"}]}))

    # posts
    for i, p in enumerate(posts):
        newer, older = (posts[i - 1] if i else None), (posts[i + 1] if i + 1 < len(posts) else None)
        rel = [q for q in cats[p["cat"]] if q is not p][:3]
        if p.get("anim"):
            hero = (f'<div class="post-hero"><picture><source srcset="{esc(p["thumb"])}" media="(prefers-reduced-motion: reduce)">'
                    f'<img src="{esc(p["anim"])}" alt="{esc(p["title"])}" width="800" height="450"></picture></div>')
        else:
            hero = f'<div class="post-hero"><img src="{esc(p["thumb"])}" alt="" referrerpolicy="no-referrer" onerror="this.parentNode.remove()"></div>' if p["thumb"] and p["thumb"].startswith("/images/") else ""
        pager = '<div class="pager">' + (f'<a href="/blog/{newer["slug"]}/"><small>← Newer</small>{esc(newer["title"])}</a>' if newer else "<span></span>") + \
                (f'<a class="next" href="/blog/{older["slug"]}/"><small>Older →</small>{esc(older["title"])}</a>' if older else "<span></span>") + "</div>"
        tags = ('<div class="tags">' + "".join(f'<span class="pill">#{esc(t)}</span>' for t in p["tags"]) + "</div>") if p["tags"] else ""
        # table of contents from the H2 headings (ids added to the headings)
        heads, used = [], set()

        def _hid(m):
            txt = re.sub(r"<[^>]+>", "", m.group(1)).strip()
            hid = re.sub(r"[^a-z0-9]+", "-", html.unescape(txt).lower()).strip("-")[:60] or "section"
            while hid in used:
                hid += "-x"
            used.add(hid)
            heads.append((hid, txt))
            return f'<h2 id="{hid}">{m.group(1)}</h2>'
        p_body = re.sub(r"<h2>(.*?)</h2>", _hid, p["body"], flags=re.S)
        toc = ('<nav class="toc"><strong>In this post</strong><ol>' + "".join(
            f'<li><a href="#{h}">{t}</a></li>' for h, t in heads) + "</ol></nav>") if len(heads) >= 3 else ""
        purl = urllib.parse.quote(f"{URL}/blog/{p['slug']}/", safe="")
        ptxt = urllib.parse.quote(p["title"], safe="")
        share = f"""<div class="share"><span>Share</span>
  <a href="https://wa.me/?text={ptxt}%20{purl}" target="_blank" rel="noopener" style="--b:#25d366">WhatsApp</a>
  <a href="https://www.facebook.com/sharer/sharer.php?u={purl}" target="_blank" rel="noopener" style="--b:#1877f2">Facebook</a>
  <a href="https://twitter.com/intent/tweet?text={ptxt}&url={purl}" target="_blank" rel="noopener" style="--b:#111">X</a>
  <a href="https://www.linkedin.com/sharing/share-offsite/?url={purl}" target="_blank" rel="noopener" style="--b:#0a66c2">LinkedIn</a>
  <a href="https://t.me/share/url?url={purl}&text={ptxt}" target="_blank" rel="noopener" style="--b:#229ed9">Telegram</a>
  <button onclick="navigator.clipboard.writeText(location.href);this.textContent='Link copied ✓'">Copy link</button></div>"""
        crumbs = (f'<nav class="crumbs"><a href="/">Home</a> › <a href="/blog/">Blog</a> › '
                  f'<a href="/category/{cat_slug(p["cat"])}/">{esc(p["cat"])}</a></nav>')
        ld = json.dumps({"@context": "https://schema.org", "@type": "BlogPosting", "headline": p["title"],
                         "datePublished": p["date"].isoformat(), "author": {"@type": "Person", "name": "Mohamed Fahim"},
                         "publisher": {"@type": "Organization", "name": NAME}, "mainEntityOfPage": f"{URL}/blog/{p['slug']}/"})
        body = f"""<div class="progress" id="progress"></div>
<article class="wrap">
  {crumbs}
  <header class="post-head"><div class="cat">{ICONS.get(p["cat"], "")} {esc(p["cat"])}</div><h1>{esc(p["title"])}</h1>
  <div class="meta">By Bruzi · {p["date_h"]} · {p["mins"]} min read</div></header>
  {hero}
  {share}
  {toc}
  <div class="prose">{p_body}</div>
  {tags}
  {share}
  <div class="post-foot"><img src="/assets/logo.jpg" alt=""><div><strong>Mohamed Fahim (Bruzi)</strong>
  <p>Creator of BruziVerse. New videos every day on <a href="{YOUTUBE}" target="_blank" rel="noopener">YouTube</a>, plus Reels on <a href="{INSTAGRAM}" target="_blank" rel="noopener">Instagram</a>.</p></div></div>
  {pager}
  {f"""<section class="comments"><h2>Comments</h2><p>Questions or your own tips? Comment below (sign in with GitHub), or message me on
  <a href="{INSTAGRAM}" target="_blank" rel="noopener">Instagram</a>.</p>
  <script src="https://giscus.app/client.js" data-repo="{GISCUS['repo']}" data-repo-id="{GISCUS['repo_id']}"
   data-category="{GISCUS['category']}" data-category-id="{GISCUS['category_id']}" data-mapping="pathname" data-strict="1"
   data-reactions-enabled="1" data-emit-metadata="0" data-input-position="top" data-theme="transparent_dark"
   data-lang="en" data-loading="lazy" crossorigin="anonymous" async></script></section>""" if GISCUS else ""}
</article>
{f'<section class="section"><div class="wrap"><div class="section-head"><div><h2>More {esc(p["cat"])}</h2></div></div><div class="grid">{"".join(card(q) for q in rel)}</div></div></section>' if rel else ""}
<script>addEventListener('scroll',()=>{{const h=document.documentElement,b=document.getElementById('progress');if(b)b.style.width=(100*h.scrollTop/Math.max(1,h.scrollHeight-h.clientHeight))+'%';}},{{passive:true}});</script>"""
        write(f"blog/{p['slug']}/index.html", shell(p["title"], body, desc=p["excerpt"], path=f"/blog/{p['slug']}/",
                                                    image=p["thumb"] if p["thumb"] and p["thumb"].startswith("/images/") else None,
                                                    nav="Blog", kind="article",
                                                    extra_head=f'<script type="application/ld+json">{ld}</script>\n'))

    # about
    about = f"""<section class="section"><div class="wrap page-box">
  <div class="eyebrow">About</div><h1 style="font-size:clamp(34px,5vw,52px);margin:10px 0 18px">Hi, I'm <span class="grad-text">Bruzi</span> 👋</h1>
  <div class="prose" style="margin:0">
  <p>I'm Mohamed Fahim, also known as Bruzi, and this is <strong>BruziVerse: {TAGLINE}</strong>.</p>
  <p>BruziVerse brings smart everyday living into one place:</p>
  <ul>
    <li><strong>🤖 AI &amp; Tech:</strong> simple AI prompts, tools and tech hacks that save time and make daily life easier.</li>
    <li><strong>🚀 Business:</strong> startup ideas, side hustles and growing online.</li>
    <li><strong>🍔 Food:</strong> honest food reviews, tasty finds and practical meal ideas.</li>
    <li><strong>👔 Style:</strong> men's fashion, outfits and grooming that work.</li>
    <li><strong>💜 Life:</strong> love, friendship, stress and growing up.</li>
    <li><strong>💪 Fitness:</strong> workouts, calorie and nutrition experiments, and real-life healthy habits.</li>
    <li><strong>🌿 Lifestyle:</strong> daily routines, personal growth and vlogs.</li>
    <li><strong>🎧 ASMR Shorts:</strong> quick, relaxing and satisfying visual and sound moments.</li>
  </ul>
  <p>This website started life as <em>Bruzi blog</em> back in 2017, where I wrote about fashion, food, business, love and life in Chennai. Those posts live on here in the <a href="/blog/">blog</a>, alongside everything new.</p>
  <p><strong>Eat well. Work smart. Stay fit. Relax, all with Bruzi.</strong></p>
  </div>
  <div style="margin-top:30px">{social_block()}</div>
</div></section>"""
    write("about/index.html", shell("About", about, desc="About Mohamed Fahim (Bruzi) and BruziVerse.", path="/about/", nav="About"))

    contact = f"""<section class="section"><div class="wrap page-box">
  <div class="eyebrow">Contact</div><h1 style="font-size:clamp(34px,5vw,52px);margin:10px 0 12px">Let's <span class="grad-text">work together</span></h1>
  <p style="color:var(--muted);font-size:19px">Collaborations, brand deals and business enquiries are welcome. Email me and I'll get back to you.</p>
  <a class="btn primary" href="mailto:{EMAIL}" style="margin:8px 0 26px">✉ {EMAIL}</a>
  {social_block()}
</div></section>"""
    write("contact/index.html", shell("Contact", contact, desc="Contact BruziVerse for collaborations and business.", path="/contact/", nav="Contact"))

    write("404.html", shell("Page not found", f"""<section class="section"><div class="wrap page-box" style="text-align:center">
  <h1 style="font-size:64px;margin:0" class="grad-text">404</h1><p style="color:var(--muted)">This page drifted outside the wall.</p>
  <a class="btn primary" href="/">Back home</a> <a class="btn" href="/blog/">Browse the blog</a></div></section>""", path="/404.html"))

    # feed, sitemap, robots, CNAME
    items = "".join(f"""<item><title>{esc(p["title"])}</title><link>{URL}/blog/{p["slug"]}/</link><guid>{URL}/blog/{p["slug"]}/</guid>
<pubDate>{format_datetime(p["date"])}</pubDate><description>{esc(p["excerpt"])}</description></item>""" for p in posts[:30])
    write("feed.xml", f"""<?xml version="1.0" encoding="UTF-8"?><rss version="2.0"><channel><title>{NAME}</title><link>{URL}/</link>
<description>{TAGLINE}</description><language>en</language>{items}</channel></rss>""")
    urls = (["/", "/blog/", "/about/", "/contact/", "/privacy/"] + [f"/category/{cat_slug(c)}/" for c in cats]
            + [f"/blog/{p['slug']}/" for p in posts])
    write("sitemap.xml", '<?xml version="1.0" encoding="UTF-8"?><urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">'
          + "".join(f"<url><loc>{URL}{u}</loc></url>" for u in urls) + "</urlset>")
    write("robots.txt", f"User-agent: *\nAllow: /\nSitemap: {URL}/sitemap.xml\n")
    write("CNAME", "bruziverse.com\n")
    n_img = len(os.listdir(os.path.join(SITE, "images"))) if os.path.isdir(os.path.join(SITE, "images")) else 0
    size = sum(os.path.getsize(os.path.join(d, f)) for d, _, fs in os.walk(SITE) for f in fs)
    print(f"built {len(posts)} posts ({len(hidden)} hidden), {n_img} local images, {size / 1e6:.1f} MB -> {SITE}")


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    build()
    if "--serve" in sys.argv:
        from functools import partial
        from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
        print("preview: http://127.0.0.1:8770", flush=True)
        ThreadingHTTPServer(("127.0.0.1", 8770), partial(SimpleHTTPRequestHandler, directory=SITE)).serve_forever()
