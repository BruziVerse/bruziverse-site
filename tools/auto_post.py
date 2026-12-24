"""BruziVerse daily auto post.

Once a day: find today's trending topics, pick one that fits the blog, write a
1,700-2,000 word post, check it, and save it to content/new/<category>/ so the
next site build publishes it. auto-post.ps1 (repo root) runs this and then
publish.ps1.

Who writes the text (tools/auto_post_config.json -> "writers", tried in order):
  "claude"  Claude Code installed on this PC (`claude -p`). Uses your Claude plan,
            no API key, no extra bill. Can search the web while writing.
  "claude_key"  the Claude API with your own key: works without a Claude plan, Anthropic bills what is used.
            Needs the `anthropic` package, which the Blog Maker app brings along (blog-engine.exe).
  "gemini"  Google Gemini API with Google Search, with your own key from Google AI Studio.
Keys are typed into the Blog Maker app and kept encrypted for this Windows user, outside this folder.

Checks before anything is saved:
  - the topic is not one the site already covered (titles + this tool's log)
  - body is between min_words and max_words (one fix-up try)
  - a "Sources" list at the end with at least 2 links that actually open
  - no run of 12+ words copied from any source page (one rewrite try)
  - category is one the site knows
If any check fails, nothing is saved and the reason goes in the log.

Turn it off: set "enabled": false in tools/auto_post_config.json (you can edit
that file on github.com from your phone; the PC pulls before each run), or run
tools\\auto_post_off.ps1 on the PC.

Standard library only (except "claude_key"), so it runs with the same Python as build.py.
Usage:  python tools/auto_post.py            (normal daily run)
        python tools/auto_post.py --dry-run  (does everything, saves nothing)
        python tools/auto_post.py --force    (run even if today's post exists)
        python tools/auto_post.py --draft    (keep the post in tools/drafts until it is published)
        python tools/auto_post.py --topic "your idea" [--category Food]   (your own topic instead of a trend)
        python tools/auto_post.py --publish tools/drafts/<file>.md        (put a draft on the site)
"daily_mode": "draft" in the config makes the daily run keep a draft too. The window for all this is the
BruziVerse Blog Maker app.
"""
import base64
import datetime as dt
import html
import json
import os
import re
import shutil
import subprocess
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
import xml.etree.ElementTree as ET

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
CONTENT = os.path.join(ROOT, "content")
CONFIG = os.path.join(ROOT, "tools", "auto_post_config.json")
LOG = os.path.join(CONTENT, "auto_post_log.json")
DRAFTS = os.path.join(ROOT, "tools", "drafts")
IST = dt.timezone(dt.timedelta(hours=5, minutes=30))
UA = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/126 Safari/537.36"

CATS = {  # category name -> folder, must match build.py NEW_CATS
    "AI & Tech": "ai-tech", "Business": "business", "Food": "food",
    "Health & Fitness": "health-fitness", "Love & Life": "love-life",
    "Social Media": "social-media", "Style": "style", "Travel": "travel",
}

DEFAULT_CONFIG = {
    "enabled": True,
    "daily_mode": "publish",
    "writers": ["claude", "gemini"],
    "trend_regions": ["IN", "US"],
    "min_words": 1700,
    "max_words": 2000,
    "niches": "AI tools and tech tips, creator tools and growing on YouTube/Instagram, food and recipes, "
              "fitness and healthy habits, lifestyle, ASMR, gadgets, money-smart everyday tips, travel in India",
    "avoid": "politics, elections, government disputes, wars, deaths, accidents, crimes, court cases, disasters, "
             "religion disputes, gossip about private people, betting or gambling, adult content, "
             "medical treatment claims",
    "claude_model": "",
    "claude_key_model": "claude-opus-5-6",
    "gemini_model": "gemini-2.5-flash-lite",
    "timeout_minutes": 15,
}

DRY = "--dry-run" in sys.argv
FORCE = "--force" in sys.argv


def arg(name):
    return sys.argv[sys.argv.index(name) + 1].strip() if name in sys.argv[:-1] else ""


OWN, OWN_CAT, PUBLISH = arg("--topic")[:300], arg("--category"), arg("--publish")


def say(*a):
    print(*a, flush=True)


def now_ist():
    return dt.datetime.now(IST)


# ---------------------------------------------------------------- config + log

def load_config():
    cfg = dict(DEFAULT_CONFIG)
    if os.path.exists(CONFIG):
        with open(CONFIG, encoding="utf-8-sig") as f:
            cfg.update(json.load(f))
    if cfg["gemini_model"] == "gemini-2.5-flash":       # retired in December 2026; -lite still searches with a free key
        cfg["gemini_model"] = DEFAULT_CONFIG["gemini_model"]
    return cfg


def load_log():
    if os.path.exists(LOG):
        with open(LOG, encoding="utf-8-sig") as f:
            return json.load(f)
    return []


def add_log(entry):
    if DRY:
        say("[dry run] log entry:", json.dumps(entry, ensure_ascii=False)[:400])
        return
    log = load_log()
    log.append(entry)
    with open(LOG, "w", encoding="utf-8", newline="\n") as f:
        json.dump(log[-400:], f, ensure_ascii=False, indent=1)


# ---------------------------------------------------------------- what the site already has

def front_matter(path):
    text = open(path, encoding="utf-8-sig").read()
    m = re.match(r"^---\s*\n(.*?)\n---\s*\n", text, re.S)
    meta = {}
    if m:
        for line in m.group(1).splitlines():
            if ":" in line:
                k, v = line.split(":", 1)
                meta[k.strip().lower()] = v.strip().strip('"')
    return meta


def existing_posts():
    titles, slugs = [], set()
    for d, _, files in os.walk(os.path.join(CONTENT, "new")):
        for f in files:
            if f.endswith(".md"):
                meta = front_matter(os.path.join(d, f))
                titles.append(meta.get("title", f[:-3]))
                slugs.add(meta.get("slug") or re.sub(r"^\d+-", "", f[:-3]))
    pj = os.path.join(CONTENT, "posts.json")
    if os.path.exists(pj):
        try:
            for p in json.load(open(pj, encoding="utf-8-sig")):
                if isinstance(p, dict):
                    titles.append(html.unescape(str(p.get("title", ""))))
                    if p.get("slug"):
                        slugs.add(p["slug"])
        except ValueError:
            pass
    return [t for t in titles if t], slugs


STOP = set("a an the and or of to in on for with your you how what why is are best guide 2025 2026 2027 tips "
           "india indian from at by this that it its new top ways can do does vs".split())


def words_of(s):
    return {w for w in re.findall(r"[a-z0-9]+", s.lower()) if w not in STOP and len(w) > 2}


def too_close(title, titles, limit=0.6):
    a = words_of(title)
    if not a:
        return None
    for t in titles:
        b = words_of(t)
        if b and len(a & b) / len(a | b) >= limit:
            return t
    return None


# ---------------------------------------------------------------- web helpers

def get(url, timeout=20, limit=3_000_000):
    req = urllib.request.Request(url, headers={"User-Agent": UA, "Accept-Language": "en-IN,en;q=0.9"})
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return r.status, r.read(limit).decode(r.headers.get_content_charset() or "utf-8", "replace")


def page_text(htm):
    htm = re.sub(r"(?is)<(script|style|noscript|svg|template)[^>]*>.*?</\1>", " ", htm)
    return html.unescape(re.sub(r"<[^>]+>", " ", htm))


def trends(regions):
    """Google Trends 'trending now' RSS: today's rising searches with a few news links each."""
    ns = {"ht": "https://trends.google.com/trending/rss"}
    out = []
    for geo in regions:
        try:
            _, xml = get(f"https://trends.google.com/trending/rss?geo={urllib.parse.quote(geo)}")
            root = ET.fromstring(xml)
        except Exception as e:  # noqa: BLE001 - one region failing should not stop the run
            say(f"  trends {geo}: could not read ({e})")
            continue
        for it in root.iter("item"):
            news = []
            for n in it.findall("ht:news_item", ns):
                news.append({"title": html.unescape(n.findtext("ht:news_item_title", "", ns)),
                             "url": n.findtext("ht:news_item_url", "", ns),
                             "source": n.findtext("ht:news_item_source", "", ns)})
            out.append({"query": it.findtext("title", ""), "region": geo,
                        "traffic": it.findtext("ht:approx_traffic", "", ns), "news": news[:3]})
        say(f"  trends {geo}: {sum(1 for t in out if t['region'] == geo)} topics")
    return out


# ---------------------------------------------------------------- writers

class WriterError(Exception):
    pass


def ask_claude(prompt, cfg, research=True):
    exe = shutil.which("claude")
    if not exe:
        raise WriterError("Claude Code (claude) is not installed or not on PATH")
    args = [exe, "-p", "--output-format", "json", "--no-session-persistence",
            "--strict-mcp-config", "--disallowedTools", "Bash,Edit,Write,MultiEdit,NotebookEdit,Task"]
    if research:
        args += ["--allowedTools", "WebSearch,WebFetch"]
    if cfg.get("claude_model"):
        args += ["--model", cfg["claude_model"]]
    try:
        r = subprocess.run(args, input=prompt, capture_output=True, text=True, encoding="utf-8",
                           timeout=int(cfg["timeout_minutes"]) * 60, cwd=os.path.join(ROOT, "tools"))
    except subprocess.TimeoutExpired:
        raise WriterError("Claude Code took too long")
    try:
        data = json.loads(r.stdout)
    except ValueError:
        raise WriterError("Claude Code gave no answer: " + (r.stderr or r.stdout)[-300:])
    if data.get("is_error") or not data.get("result"):
        raise WriterError("Claude Code error: " + str(data.get("result") or data.get("subtype"))[:300])
    return data["result"]


# keys: one small file, encrypted by Windows for this user (DPAPI), never inside the website folder
KEYS = os.path.join(os.environ.get("BBM_DATA") or os.path.join(os.path.dirname(ROOT), "apps", "BruziVerse-Blog-Maker", "data"),
                    "keys.json")


def dpapi(data, lock):
    import ctypes
    from ctypes import wintypes

    class Blob(ctypes.Structure):
        _fields_ = [("n", wintypes.DWORD), ("p", ctypes.POINTER(ctypes.c_char))]
    a, b = Blob(len(data), ctypes.cast(ctypes.create_string_buffer(data, len(data)), ctypes.POINTER(ctypes.c_char))), Blob()
    f = ctypes.windll.crypt32.CryptProtectData if lock else ctypes.windll.crypt32.CryptUnprotectData
    if not f(ctypes.byref(a), None, None, None, None, 1, ctypes.byref(b)):
        raise WriterError("Windows could not open the saved API key. Save it again in the Blog Maker app.")
    out = ctypes.string_at(b.p, b.n)
    ctypes.windll.kernel32.LocalFree(ctypes.cast(b.p, ctypes.c_void_p))
    return out


def load_keys():
    try:
        with open(KEYS, encoding="utf-8") as f:
            return json.load(f)
    except (OSError, ValueError):
        return {}


def stored_key(name):
    k = load_keys().get(name)
    return dpapi(base64.b64decode(k), False).decode() if k else ""


def save_key(name, key):
    """from the app, which sends the key through stdin; an empty one removes it. A key the service refuses is not kept."""
    if name not in ("claude", "gemini"):
        return 2
    old = load_keys()

    def put(keys):
        os.makedirs(os.path.dirname(KEYS), exist_ok=True)
        with open(KEYS + ".part", "w", encoding="utf-8") as f:
            json.dump(keys, f)
        os.replace(KEYS + ".part", KEYS)
    if not key:
        put({k: v for k, v in old.items() if k != name})
        say("KEY REMOVED")
        return 0
    if not re.fullmatch(r"[\x21-\x7e]{20,400}", key):
        say("KEY REFUSED|That does not look like an API key. Copy the whole key and try again.")
        return 1
    put({**old, name: base64.b64encode(dpapi(key.encode(), True)).decode()})
    try:
        check_claude_key(load_config()) if name == "claude" else check_gemini_key(load_config())
    except KeyRefused as e:
        put(old)
        say(f"KEY REFUSED|{e}")
        return 1
    except WriterError as e:
        say(f"KEY SAVED|Saved, but it could not be checked: {e}")
        return 0
    say("KEY SAVED|The key works.")
    return 0


class KeyRefused(WriterError):
    pass


# ---- Claude with an API key (official SDK, inside blog-engine.exe)

PRICES = {"claude-opus-5-6": (4, 20, 0.2), "claude-sonnet-5-6": (2, 10, 0.1)}  # dollars per million tokens: in, out, cache read
SEARCH_PRICE = 0.01
spent = {"usd": 0.0}


def claude_client(cfg):
    key = stored_key("claude")
    if not key:
        raise WriterError("none is saved")
    try:
        import anthropic
    except ImportError:
        raise WriterError("writing with a Claude API key needs the BruziVerse Blog Maker app")
    os.environ.pop("ANTHROPIC_AUTH_TOKEN", None)
    return anthropic, anthropic.Anthropic(api_key=key, base_url=os.environ.get("BBM_CLAUDE_URL") or "https://api.anthropic.com",
                                          timeout=int(cfg["timeout_minutes"]) * 60)


def claude_call(cfg, f):
    """f(client), with every way it can go wrong said in plain words"""
    anthropic, client = claude_client(cfg)
    try:
        return f(client)
    except anthropic.AuthenticationError:
        raise KeyRefused("Anthropic does not accept this Claude API key")
    except anthropic.NotFoundError:
        raise WriterError(f"this Claude API key cannot use {cfg['claude_key_model']}")
    except anthropic.RateLimitError:
        raise WriterError("the Claude API key is at its limit for now, try again later")
    except anthropic.APIStatusError as e:
        if e.status_code == 402 or "credit balance" in str(e.message).lower():
            raise WriterError("the Claude API account has no credits left. Add some at platform.claude.com, under Billing")
        raise WriterError(f"Claude API {e.status_code}: {str(e.message)[:300]}")
    except anthropic.APIConnectionError:
        raise WriterError("no connection to the Claude API")


def check_claude_key(cfg):
    claude_call(cfg, lambda c: c.models.retrieve(cfg["claude_key_model"]))      # free


def ask_claude_key(prompt, cfg, research=True):
    model, end = cfg["claude_key_model"], time.time() + int(cfg["timeout_minutes"]) * 60
    more, messages, blocks = {}, [{"role": "user", "content": prompt}], []
    if research:
        more["tools"] = [
            {"type": "web_search_20260318", "name": "web_search", "max_uses": 8, "response_inclusion": "excluded",
             "user_location": {"type": "approximate", "country": "IN", "timezone": "Asia/Kolkata"}},
            {"type": "web_fetch_20260318", "name": "web_fetch", "max_uses": 8, "max_content_tokens": 15000,
             "response_inclusion": "excluded"}]

    def turn(client):
        # "default" fallbacks: when a safety check stops the model by mistake, another Claude model answers
        with client.beta.messages.stream(model=model, max_tokens=64000, messages=messages, output_config={"effort": "medium"},
                                         betas=["server-side-fallback-2026-07-01"], fallbacks="default", **more) as s:
            return s.get_final_message()

    while True:
        r = claude_call(cfg, turn)
        u, (p_in, p_out, p_read) = r.usage, PRICES.get(model, PRICES["claude-opus-5-6"])
        spent["usd"] += ((u.input_tokens + 1.25 * (u.cache_creation_input_tokens or 0)) * p_in + (u.cache_read_input_tokens or 0) * p_read
                         + u.output_tokens * p_out) / 1e6 + (u.server_tool_use.web_search_requests if u.server_tool_use else 0) * SEARCH_PRICE
        blocks += r.content
        if r.stop_reason != "pause_turn":
            break
        if time.time() > end or any(b.type == "fallback" for b in r.content):
            raise WriterError("the Claude API took too long")
        messages.append({"role": "assistant", "content": r.content})        # a long search: the API goes on where it was
        if r.container:
            more["container"] = r.container.id
    if r.stop_reason == "refusal":
        raise WriterError("Claude did not want to write about this topic")
    if r.stop_reason != "end_turn":
        raise WriterError(f"the answer was cut off ({r.stop_reason})")
    parts = [""]        # text between two searches is a remark, the longest piece is the answer
    for b in blocks:
        if b.type == "text":
            parts[-1] += b.text
        elif "tool" in b.type:
            parts.append("")
    text = max(parts, key=len)
    if not text.strip():
        raise WriterError("the Claude API gave no text")
    return text


def check_gemini_key(cfg):
    req = urllib.request.Request(f"https://generativelanguage.googleapis.com/v1beta/models/{urllib.parse.quote(cfg['gemini_model'])}",
                                 headers={"x-goog-api-key": stored_key("gemini")})
    try:
        urllib.request.urlopen(req, timeout=30).close()
    except urllib.error.HTTPError as e:
        if e.code in (400, 401, 403):
            raise KeyRefused("Google does not accept this Gemini API key")
        raise WriterError(f"Gemini answered {e.code}")
    except OSError:
        raise WriterError("no connection to Google")


def ask_gemini(prompt, cfg, research=True):
    key = stored_key("gemini") or os.environ.get("GEMINI_API_KEY", "").strip()
    if not key:
        raise WriterError("no key is saved")
    body = {"contents": [{"role": "user", "parts": [{"text": prompt}]}],
            "generationConfig": {"temperature": 0.8, "maxOutputTokens": 8192}}
    if research:
        body["tools"] = [{"google_search": {}}]
    url = (f"https://generativelanguage.googleapis.com/v1beta/models/"
           f"{urllib.parse.quote(cfg['gemini_model'])}:generateContent")
    req = urllib.request.Request(url, data=json.dumps(body).encode(), method="POST",
                                 headers={"Content-Type": "application/json", "x-goog-api-key": key})
    try:
        with urllib.request.urlopen(req, timeout=int(cfg["timeout_minutes"]) * 60) as r:
            data = json.load(r)
    except urllib.error.HTTPError as e:
        raise WriterError(f"Gemini HTTP {e.code}: {e.read()[:300]!r}")
    except Exception as e:  # noqa: BLE001
        raise WriterError(f"Gemini: {e}")
    try:
        return "".join(p.get("text", "") for p in data["candidates"][0]["content"]["parts"])
    except (KeyError, IndexError):
        raise WriterError("Gemini gave no text: " + json.dumps(data)[:300])


WRITERS = {"claude": ask_claude, "claude_key": ask_claude_key, "gemini": ask_gemini}
NAMES = {"claude": "Claude plan", "claude_key": "Claude API key", "gemini": "Gemini"}


def ask(prompt, cfg, state, research=True):
    """Use the writer that worked last; otherwise try each in order."""
    order = ([state["writer"]] if state.get("writer") else []) + [w for w in cfg["writers"] if w != state.get("writer")]
    errors = []
    for w in order:
        if w not in WRITERS:
            continue
        try:
            text = WRITERS[w](prompt, cfg, research)
            state["writer"] = w
            return text
        except WriterError as e:
            errors.append(f"{NAMES[w]}: {e}")
            say(f"  {NAMES[w]} could not write: {e}")
    raise WriterError("; ".join(errors) or "no writer configured")


def json_from(text):
    m = re.search(r"\{.*\}", text, re.S)
    if not m:
        raise ValueError("no JSON in answer")
    return json.loads(m.group(0))


# ---------------------------------------------------------------- picking the topic

def pick_topic(trend_list, covered, cfg, state, exclude):
    lines = []
    for i, t in enumerate(trend_list[:60]):
        news = "; ".join(n["title"] for n in t["news"][:2])
        lines.append(f"{i}. {t['query']} [{t['region']}, {t['traffic']} searches] {news}")
    trend_text = "\n".join(lines) or "(today's trend list could not be read)"
    prompt = f"""You choose today's blog topic for BruziVerse (bruziverse.com), an Indian lifestyle and tech blog.
Blog niches: {cfg['niches']}.
Site categories (use exactly one): {', '.join(CATS)}.

Today's trending searches (Google Trends):
{trend_text}

Pick the ONE trending item that best fits the blog's niches and can become a genuinely useful,
practical 1,700-2,000 word article (a how-to, explainer, buyer's guide or tips post tied to the trend).
Never pick anything about: {cfg['avoid']}.
If no trending item fits, search the web for what is trending this week inside the blog's niches
and pick the most popular niche topic instead (set "trend_index" to null).

Do NOT pick a topic the site already covered. Recent and existing titles:
{chr(10).join('- ' + t for t in covered[-150:])}
{('Also do not pick: ' + '; '.join(exclude)) if exclude else ''}

Answer with JSON only, no other text:
{{"trend_index": <number or null>, "trend": "<the trending search or niche trend>",
 "title": "<working title, plain and specific, under 70 characters>",
 "angle": "<one sentence: what the reader gets>", "category": "<one site category>",
 "why_trending": "<one sentence>"}}"""
    t = json_from(ask(prompt, cfg, state, research=True))
    if not isinstance(t.get("title"), str) or not t["title"].strip() or not t.get("angle"):
        raise ValueError("the answer had no title or angle")
    t["trend"] = str(t.get("trend") or t["title"])
    return t


def own_topic(idea, category, cfg, state):
    """the user's own idea -> the same fields pick_topic gives"""
    prompt = f"""A blogger wants a post for BruziVerse (bruziverse.com), an Indian lifestyle and tech blog, about this idea:
"{idea}"

Site categories (use exactly one): {', '.join(CATS)}.
Keep to the idea; only make it clear and specific. Answer with JSON only, no other text:
{{"title": "<working title, plain and specific, under 70 characters>",
 "angle": "<one sentence: what the reader gets>", "category": "<one site category>"}}"""
    t = json_from(ask(prompt, cfg, state, research=False))
    t.update(trend=idea, trend_index=None, why_trending="the blogger's own topic")
    if category in CATS:
        t["category"] = category
    if t.get("category") not in CATS or not t.get("title") or not t.get("angle"):
        raise ValueError("the topic could not be prepared")
    return t


# ---------------------------------------------------------------- writing + checks

FORMAT = """Reply in exactly this format and nothing else:
TITLE: <title, under 70 characters, no clickbait>
SLUG: <lowercase-words-with-hyphens>
EXCERPT: <one or two sentences for the post card, under 200 characters>
TAGS: <4 to 7 tags, comma separated>
---
<the article in Markdown>"""


def write_post(topic, trend_item, cfg, state):
    news = ""
    if trend_item and trend_item.get("news"):
        news = "News links about this trend (read them for facts, never copy their wording):\n" + \
               "\n".join(f"- {n['title']} ({n['source']}): {n['url']}" for n in trend_item["news"])
    prompt = f"""Write today's BruziVerse blog post (bruziverse.com, Indian readers, friendly and practical).

Topic: {topic['title']}
Trend: {topic['trend']} ({topic.get('why_trending', '')})
Reader gets: {topic['angle']}
Category: {topic['category']}
{news}

Rules:
- Research the topic on the web first so facts are current and correct. Do not invent numbers,
  prices, dates, quotes or studies. If you are not sure of a fact, leave it out.
- Write everything in your own words. Never copy sentences from any page; at most one short
  quote, in quotation marks, credited to its source.
- Length: the article body (not counting the Sources list) must be {cfg['min_words'] + 100} to
  {cfg['max_words'] - 80} words. Count carefully.
- Open with 2-3 short paragraphs that say why this matters right now. No H1 heading.
- Then 5-8 sections with "## " headings, short paragraphs, bullet lists or numbered steps where useful,
  real examples for India (rupees, Indian apps and shops) where they fit.
- Add a "## Quick answers" section with 3-4 common questions as bold lines and short answers.
- End with "## Sources" listing 3 to 6 web pages you actually used, one per line as
  "- [Page title](https://full-url)". Only real, working URLs.
- No mention of being an AI. No "In conclusion". No emojis.

{FORMAT}"""
    return ask(prompt, cfg, state, research=True)


def parse_post(text):
    text = text.strip().strip("`")
    m = re.search(r"TITLE:\s*(.+?)\n\s*SLUG:\s*(.+?)\n\s*EXCERPT:\s*(.+?)\n\s*TAGS:\s*(.+?)\n\s*---\s*\n(.*)", text, re.S)
    if not m:
        raise ValueError("answer was not in the expected format")
    title, slug, excerpt, tags, body = (g.strip() for g in m.groups())
    slug = re.sub(r"[^a-z0-9]+", "-", slug.lower()).strip("-")[:80] or \
        re.sub(r"[^a-z0-9]+", "-", title.lower()).strip("-")[:80]
    body = re.sub(r"^#\s+.*\n+", "", body)  # drop a stray H1
    return {"title": title.strip('"'), "slug": slug, "excerpt": excerpt.strip('"'),
            "tags": tags, "body": body.strip() + "\n"}


def split_sources(body):
    m = re.search(r"(?im)^#{2,3}\s*sources\s*$", body)
    if not m:
        return body, ""
    return body[:m.start()], body[m.start():]


def count_words(md):
    md = re.sub(r"\[([^\]]*)\]\([^)]*\)", r"\1", md)
    return len(re.findall(r"[A-Za-z0-9\u0900-\u0DFF][\w'\u0900-\u0DFF-]*", md))


def live_sources(src_md):
    urls = list(dict.fromkeys(re.findall(r"\((https?://[^)\s]+)\)", src_md) or re.findall(r"https?://\S+", src_md)))
    live, texts = [], {}
    for u in urls[:8]:
        try:
            status, htm = get(u, timeout=20)
            if 200 <= status < 400:
                live.append(u)
                texts[u] = page_text(htm)
        except Exception as e:  # noqa: BLE001
            say("  source did not open:", u, f"({type(e).__name__})")
    return urls, live, texts


def shingles(text, n=12):
    w = re.findall(r"[a-z0-9']+", text.lower())
    return {" ".join(w[i:i + n]) for i in range(len(w) - n + 1)}


def copied_runs(body, texts):
    mine = shingles(body)
    hits = []
    for u, t in texts.items():
        same = mine & shingles(t)
        if same:
            hits.append((u, sorted(same)[:3]))
    return hits


def remove_dead_sources(src_md, live):
    keep = [ln for ln in src_md.splitlines()
            if not re.search(r"https?://", ln) or any(u in ln for u in live)]
    return "\n".join(keep).strip() + "\n"


# ---------------------------------------------------------------- saving

def next_file(cat_dir, slug):
    os.makedirs(cat_dir, exist_ok=True)
    nums = [int(m.group(1)) for f in os.listdir(cat_dir) if (m := re.match(r"(\d+)-", f))]
    return os.path.join(cat_dir, f"{max(nums, default=0) + 1}-{slug}.md")


def save(post, topic, when, draft=False):
    if draft:
        os.makedirs(DRAFTS, exist_ok=True)
        path = os.path.join(DRAFTS, f"{when:%Y%m%d-%H%M}-{post['slug']}.md")
    else:
        path = next_file(os.path.join(CONTENT, "new", CATS[topic["category"]]), post["slug"])
    fm = (f'---\ntitle: "{post["title"].replace(chr(34), chr(39))}"\nslug: {post["slug"]}\n'
          f'category: {topic["category"]}\ndate: {when:%Y-%m-%dT%H:%M:%S}\n'
          f'excerpt: {post["excerpt"]}\ntags: {post["tags"]}\n'
          + (f'trend: {" ".join(post.get("trend", "").split())}\nwriter: {post.get("writer", "")}\n' if draft else "") +
          'auto: daily trending post\n---\n\n')
    if not DRY:
        with open(path, "w", encoding="utf-8", newline="\n") as f:
            f.write(fm + post["body"])
    return path


def move(a, b):
    """os.replace that waits a moment when another program is just reading the file"""
    for left in range(20, -1, -1):
        try:
            return os.replace(a, b)
        except PermissionError:
            if not left:
                raise
            time.sleep(0.25)


def publish_draft(path):
    """a draft from tools/drafts goes to content/new with today's date; the site build then shows it"""
    path = os.path.abspath(path)
    if os.path.dirname(path) != DRAFTS or not os.path.isfile(path):
        say("FAILED: this draft is not there any more")
        return 2
    meta = front_matter(path)
    text = re.sub(r"^---\s*\n.*?\n---\s*\n", "", open(path, encoding="utf-8-sig").read(), count=1, flags=re.S)
    if meta.get("category") not in CATS or not meta.get("title") or not meta.get("slug") or not text.strip():
        say("FAILED: the draft needs a title, a category and text")
        return 2
    post = {k: meta.get(k, "") for k in ("title", "slug", "excerpt", "tags")}
    post["body"] = text.strip() + "\n"
    when = now_ist().replace(second=0, microsecond=0) - dt.timedelta(minutes=2)
    if post["slug"] in existing_posts()[1]:
        post["slug"] += f"-{when:%Y-%m-%d-%H%M}"
    try:
        move(path, path + ".sent")          # first, and kept until the site build has worked: see settle_draft
    except OSError as e:
        say(f"FAILED: the draft is in use by another program, try again ({e})")
        return 2
    file = os.path.relpath(save(post, meta, when), ROOT).replace("\\", "/")
    main, src = split_sources(text)
    add_log({"day": when.date().isoformat(), "started": when.isoformat(timespec="seconds"), "trend": meta.get("trend", ""),
             "category": meta["category"], "status": "saved", "title": post["title"], "slug": post["slug"], "file": file,
             "words": count_words(main), "writer": meta.get("writer", ""),
             "sources": re.findall(r"\((https?://[^)\s]+)\)", src), "by": "draft"})
    say(f"NEW_POST|{file}|{post['title']}")
    return 0


def settle_draft(path, worked):
    """after publish.ps1: forget the kept draft, or (build failed) take the post out again and bring the draft back"""
    path = os.path.join(DRAFTS, os.path.basename(path))
    if not os.path.isfile(path + ".sent"):
        return 0
    if worked:
        os.remove(path + ".sent")
        return 0
    log = load_log()
    if log and log[-1].get("by") == "draft" and log[-1].get("status") == "saved":
        new = os.path.join(ROOT, log.pop()["file"])
        if os.path.isfile(new):
            os.remove(new)
        with open(LOG, "w", encoding="utf-8", newline="\n") as f:
            json.dump(log, f, ensure_ascii=False, indent=1)
    move(path + ".sent", path)
    say("The post is back in your drafts.")
    return 0


# ---------------------------------------------------------------- main

def run():
    if "--save-key" in sys.argv:
        return save_key(arg("--save-key"), sys.stdin.readline().strip())
    if "--settle" in sys.argv:
        return settle_draft(arg("--settle"), "--worked" in sys.argv)
    if PUBLISH:
        return publish_draft(PUBLISH)
    cfg = load_config()
    today = now_ist().date().isoformat()
    draft = "--draft" in sys.argv or cfg.get("daily_mode") == "draft"
    if not cfg.get("enabled", True) and not FORCE:
        say("Auto post is turned off (enabled: false in tools/auto_post_config.json).")
        return 0
    log = load_log()
    if not FORCE and any(e.get("day") == today and e.get("status") in ("saved", "draft") and not e.get("by") for e in log):
        say("Today's post is already written. Nothing to do.")
        return 0

    state = {}
    entry = {"day": today, "started": now_ist().isoformat(timespec="seconds")}
    if FORCE:
        entry["by"] = "hand"        # written from the app: today's daily post still comes
    titles, slugs = existing_posts()
    covered = titles + [e.get("title", "") for e in log if e.get("title")]
    recent_trends = {e.get("trend", "").lower() for e in log[-30:] if e.get("trend")}
    say("1/5 Reading today's trends")
    trend_list = [] if OWN else trends(cfg["trend_regions"])

    say("2/5 Choosing the topic")
    exclude, topic = [], None
    for _ in range(3):
        try:
            t = own_topic(OWN, OWN_CAT, cfg, state) if OWN else pick_topic(trend_list, covered, cfg, state, exclude)
        except (WriterError, ValueError) as e:
            entry.update(status="failed", reason=f"topic: {e}")
            add_log(entry)
            say("FAILED:", entry["reason"])
            return 2
        clash = too_close(t.get("title", ""), covered)
        if OWN:
            if clash:
                say(f"  note: the site already has '{clash}'")
            topic = t
            break
        if t.get("category") not in CATS:
            exclude.append(f'{t.get("title")} (category must be one of the site categories)')
        elif clash or t.get("trend", "").lower() in recent_trends:
            exclude.append(t.get("title", "") + (f" (too close to '{clash}')" if clash else " (trend used recently)"))
        else:
            topic = t
            break
        say("  skipped:", exclude[-1])
    if not topic:
        entry.update(status="failed", reason="no new topic after 3 tries: " + " | ".join(exclude))
        add_log(entry)
        say("FAILED:", entry["reason"])
        return 2
    idx = topic.get("trend_index")
    trend_item = trend_list[idx] if isinstance(idx, int) and 0 <= idx < len(trend_list) else None
    entry.update(trend=topic.get("trend", ""), category=topic["category"])
    say(f"  topic: {topic['title']}  ({topic['category']}; trend: {topic.get('trend')})")

    say("3/5 Writing the post")
    try:
        post = parse_post(write_post(topic, trend_item, cfg, state))
    except (WriterError, ValueError) as e:
        entry.update(status="failed", reason=f"writing: {e}")
        add_log(entry)
        say("FAILED:", entry["reason"])
        return 2

    say("4/5 Checking the post")
    problems = []
    for attempt in range(2):
        main, src = split_sources(post["body"])
        n = count_words(main)
        urls, live, texts = live_sources(src)
        hits = copied_runs(main, texts)
        problems = []
        if not cfg["min_words"] <= n <= cfg["max_words"]:
            problems.append(f"the article body has {n} words; it must be {cfg['min_words']}-{cfg['max_words']} "
                            f"(aim for {cfg['min_words'] + 120}-{cfg['max_words'] - 100})")
        if len(live) < 2:
            problems.append(f"the Sources list needs at least 2 working links; these opened: {live or 'none'}, "
                            f"these did not: {[u for u in urls if u not in live] or 'none'}")
        if hits:
            problems.append("these passages copy a source word for word and must be rewritten in new words: " +
                            "; ".join(f'"{h[1][0]}" ({h[0]})' for h in hits))
        say(f"  words {n}, sources {len(live)}/{len(urls)} working, copied runs {len(hits)}")
        if not problems:
            break
        if attempt == 1:
            break
        say("  fixing:", " | ".join(problems))
        fix = (f"Here is a blog post that needs fixing.\nProblems:\n- " + "\n- ".join(problems) +
               f"\n\nFix only those problems and keep everything else. Keep the Sources section as the last "
               f"section with only real, working links.\n{FORMAT}\n\nThe post:\nTITLE: {post['title']}\n"
               f"SLUG: {post['slug']}\nEXCERPT: {post['excerpt']}\nTAGS: {post['tags']}\n---\n{post['body']}")
        try:
            post = parse_post(ask(fix, cfg, state, research=len(live) < 2))
        except (WriterError, ValueError) as e:
            problems.append(f"fix-up failed: {e}")
            break
    if problems:
        entry.update(status="failed", title=post["title"], reason="checks: " + " | ".join(problems))
        add_log(entry)
        say("FAILED:", entry["reason"])
        return 2

    main, src = split_sources(post["body"])
    post["body"] = main.rstrip() + "\n\n" + remove_dead_sources(src, live)
    if post["slug"] in slugs:
        post["slug"] += "-" + today
    clash = too_close(post["title"], covered, 0.75)
    if clash and not OWN:
        entry.update(status="failed", title=post["title"], reason=f"final title too close to '{clash}'")
        add_log(entry)
        say("FAILED:", entry["reason"])
        return 2

    say("5/5 Saving")
    when = now_ist().replace(second=0, microsecond=0) - dt.timedelta(minutes=2)  # in the past, so this build shows it
    post.update(trend=topic.get("trend", ""), writer=state.get("writer") or "")
    path = save(post, topic, when, draft)
    entry.update(status="dry-run" if DRY else "draft" if draft else "saved", title=post["title"], slug=post["slug"],
                 file=os.path.relpath(path, ROOT).replace("\\", "/"), words=count_words(main),
                 writer=state.get("writer"), sources=live)
    add_log(entry)
    say(f"{'DRAFT' if draft else 'NEW_POST'}|{entry['file']}|{post['title']}")
    if DRY:
        out = os.path.join(ROOT, "tools", "auto_post_dry_run.md")
        with open(out, "w", encoding="utf-8", newline="\n") as f:
            f.write(f"# {post['title']}\n\n{post['body']}")
        say("[dry run] nothing saved to the site; preview written to", out)
    return 0


if __name__ == "__main__":
    code = run()
    if spent["usd"]:
        say(f"API cost: about ${spent['usd']:.2f}")
    sys.exit(code)
