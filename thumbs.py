"""Branded topic thumbnails for blog posts that have no picture of their own (user 29-11: "generate thumbnail picture
for the post is not available and here after every blog generate thumbnail with topic").

make(slug, title, cat) -> path of a 1200x675 JPG in cache/thumbs (re-made only when title/category change).
Design: dark BruziVerse space background tinted with the category colour, a big topic emoji picked from the title,
the category label, the title, and the BruziVerse logo + bruziverse.com.
"""
import hashlib
import math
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



class Scene:
    """all the pieces of one thumbnail; frame(t) draws it at time t in [0, 1) - the loop is seamless"""

    def __init__(self, title, cat):
        self.col = col = CAT_COLOR.get(cat, (168, 85, 247))
        rnd = random.Random(title)
        bg = Image.new("RGB", (W, H), (11, 7, 22))
        glow = Image.new("RGB", (W, H), (0, 0, 0))
        g = ImageDraw.Draw(glow)
        g.ellipse((-200, -260, 700, 560), fill=tuple(int(c * 0.55) for c in col))
        g.ellipse((760, 330, 1450, 960), fill=(110, 40, 140))
        self.bg = Image.blend(bg, glow.filter(ImageFilter.GaussianBlur(140)), 0.75)
        self.stars = [(rnd.randrange(W), rnd.randrange(H), rnd.choice((1, 1, 1, 2)), rnd.randrange(120, 255), rnd.random())
                      for _ in range(170)]
        self.cx, self.cy, self.R = 250, 300, 170
        emo = topic_emoji(title, cat)
        ef = font("emoji", 109)
        d0 = ImageDraw.Draw(Image.new("RGBA", (4, 4)))
        eb = d0.textbbox((0, 0), emo, font=ef, embedded_color=True)
        tile = Image.new("RGBA", (eb[2] - eb[0] + 10, eb[3] - eb[1] + 10), (0, 0, 0, 0))
        ImageDraw.Draw(tile).text((5 - eb[0], 5 - eb[1]), emo, font=ef, embedded_color=True)
        box = tile.getchannel("A").getbbox()  # crop to the visible glyph so every emoji sits centred in the circle
        if box:
            tile = tile.crop(box)
        sc = 200 / max(tile.width, tile.height)
        self.tile = tile.resize((int(tile.width * sc), int(tile.height * sc)), Image.LANCZOS)
        # text layer (drawn once): category pill, title, logo + site, bottom bar
        txt = Image.new("RGBA", (W, H), (0, 0, 0, 0))
        d = ImageDraw.Draw(txt)
        x0, tw = 480, 640
        pf = font("bold", 30)
        label = cat.upper()
        pw = d.textlength(label, font=pf) + 44
        d.rounded_rectangle((x0, 118, x0 + pw, 170), radius=26, fill=col + (255,))
        d.text((x0 + 22, 144), label, font=pf, fill=(18, 10, 30), anchor="lm")
        for size in (66, 60, 54, 48, 44):
            tf = font("title", size)
            lines = wrap(d, title, tf, tw, 4)
            if len(lines) <= 4 and not lines[-1].endswith("…"):
                break
        y = 200
        for ln in lines:
            d.text((x0, y), ln, font=tf, fill=(255, 255, 255))
            y += int(size * 1.18)
        try:
            lg = Image.open(LOGO).convert("RGBA").resize((64, 64), Image.LANCZOS)
            m = Image.new("L", (64, 64), 0)
            ImageDraw.Draw(m).ellipse((0, 0, 63, 63), fill=255)
            lg.putalpha(m)
            txt.alpha_composite(lg, (x0, 565))
        except Exception:
            pass
        d.text((x0 + 80, 578), "BRUZIVERSE", font=font("title", 30), fill=(255, 255, 255))
        d.text((x0 + 80, 612), "bruziverse.com", font=font("bold", 22), fill=(200, 190, 230))
        d.rectangle((0, H - 8, W, H), fill=col + (255,))
        self.txt = txt

    def frame(self, t):
        s = math.sin(2 * math.pi * t)
        img = self.bg.copy()
        d = ImageDraw.Draw(img)
        for x, y, r, v, ph in self.stars:  # twinkling stars
            k = 0.55 + 0.45 * math.sin(2 * math.pi * (t + ph))
            b = int(v * k)
            d.ellipse((x, y, x + r, y + r), fill=(b, b, min(255, b + 20)))
        cx, cy, R, col = self.cx, self.cy, self.R, self.col
        pulse = 0.5 + 0.5 * math.sin(2 * math.pi * t - math.pi / 2)  # 0..1, starts low
        halo = Image.new("RGBA", (W, H), (0, 0, 0, 0))
        grow = int(26 + 18 * pulse)
        ImageDraw.Draw(halo).ellipse((cx - R - grow, cy - R - grow, cx + R + grow, cy + R + grow),
                                     fill=col + (int(70 + 70 * pulse),))
        halo = halo.filter(ImageFilter.GaussianBlur(28))
        img = img.convert("RGBA")
        img.alpha_composite(halo)
        d = ImageDraw.Draw(img)
        d.ellipse((cx - R, cy - R, cx + R, cy + R), fill=(26, 17, 48, 255), outline=col + (255,), width=6)
        # orbiting spark on the ring
        a = 2 * math.pi * t - math.pi / 2
        sx, sy = cx + R * math.cos(a), cy + R * math.sin(a)
        d.ellipse((sx - 9, sy - 9, sx + 9, sy + 9), fill=(255, 255, 255, 235))
        # floating emoji
        tile = self.tile
        zoom = 1 + 0.04 * s
        if abs(zoom - 1) > 0.002:
            tile = tile.resize((int(tile.width * zoom), int(tile.height * zoom)), Image.LANCZOS)
        img.alpha_composite(tile, (int(cx - tile.width / 2), int(cy - tile.height / 2 - 12 * s)))
        img.alpha_composite(self.txt)
        return img.convert("RGB")


def render(title, cat):
    return Scene(title, cat).frame(0.25)  # still image: emoji at the top of its float


def _key(title, cat):
    return hashlib.md5(f"{VERSION}|{title}|{cat}".encode("utf-8")).hexdigest()[:8]


def _clean(prefix, keep):
    for old in os.listdir(CACHE):
        if old.startswith(prefix) and old != keep:
            os.remove(os.path.join(CACHE, old))


def make(slug, title, cat):
    """still JPG (cards fallback, social previews)"""
    os.makedirs(CACHE, exist_ok=True)
    name = f"{slug}-{_key(title, cat)}.jpg"
    path = os.path.join(CACHE, name)
    if not os.path.exists(path):
        for old in os.listdir(CACHE):
            if old.startswith(slug + "-") and old.endswith(".jpg") and old != name:
                os.remove(os.path.join(CACHE, old))
        render(title, cat).save(path, quality=86, optimize=True)
    return path


ANIM_W, ANIM_H, FRAMES, MS = 800, 450, 30, 50  # 1.5 s seamless loop (user 29-11: "can it be fast")


def make_anim(slug, title, cat):
    """animated WebP (cards + post header): floating emoji, pulsing glow, orbiting spark, twinkling stars"""
    os.makedirs(CACHE, exist_ok=True)
    name = f"{slug}-{_key(title + f'|{MS}ms', cat)}.webp"
    path = os.path.join(CACHE, name)
    if not os.path.exists(path):
        for old in os.listdir(CACHE):
            if old.startswith(slug + "-") and old.endswith(".webp") and old != name:
                os.remove(os.path.join(CACHE, old))
        sc = Scene(title, cat)
        frames = [sc.frame(i / FRAMES).resize((ANIM_W, ANIM_H), Image.LANCZOS) for i in range(FRAMES)]
        frames[0].save(path, save_all=True, append_images=frames[1:], duration=MS, loop=0, quality=72, method=4)
    return path


def make_anim_small(anim_path, w=480):
    """card-size copy of an animated thumbnail (09-12-2026: cards show it only 300-400 px wide, so the 800 px one
    was mostly wasted download). Same frames and speed; re-made when the big one changes (its name changes)."""
    from PIL import ImageSequence
    out = anim_path[:-len(".webp")] + f"-{w}.webp"
    if not os.path.exists(out):
        im = Image.open(anim_path)
        frames = [f.convert("RGB").resize((w, w * ANIM_H // ANIM_W), Image.LANCZOS) for f in ImageSequence.Iterator(im)]
        frames[0].save(out, save_all=True, append_images=frames[1:], duration=MS, loop=0, quality=72, method=4)
    return out


# redesign 24-12-2026: every guide is a planet. The round picture with its orbiting dot, cut out of the animated thumbnail
# (same frames, same speed), so lists load a small file instead of the whole 16:9 one
ORB = 240
ORB_CX, ORB_CY, ORB_R = 0.2062, 0.4385, 0.153    # centre and radius of the medallion, as parts of the picture's width / height / width


def make_orb(anim_path):
    from PIL import ImageSequence
    out = anim_path[:-len(".webp")] + "-orb.webp"
    if not os.path.exists(out):
        im = Image.open(anim_path)
        w, h = im.size
        cx, cy, r = w * ORB_CX, h * ORB_CY, w * ORB_R
        box = tuple(round(v) for v in (cx - r, cy - r, cx + r, cy + r))
        frames = [f.convert("RGB").crop(box).resize((ORB, ORB), Image.LANCZOS) for f in ImageSequence.Iterator(im)]
        tmp = out + f".{os.getpid()}.tmp"
        frames[0].save(tmp, "WEBP", save_all=True, append_images=frames[1:], duration=MS, loop=0, quality=70, method=4)
        os.replace(tmp, out)
    return out


if __name__ == "__main__":
    import sys
    t = sys.argv[1] if len(sys.argv) > 1 else "It Sounded Exactly Like My Cousin: How to Spot a Deepfake Voice Call"
    c = sys.argv[2] if len(sys.argv) > 2 else "AI & Tech"
    print(make("test-thumb", t, c))
    print(make_anim("test-thumb", t, c))