# Design: BruziVerse

The locked system. Every page of bruziverse.com shares it, and `build.py` fills it with content. Change it on purpose; this file is the rule.

## System
- Genre: atmospheric
- Shape of the first page: Index-First
- Theme: brand (the BruziVerse logo, its night sky and its violet)
- Axes: dark / wide display / violet accent · posture: custom · modes: dark (default) and light
- Signature: **every guide is a planet**, the round picture with its orbiting dot, cut from its animated thumbnail by `thumbs.make_orb`. On the home page the newest guide of each topic circles the B mark.

## Tokens
The first blocks of `theme/style.css` are the source of truth. The roles:
```css
:root, [data-theme="dark"] {
  --color-paper: oklch(14.6% 0.039 277.6); --color-paper-2: oklch(19.6% 0.052 281); --color-paper-3: oklch(25% 0.066 283);
  --color-ink: oklch(96.4% 0.018 295); --color-ink-2: oklch(88.5% 0.035 292); --color-muted: oklch(76% 0.055 292); --color-rule: oklch(35% 0.06 285);
  --color-accent: oklch(63.5% 0.21 288.9); --color-accent-ink: oklch(14.6% 0.039 277.6); --color-focus: oklch(82% 0.1 294);
}
:root[data-theme="light"] {
  --color-paper: oklch(97.4% 0.013 293); --color-ink: oklch(19.2% 0.075 281); --color-accent: oklch(48% 0.22 284); --color-accent-ink: oklch(98.6% 0.006 293);
}
```
- Type: Unbounded 700 for page and section heads, Inter 400 and 600 for everything else. Both are served from this site.
- Violet is the only accent. Gold, cyan and pink belong to the logo, the sky picture and the planets, never to buttons, text or backgrounds.
- A part that must stay night in both themes (the home hero) carries `data-theme="dark"`.

## Controls
- Primary: violet fill, full pill, 52px. One per view, for the main action.
- Secondary: 1px outline, same pill and height. Smaller tools are 44px.
- Text links are underlined; no arrows, no emoji, no tracked capitals.

## Lists and pages
- Lists are open rows with a hairline above, never boxes: planet, title, summary, then topic, date and minutes as spaced words.
- 12 columns, 1440px container, one column gap, 120 to 144px between sections.
- Guides: reading column of 68ch with a sticky contents list. A guide with its own photo shows it full width; a guide with a made thumbnail opens with its planet.
- The footer starts with the wordmark across the whole page.

## Motion
- Calm: the sky drifts, stars twinkle, planets turn slowly. Nothing else moves by itself and nothing waits for a scroll to appear. Under reduced motion the sky and all transitions stop.

## Exports
The token blocks above. Tailwind, DTCG or shadcn versions are added here on request.
