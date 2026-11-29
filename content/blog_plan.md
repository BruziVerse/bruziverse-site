# New BruziVerse blog posts (requested 29-11-2026, 00:50)

User: "write 10 blog posts for each category in my website with new [non-cliché] ideas with trendy topics".
Start only after the Claude usage window refreshes (5-hour limit reset ~02:10 IST on 29-11-2026).

## Categories (the 8 blog sections on bruziverse.com) -> 10 posts each = 80 posts
AI & Tech, Business, Food, Health & Fitness, Style, Love & Life, Social Media, Travel

## Rules for every post
- Fresh, specific angle on a topic people search for in 2026-27 (not generic "10 tips" clichés);
  India / Chennai flavour where it fits; practical and honest; written as Bruzi (Mohamed Fahim), first person where natural.
- 800-1200 words, H2/H3 sections, a short intro hook, a clear takeaway, no filler. Original writing only:
  no copied text, no fake statistics or invented quotes; health/money posts add a sensible "check with a professional" line.
- Front matter per file: title, slug, category (one of the 8), date, excerpt (<=160 chars), tags (3-6).
- No images from other websites (cards fall back to the category gradient + icon).

## Files and publishing
- One Markdown file per post: content/new/<category-slug>/<slug>.md
- build.py: add support for content/new/**/*.md (Markdown -> HTML), merged with the WordPress posts;
  posts with a date in the future stay hidden until a later publish run.
- Recommended pacing (Google "scaled content" policy): give the 80 posts dates spread over ~4 weeks
  (about 3 per day) instead of publishing all at once; publish.ps1 then rebuilds + pushes.
- Work in batches of 2 categories (20 posts) per usage window; keep a checklist below.

## Thumbnails (user 29-11)
Every post without its own photo gets a branded topic thumbnail automatically at build time (thumbs.py: topic emoji
from the title, category colour, title, BruziVerse logo). Nothing to do per post; just build/publish.

## Progress
- [x] AI & Tech   - [x] Business   - [x] Food (written 29-11, not yet published)  Health & Fitness: 01-05 written; 06-10 to write
  (planned: 06 fitness trackers & smart rings, 07 text neck / phone posture, 08 workout habit for busy weeks,
  09 breathing for stress, 10 walking & step goals)   - [ ] Health & Fitness
- [ ] Style       - [ ] Love & Life - [ ] Social Media - [ ] Travel
- [x] build.py Markdown support + future-date hiding   - [x] first publish (29-11: 20 posts, dated 29-11 00:00-02:32)
- User 29-11 "UPLOAD IT IN WEBSITE": publish each batch right after writing it (date = day of writing), not the
  4-week schedule. Site output is now docs/ on main (GitHub Pages source main:/docs).
- Dates: tools/assign_dates.py (3 a day from 30 Nov 2026, categories mixed). Check: tools/check_new.py.
- Batch 1 (29-11, AI & Tech + Business) came out 534-836 words per post, under the 800-1200 target; ask user
  whether to expand them / keep ~600-900 for the rest. -> User 29-11: "Keep them as is" (no expansion);
  later batches aim for 850-1000 words.
