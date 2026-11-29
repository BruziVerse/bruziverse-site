# 300 long BruziVerse posts (requested 29-11-2026)

User: "create 300 blog post with 1500-2000 words split into every category evenly".
Choices (29-11): DRIP-PUBLISH (not all at once) and the 38/37 split
(AI & Tech, Business, Food, Health & Fitness = 38 each; Style, Love & Life, Social Media, Travel = 37 each).

## Plan file
content/plan300.tsv (made by tools/plan300.py): n, date, folder, category, file, slug, title.
- Order interleaves the 8 categories; 10 posts per day from 30-11-2026 to 29-12-2026, dated 06:00-06:45 IST.
- A post is DONE when content/new/<folder>/<file> exists. Write in plan order (n = 1, 2, 3 ...), so the earliest dates
  are always written first. Check progress: count of plan rows whose file exists.

## Rules for every post
- 1500-2000 words of body text (check with a word count after writing; expand if under 1500).
- Front matter exactly: title, slug, category, date (from the plan), excerpt (<=160 chars), tags (4-6).
- Structure: hook intro, 6-10 H2 sections with H3s/lists/tables where useful, practical steps, a short FAQ (3-5 Q&As),
  and "The takeaway". India/Chennai flavour where natural; first person (Bruzi) where natural.
- Original writing only. No fake statistics, no invented quotes, no specific prices/laws/fees stated as current fact
  unless well established; say "check the official site" for rules that change (GST, visas, railways, apps).
- Health, money, legal posts: a clear "talk to a doctor / CA / lawyer" note.
- Don't repeat topics already on the site (the 80 posts in content/new/*/01-10 and the old WordPress posts).

## Publishing (drip)
- build.py hides posts whose date is in the future, so finished posts can be committed early.
- Windows scheduled task "BruziVerse Blog Publish" runs publish.ps1 every day at 07:05 (and when the PC starts if it
  missed a run); that day's 10 posts go live automatically.
- After writing a batch: run publish.ps1 once (it commits/pushes the new files; future posts stay hidden).

## Progress
(see plan300.tsv + files present)
