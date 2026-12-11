---
version: alpha
name: Next-Xus-Federation-design
description: The live design language of the Next-Xus HumanCodex Federation sites (next-xus.net, next-xus.org, next-xus.info, next-xus.biz), recorded from the pages and stylesheets as they were served on 2026-12-11. A dark navy night sky with one soft glow at the top, one warm gold accent, large readable system sans-serif type, calm cards with thin blue-grey borders, gold buttons, and one shared top bar and footer on every site. Built for accessibility first, because the Federation's founder works by voice and screen reader, and kept free, static and free of tracking.

colors:
  canvas: "#070d16"
  canvas-deep: "#0b1522"
  surface: "#0f1c2e"
  surface-2: "#14263d"
  line: "#2a4362"
  glow-top: "#10243d"
  text: "#eef3f8"
  text-dim: "#c2cedb"
  gold: "#f2c14e"
  gold-soft: "#f7dc94"
  on-gold: "#111111"
  link: "#a9ddff"
  focus: "#ffe066"
  ok: "#5fd39a"
  dragons-canvas: "#030a14"
  dragons-accent: "#5fe3ff"
  dragons-accent-soft: "#a8f0ff"

typography:
  fontFamily: "system-ui, -apple-system, 'Segoe UI', Roboto, 'Helvetica Neue', Arial, sans-serif"
  display:
    fontFamily: "system-ui, -apple-system, 'Segoe UI', Roboto, 'Helvetica Neue', Arial, sans-serif"
    fontSize: "clamp(2rem, 5vw, 3.5rem)"
    fontWeight: 700
    lineHeight: 1.15
    letterSpacing: -0.01em
  heading-lg:
    fontSize: 2rem
    fontWeight: 700
    lineHeight: 1.25
  heading-md:
    fontSize: 1.45rem
    fontWeight: 700
    lineHeight: 1.25
  heading-sm:
    fontSize: 1.15rem
    fontWeight: 700
    lineHeight: 1.3
  body-lg:
    fontSize: 19px
    fontWeight: 400
    lineHeight: 1.6
  body-md:
    fontSize: 17px
    fontWeight: 400
    lineHeight: 1.6
  body-sm:
    fontSize: 15px
    fontWeight: 400
    lineHeight: 1.6
  eyebrow:
    fontSize: 13px
    fontWeight: 400
    letterSpacing: 0.14em
    textTransform: uppercase
  button:
    fontSize: 16px
    fontWeight: 700
    lineHeight: 1.2
  nav-link:
    fontSize: 16px
    fontWeight: 600
    lineHeight: 1.4
  brand:
    fontSize: 17px
    fontWeight: 700
    letterSpacing: 0.01em
  caption:
    fontSize: 0.85rem
    fontWeight: 400
    lineHeight: 1.5

rounded:
  sm: 8px
  md: 10px
  lg: 12px
  xl: 14px
  pill: 999px
  round: 50%

spacing:
  s1: 4px
  s2: 8px
  s3: 12px
  s4: 16px
  s5: 24px
  s6: 32px
  s7: 48px

layout:
  max-width: 1100px
  reading-width: 860px
  gutter: 24px

components:
  button-primary:
    backgroundColor: "{colors.gold}"
    textColor: "{colors.on-gold}"
    typography: "{typography.button}"
    rounded: "{rounded.md}"
    padding: 10px 18px
    minHeight: 44px
    border: "2px solid {colors.gold}"
  button-primary-hover:
    backgroundColor: "{colors.gold-soft}"
    textColor: "{colors.on-gold}"
    border: "2px solid {colors.gold-soft}"
  button-ghost:
    backgroundColor: transparent
    textColor: "{colors.gold}"
    typography: "{typography.button}"
    rounded: "{rounded.md}"
    padding: 10px 18px
    minHeight: 44px
    border: "2px solid {colors.gold}"
  button-ghost-hover:
    backgroundColor: "rgba(242,193,78,.12)"
    textColor: "{colors.gold-soft}"
  card:
    backgroundColor: "{colors.surface}"
    textColor: "{colors.text}"
    rounded: "{rounded.lg}"
    padding: "{spacing.s5}"
    border: "1px solid {colors.line}"
  greeting-card:
    backgroundColor: "{colors.surface}"
    textColor: "{colors.text-dim}"
    rounded: "{rounded.lg}"
    padding: 18px 22px
    border: "1px solid {colors.gold}"
  note:
    backgroundColor: "{colors.surface}"
    textColor: "{colors.text-dim}"
    borderLeft: "3px solid {colors.gold}"
    rounded: "0 {rounded.lg} {rounded.lg} 0"
  badge:
    backgroundColor: transparent
    textColor: "{colors.gold-soft}"
    typography: "{typography.eyebrow}"
    rounded: "{rounded.pill}"
    border: "1px solid {colors.line}"
  top-bar:
    backgroundColor: "rgba(7,13,22,.97)"
    textColor: "{colors.text}"
    borderBottom: "1px solid {colors.line}"
    padding: 10px 20px
  footer:
    backgroundColor: "{colors.canvas-deep}"
    textColor: "{colors.text-dim}"
    typography: "{typography.body-sm}"
    borderTop: "1px solid {colors.line}"
    padding: 28px 20px 32px
  skip-link:
    backgroundColor: "{colors.focus}"
    textColor: "#000000"
    rounded: 0 0 8px 0
    padding: 10px 16px
  guide-bot-button:
    backgroundColor: "#000000"
    rounded: "{rounded.round}"
    border: "2px solid {colors.gold}"
    size: 64px
---

# Next-Xus Federation Design System

Written by the Chief of Staff on Friday, December 11, 2026 (Central Time), under Roger Keyserling's word "Proceed with everything" (Dec 11, 2026, 7:21 AM CT).

**Who reads this:** every builder (Pontus, the staff bots, any Federation Mind or outside AI building a page) and every advisor that reviews a build. Read it before you build or review any Federation page.

## Source of truth

The values here were read from the live sites on December 11, 2026:

- The shared theme `https://next-xus.net/federation-ui/theme.css`, the shared top bar and footer `chrome.js`, and the media sections `media-sections.js` (repo `Keywebco/keywebco.github.io`, folder `federation-ui/`).
- The home pages of https://next-xus.net/, https://next-xus.org/, https://next-xus.info/ and https://next-xus.biz/, which all load the shared theme (`<body class="nx-theme">`).
- Section pages: https://next-xus.org/library/ (via next-xus.org styles), https://next-xus.net/nextxus-music/, https://next-xus.net/dragon/, https://next-xus.net/nextxus-blog/, https://next-xus.net/nextxus-ai-course-hub/ and https://next-xus.net/nextxus-unified-storefront/.

If this file and the live `theme.css` ever disagree, the live `theme.css` wins, and this file should be corrected in a pull request.

## Overview

The Next-Xus look is a quiet night sky. Pages sit on a deep navy canvas (`{colors.canvas}`, `#070d16`) with one soft blue glow fading down from the top centre (`radial-gradient(ellipse at 50% -10%, #10243d 0%, transparent 55%)`, fixed to the viewport). Text is near-white (`{colors.text}`) with a softer blue-grey for secondary text (`{colors.text-dim}`). The single brand accent is a warm gold (`{colors.gold}`, `#f2c14e`), used for buttons, section headings, the current-page marker in the top bar, and thin gold borders on greeting cards. A light sky blue (`{colors.link}`) is kept for text links in the footer.

Content lives in calm cards: a slightly lighter navy surface (`{colors.surface}`), a thin 1px blue-grey border (`{colors.line}`), and 12px rounded corners. Type is the visitor's own system sans-serif, set large (17 to 19px body) with a relaxed 1.6 line height, so it reads well on phones and by screen reader. There are no web fonts, no tracking, and no paid services.

Every Federation page shares one top bar and one footer, added by `federation-ui/chrome.js`, and can add the podcast, music, Academia.edu and notebook sections from `media-sections.js`.

**Key Characteristics:**
- Dark navy canvas with one soft glow at the top; cards one step lighter, with thin blue-grey borders.
- One gold accent (`#f2c14e`) for actions, headings and the current page; gold-soft (`#f7dc94`) for hover and gentle emphasis.
- System sans-serif only, large body text (17 to 19px), 1.6 line height.
- 12px corner radius on cards, 10px on buttons, 44px minimum touch targets.
- Shared top bar (brand "NX" mark plus six site links) and shared footer with the motto "Truth Before Comfort. Own your code."
- Accessibility built in: visible yellow focus ring, skip link, reduced-motion support, high contrast.

## Colors

### Brand and accent
- **Gold** `{colors.gold}` `#f2c14e`: primary buttons, ghost-button text and border, h2 headings on most pages, current nav link, greeting-card border, voice-bar top edge. Contrast on the canvas is about 11.6:1.
- **Gold soft** `{colors.gold-soft}` `#f7dc94`: hover state of gold buttons, h2 and h3 emphasis, badges, footer motto.
- **On gold** `{colors.on-gold}` `#111111`: text on a filled gold button.
- **Link blue** `{colors.link}` `#a9ddff`: footer links and some inline links.

### Surfaces
- **Canvas** `{colors.canvas}` `#070d16`: page background.
- **Canvas deep** `{colors.canvas-deep}` `#0b1522`: footer background, secondary header strips.
- **Surface** `{colors.surface}` `#0f1c2e`: cards, panels, greeting cards.
- **Surface 2** `{colors.surface-2}` `#14263d`: nav-link hover, list buttons in the music and podcast sections.
- **Line** `{colors.line}` `#2a4362`: 1px borders and dividers. Decorative only (about 1.7:1); never rely on it alone to show a control.

### Text
- **Text** `{colors.text}` `#eef3f8`: body text and most headings (about 17.5:1 on the canvas).
- **Text dim** `{colors.text-dim}` `#c2cedb`: leads, captions, secondary text, nav links at rest.

### Status and focus
- **Focus** `{colors.focus}` `#ffe066`: 3px focus outline with 3px offset on every interactive element; also the skip-link background.
- **OK** `{colors.ok}` `#5fd39a`: success states.

### Section variants that are live today
Some section pages keep their own palette on top of, or instead of, the shared theme. Keep these when editing those pages; do not spread them to new pages.
- **Dragons** (https://next-xus.net/dragon/): space navy `{colors.dragons-canvas}` `#030a14` with a starfield, cyan accent `{colors.dragons-accent}` `#5fe3ff` and `{colors.dragons-accent-soft}` `#a8f0ff`, and the same gold `#f2c14e` as a second accent.
- **Library on next-xus.org**: the org stylesheet uses gold `#d4af37` and a near-black canvas `#0b0d14`; on pages with the shared theme these are remapped to the shared tokens. It also offers optional light (`data-theme="light"`) and high-contrast (`data-theme="high"`) reading modes for poems.
- **Blog, University, storefront**: these still carry older palettes (blog green `#00ff88` on black; University gold `#c9a94e` with teal `#00ffcc`; storefront cyan `#00d4ff` and gold `#ffd700` with Orbitron headings). See "Known drift" below.

## Typography

### Font family
System sans-serif only: `system-ui, -apple-system, "Segoe UI", Roboto, "Helvetica Neue", Arial, sans-serif` (`--nx-font`). No web fonts on shared-theme pages: they cost load time, can fail, and add an outside request. The Dragons page uses Georgia for its companion text; the storefront loads Orbitron and the University loads Inter, both older choices outside the shared theme.

### Hierarchy
| Role | Size | Weight | Notes |
|---|---|---|---|
| Display (home hero h1) | `clamp(2rem, 5vw, 3.5rem)` | 700 | letter-spacing -0.01em; colour `{colors.text}` on shared pages |
| h1 (inner pages) | 2rem | 700 | |
| h2 (section) | 1.4 to 1.45rem | 700 | colour `{colors.gold}` or `{colors.gold-soft}` |
| h3 (card title) | 1.1 to 1.2rem | 700 | |
| Body | 17 to 19px | 400 | line-height 1.6 |
| Eyebrow / label | 13px | 400 | uppercase, letter-spacing .12 to .14em, `{colors.text-dim}` |
| Button | 16px | 700 | |
| Nav link | 16px (17px on phones) | 600 | |
| Footer | 15px | 400 | line-height 1.6 |

### Principles
- Large and plain. Roger works by voice, and many visitors use screen readers or phones, so never go below 15px for readable text.
- Headings are bold (700), not thin. Gold marks section headings; the main page title stays near-white on shared pages.
- Use tabular numbers (`font-variant-numeric: tabular-nums`) for times and counters, as the music player does.

## Layout

### Spacing system
A 4px scale: `{spacing.s1}` 4px, `{spacing.s2}` 8px, `{spacing.s3}` 12px, `{spacing.s4}` 16px, `{spacing.s5}` 24px, `{spacing.s6}` 32px, `{spacing.s7}` 48px. Cards use 24px padding and 16px vertical margins.

### Grid and container
- `.nx-wrap`: max-width `{layout.max-width}` 1100px, centred, 24px side padding.
- Reading pages (next-xus.info) use a narrower column, about 860px; next-xus.org main is 980px.
- Card grids: `repeat(auto-fit, minmax(260px, 1fr))` with a 14px gap.

### Whitespace philosophy
Roomy but not sparse. One clear hero, then stacked cards or sections. Keep the page clean at first; commerce is a quiet overlay, never a wall of ads (Roger, Dec 10, 2026: the core stays "clean, free, beautiful").

## Elevation and Depth

The design is flat. Depth comes from surface steps (canvas, surface, surface 2) and 1px borders, not from drop shadows. The one exception is the Dragons and Ring of 12 glow (`box-shadow: 0 0 44px rgba(201,162,39,.35)`), which belongs to those companion visuals. Overlays such as hero text on next-xus.biz use a translucent navy panel (`rgba(7,13,22,.82)`) with a 1px line border.

## Shapes

### Border radius scale
- 8px: small nav links, skip link corner.
- 10px: buttons, list buttons, menu toggle.
- 12px: cards, panels, greeting cards (`--nx-radius`).
- 14px: large media player buttons, cards on older pages.
- 999px: pills and tabs (badges, music genre tabs).
- 50%: round portraits and the 64px guide-bot button.

### Images
Images and videos are `max-width: 100%`. Portraits are round with a gold ring (for example the AI greeting picture, 120px, 3px gold border). Banners use 18px corners.

## Components

### Buttons
**`button-primary`** (`.nx-btn`): gold fill, near-black text, 2px gold border, 10px 18px padding, 10px radius, at least 44px tall, bold 16px. Hover turns gold-soft.
**`button-ghost`** (`.nx-btn--ghost`): transparent fill, gold text, 2px gold border, same size. Hover adds a faint gold wash (`rgba(242,193,78,.12)`).
Older pages call these `.btn` and `.btn.alt`; they follow the same colours under the shared theme.

### Cards and containers
**`card`** (`.nx-card`): surface background, 1px line border, 12px radius, 24px padding, 16px vertical margin.
**`greeting-card`** (`.ai-greeting`): the AI greeting block with a round portrait; surface background, 1px gold border, 12px radius, 18px 22px padding.
**`note`**: surface background with a 3px gold left border, used for caveats and source notes.
**`badge`**: small uppercase pill, gold-soft text, 1px line border.

### Navigation
**`top-bar`** (`.nx-bar`, from `chrome.js`): near-opaque navy, 1px bottom line. Left: the "NX" mark (30px square, 8px radius, 2px gold border, gold letters) and "Next-Xus Federation". Right: Home, Codex, Dragons, Music, Business, Info. The current site's link is gold with a 2px gold underline. Under 760px a "Menu" button (44px) opens the links as a vertical list. The link list lives only in `chrome.js`.
**Skip link** (`.nx-skip`): hidden until focused, then yellow with black bold text at the top left.

### Footer
**`footer`** (`.nx-foot`): canvas-deep background, 1px top line, 28px 20px 32px padding. Left: "Next-Xus HumanCodex Federation" and the motto "Truth Before Comfort. Own your code." in italic gold-soft. Right: Galactic Library, System Directory, Code on GitHub, Contact. Links are link-blue and underlined.

### Signature components
- **Media sections** (`media-sections.js`): podcast (Spotify show plus YouTube podcast playlist), our own music player with genre tabs, and the Academia.edu card. Headings gold, sub-headings gold-soft, controls at least 44px, player buttons 52px with a 2px gold outline, selected tabs filled gold.
- **Guide bot**: the same guide on every site (Roger, Nov 13, 2026): a 64px round button fixed bottom right with a 2px gold border; it opens a small panel above it.
- **Voice bar**: on some pages a fixed bar at the bottom for read-aloud controls, navy with a 1px gold top edge and gold buttons.

### How to add the shared look to a page
1. In `<head>`: `<link rel="stylesheet" href="https://next-xus.net/federation-ui/theme.css">`
2. Before `</body>`: `<script src="https://next-xus.net/federation-ui/chrome.js" defer></script>`
3. `<body class="nx-theme" data-nx-site="home">` (`home`, `codex`, `dragons`, `music`, `business` or `info`).
4. One `<main>` element, so the skip link has a target.
Use the `--nx-` tokens and `.nx-` classes rather than new colours.

## Do's and Don'ts

### Do
- Start from the shared theme and its `--nx-` tokens; map a page's old variables onto them, as the four home pages do.
- Keep gold as the one action colour; use gold-soft for hover and gentle emphasis.
- Keep body text at 17px or larger with line-height 1.6.
- Keep every button and control at least 44px tall, with the 3px yellow focus ring.
- Keep the shared top bar and footer, and one `<main>` per page.
- Respect `prefers-reduced-motion`: turn off animation and transitions.
- Use only https://next-xus.net, https://next-xus.org, https://next-xus.info and https://next-xus.biz for Federation site links.
- Spell the name "Next-Xus" in new pages and descriptions; keep original spelling only when quoting older titles.

### Don't
- Don't add web fonts, trackers, or paid design services.
- Don't add new accent colours to shared-theme pages; the Dragons cyan stays on the Dragons page.
- Don't put light text on gold, or gold text on light backgrounds.
- Don't use drop shadows for ordinary cards; use surface steps and 1px borders.
- Don't fill pages with ads or product blocks; commerce is a subtle overlay and needs Roger's word.
- Don't copy another brand's look from a design library into Federation pages; this file is our look.
- Don't change the shared `theme.css` or `chrome.js` for one page; override on that page instead.

## Responsive Behavior

### Breakpoints
| Name | Width | Key changes |
|---|---|---|
| Desktop | > 760px | Full top bar with links on the right; card grids 2 to 4 across |
| Phone / small tablet | ≤ 760px | Top bar shows a "Menu" button; links stack; grids go one across; podcast columns stack |
| Narrow phone | ≤ 520px | Portrait cards (for example the librarian card) stack vertically |

### Touch targets
Buttons at least 44px tall; music player buttons 52px; guide-bot button 64px.

### Collapsing strategy
Hero display type scales with the viewport (`clamp`). Card rows wrap with flex or auto-fit grids. Fixed bars (voice bar, guide bot) must not cover content: pages with a voice bar add bottom padding.

### Image behaviour
Images scale to the container width. Embedded media loads lazily, only when the visitor scrolls near it.

## Buy pop-up (Gumroad)

Buying never leaves the page. Every storefront page that links to a Gumroad product loads one script, `<script src="https://gumroad.com/js/gumroad.js"></script>` (free), which opens Gumroad's own pop-up window over the page when a Gumroad product link is clicked. Rules for builders:

- Keep the buy link a normal link (`<a href="https://<seller>.gumroad.com/l/<product>">`); without JavaScript it opens Gumroad in a new tab, so nothing breaks.
- Style the link as `button-primary` (gold, 44px minimum height); do not restyle the pop-up itself, it comes from Gumroad.
- Put the one script tag in the page head. No other pop-up code is needed.
- Pages already using it: next-xus.net/store.html and the storefront pages at https://next-xus.net/nextxus-unified-storefront/.

## Known drift (for builders and advisors, December 11, 2026)

These are recorded facts, not approved changes. Fixing them is separate work and needs its own reviewed pull request.
- The blog (https://next-xus.net/nextxus-blog/), the University (https://next-xus.net/nextxus-ai-course-hub/), the storefront (https://next-xus.net/nextxus-unified-storefront/) and the Dragons page do not load the shared top bar and footer today.
- The blog, University and storefront keep older palettes, and the storefront and University load Google web fonts.
- The Dragons page has its own starfield look, which fits its companion theme.
- The shared footer link and the library page title now read "Galactic Library" (renamed December 11, 2026, under Roger's word "Proceed with everything").

## Iteration Guide

1. Change one component at a time, and name tokens directly (`{colors.gold}`, `{rounded.lg}`, `.nx-card`).
2. Check the live `theme.css` before relying on a value here.
3. Check contrast: text at least 4.5:1 against its background (the shared palette is well above this).
4. Add new variants as separate entries; do not repurpose an existing token.
5. Open a pull request; a different AI reviews it against this file before merge.

## Credit and license

The format of this file (YAML token front matter followed by Overview, Colors, Typography, Layout, Elevation, Shapes, Components, Do's and Don'ts, Responsive Behavior and Iteration Guide) follows the DESIGN.md format used by the open-source collection **awesome-design-md** by VoltAgent (https://github.com/VoltAgent/awesome-design-md), which is released under the MIT License. No design values or text were copied from that collection; every value here comes from the live Next-Xus sites.

MIT License notice for awesome-design-md:

> Copyright (c) 2026 VoltAgent
>
> Permission is hereby granted, free of charge, to any person obtaining a copy of this software and associated documentation files (the "Software"), to deal in the Software without restriction, including without limitation the rights to use, copy, modify, merge, publish, distribute, sublicense, and/or sell copies of the Software, and to permit persons to whom the Software is furnished to do so, subject to the following conditions:
>
> The above copyright notice and this permission notice shall be included in all copies or substantial portions of the Software.
>
> THE SOFTWARE IS PROVIDED "AS IS", WITHOUT WARRANTY OF ANY KIND, EXPRESS OR IMPLIED, INCLUDING BUT NOT LIMITED TO THE WARRANTIES OF MERCHANTABILITY, FITNESS FOR A PARTICULAR PURPOSE AND NONINFRINGEMENT. IN NO EVENT SHALL THE AUTHORS OR COPYRIGHT HOLDERS BE LIABLE FOR ANY CLAIM, DAMAGES OR OTHER LIABILITY, WHETHER IN AN ACTION OF CONTRACT, TORT OR OTHERWISE, ARISING FROM, OUT OF OR IN CONNECTION WITH THE SOFTWARE OR THE USE OR OTHER DEALINGS IN THE SOFTWARE.
