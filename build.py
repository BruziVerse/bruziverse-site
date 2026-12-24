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
BRANDING = os.path.join(HERE, "theme", "brand")  # BruziVerse brand kit (Dec 2026): logos, profile picture, app icon, banner

URL = "https://bruziverse.com"
NAME = "BruziVerse"
TAGLINE = "Life Outside the Wall"
EMAIL = "email@bruziverse.com"
YOUTUBE = "https://www.youtube.com/@BruziVerse"
INSTAGRAM = "https://www.instagram.com/bruziverse"
X = "https://x.com/BruziVerse"
FACEBOOK = "https://www.facebook.com/profile.php?id=61596713894389"
YT_CHANNEL = "UCHQObDZEqK3OV298xSJg1LQ"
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
                v = web_variants(loc)
                t.attrs = {"src": v["src"] if v else loc, "alt": alt, "loading": "lazy", "decoding": "async"}
                if v:   # WebP copies + the size, so the text does not jump when the picture arrives
                    t.attrs.update({"srcset": v["srcset"], "sizes": BODY_SIZES, "width": str(v["w"]), "height": str(v["h"])})
            else:  # image that the old post took from another website: keep the original link, hide it if it is gone
                t.attrs = {"src": src.split("?")[0] if "wp.com" in src else src, "alt": alt, "loading": "lazy",
                           "referrerpolicy": "no-referrer", "data-fb": "rm"}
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


# ---------------------------------------------------------------- design v2 helpers
CAT_HEX = {"AI & Tech": "#a855f7", "Business": "#f59e0b", "Food": "#22c55e", "Health & Fitness": "#22d3ee",
           "Style": "#ec4899", "Love & Life": "#f472b6", "Social Media": "#3b82f6", "Travel": "#14b8a6", "Life": "#facc15"}
CAT_BLURB = {"AI & Tech": "AI tools, prompts and phone tips, explained simply, so tech saves you time instead of eating it.",
             "Business": "Side hustles, small business and money, the practical way, for people starting from zero.",
             "Food": "Indian recipes, kitchen basics and honest food finds. Chennai taste buds, healthy where it counts.",
             "Health & Fitness": "Workouts, food and sleep habits that fit a busy Indian life, no fancy gym needed.",
             "Style": "Men's fashion and grooming that work in our weather and on a real budget.",
             "Love & Life": "Relationships, family, friends and growing up. The stuff we all think about but rarely talk about.",
             "Social Media": "Growing on Instagram and YouTube, shared as I learn it myself.",
             "Travel": "Trips across India, from Goa to Hampi, with the practical bits people forget to tell you.",
             "Life": "Everyday stories and the original Bruzi blog from 2017."}

ICON_SVG = {
    "search": '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" aria-hidden="true"><circle cx="11" cy="11" r="7"/><path d="m20 20-3.5-3.5"/></svg>',
    "sun": '<svg class="sun" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" aria-hidden="true"><circle cx="12" cy="12" r="4"/><path d="M12 2v2M12 20v2M4.9 4.9l1.4 1.4M17.7 17.7l1.4 1.4M2 12h2M20 12h2M4.9 19.1l1.4-1.4M17.7 6.3l1.4-1.4"/></svg>',
    "moon": '<svg class="moon" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" aria-hidden="true"><path d="M21 12.8A9 9 0 1 1 11.2 3a7 7 0 0 0 9.8 9.8z"/></svg>',
    "menu": '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" aria-hidden="true"><path d="M4 7h16M4 12h16M4 17h16"/></svg>',
    "listen": '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" aria-hidden="true"><path d="M11 5 6 9H3v6h3l5 4z"/><path d="M15.5 8.5a5 5 0 0 1 0 7M18.5 5.5a9 9 0 0 1 0 13"/></svg>',
    "share": '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" aria-hidden="true"><circle cx="18" cy="5" r="3"/><circle cx="6" cy="12" r="3"/><circle cx="18" cy="19" r="3"/><path d="m8.6 13.5 6.8 4M15.4 6.5l-6.8 4"/></svg>',
    "print": '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" aria-hidden="true"><path d="M6 9V2h12v7M6 18H4a2 2 0 0 1-2-2v-5a2 2 0 0 1 2-2h16a2 2 0 0 1 2 2v5a2 2 0 0 1-2 2h-2"/><path d="M6 14h12v8H6z"/></svg>',
    "bookmark": '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" aria-hidden="true"><path d="M19 21l-7-5-7 5V5a2 2 0 0 1 2-2h10a2 2 0 0 1 2 2z"/></svg>',
    "dice": '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" aria-hidden="true"><rect x="3" y="3" width="18" height="18" rx="4"/><circle cx="8.5" cy="8.5" r="1.2" fill="currentColor"/><circle cx="15.5" cy="15.5" r="1.2" fill="currentColor"/><circle cx="15.5" cy="8.5" r="1.2" fill="currentColor"/><circle cx="8.5" cy="15.5" r="1.2" fill="currentColor"/><circle cx="12" cy="12" r="1.2" fill="currentColor"/></svg>',
    "focus": '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" aria-hidden="true"><path d="M4 8V4h4M20 8V4h-4M4 16v4h4M20 16v4h-4"/><circle cx="12" cy="12" r="3"/></svg>',
    "grid": '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" aria-hidden="true"><rect x="3" y="3" width="7" height="7" rx="1.5"/><rect x="14" y="3" width="7" height="7" rx="1.5"/><rect x="3" y="14" width="7" height="7" rx="1.5"/><rect x="14" y="14" width="7" height="7" rx="1.5"/></svg>',
    "list": '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" aria-hidden="true"><path d="M8 6h13M8 12h13M8 18h13"/><circle cx="3.5" cy="6" r="1" fill="currentColor"/><circle cx="3.5" cy="12" r="1" fill="currentColor"/><circle cx="3.5" cy="18" r="1" fill="currentColor"/></svg>',
    "link": '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" aria-hidden="true"><path d="M10 13a5 5 0 0 0 7.5.5l3-3a5 5 0 0 0-7-7l-1.7 1.7"/><path d="M14 11a5 5 0 0 0-7.5-.5l-3 3a5 5 0 0 0 7 7l1.7-1.7"/></svg>',
}


def _sky():
    """animated sky layer behind every page (dark theme): twinkling glow stars + shooting stars (fixed positions)"""
    import random
    r = random.Random(11)
    stars = "".join(f'<i style="left:{r.uniform(1, 99):.1f}%;top:{r.uniform(1, 99):.1f}%;--s:{r.choice((2, 2, 3, 3, 4))}px;'
                    f'--d:{r.uniform(2.2, 5.5):.1f}s;--w:-{r.uniform(0, 5):.1f}s"></i>' for _ in range(55))
    shoots = "".join(f'<b style="left:{x}%;top:{y}%;--w:{w}s;--t:{t}s"></b>'
                     for x, y, w, t in ((88, 6, 0, 7), (70, 30, 2.5, 9), (96, 48, 5, 11), (55, 12, 8, 13)))
    return f'<div class="sky" aria-hidden="true">{stars}{shoots}</div>'


SKY = _sky()


def cat_style(c):
    return f'--c:{CAT_HEX.get(c, "#8b6bff")}'


# ---------------------------------------------------------------- page shell
def shell(title, body, *, desc="", path="/", image=None, nav="", kind="website", extra_head="", page="page"):
    full = title if title == NAME else (f"{title} | {NAME}" if len(title) <= 48 else title)  # keep titles near 60 chars for search results
    desc = desc or TAGLINE
    if len(desc) > 160:
        desc = desc[:157].rsplit(" ", 1)[0].rstrip(",;:") + "…"
    img = image or "/assets/og.jpg"
    img_abs = img if img.startswith("http") else URL + img
    navs = [("/", "Home"), ("/blog/", "Blog"), ("/shop/", "Shop"), ("/about/", "About"), ("/contact/", "Contact")]
    nav_html = "".join(f'<a href="{h}" class="{"on" if nav == t else ""}"'
                       f'{" aria-current=\"page\"" if nav == t else ""}>{t}</a>' for h, t in navs)
    year = dt.date.today().year
    return f"""<!doctype html>
<html lang="en-IN" data-theme="dark">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<meta http-equiv="Content-Security-Policy" content="{CSP}">
<meta name="referrer" content="strict-origin-when-cross-origin">
<script>{HEAD_JS}</script>
<title>{esc(full)}</title>
<meta name="description" content="{esc(desc or TAGLINE)}">
<meta name="robots" content="index,follow,max-image-preview:large">
<meta name="author" content="Mohamed Fahim">
<link rel="canonical" href="{URL}{path}">
<meta property="og:site_name" content="{NAME}">
<meta property="og:locale" content="en_IN">
<meta property="og:type" content="{kind}">
<meta property="og:title" content="{esc(full)}">
<meta property="og:description" content="{esc(desc or TAGLINE)}">
<meta property="og:url" content="{URL}{path}">
<meta property="og:image" content="{esc(img_abs)}">
<meta name="twitter:card" content="summary_large_image">
<meta name="twitter:site" content="@BruziVerse">
<meta name="twitter:title" content="{esc(full)}">
<meta name="twitter:description" content="{esc(desc or TAGLINE)}">
<meta name="twitter:image" content="{esc(img_abs)}">
<meta name="theme-color" content="#07081a">
<link rel="icon" href="/assets/favicon.png">
<link rel="apple-touch-icon" href="/assets/icon-192.png">
<link rel="manifest" href="/site.webmanifest">
<link rel="alternate" type="application/rss+xml" title="{NAME}" href="/feed.xml">
<link rel="preload" href="/assets/fonts/inter-latin.woff2" as="font" type="font/woff2" crossorigin>
<link rel="preload" href="/assets/fonts/unbounded-700-latin.woff2" as="font" type="font/woff2" crossorigin>
<link rel="stylesheet" href="/assets/style.css?v={ASSET_V}">
{f'<script data-goatcounter="https://{GOATCOUNTER}.goatcounter.com/count" async src="https://gc.zgo.at/count.js"></script>' if GOATCOUNTER else ""}
{extra_head}</head>
<body data-page="{page}">
{SKY}
<a class="skip" href="#main">Skip to content</a>
<header class="site-head"><div class="wrap">
  <a class="brand" href="/" aria-label="BruziVerse home"><img class="logo-d" src="/assets/logo-horizontal.svg" alt="BruziVerse" width="150" height="34"><img class="logo-l" src="/assets/logo-horizontal-light.svg" alt="BruziVerse" width="150" height="34"></a>
  <nav class="nav" aria-label="Main">{nav_html}</nav>
  <div class="head-tools">
    <button class="icon-btn search-btn" type="button" aria-label="Search posts">{ICON_SVG["search"]}<span>Search</span><kbd>Ctrl K</kbd></button>
    <button class="icon-btn random-btn" type="button" aria-label="Surprise me: open a random post" title="Surprise me (R)">{ICON_SVG["dice"]}</button>
    <button class="icon-btn saved-btn" type="button" aria-label="Saved posts and reading history" title="Saved posts (B)">{ICON_SVG["bookmark"]}<span class="badge" hidden>0</span></button>
    <button class="icon-btn theme-btn" type="button" aria-label="Switch theme">{ICON_SVG["moon"]}{ICON_SVG["sun"]}</button>
    <button class="icon-btn menu-btn" type="button" aria-label="Menu" aria-expanded="false">{ICON_SVG["menu"]}</button>
  </div>
</div></header>
<main id="main">
{body}
</main>
<footer class="site-foot"><div class="wrap">
  <div class="about-f"><a class="brand" href="/" aria-label="BruziVerse home"><img class="logo-d" src="/assets/logo-horizontal.svg" alt="BruziVerse" width="150" height="34"><img class="logo-l" src="/assets/logo-horizontal-light.svg" alt="BruziVerse" width="150" height="34"></a>
    <p>{TAGLINE}. I'm Bruzi (Mohamed Fahim), and I write simple, practical guides from Chennai on AI, money, food, fitness, style, life and travel.</p></div>
  <div><h2>Topics</h2>{"".join(f'<a href="/category/{cat_slug(c)}/">{ICONS.get(c, "")} {esc(c)}</a>' for c in FOOT_CATS)}</div>
  <div><h2>Explore</h2><a href="/blog/">All posts</a><a href="/shop/">Shop</a><a href="/about/">About</a><a href="/contact/">Contact</a><a href="/feed.xml">RSS feed</a><button type="button" class="link-btn install-btn" hidden>Install the app</button><button type="button" class="link-btn keys-btn">Keyboard shortcuts</button></div>
  <div><h2>Follow</h2><a href="{YOUTUBE}" target="_blank" rel="noopener">YouTube</a><a href="{INSTAGRAM}" target="_blank" rel="noopener">Instagram</a><a href="{FACEBOOK}" target="_blank" rel="noopener">Facebook</a><a href="{X}" target="_blank" rel="noopener">X</a><a href="mailto:{EMAIL}">Email</a></div>
  <div class="copy"><span>© {year} BruziVerse · Mohamed Fahim</span><a href="/privacy/">Privacy</a><a href="/sitemap.xml">Sitemap</a><span>Made in Chennai</span></div>
</div></footer>
<button class="to-top" type="button" aria-label="Back to top">↑</button>
<div class="sbox" role="dialog" aria-modal="true" aria-label="Search posts"><div class="panel-s">
  <div class="row">{ICON_SVG["search"]}<input type="search" placeholder="Search {len(SEARCH_COUNT) and SEARCH_COUNT[0] or ""} posts…" aria-label="Search posts" autocomplete="off"><button class="icon-btn close-s" type="button" aria-label="Close search">Esc</button></div>
  <div class="res" aria-live="polite"></div></div></div>
<script src="/assets/site.js?v={ASSET_V}" defer></script>
</body>
</html>
"""


SEARCH_COUNT = []   # filled in build() with the number of posts (used in the search placeholder)
ASSET_V = "dev"   # replaced in assets() by a hash of the minified CSS + JS, so it only changes when they do
HERO_W = (1280, 1920, 2560)
HERO_SRCSET = ", ".join(f"/assets/hero-{w}.webp {w}w" for w in HERO_W)
HERO_SIZES = "(max-width: 1600px) 100vw, 1600px"


# The only inline script (runs in <head> before the page paints): saved theme (dark unless the reader picked light, user 20-12), hiding images that fail to load
# (data-fb, instead of inline onerror handlers) and refusing to be framed by other sites (clickjacking).
HEAD_JS = ("try{var t=localStorage.getItem('bv-theme');document.documentElement.dataset.theme=(t==='light'?'light':'dark')}"
           "catch(e){document.documentElement.dataset.theme='dark'}"
           "document.addEventListener('error',function(e){var i=e.target;if(i.tagName==='IMG'&&i.dataset.fb){"
           "if(i.dataset.fb==='card')i.parentNode.classList.add('noimg');i.remove()}},true);"
           "if(top!==self){try{top.location=self.location}catch(e){}}")


def _csp():
    import base64, hashlib
    h = base64.b64encode(hashlib.sha256(HEAD_JS.encode()).digest()).decode()
    return "; ".join([
        "default-src 'self'",
        f"script-src 'self' 'sha256-{h}' https://gc.zgo.at https://giscus.app",
        "style-src 'self' 'unsafe-inline' https://giscus.app",
        "font-src 'self'",
        "img-src 'self' data: https:",
        f"connect-src 'self' https://{GOATCOUNTER}.goatcounter.com https://giscus.app",
        "frame-src https://giscus.app https://www.youtube.com https://www.youtube-nocookie.com https://player.vimeo.com",
        "worker-src 'self'", "manifest-src 'self'", "media-src 'self' https:",
        "object-src 'none'", "base-uri 'self'", "form-action 'self'", "upgrade-insecure-requests"])


CSP = _csp()


# how wide pictures are on screen, so the browser picks the smallest copy that is still sharp (09-12-2026)
CARD_SIZES = "(max-width: 640px) calc(100vw - 32px), (max-width: 980px) 46vw, 380px"
POST_HERO_SIZES = "(max-width: 1100px) calc(100vw - 32px), 1200px"
BODY_SIZES = "(max-width: 980px) calc(100vw - 32px), 860px"
WEBP_CACHE = os.path.join(HERE, "cache", "webp")
ORIG_OF = {}   # WebP copy -> the original picture (share previews keep the JPG/PNG)


def web_variants(site_path, widths=(480, 1200)):
    """/images/x.jpg -> WebP copies 480 px and 1200 px wide (made once in cache/webp/, copied into the site) and
    the size of the larger one, for srcset + width/height. None for remote, animated or unreadable pictures."""
    if not site_path or not site_path.startswith("/images/") or site_path.startswith("/images/thumbs/"):
        return None
    src = os.path.join(SITE, *site_path.lstrip("/").split("/"))
    try:
        im = Image.open(src)
        if getattr(im, "is_animated", False):     # GIFs keep moving
            return None
        W, H = im.size
    except Exception:
        return None
    os.makedirs(WEBP_CACHE, exist_ok=True)
    base = os.path.splitext(os.path.basename(src))[0]
    out = []
    for w in widths:
        w = min(w, W)
        name = f"{base}-w{w}.webp"
        cached = os.path.join(WEBP_CACHE, name)
        if not os.path.exists(cached):
            pic = im.convert("RGBA" if im.mode in ("RGBA", "LA", "P") else "RGB")
            if w < W:
                pic = pic.resize((w, round(H * w / W)), Image.LANCZOS)
            pic.save(cached, "WEBP", quality=80, method=6)
        dst = os.path.join(SITE, "images", name)
        if not os.path.exists(dst):
            shutil.copyfile(cached, dst)
        out.append((w, "/images/" + name))
        if w == W:
            break
    w, big = out[-1]
    for _, pth in out:
        ORIG_OF[pth] = site_path
    return {"src": big, "srcset": ", ".join(f"{p} {x}w" for x, p in out), "w": w, "h": round(H * w / W)}


def thumb_html(p, eager=False):
    # the picture at the top of a post is the biggest thing on screen: load it first; cards load when scrolled to
    load = ' fetchpriority="high"' if eager else ' loading="lazy"'
    if p.get("anim"):  # always the animated thumbnail (user 29-11: phones in battery saver / reduce-motion showed the still one)
        small = p.get("anim_small")
        if eager or not small:
            return f'<picture><img src="{esc(p["anim"])}" alt=""{load} decoding="async" width="800" height="450"></picture>'
        return (f'<picture><img src="{esc(small)}" srcset="{esc(small)} 480w, {esc(p["anim"])} 800w" '
                f'sizes="{CARD_SIZES}" alt=""{load} decoding="async" width="800" height="450"></picture>')
    if p["thumb"]:
        v = p.get("thumb_v")
        if v:
            return (f'<img src="{v["src"]}" srcset="{v["srcset"]}" sizes="{POST_HERO_SIZES if eager else CARD_SIZES}" '
                    f'alt=""{load} decoding="async" width="{v["w"]}" height="{v["h"]}" data-fb="card">')
        return (f'<img src="{esc(p["thumb"])}" alt=""{load} decoding="async" referrerpolicy="no-referrer" '
                f'data-fb="card">')
    return ""


def card_img(p):
    """the smallest picture for a post (cards, search results, saved list)"""
    if p.get("anim"):
        return p.get("anim_small") or p["anim"]
    v = p.get("thumb_v")
    if v:
        return v["srcset"].split(" ")[0]
    return p["thumb"] or ""


# guides that always stand first on the home page, in the blog list and on their topic page (user, 24-12-2026).
# Take a slug out to unpin it. The feed, the sitemap and next / previous stay in date order.
PINNED = ["bruziverse-uploader-windows-guide"]
PIN_CHIP = '<span class="chip">📌 Pinned</span> '


def card(p):
    t = thumb_html(p)
    thumb = f'<div class="thumb">{t}</div>' if t else f'<div class="thumb noimg">{ICONS.get(p["cat"], "✨")}</div>'
    return (f'<article class="card" style="{cat_style(p["cat"])}" data-cat="{esc(p["cat"])}" data-slug="{esc(p["slug"])}" data-m="{p["mins"]}" '
            f'data-t="{esc(p["title"].lower())}" data-q="{esc((p["title"] + " " + p["excerpt"] + " " + " ".join(p["tags"])).lower())}">'
            f'<a class="card-a" href="/blog/{p["slug"]}/">'
            f'{thumb}<div class="body"><span>{PIN_CHIP if p.get("pinned") else ""}<span class="chip">{ICONS.get(p["cat"], "")} {esc(p["cat"])}</span></span>'
            f'<h3>{esc(p["title"])}</h3><p>{esc(p["excerpt"])}</p>'
            f'<span class="meta">{p["date_h"]} · {p["mins"]} min read</span></div></a>'
            f'<button type="button" class="save" aria-pressed="false" aria-label="Save for later: {esc(p["title"])}">{ICON_SVG["bookmark"]}</button></article>')


def social_block():
    return f"""<div class="socials">
  <a class="social" href="{YOUTUBE}" target="_blank" rel="noopener"><span class="dot" style="background:#ff0033">▶</span><span>YouTube<small>@BruziVerse</small></span></a>
  <a class="social" href="{INSTAGRAM}" target="_blank" rel="noopener"><span class="dot" style="background:linear-gradient(45deg,#f59e0b,#ec4899,#a855f7)">◎</span><span>Instagram<small>@bruziverse</small></span></a>
  <a class="social" href="{FACEBOOK}" target="_blank" rel="noopener"><span class="dot" style="background:#1877f2">f</span><span>Facebook<small>BruziVerse</small></span></a>
  <a class="social" href="{X}" target="_blank" rel="noopener"><span class="dot" style="background:#111">𝕏</span><span>X<small>@BruziVerse</small></span></a>
  <a class="social" href="mailto:{EMAIL}"><span class="dot" style="background:#5b3fa0">✉</span><span>Email<small>{EMAIL}</small></span></a>
</div>"""


def youtube_videos(n=8):
    """latest public videos from the channel's RSS feed (cached, so a failed fetch keeps the last list)"""
    cache = os.path.join(HERE, "cache", "youtube_feed.xml")
    try:
        with urllib.request.urlopen(urllib.request.Request(
                f"https://www.youtube.com/feeds/videos.xml?channel_id={YT_CHANNEL}", headers=UA), timeout=20) as r:
            data = r.read()
        with open(cache, "wb") as f:
            f.write(data)
    except Exception as e:
        print("  youtube feed:", e)
        if not os.path.exists(cache):
            return []
        data = open(cache, "rb").read()
    out = []
    for m in re.finditer(rb"<entry>(.*?)</entry>", data, re.S):
        e = m.group(1).decode("utf-8", "replace")
        vid = re.search(r"<yt:videoId>([^<]+)", e)
        tit = re.search(r"<title>([^<]+)", e)
        if vid and tit:
            out.append({"id": vid.group(1), "title": html.unescape(tit.group(1)).replace(" #shorts", "")})
    return out[:n]


def enhance(body):
    """post body -> (html, headings for the TOC, FAQ pairs). Adds heading ids, turns the FAQ section into an
    accordion, boxes 'The takeaway', and wraps tables so they scroll on phones."""
    soup = BeautifulSoup(body, "html.parser")
    heads, used, faqs = [], set(), []
    for h in soup.find_all("h2"):
        txt = h.get_text(" ", strip=True)
        hid = re.sub(r"[^a-z0-9]+", "-", txt.lower()).strip("-")[:60] or "section"
        while hid in used:
            hid += "-x"
        used.add(hid)
        h["id"] = hid
        heads.append((hid, txt))
    for t in soup.find_all("table"):
        w = soup.new_tag("div", attrs={"class": "table-wrap"})
        t.wrap(w)
    for h in soup.find_all("h2"):
        title = h.get_text(" ", strip=True).lower()
        if title.startswith("frequently asked") or title == "faq" or title.startswith("faqs"):
            box = soup.new_tag("div", attrs={"class": "faq"})
            sib = h.find_next_sibling()
            cur = None
            while sib is not None and sib.name != "h2":
                nxt = sib.find_next_sibling()
                if sib.name == "h3":
                    det = soup.new_tag("details")
                    summ = soup.new_tag("summary")
                    summ.string = sib.get_text(" ", strip=True)
                    det.append(summ)
                    cur = soup.new_tag("div")
                    det.append(cur)
                    box.append(det)
                    faqs.append([summ.string, ""])
                    sib.decompose()
                elif cur is not None:
                    faqs[-1][1] += (" " if faqs[-1][1] else "") + sib.get_text(" ", strip=True)
                    cur.append(sib.extract())
                sib = nxt
            if faqs:
                h.insert_after(box)
        elif title.startswith("the takeaway") or title in ("takeaway", "the bottom line", "conclusion"):
            box = soup.new_tag("section", attrs={"class": "takeaway"})
            sib = h.find_next_sibling()
            h.wrap(box)
            while sib is not None and sib.name != "h2":
                nxt = sib.find_next_sibling()
                box.append(sib.extract())
                sib = nxt
    return str(soup), heads, faqs



# ---------------------------------------------------------------- build
def write(rel, text):
    p = os.path.join(SITE, rel)
    os.makedirs(os.path.dirname(p), exist_ok=True)
    with open(p, "w", encoding="utf-8", newline="\n") as f:
        f.write(text)


def assets():
    a = os.path.join(SITE, "assets")
    os.makedirs(a, exist_ok=True)
    global ASSET_V
    import hashlib
    css = minify_css(io_read(os.path.join(HERE, "theme", "style.css")))
    js = minify_js(io_read(os.path.join(HERE, "theme", "site.js")))
    ASSET_V = hashlib.sha1((css + js).encode()).hexdigest()[:10]
    write("assets/style.css", css)
    write("assets/site.js", js)
    write("sw.js", SERVICE_WORKER)
    fonts = os.path.join(HERE, "theme", "fonts")      # self-hosted Inter + Unbounded (see theme/style.css)
    os.makedirs(os.path.join(a, "fonts"), exist_ok=True)
    for f in os.listdir(fonts):
        shutil.copyfile(os.path.join(fonts, f), os.path.join(a, "fonts", f))
    # branding images are made once and cached in cache/brand-<hash>/; the hash covers the source files and the
    # settings below, so a new banner/logo (or new settings) re-makes them and the old folder is removed
    src_pic, src_ban = os.path.join(BRANDING, "profile_picture.png"), os.path.join(BRANDING, "banner.jpg")
    src_icon = os.path.join(BRANDING, "app-icon-1024.png")
    for f in ("logo-horizontal.svg", "logo-horizontal-light.svg"):   # header + footer logo (dark and light theme)
        shutil.copyfile(os.path.join(BRANDING, f), os.path.join(a, f))
    h = hashlib.sha1(f"brand-v7|{HERO_W}".encode())
    for p in (src_pic, src_ban, src_icon):
        with open(p, "rb") as f:
            h.update(f.read())
    bdir = os.path.join(HERE, "cache", "brand-" + h.hexdigest()[:10])
    if not os.path.isdir(bdir):
        for old in os.listdir(os.path.join(HERE, "cache")):
            if old.startswith("brand-"):
                shutil.rmtree(os.path.join(HERE, "cache", old), ignore_errors=True)
        os.makedirs(bdir)
        pic = Image.open(src_pic).convert("RGB")
        pic.resize((192, 192), Image.LANCZOS).save(os.path.join(bdir, "logo.jpg"), quality=90, optimize=True)  # 38-68 px on screen
        icon = Image.open(src_icon).convert("RGBA")   # brand kit app icon (rounded corners, transparent outside)
        icon.resize((96, 96), Image.LANCZOS).save(os.path.join(bdir, "favicon.png"), optimize=True)
        for s in (192, 512):   # 256-colour PNG (still PNG for iPhones); profile picture is square, so no see-through corners
            pic.resize((s, s), Image.LANCZOS).quantize(colors=256, method=Image.Quantize.MEDIANCUT,
                                                       dither=Image.Dither.FLOYDSTEINBERG).save(
                os.path.join(bdir, f"icon-{s}.png"), optimize=True)
        ban = Image.open(src_ban).convert("RGB")   # brand kit banner has no handle text, so nothing to remove
        ban.resize((1600, 900), Image.LANCZOS).save(os.path.join(bdir, "hero.jpg"), quality=82, optimize=True, progressive=True)
        # HD banner (user 29-11 "image is not clear, make it HD"): sharp WebP sizes so phones (about 1200 px wide
        # at 3x) and big screens each get a crisp copy
        from PIL import ImageFilter as _IF
        for bw in HERO_W:
            hb = ban.resize((bw, round(bw * ban.height / ban.width)), Image.LANCZOS) if bw < ban.width else ban.copy()
            hb.filter(_IF.UnsharpMask(radius=1.1, percent=55, threshold=2)).save(
                os.path.join(bdir, f"hero-{bw}.webp"), quality=90, method=6)
        w, h = ban.size
        ch = round(w * 630 / 1200)
        ban.crop((0, (h - ch) // 2, w, (h - ch) // 2 + ch)).resize((1200, 630), Image.LANCZOS).save(
            os.path.join(bdir, "og.jpg"), quality=85, optimize=True)
        galaxy_background().save(os.path.join(bdir, "galaxy.webp"), quality=80, method=6)
    for f in os.listdir(bdir):
        shutil.copyfile(os.path.join(bdir, f), os.path.join(a, f))


def io_read(p):
    with open(p, encoding="utf-8") as f:
        return f.read()


def minify_css(s):
    s = re.sub(r"/\*.*?\*/", "", s, flags=re.S)
    s = re.sub(r"\s+", " ", s)
    s = re.sub(r"\s*([{};,>])\s*", r"\1", s)
    return s.replace(";}", "}").strip()


def minify_js(s):
    s = re.sub(r"^\s*/\*.*?\*/\s*$", "", s, flags=re.S | re.M)   # block comments on their own lines
    s = re.sub(r"^\s*//.*$", "", s, flags=re.M)                     # whole-line // comments only (keeps URLs)
    return "\n".join(line.strip() for line in s.splitlines() if line.strip())


# offline + instant repeat visits. Pages: network-first (always fresh; the saved copy is used offline), last 40 kept.
# /images/ (hashed file names): cache-first. /assets/: cached copy at once, refreshed in the background.
# Only same-site files are cached (third-party fonts/thumbnails stay in the browser's normal cache).
SERVICE_WORKER = """const PAGES='bv-pages',STATIC='bv-static';
const trim=async(n,max)=>{const c=await caches.open(n),k=await c.keys();await Promise.all(k.slice(0,Math.max(0,k.length-max)).map(r=>c.delete(r)))};
self.addEventListener('install',e=>{self.skipWaiting();e.waitUntil(caches.open(PAGES).then(c=>c.addAll(['/','/blog/'])).catch(()=>{}))});
self.addEventListener('activate',e=>e.waitUntil((async()=>{for(const k of await caches.keys())if(k!==PAGES&&k!==STATIC)await caches.delete(k);
if(self.registration.navigationPreload)await self.registration.navigationPreload.enable();await trim(STATIC,250);await self.clients.claim()})()));
self.addEventListener('fetch',e=>{const r=e.request;if(r.method!=='GET')return;const u=new URL(r.url);
if(r.mode==='navigate'){e.respondWith((async()=>{try{const res=(await e.preloadResponse)||await fetch(r);const cp=res.clone();
e.waitUntil(caches.open(PAGES).then(c=>c.put(r,cp)).then(()=>trim(PAGES,40)));return res}
catch(_){return(await caches.match(r))||(await caches.match('/'))}})());return}
if(u.origin!==location.origin)return;
if(u.pathname.startsWith('/images/'))e.respondWith(caches.open(STATIC).then(c=>c.match(r).then(m=>m||fetch(r).then(res=>{if(res.ok)c.put(r,res.clone());return res}))));
else if(u.pathname.startsWith('/assets/'))e.respondWith(caches.open(STATIC).then(c=>c.match(r).then(m=>{const net=fetch(r).then(res=>{if(res.ok)c.put(r,res.clone());return res});
if(m){e.waitUntil(net.catch(()=>{}));return m}return net})))});
"""


def remove_banner_handles(ban):
    """user 29-11: remove the "@fahimbruzi | @bruziverse" line from the website banner. The text strip is covered
    with galaxy texture cloned (mirrored) from just below it, blended in with soft edges."""
    from PIL import ImageDraw, ImageFilter
    sx, sy = ban.width / 2560, ban.height / 1440          # coordinates measured on the 2560x1440 banner
    x0, y0, x1, y1 = int(1466 * sx), int(1022 * sy), int(2050 * sx), int(1086 * sy)
    import numpy as np
    h, w = y1 - y0, x1 - x0
    a = np.asarray(ban, dtype=np.float32)
    k = np.exp(-0.5 * (np.arange(-45, 46) / 15.0) ** 2); k /= k.sum()      # smooth rows sideways (no streaks)
    smooth = lambda r: np.stack([np.convolve(np.pad(r[:, c], 45, mode="edge"), k, mode="valid") for c in range(3)], 1)
    top = smooth(a[y0 + 1:y0 + 5, x0:x1].mean(0))                            # gap between the two text lines
    bot = smooth(a[y1:y1 + 4, x0:x1].mean(0))                                # just below the handle text
    t = np.linspace(0, 1, h, dtype=np.float32)[:, None, None]
    fill = top[None] * (1 - t) + bot[None] * t                                 # smooth vertical blend
    src = a[y1 + 4:y1 + 4 + h, x0:x1]                                          # nearby galaxy for stars/texture
    blur = np.asarray(Image.fromarray(src.astype(np.uint8)).filter(ImageFilter.GaussianBlur(4)), dtype=np.float32)
    fill = np.clip(fill + (src - blur) * 0.9, 0, 255).astype(np.uint8)
    patch = Image.fromarray(fill).filter(ImageFilter.GaussianBlur(0.6))
    mask = Image.new("L", (w, h), 0)
    f = int(10 * sx)
    ImageDraw.Draw(mask).rectangle((f, f // 2 + 2, x1 - x0 - f, h - f // 2 - 2), fill=255)
    mask = mask.filter(ImageFilter.GaussianBlur(f / 2))
    out = ban.copy()
    out.paste(patch, (x0, y0), mask)
    return out


def galaxy_background():
    """full-page galaxy background (dark theme), drawn once and cached: nebula clouds in the brand kit colours
    (cyan, violet, magenta), a milky-way band and a star field. Fixed seed, so every build makes the same file."""
    import random
    from PIL import ImageDraw, ImageFilter, ImageChops
    cache = os.path.join(HERE, "cache", "galaxy-v3.png")
    if not os.path.exists(cache):
        rnd = random.Random(7)
        W, H = 1800, 1100
        img = Image.new("RGB", (W, H), (7, 8, 26))
        # nebula clouds: big soft clouds, then smaller brighter knots for texture
        for col, n, (lo, hi), alpha, blur in (((80, 55, 200), 8, (300, 560), 60, 150), ((200, 50, 130), 6, (260, 460), 55, 140),
                                              ((40, 170, 200), 3, (200, 340), 38, 130), ((43, 29, 107), 6, (300, 520), 60, 150),
                                              ((125, 95, 245), 26, (60, 180), 70, 45), ((230, 80, 160), 18, (50, 150), 60, 40),
                                              ((60, 200, 225), 8, (40, 110), 45, 35)):
            layer = Image.new("RGB", (W, H), (0, 0, 0))
            d = ImageDraw.Draw(layer)
            for _ in range(n):
                cx, cy = rnd.randint(-100, W + 100), rnd.randint(-100, H + 100)
                if blur < 60:  # small knots cluster along the milky-way diagonal
                    t = rnd.random(); cx = int(t * W + rnd.gauss(0, 120)); cy = int(H * .85 - t * H * .7 + rnd.gauss(0, 110))
                rx, ry = rnd.randint(lo, hi), rnd.randint(lo // 2, hi)
                k = alpha / 255 * rnd.uniform(.5, 1)
                d.ellipse((cx - rx, cy - ry, cx + rx, cy + ry), fill=tuple(int(c * k) for c in col))
            img = ImageChops.add(img, layer.filter(ImageFilter.GaussianBlur(blur)))
        # milky-way band (diagonal), made of many faint dots, softened
        band = Image.new("RGB", (W, H), (0, 0, 0))
        d = ImageDraw.Draw(band)
        for _ in range(26000):
            t = rnd.random()
            x = t * W
            y = H * .85 - t * H * .7 + rnd.gauss(0, 85)
            v = rnd.randint(50, 170)
            d.point((x, y), fill=(v, int(v * .88), v))
        img = ImageChops.add(img, band.filter(ImageFilter.GaussianBlur(1.2)))
        img = ImageChops.add(img, band.filter(ImageFilter.GaussianBlur(28)))
        # stars: many faint points, a few bright ones with a soft halo
        d = ImageDraw.Draw(img)
        for _ in range(6000):
            x, y = rnd.randrange(W), rnd.randrange(H)
            v = int(rnd.uniform(60, 255) * (1 if rnd.random() < .2 else .6))
            tint = rnd.choice(((255, 255, 255), (255, 255, 255), (233, 213, 255), (251, 207, 232), (253, 230, 138)))
            c = tuple(int(t_ * v / 255) for t_ in tint)
            if rnd.random() < .025:
                d.ellipse((x - 1.5, y - 1.5, x + 1.5, y + 1.5), fill=c)
            else:
                d.point((x, y), fill=c)
        glow = img.filter(ImageFilter.GaussianBlur(2))
        img = ImageChops.lighter(img, glow)
        img.save(cache)
    return Image.open(cache).convert("RGB")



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
            thumb = ORIG_OF.get(m.group(1), m.group(1)) if m else None   # the original, not its WebP copy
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
            if date > now and not os.environ.get("BV_PREVIEW"):  # BV_PREVIEW=1: local preview build with scheduled posts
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
    SEARCH_COUNT[:] = [len(posts)]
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
                if key == "anim":   # card-size copy (cards show it 300-400 px wide): about half the download
                    small = thumbs.make_anim_small(src)
                    shutil.copyfile(small, os.path.join(SITE, "images", "thumbs", os.path.basename(small)))
                    p["anim_small"] = "/images/thumbs/" + os.path.basename(small)
            n_gen += 1
        else:
            p["thumb_v"] = web_variants(p["thumb"])
    print(f"  {n_gen} topic thumbnails (still + animated + card size)")
    by_slug = {p["slug"]: p for p in posts}
    pinned = [by_slug[x] for x in PINNED if x in by_slug]
    for p in pinned:
        p["pinned"] = True
    listed = pinned + [p for p in posts if not p.get("pinned")]   # the order used in lists
    cats = {}
    for p in listed:
        cats.setdefault(p["cat"], []).append(p)
    order = [c for c in FOOT_CATS if c in cats] + [c for c in cats if c not in FOOT_CATS]
    vids = youtube_videos()
    print(f"  {len(vids)} YouTube videos from the channel feed")

    # ------------------------------------------------ home
    # user 29-11: HD banner on top, topic buttons, then only the newest 8 posts
    latest = listed[:8]
    # redesign v3 (20-12-2026, user: "redesign with every plugin available, make it more interactive")
    rot_words = "|".join(order)
    hours = round(sum(p["mins"] for p in posts) / 60)
    stats = "".join(f'<div class="stat"><b data-count="{n}">{n}{suf}</b><span>{lbl}</span></div>' for n, suf, lbl in (
        (len(posts), "", "guides so far"), (len(order), "", "topics I write about"), (hours, "", "hours of reading"), (2017, "", "writing since")))
    slides = "".join(
        f'<article class="slide" style="{cat_style(p["cat"])}" data-slug="{esc(p["slug"])}"><a href="/blog/{p["slug"]}/">'
        f'<div class="s-img">{thumb_html(p) or ICONS.get(p["cat"], "✨")}</div>'
        f'<div class="s-txt"><span>{PIN_CHIP if p.get("pinned") else ""}<span class="chip">{ICONS.get(p["cat"], "")} {esc(p["cat"])}</span></span><h3>{esc(p["title"])}</h3>'
        f'<p>{esc(p["excerpt"])}</p><span class="meta">{p["date_h"]} · {p["mins"]} min read</span></div></a></article>'
        for p in latest)
    tabs = "".join(f'<button type="button" role="tab" id="tab-{cat_slug(c)}" aria-controls="tp-{cat_slug(c)}" '
                   f'aria-selected="{"true" if i == 0 else "false"}" tabindex="{0 if i == 0 else -1}" style="{cat_style(c)}">'
                   f'<span class="e">{ICONS.get(c, "")}</span>{esc(c)} <small>{len(cats[c])}</small></button>'
                   for i, c in enumerate(order))
    panels = "".join(f'<div class="tpanel" role="tabpanel" id="tp-{cat_slug(c)}" aria-labelledby="tab-{cat_slug(c)}" style="{cat_style(c)}"{"" if i == 0 else " hidden"}>'
                     f'<p class="blurb">{esc(CAT_BLURB.get(c, ""))}</p><div class="grid four">{"".join(card(q) for q in cats[c][:4])}</div>'
                     f'<a class="more" href="/category/{cat_slug(c)}/">All {len(cats[c])} {esc(c)} posts →</a></div>'
                     for i, c in enumerate(order))
    vid_html = ("<div class=\"vids\">" + "".join(
        f'<a class="vid" href="https://www.youtube.com/watch?v={v["id"]}" data-yt="{esc(v["id"])}" target="_blank" rel="noopener"><div class="t">'
        f'<img src="https://i.ytimg.com/vi/{v["id"]}/hqdefault.jpg" alt="" loading="lazy" width="480" height="360"></div>'
        f'<h3>{esc(v["title"])}</h3></a>' for v in vids) + "</div>") if vids else ""
    watch = f"""<section class="section reveal"><div class="wrap"><div class="watch">
  <div class="top"><div><h2>Watch me on YouTube</h2>
  <p>Quick AI tips, food, fitness and fun Shorts, new every day. Tap one to play it right here.</p></div>
  <a class="btn yt" href="{YOUTUBE}?sub_confirmation=1" target="_blank" rel="noopener">▶ Subscribe on YouTube</a></div>
  {vid_html}
  {social_block()}
</div></div></section>"""
    follow = f"""<section class="section tight reveal"><div class="wrap">
  <div class="panel follow"><div><h2>Let's stay in touch</h2>
    <p>I post new guides every morning and Shorts every day. Follow me wherever you hang out, or add BruziVerse to your phone like an app.</p></div>
    <div class="follow-list"><a class="btn small yt" href="{YOUTUBE}" target="_blank" rel="noopener">YouTube</a>
    <a class="btn small" href="{INSTAGRAM}" target="_blank" rel="noopener">Instagram</a>
    <a class="btn small" href="{FACEBOOK}" target="_blank" rel="noopener">Facebook</a>
    <a class="btn small" href="{X}" target="_blank" rel="noopener">X</a>
    <a class="btn small" href="/feed.xml">RSS</a>
    <button type="button" class="btn small primary install-btn" hidden>⬇ Install the app</button></div></div>
</div></section>"""
    shop = json.load(open(os.path.join(CONTENT, "shop.json"), encoding="utf-8"))
    dig = (shop.get("digital") or [None])[0]
    shop_band = f"""<section class="section tight reveal"><div class="wrap"><a class="shop-band" href="/shop/">
  <img src="/shop/{esc(dig["shots"][0])}" alt="The {esc(dig["name"])} app window" loading="lazy" width="700" height="441">
  <div><span class="chip">💾 Something I made</span><h2>{esc(dig["name"])}</h2><p>{esc(dig["tagline"])} {esc(dig["desc"])}</p>
  <span class="price"><b>₹{dig["price"]}</b>{f' <s>₹{dig["was"]}</s>' if dig.get("was") else ""} <small>{esc(dig["billing"])}</small></span>
  <span class="btn primary small">See the app →</span></div></a></div></section>""" if dig else ""
    home = f"""<section class="hero2">
  <div class="banner"><picture><source type="image/webp" sizes="{HERO_SIZES}" srcset="{HERO_SRCSET}">
    <img src="/assets/hero.jpg" alt="BruziVerse: Life Outside the Wall, by Mohamed Fahim (Bruzi). AI and tech, food, fitness, lifestyle and ASMR." width="1600" height="900" fetchpriority="high"></picture></div>
  <div class="wrap bar-wrap"><div class="hero-bar"><div><h1>Vanakkam, I'm <span class="grad-text">Bruzi</span> 👋</h1>
    <p>I write simple, practical guides on <span class="rotator" data-words="{esc(rot_words)}">{esc(order[0])}</span> for life in India. New ones every morning, from Chennai.</p></div>
    <div class="btns"><a class="btn primary" href="/blog/">Start reading</a>
    <button class="btn random-btn" type="button">{ICON_SVG["dice"]} Surprise me</button>
    <a class="btn yt" href="{YOUTUBE}?sub_confirmation=1" target="_blank" rel="noopener">▶ Subscribe</a></div></div>
    <div class="stats">{stats}</div>
</div></section>
<section class="section tight reveal"><div class="wrap"><div class="hello">
  <img src="/assets/logo.jpg" alt="Bruzi" width="96" height="96" loading="lazy">
  <div><h2>Hi, glad you're here</h2>
  <p>BruziVerse started as a small blog I wrote in Chennai back in 2017. Today it's where I share what I learn about AI, money, food, fitness and life, in plain words, the way I'd explain it to a friend.</p>
  <p>Got a question, or a topic you want me to cover? <a href="https://ig.me/m/bruziverse" target="_blank" rel="noopener">Message me on Instagram</a>.</p>
  <p class="sign">Bruzi</p></div></div></div></section>
<section class="section tight" id="resume" hidden><div class="wrap">
  <div class="section-head"><div><h2>Pick up where you left off</h2><p>Saved on this device only.</p></div><button class="more link-btn saved-btn" type="button">Saved and history →</button></div>
  <div class="resume-row"></div>
</div></section>
<section class="section tight"><div class="wrap">
  <div class="section-head"><div><h2>New this morning</h2><p>My latest guides{", with one pinned at the front" if pinned else ""}. Swipe, or use the arrows.</p></div>
    <div class="rail-nav"><button class="icon-btn prev" type="button" aria-label="Previous post">←</button><button class="icon-btn next" type="button" aria-label="Next post">→</button></div></div>
  <div class="rail" tabindex="0" aria-label="Newest posts" aria-roledescription="carousel">{slides}</div>
  <div class="dots" aria-hidden="true"></div>
</div></section>
<section class="section tight reveal"><div class="wrap">
  <div class="section-head"><div><h2>What are you into today?</h2><p>Pick a topic and I'll show you my newest guides on it.</p></div><a class="more" href="/blog/">All {len(posts)} posts →</a></div>
  <div class="tabs" role="tablist" aria-label="Topics">{tabs}</div>
  {panels}
</div></section>
{shop_band}
{watch}
{follow}"""
    site_ld = json.dumps([
        {"@context": "https://schema.org", "@type": "WebSite", "name": NAME, "url": URL + "/", "description": TAGLINE,
         "inLanguage": "en-IN", "potentialAction": {"@type": "SearchAction", "target": URL + "/blog/?q={search_term_string}",
                                                     "query-input": "required name=search_term_string"}},
        {"@context": "https://schema.org", "@type": "Person", "name": "Mohamed Fahim", "alternateName": "Bruzi", "url": URL + "/about/",
         "image": URL + "/assets/icon-512.png", "sameAs": [YOUTUBE, INSTAGRAM, FACEBOOK, X]}], ensure_ascii=False)
    write("index.html", shell(NAME, home, desc=f"{TAGLINE}. Practical guides on AI & tech, business, food, fitness, style, life, social media and travel by Mohamed Fahim (Bruzi).",
                              nav="Home", page="home", extra_head=(
        f'<link rel="preload" as="image" type="image/webp" fetchpriority="high" imagesizes="{HERO_SIZES}" '
        f'imagesrcset="{HERO_SRCSET}">\n'
        f'<script type="application/ld+json">{site_ld}</script>\n')))

    # ------------------------------------------------ blog index
    filt = "".join(f'<button type="button" aria-pressed="false" data-c="{esc(c)}">{ICONS.get(c, "")} {esc(c)} <small>{len(cats[c])}</small></button>'
                   for c in order)
    blog = f"""<section class="list-head"><div class="wrap">
  <div class="eyebrow">The blog</div><h1>Everything I've written</h1>
  <p>{len(posts)} guides on AI, business, food, fitness, style, life, social media and travel, from my first posts in 2017 to this morning's.</p>
</div></section>
<section class="section tight"><div class="wrap">
  <div class="toolbar"><label class="sr-only" for="q">Search posts</label><input id="q" class="search" type="search" placeholder="Search posts…">
    <div style="display:flex;gap:10px;align-items:center"><span class="count-note" id="count"></span>
    <label class="sr-only" for="sort">Sort posts</label><select id="sort" class="sort"><option value="new">Newest first</option><option value="old">Oldest first</option><option value="az">A to Z</option><option value="short">Quick reads first</option></select>
    <div class="view-sw" role="group" aria-label="Layout"><button type="button" class="icon-btn" data-view="grid" aria-pressed="true" aria-label="Grid view">{ICON_SVG["grid"]}</button><button type="button" class="icon-btn" data-view="list" aria-pressed="false" aria-label="List view">{ICON_SVG["list"]}</button></div></div></div>
  <div class="filters" role="group" aria-label="Filter by topic"><button type="button" class="on" aria-pressed="true" data-c="">All <small>{len(posts)}</small></button>{filt}</div>
  <div class="filters mine" role="group" aria-label="Your posts"><button type="button" class="tog" id="only-saved" aria-pressed="false">{ICON_SVG["bookmark"]} Saved only</button><button type="button" class="tog" id="hide-read" aria-pressed="false">✓ Hide posts I've read</button></div>
  <div class="grid" id="posts">{"".join(card(p) for p in listed)}</div>
  <p id="none" hidden style="color:var(--muted)">No posts match that search. Try a shorter word.</p>
  <div class="load-more"><button class="btn" type="button" id="more">Load more posts</button></div>
</div></section>"""
    write("blog/index.html", shell("Blog", blog, desc=f"All {len(posts)} BruziVerse blog posts: practical guides on AI, business, food, fitness, style, life, social media and travel.",
                                   path="/blog/", nav="Blog", page="blog"))

    # ------------------------------------------------ category pages
    for c, items in cats.items():
        others = "".join(f'<a class="chip" style="{cat_style(o)}" href="/category/{cat_slug(o)}/">{ICONS.get(o, "")} {esc(o)}</a>' for o in order if o != c)
        bc = json.dumps({"@context": "https://schema.org", "@type": "BreadcrumbList", "itemListElement": [
            {"@type": "ListItem", "position": 1, "name": "Home", "item": URL + "/"},
            {"@type": "ListItem", "position": 2, "name": "Blog", "item": URL + "/blog/"},
            {"@type": "ListItem", "position": 3, "name": c, "item": f"{URL}/category/{cat_slug(c)}/"}]}, ensure_ascii=False)
        cpage = f"""<section class="list-head"><div class="wrap">
  <nav class="crumbs" aria-label="Breadcrumb"><a href="/">Home</a> › <a href="/blog/">Blog</a> › {esc(c)}</nav>
  <div class="dot-title" style="{cat_style(c)};margin-top:18px"><span class="e">{ICONS.get(c, "")}</span><div class="eyebrow" style="color:var(--c)">{len(items)} posts</div></div>
  <h1>{esc(c)}</h1><p>{esc(CAT_BLURB.get(c, ""))}</p>
</div></section>
<section class="section tight"><div class="wrap">
  <div class="grid">{"".join(card(q) for q in items)}</div>
  <h2 style="margin:56px 0 14px;font-size:22px">More topics</h2><div class="follow-list">{others}</div>
</div></section>"""
        write(f"category/{cat_slug(c)}/index.html", shell(c, cpage, desc=f"BruziVerse {c} guides: {CAT_BLURB.get(c, '')}",
                                                          path=f"/category/{cat_slug(c)}/", nav="Blog", page="category",
                                                          extra_head=f'<script type="application/ld+json">{bc}</script>\n'))

    # ------------------------------------------------ privacy
    write("privacy/index.html", shell("Privacy", f"""<section class="section"><div class="wrap page-box"><div class="prose">
  <h1>Privacy policy</h1><p>Last updated: {dt.date.today():%d %B %Y}</p>
  <p>BruziVerse (bruziverse.com) is a personal blog by Mohamed Fahim. This page explains what happens to your information when you visit.</p>
  <h2>What we collect</h2><p>This website does not ask you to log in, does not set cookies of its own and does not run advertising.
  The site is hosted on GitHub Pages, which may keep standard server logs (such as IP addresses) for security; see GitHub's privacy statement.
  Fonts are served from this website itself. Video thumbnails on the home page are loaded from YouTube (i.ytimg.com).</p>
  <h2>Settings saved in your browser</h2><p>If you switch between the dark and light theme or change the text size, that choice is saved in
  your own browser (local storage) so the site remembers it next time. It never leaves your device.</p>
  <h2>Listen to a post</h2><p>The “Listen” button uses your browser's built-in text-to-speech voice. The text is read on your device and is not sent to us.</p>
  <h2>Visitor statistics</h2><p>We count page views with GoatCounter, a privacy-friendly analytics service that does not use cookies
  and does not track you across websites. It records things like the page visited, the referring site, browser type, screen size
  and country, in aggregate. See GoatCounter's privacy policy for details.</p>
  <h2>Comments</h2><p>Comments under posts use giscus, which stores them as GitHub Discussions. To comment you sign in with your
  GitHub account, and your comment and GitHub username are public. GitHub's privacy statement applies.</p>
  <h2>Links and sharing</h2><p>Share buttons are plain links. Nothing is sent to social networks unless you click one. Links to YouTube, Instagram,
  Facebook and other sites are covered by those sites' own privacy policies.</p>
  <h2>Contact</h2><p>Questions? Email <a href="mailto:{EMAIL}">{EMAIL}</a>.</p>
</div></div></section>""", desc="BruziVerse privacy policy: no cookies or ads, privacy-friendly visitor counts, how comments and saved theme settings work.", path="/privacy/"))

    # ------------------------------------------------ BruziVerse Uploader for Android: its privacy policy (linked from the app and Google Play)
    write("uploader/privacy/index.html", shell("BruziVerse Uploader privacy policy", f"""<section class="section"><div class="wrap page-box"><div class="prose">
  <h1>BruziVerse Uploader for Android: privacy policy</h1><p>Last updated: 23 December 2026</p>
  <p>BruziVerse Uploader (“the app”) is made by BruziVerse (Mohamed Fahim), Chennai, India. Contact: <a href="mailto:{EMAIL}">{EMAIL}</a></p>
  <h2>What the app keeps</h2><p>The app has no server of its own and no account with us. Everything it keeps stays on your phone, in the app's own storage:</p>
  <ul><li>your settings (folders, days and times, where Shorts go, language and look)</li>
  <li>the plan of which video goes out when, and what has been uploaded</li>
  <li>the name of your YouTube channel, to show it in the app</li>
  <li>your Google Gemini key, if you add one</li>
  <li>whether you unlocked Pro, and the times of this week's uploads (for the free plan's limit of 10 a week)</li>
  <li>small pictures of your videos for the lists</li></ul>
  <p>The app does not back this up to any cloud. Uninstalling the app deletes all of it.</p>
  <h2>What leaves your phone, and where it goes</h2>
  <ul><li><b>YouTube (Google).</b> When the app uploads, it sends the video you chose, its title, description, tags and thumbnail to your own YouTube channel through the YouTube Data API, after you sign in with Google. The Reach page reads the view, like and comment counts of your channel's videos from YouTube. The app uses YouTube API Services: see the <a href="https://www.youtube.com/t/terms" rel="noopener">YouTube Terms of Service</a> and <a href="https://policies.google.com/privacy" rel="noopener">Google's Privacy Policy</a>. The app never sees your Google password; Google's own sign-in screen handles it.</li>
  <li><b>Google Gemini (only if you add your own key).</b> When you press “Write with AI”, the video's working title and the notes you typed go to Google's Gemini service to write a title and description.</li>
  <li><b>Instagram, Facebook, TikTok.</b> The app never posts there for you. When you tap “Post now”, Android's share sheet hands the video to that app on your phone, and you post it yourself.</li>
  <li><b>Google Play (only if you buy Pro).</b> The purchase happens on Google Play's own payment screen, under Google's terms. The app asks Google Play only whether this Google account owns the Pro unlock, and keeps that yes or no on the phone. It never sees your card or payment details.</li>
  <li><b>Your Windows PC (only if you use “Connect to my PC”).</b> The app opens your own BruziVerse Uploader for Windows on your home Wi-Fi.</li></ul>
  <p>We (BruziVerse) receive none of this data. The app has no ads, no analytics and no tracking.</p>
  <h2>Your control</h2>
  <ul><li>Remove the app's access to your YouTube account at any time: in the app, Settings &gt; YouTube account &gt; Sign out, or in your Google Account at <a href="https://myaccount.google.com/permissions" rel="noopener">myaccount.google.com/permissions</a>.</li>
  <li>Delete everything the app keeps by uninstalling it, or in Android Settings &gt; Apps &gt; BruziVerse Uploader &gt; Storage &gt; Clear storage.</li>
  <li>Videos already uploaded are in your YouTube channel; delete or change them in YouTube Studio.</li></ul>
  <h2>Children</h2><p>The app is for creators aged 18 and over and is not made for children.</p>
  <h2>Changes</h2><p>If this policy changes, the new version will be on this page with a new date.</p>
</div></div></section>""", desc="Privacy policy of the BruziVerse Uploader Android app: what stays on your phone, what goes to YouTube and Google, and how to remove access.", path="/uploader/privacy/"))

    # ------------------------------------------------ BruziVerse Uploader guides (interactive page + PDF, made from app screenshots; linked from the apps and two blog posts)
    gsrc = os.path.join(CONTENT, "uploader-guide")
    if os.path.isdir(gsrc):
        shutil.copytree(gsrc, os.path.join(SITE, "uploader", "guide"), dirs_exist_ok=True)

    write("site.webmanifest", json.dumps({"name": "BruziVerse", "short_name": "BruziVerse", "start_url": "/",
                                          "description": TAGLINE, "display": "standalone", "background_color": "#07081a",
                                          "theme_color": "#07081a",
                                          "icons": [{"src": "/assets/icon-192.png", "sizes": "192x192", "type": "image/png"},
                                                    {"src": "/assets/icon-512.png", "sizes": "512x512", "type": "image/png"}]}))

    # ------------------------------------------------ posts
    def related(p):
        tags = {t.lower() for t in p["tags"]}
        scored = []
        for q in posts:
            if q is p:
                continue
            s = 2 * len(tags & {t.lower() for t in q["tags"]}) + (3 if q["cat"] == p["cat"] else 0)
            if s:
                scored.append((s, q["date"], q))
        scored.sort(key=lambda x: (x[0], x[1]), reverse=True)
        return [{**q, "pinned": False} for _, _, q in scored[:3]]   # no "Pinned" mark in Keep reading

    for i, p in enumerate(posts):
        newer, older = (posts[i - 1] if i else None), (posts[i + 1] if i + 1 < len(posts) else None)
        rel = related(p)
        if p.get("anim") or (p["thumb"] and p["thumb"].startswith("/images/")):
            hero = f'<div class="post-hero">{thumb_html(p, eager=True)}</div>'
        else:
            hero = ""
        pager = '<nav class="pager" aria-label="More posts">' + (f'<a href="/blog/{newer["slug"]}/"><small>← Newer</small>{esc(newer["title"])}</a>' if newer else "<span></span>") + \
                (f'<a class="next" href="/blog/{older["slug"]}/"><small>Older →</small>{esc(older["title"])}</a>' if older else "<span></span>") + "</nav>"
        tags = ('<div class="tags">' + "".join(f'<a class="pill" href="/blog/?q={urllib.parse.quote(t)}">#{esc(t)}</a>' for t in p["tags"]) + "</div>") if p["tags"] else ""
        p_body, heads, faqs = enhance(p["body"])
        toc_list = "".join(f'<li><a href="#{h}">{esc(t)}</a></li>' for h, t in heads)
        toc = f'<nav class="toc" aria-label="In this post"><strong>In this post</strong><ol>{toc_list}</ol></nav>' if len(heads) >= 3 else ""
        purl = urllib.parse.quote(f"{URL}/blog/{p['slug']}/", safe="")
        ptxt = urllib.parse.quote(p["title"], safe="")
        share = f"""<div class="share"><span>Share</span>
  <a href="https://wa.me/?text={ptxt}%20{purl}" target="_blank" rel="noopener" style="--b:#0f7a3f">WhatsApp</a>
  <a href="https://www.facebook.com/sharer/sharer.php?u={purl}" target="_blank" rel="noopener" style="--b:#1565d8">Facebook</a>
  <a href="https://x.com/intent/post?text={ptxt}&amp;url={purl}&amp;via=BruziVerse" target="_blank" rel="noopener" style="--b:#111">X</a>
  <a href="https://www.linkedin.com/sharing/share-offsite/?url={purl}" target="_blank" rel="noopener" style="--b:#0a66c2">LinkedIn</a>
  <a href="https://t.me/share/url?url={purl}&amp;text={ptxt}" target="_blank" rel="noopener" style="--b:#17739e">Telegram</a>
  <button type="button" class="copy copy-link">{ICON_SVG["link"]} Copy link</button></div>"""
        tools = f"""<div class="tools" role="toolbar" aria-label="Reading tools">
  <button type="button" class="tool save-post" aria-pressed="false">{ICON_SVG["bookmark"]}<span class="lbl">Save</span></button>
  <button type="button" class="tool listen" aria-pressed="false">{ICON_SVG["listen"]}<span class="lbl">Listen</span></button>
  <button type="button" class="tool" data-size="-1" aria-label="Smaller text">A−</button><button type="button" class="tool" data-size="1" aria-label="Larger text">A+</button>
  <span class="sep"></span>
  <button type="button" class="tool native-share">{ICON_SVG["share"]}<span class="lbl">Share</span></button>
  <button type="button" class="tool copy-link">{ICON_SVG["link"]}<span class="lbl">Copy link</span></button>
  <button type="button" class="tool print-btn">{ICON_SVG["print"]}<span class="lbl">Print</span></button>
  <button type="button" class="tool focus-btn" aria-pressed="false" title="Focus mode (F)">{ICON_SVG["focus"]}<span class="lbl">Focus</span></button></div>"""
        crumbs = (f'<nav class="crumbs post-crumbs" aria-label="Breadcrumb"><a href="/">Home</a> › <a href="/blog/">Blog</a> › '
                  f'<a href="/category/{cat_slug(p["cat"])}/">{esc(p["cat"])}</a></nav>')
        img_abs = URL + (p["thumb"] if p["thumb"] and p["thumb"].startswith("/") else "/assets/og.jpg")
        ld = [{"@context": "https://schema.org", "@type": "BlogPosting", "headline": p["title"], "description": p["excerpt"],
               "image": img_abs, "datePublished": p["date"].isoformat(), "dateModified": p["date"].isoformat(),
               "inLanguage": "en-IN", "articleSection": p["cat"], "keywords": ", ".join(p["tags"]),
               "wordCount": p["mins"] * 220,
               "author": {"@type": "Person", "name": "Mohamed Fahim", "url": URL + "/about/"},
               "publisher": {"@type": "Organization", "name": NAME, "logo": {"@type": "ImageObject", "url": URL + "/assets/icon-512.png"}},
               "mainEntityOfPage": f"{URL}/blog/{p['slug']}/"},
              {"@context": "https://schema.org", "@type": "BreadcrumbList", "itemListElement": [
                  {"@type": "ListItem", "position": 1, "name": "Home", "item": URL + "/"},
                  {"@type": "ListItem", "position": 2, "name": p["cat"], "item": f"{URL}/category/{cat_slug(p['cat'])}/"},
                  {"@type": "ListItem", "position": 3, "name": p["title"], "item": f"{URL}/blog/{p['slug']}/"}]}]
        if faqs:
            ld.append({"@context": "https://schema.org", "@type": "FAQPage", "mainEntity": [
                {"@type": "Question", "name": str(q), "acceptedAnswer": {"@type": "Answer", "text": a}} for q, a in faqs if a]})
        ld_s = json.dumps(ld, ensure_ascii=False).replace("</", "<\\/")
        side = f"""<aside class="post-side">{toc}
  <div class="side-card"><h4>📺 Watch me on YouTube</h4><p>A new Short every day on AI, food, fitness and life.</p><a class="btn small yt" href="{YOUTUBE}?sub_confirmation=1" target="_blank" rel="noopener">Subscribe</a></div></aside>"""
        body = f"""<div class="progress" id="progress"></div>
<article class="wrap post" data-slug="{esc(p["slug"])}" data-t="{esc(p["title"])}" data-c="{esc(p["cat"])}" data-i="{esc(card_img(p))}" data-m="{p["mins"]}">
  <div class="left-pill" aria-hidden="true"></div>
  {crumbs}
  <header class="post-head"><span class="chip" style="{cat_style(p["cat"])}">{ICONS.get(p["cat"], "")} {esc(p["cat"])}</span><h1>{esc(p["title"])}</h1>
  <p class="dek">{esc(p["excerpt"])}</p>
  <div class="byline"><img src="/assets/logo.jpg" alt="" width="40" height="40"><span>By <strong>Mohamed Fahim (Bruzi)</strong></span><span>·</span>
  <time datetime="{p["date"].date().isoformat()}">{p["date_h"]}</time><span>·</span><span>{p["mins"]} min read</span></div></header>
  {hero}
  <div class="post-layout"><div class="post-main">
  {tools}
  {f'<div class="toc-inline">{toc}</div>' if toc else ""}
  <div class="prose">{p_body}</div>
  {tags}
  <div class="helpful" data-slug="{esc(p["slug"])}"><span>Did this help you?</span><button type="button" class="btn small" data-v="yes">👍 Yes</button><button type="button" class="btn small" data-v="no">👎 Not really</button><span class="thanks" hidden>Thank you! It tells me what to write more of.</span></div>
  {share}
  <div class="author"><img src="/assets/logo.jpg" alt="" width="68" height="68"><div><strong>Written by Bruzi (Mohamed Fahim)</strong>
  <p>Hi, I'm the person behind BruziVerse. I write these guides from Chennai and post Shorts every day on <a href="{YOUTUBE}" target="_blank" rel="noopener">YouTube</a> and Reels on <a href="{INSTAGRAM}" target="_blank" rel="noopener">Instagram</a>. If this helped, say hi there. <a href="/about/">More about me</a>.</p></div></div>
  {pager}
  {f'''<section class="comments"><h2>Comments</h2><p>Questions or your own tips? Comment below (sign in with GitHub), or message me on
  <a href="{INSTAGRAM}" target="_blank" rel="noopener">Instagram</a>.</p>
  <div id="giscus" data-repo="{GISCUS['repo']}" data-repo-id="{GISCUS['repo_id']}" data-category="{GISCUS['category']}"
   data-category-id="{GISCUS['category_id']}" data-mapping="pathname" data-strict="1" data-reactions-enabled="1" data-emit-metadata="0"
   data-input-position="top" data-lang="en" data-loading="lazy"></div></section>''' if GISCUS else ""}
  </div>{side}</div>
</article>
{f'<section class="section related"><div class="wrap"><div class="section-head"><div><h2>Keep reading</h2><p>More guides like this one.</p></div><a class="more" href="/category/{cat_slug(p["cat"])}/">More {esc(p["cat"])} →</a></div><div class="grid">{"".join(card(q) for q in rel)}</div></div></section>' if rel else ""}"""
        write(f"blog/{p['slug']}/index.html", shell(p["title"], body, desc=p["excerpt"], path=f"/blog/{p['slug']}/",
                                                    image=p["thumb"] if p["thumb"] and p["thumb"].startswith("/images/") else None,
                                                    nav="Blog", kind="article", page="post",
                                                    extra_head=(f'<meta property="article:published_time" content="{p["date"].isoformat()}">\n'
                                                                f'<meta property="article:section" content="{esc(p["cat"])}">\n'
                                                                f'<script type="application/ld+json">{ld_s}</script>\n')))

    # ------------------------------------------------ search index
    write("search.json", json.dumps([{"t": p["title"], "u": f"/blog/{p['slug']}/", "s": p["slug"], "c": p["cat"], "col": CAT_HEX.get(p["cat"], "#a855f7"),
                                      "e": p["excerpt"], "k": " ".join(p["tags"]), "i": card_img(p), "d": p["date_h"], "m": p["mins"],
                                      "ic": ICONS.get(p["cat"], "✨")} for p in posts], ensure_ascii=False, separators=(",", ":")))

    # ------------------------------------------------ about / contact / 404
    about = f"""<section class="section"><div class="wrap page-box">
  <div class="eyebrow">About</div><h1>Hi, I'm <span class="grad-text">Bruzi</span> 👋</h1>
  <div class="prose">
  <p>I'm Mohamed Fahim, also known as Bruzi, and this is <strong>BruziVerse: {TAGLINE}</strong>.</p>
  <p>BruziVerse brings smart everyday living into one place:</p>
  <ul>
    <li><strong>🤖 AI &amp; Tech:</strong> simple AI prompts, tools and tech hacks that save time and make daily life easier.</li>
    <li><strong>🚀 Business:</strong> startup ideas, side hustles and growing online.</li>
    <li><strong>🍛 Food:</strong> honest food reviews, tasty finds and practical meal ideas.</li>
    <li><strong>💪 Fitness:</strong> workouts, calorie and nutrition experiments, and real-life healthy habits.</li>
    <li><strong>👔 Style:</strong> men's fashion, outfits and grooming that work.</li>
    <li><strong>💜 Life:</strong> love, friendship, stress and growing up.</li>
    <li><strong>📱 Social Media:</strong> growing on YouTube and Instagram, captions and content ideas.</li>
    <li><strong>🌴 Travel:</strong> practical guides for trips across India.</li>
    <li><strong>🎧 ASMR Shorts:</strong> quick, relaxing and satisfying visual and sound moments.</li>
  </ul>
  <p>This website started life as <em>Bruzi blog</em> back in 2017, where I wrote about fashion, food, business, love and life in Chennai. Those posts live on here in the <a href="/blog/">blog</a>, alongside everything new.</p>
  <p><strong>Eat well. Work smart. Stay fit. Relax, all with Bruzi.</strong></p>
  </div>
  <div style="margin-top:30px">{social_block()}</div>
</div></section>"""
    write("about/index.html", shell("About", about, desc="About Mohamed Fahim (Bruzi), the Chennai creator behind BruziVerse: practical guides and daily videos on AI, business, food, fitness, style and life.", path="/about/", nav="About"))

    contact = f"""<section class="section"><div class="wrap page-box">
  <div class="eyebrow">Contact</div><h1>Let's <span class="grad-text">work together</span></h1>
  <p style="color:var(--muted);font-size:19px">Collaborations, brand deals and business enquiries are welcome. Email me and I'll get back to you.</p>
  <a class="btn primary" href="mailto:{EMAIL}" style="margin:8px 0 10px">✉ {EMAIL}</a>
  <div class="contact-grid">
  <a class="social" href="mailto:{EMAIL}?subject=Collaboration"><span class="dot" style="background:#7c3aed">🤝</span><span>Brand collaboration<small>Sponsored videos and posts</small></span></a>
  <a class="social" href="{FACEBOOK}" target="_blank" rel="noopener"><span class="dot" style="background:#1877f2">f</span><span>Facebook<small>BruziVerse</small></span></a>
  <a class="social" href="https://ig.me/m/bruziverse" target="_blank" rel="noopener"><span class="dot" style="background:linear-gradient(45deg,#f59e0b,#ec4899,#a855f7)">◎</span><span>Instagram DM<small>@bruziverse</small></span></a>
  <a class="social" href="{YOUTUBE}" target="_blank" rel="noopener"><span class="dot" style="background:#ff0033">▶</span><span>YouTube<small>@BruziVerse</small></span></a>
  <a class="social" href="{X}" target="_blank" rel="noopener"><span class="dot" style="background:#111">𝕏</span><span>X<small>@BruziVerse</small></span></a>
  </div>
</div></section>"""
    write("contact/index.html", shell("Contact", contact, desc="Contact BruziVerse for brand collaborations, sponsored videos and business enquiries. Email or message @bruziverse on Instagram.", path="/contact/", nav="Contact"))

    write("404.html", shell("Page not found", f"""<section class="section"><div class="wrap page-box" style="text-align:center">
  <h1 style="font-size:72px;margin:0" class="grad-text">404</h1><p style="color:var(--muted);font-size:18px">This page drifted outside the wall.</p>
  <p><a class="btn primary" href="/">Back home</a> <a class="btn" href="/blog/">Browse the blog</a> <button class="btn search-btn" type="button">Search</button></p></div></section>""", path="/404.html"))

    # ------------------------------------------------ shop (user 20-12: "add shop and digital product BruziVerse Uploader";
    # "dont mention merch now": merch in shop.json stays, merch_html is kept for later but not shown)
    shop = json.load(open(os.path.join(CONTENT, "shop.json"), encoding="utf-8"))
    os.makedirs(os.path.join(SITE, "shop"), exist_ok=True)
    for f in os.listdir(os.path.join(CONTENT, "shop")):
        shutil.copyfile(os.path.join(CONTENT, "shop", f), os.path.join(SITE, "shop", f))
    def digital_html(d):
        shots = "".join(f'<button type="button" class="shot" aria-label="View screenshot {i + 1} full size"><img src="/shop/{esc(x)}" alt="{esc(d["name"])} screenshot {i + 1}" loading="{"eager" if i == 0 else "lazy"}" width="1400" height="881"></button>'
                        for i, x in enumerate(d["shots"]))
        live = d.get("status") == "live" and d.get("url")
        buy = (f'<a class="btn primary" href="{esc(d["url"])}" target="_blank" rel="noopener">{esc(d.get("button") or "Buy")} · ₹{d["price"]}</a>' if live
               else f'<a class="btn" href="mailto:{EMAIL}?subject={urllib.parse.quote("Notify me: " + d["name"])}">Notify me</a>')
        return f"""<article class="dprod" data-k="digital" id="{esc(d["id"])}">
  <div class="dp-shots"><div class="shotrail">{shots}</div><p class="hint-s">Tap a screenshot to see it bigger.</p></div>
  <div class="dp-info"><div class="dp-name"><img src="/shop/{esc(d["logo"])}" alt="" width="56" height="56"><div><span class="chip">💾 Digital product · Windows app{f' · Version {esc(d["version"])}' if d.get("version") else ""}</span><h2>{esc(d["name"])}</h2></div></div>
    <p class="tag">{esc(d["tagline"])}</p><p>{esc(d["desc"])}</p>
    <div class="price"><b>₹{d["price"]}</b>{f' <s>₹{d["was"]}</s>' if d.get("was") else ""} <small>{esc(d["billing"])}</small></div>
    {buy}
    {f'<p class="new-in"><strong>New in version {esc(d.get("version", ""))}</strong></p><ul class="ticks">{"".join(f"<li>{esc(x)}</li>" for x in d["new"])}</ul>' if d.get("new") else ""}
    <ul class="ticks">{"".join(f"<li>{esc(x)}</li>" for x in d["features"])}</ul>
    <div class="needs"><strong>What you need</strong>{"".join(f'<span class="pill">{esc(x)}</span>' for x in d["needs"])}</div>
    <p class="fine">{esc(d["note"])}</p></div>
</article>"""
    def merch_html(m):
        opts = "".join(f'<button type="button" aria-pressed="{"true" if i == 0 else "false"}">{esc(o)}</button>' for i, o in enumerate(m.get("options", [])))
        live = m.get("status") == "live" and m.get("url")
        price = f'₹{m["price"]}' if m.get("price") else "Price coming soon"
        act = (f'<a class="btn small primary" href="{esc(m["url"])}" target="_blank" rel="noopener">Buy</a>' if live
               else f'<a class="btn small notify" href="mailto:{EMAIL}?subject={urllib.parse.quote("Notify me: " + m["name"])}" data-name="{esc(m["name"])}">Notify me</a>')
        return (f'<article class="mcard" data-k="merch" style="--c:{esc(m.get("color", "#7c3aed"))}"><div class="mock"><span>{m.get("emoji", "✨")}</span>'
                f'<em>{"Available" if live else "Coming soon"}</em></div><div class="body"><h3>{esc(m["name"])}</h3><p>{esc(m["desc"])}</p>'
                f'{f"<div class=opts role=group aria-label=Options>{opts}</div>" if opts else ""}<div class="mrow"><b>{price}</b>{act}</div></div></article>')
    digs = shop.get("digital", [])
    shop_ld = json.dumps([{"@context": "https://schema.org", "@type": "Product", "name": d["name"], "description": d["desc"],
                           "image": URL + "/shop/" + d["shots"][0], "brand": {"@type": "Brand", "name": NAME},
                           "offers": {"@type": "Offer", "price": str(d["price"]), "priceCurrency": "INR", "url": d.get("url") or URL + "/shop/",
                                      "availability": "https://schema.org/InStock" if d.get("status") == "live" else "https://schema.org/PreOrder"}}
                          for d in digs], ensure_ascii=False).replace("</", "<\\/")
    shop_page = f"""<section class="list-head"><div class="wrap">
  <h1>BruziVerse <span class="grad-text">Shop</span></h1>
  <p>Things I made to make a creator's life easier. Right now that's one app.</p>
</div></section>
<section class="section tight"><div class="wrap">
  {"".join(digital_html(d) for d in digs)}
</div></section>"""
    write("shop/index.html", shell("Shop", shop_page, desc="BruziVerse shop: the BruziVerse Uploader, a Windows app that schedules your YouTube videos, Shorts, Instagram Reels and Facebook Reels.",
                                   path="/shop/", nav="Shop", page="shop", extra_head=f'<script type="application/ld+json">{shop_ld}</script>\n'))

    # ------------------------------------------------ feed, sitemap, robots, CNAME
    items = "".join(f"""<item><title>{esc(p["title"])}</title><link>{URL}/blog/{p["slug"]}/</link><guid>{URL}/blog/{p["slug"]}/</guid>
<pubDate>{format_datetime(p["date"])}</pubDate><category>{esc(p["cat"])}</category><description>{esc(p["excerpt"])}</description></item>""" for p in posts[:30])
    write("feed.xml", f"""<?xml version="1.0" encoding="UTF-8"?><rss version="2.0"><channel><title>{NAME}</title><link>{URL}/</link>
<description>{TAGLINE}</description><language>en-in</language>{items}</channel></rss>""")
    today = dt.date.today().isoformat()
    urls = ([("/", today), ("/blog/", today), ("/shop/", today), ("/about/", None), ("/contact/", None), ("/privacy/", None), ("/uploader/privacy/", "2026-12-23"), ("/uploader/guide/windows/", "2026-12-23"), ("/uploader/guide/android/", "2026-12-23")]
            + [(f"/category/{cat_slug(c)}/", today) for c in cats]
            + [(f"/blog/{p['slug']}/", p["date"].date().isoformat()) for p in posts])
    write("sitemap.xml", '<?xml version="1.0" encoding="UTF-8"?><urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">'
          + "".join(f"<url><loc>{URL}{u}</loc>{f'<lastmod>{m}</lastmod>' if m else ''}</url>" for u, m in urls) + "</urlset>")
    write("robots.txt", f"User-agent: *\nAllow: /\nSitemap: {URL}/sitemap.xml\n")
    write("CNAME", "bruziverse.com\n")
    write("google5cb7460349a3f734.html", "google-site-verification: google5cb7460349a3f734.html")  # Search Console ownership (Play Console website check); keep it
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
