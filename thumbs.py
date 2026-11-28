"""Branded topic thumbnails for blog posts that have no picture of their own (user 29-11: "generate thumbnail picture
for the post is not available and here after every blog generate thumbnail with topic").

make(slug, title, cat) -> path of a 1200x675 JPG in cache/thumbs (re-made only when title/category change).
Design: dark BruziVerse space background tinted with the category colour, a big topic emoji picked from the title,
the category label, the title, and the BruziVerse logo + bruziverse.com.
"""
import hashlib
import os
import random
import re

from PIL import Image, ImageDraw, ImageFilter, ImageFont

HERE = os.path.dirname(os.path.abspath(__file__))
CACHE = os.path.join(HERE, "cache", "thumbs")
LOGO = os.path.join(HERE, "..", "AI-Diet-Video", "claude_series", "output", "branding", "profile_picture.jpg")
W, H = 1200, 675
FONTS = {"title": r"C:\Windows\Fonts\seguibl.ttf", "bold": r"C:\Windows\Fonts\segoeuib.ttf",
         "emoji": r"C:\Windows\Fonts\seguiemj.ttf"}
VERSION = "v3"  # bump to re-make every thumbnail after a design change

CAT_COLOR = {"AI & Tech": (168, 85, 247), "Business": (245, 158, 11), "Food": (34, 197, 94),
             "Health & Fitness": (34, 211, 238), "Style": (236, 72, 153), "Love & Life": (244, 114, 182),
             "Social Media": (59, 130, 246), "Travel": (20, 184, 166), "Life": (250, 204, 21)}
CAT_ICON = {"AI & Tech": "🤖", "Business": "🚀", "Food": "🍛", "Health & Fitness": "💪", "Style": "👔",
            "Love & Life": "💜", "Social Media": "📱", "Travel": "🌴", "Life": "✨"}
# topic words in the title -> emoji (first match wins, so specific topics come first)
TOPICS = [
    (r"deepfake|scam|fraud|security|safe|protect|privacy|otp", "🛡️"), (r"photo|camera|selfie", "📸"),
    (r"exam|study|student|revision|college", "📚"), (r"smart home|gadget|plug", "🏠"),
    (r"tamil|tanglish|prompt|language", "💬"), (r"whatsapp", "💬"), (r"shop|kirana|store", "🏪"),
    (r"agent|chatbot|\bai\b|machine learning", "🤖"), (r"office|meeting|email|excel|work\b|workplace", "💼"),
    (r"price|pricing|money|freelanc|invoice|tax|gst|budget|saving", "💰"), (r"creator|youtube|channel|video|igtv", "🎬"),
    (r"instagram|social media|reels|followers", "📱"), (r"cloud kitchen|kitchen", "🍱"),
    (r"delivery|quick commerce|10-minute", "🛵"), (r"handmade|craft|crochet", "🧶"), (r"brand", "🏷️"),
    (r"startup|start-up|business|entrepreneur|venture|side hustle", "🚀"), (r"biryani|biriyani", "🍛"),
    (r"restaurant|dish|food|eat|street food|recipe|meal|millet|ragi", "🍛"), (r"chennai|city|namma", "🌆"),
    (r"beach|goa|trip|travel", "🏖️"), (r"beard|hair|undercut|grooming", "💈"),
    (r"jeans|t-shirt|dress|fashion|style|outfit|watch", "👔"), (r"skin|acne|pimple|lips", "🧴"),
    (r"fitness|workout|gym|weight|walking", "💪"), (r"stress|mental|anxiety|calm|boredom", "🧘"),
    (r"break ?up|heal|pain", "💔"), (r"love|crush|girlfriend|propose|relationship|living together", "💜"),
    (r"mother|family|friend", "🤝"), (r"pubg|game", "🎮"), (r"engineering|chemical", "⚗️"),
    (r"hookah", "💨"), (r"weed|addiction", "🌱"), (r"history|sterlite", "🏭"),
]


def font(name, size):
    return ImageFont.truetype(FONTS[name], size)


def topic_emoji(title, cat):
    t = title.lower()
    for pat, emo in TOPICS:
        if re.search(pat, t):
            return emo
    return CAT_ICON.get(cat, "✨")


def wrap(draw, text, fnt, width, max_lines):
    words, lines, cur = text.split(), [], ""
    for w in words:
        test = (cur + " " + w).strip()
        if draw.textlength(test, font=fnt) <= width:
            cur = test
        else:
            if cur:
                lines.append(cur)
            cur = w
    if cur:
        lines.append(cur)
    if len(lines) > max_lines:
        lines = lines[:max_lines]
        while draw.textlength(lines[-1] + "…", font=fnt) > width and " " in lines[-1]:
            lines[-1] = lines[-1].rsplit(" ", 1)[0]
        lines[-1] += "…"
    return lines


def render(title, cat):
    col = CAT_COLOR.get(cat, (168, 85, 247))
    rnd = random.Random(title)
    img = Image.new("RGB", (W, H), (11, 7, 22))
    glow = Image.new("RGB", (W, H), (0, 0, 0))
    g = ImageDraw.Draw(glow)
    g.ellipse((-200, -260, 700, 560), fill=tuple(int(c * 0.55) for c in col))
    g.ellipse((760, 330, 1450, 960), fill=(110, 40, 140))
    img = Image.blend(img, glow.filter(ImageFilter.GaussianBlur(140)), 0.75)
    d = ImageDraw.Draw(img)
    for _ in range(170):  # star field
        x, y, r = rnd.randrange(W), rnd.randrange(H), rnd.choice((1, 1, 1, 2))
        v = rnd.randrange(120, 255)
        d.ellipse((x, y, x + r, y + r), fill=(v, v, min(255, v + 20)))
    # emoji in a glowing circle (left)
    cx, cy, R = 250, 300, 170
    halo = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    ImageDraw.Draw(halo).ellipse((cx - R - 30, cy - R - 30, cx + R + 30, cy + R + 30), fill=col + (90,))
    img.paste(halo.filter(ImageFilter.GaussianBlur(28)), (0, 0), halo.filter(ImageFilter.GaussianBlur(28)))
    d = ImageDraw.Draw(img)
    d.ellipse((cx - R, cy - R, cx + R, cy + R), fill=(26, 17, 48), outline=col, width=6)
    emo = topic_emoji(title, cat)
    ef = font("emoji", 109)
    eb = d.textbbox((0, 0), emo, font=ef, embedded_color=True)
    tile = Image.new("RGBA", (eb[2] - eb[0] + 10, eb[3] - eb[1] + 10), (0, 0, 0, 0))
    ImageDraw.Draw(tile).text((5 - eb[0], 5 - eb[1]), emo, font=ef, embedded_color=True)
    box = tile.getchannel("A").getbbox()  # crop to the visible glyph so every emoji sits centred in the circle
    if box:
        tile = tile.crop(box)
    scale = 200 / max(tile.width, tile.height)
    tile = tile.resize((int(tile.width * scale), int(tile.height * scale)), Image.LANCZOS)
    img.paste(tile, (cx - tile.width // 2, cy - tile.height // 2), tile)
    # category pill
    d = ImageDraw.Draw(img)
    x0, tw = 480, 640
    pf = font("bold", 30)
    label = cat.upper()
    pw = d.textlength(label, font=pf) + 44
    d.rounded_rectangle((x0, 118, x0 + pw, 170), radius=26, fill=col)
    d.text((x0 + 22, 144), label, font=pf, fill=(18, 10, 30), anchor="lm")
    # title, auto-sized
    for size in (66, 60, 54, 48, 44):
        tf = font("title", size)
        lines = wrap(d, title, tf, tw, 4)
        if len(lines) <= 4 and not lines[-1].endswith("…"):
            break
    y = 200
    for ln in lines:
        d.text((x0, y), ln, font=tf, fill=(255, 255, 255))
        y += int(size * 1.18)
    # footer: logo + site
    try:
        lg = Image.open(LOGO).convert("RGB").resize((64, 64), Image.LANCZOS)
        m = Image.new("L", (64, 64), 0)
        ImageDraw.Draw(m).ellipse((0, 0, 63, 63), fill=255)
        img.paste(lg, (x0, 565), m)
    except Exception:
        pass
    d.text((x0 + 80, 578), "BRUZIVERSE", font=font("title", 30), fill=(255, 255, 255))
    d.text((x0 + 80, 612), "bruziverse.com", font=font("bold", 22), fill=(200, 190, 230))
    d.rectangle((0, H - 8, W, H), fill=col)
    return img


def make(slug, title, cat):
    os.makedirs(CACHE, exist_ok=True)
    key = hashlib.md5(f"{VERSION}|{title}|{cat}".encode("utf-8")).hexdigest()[:8]
    path = os.path.join(CACHE, f"{slug}-{key}.jpg")
    if not os.path.exists(path):
        for old in os.listdir(CACHE):
            if old.startswith(slug + "-"):
                os.remove(os.path.join(CACHE, old))
        render(title, cat).save(path, quality=86, optimize=True)
    return path


if __name__ == "__main__":
    import sys
    p = make("test-thumb", sys.argv[1] if len(sys.argv) > 1 else "It Sounded Exactly Like My Cousin: How to Spot a Deepfake Voice Call",
             sys.argv[2] if len(sys.argv) > 2 else "AI & Tech")
    print(p)
