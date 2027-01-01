# saras-trader.com

Website of Saras-Trader: the open indicator library and the Saras Trader Suite.

Identity (Mohan, 7 Dec 2026): every page shows "Saras-Trader" as the name, support@saras-trader.com
as the email and "© 2026 Saras-Trader. All rights reserved." in the footer. No other company
name, email, address or location.

### Visual identity (shared by website and app)

| Token | Light (website default) | Dark (app, website dark mode) | Use |
|---|---|---|---|
| Background | `#f5f6f8` | `#0d1722` | page |
| Panel | `#ffffff` | `#132131` | cards |
| Soft | `#eaeef2` | `#1a2a3c` | chips, hover |
| Line | `#dde1e7` | `#243447` | borders |
| Ink | `#0f1b2a` | `#e9eef4` | text |
| Mute | `#566274` | `#9baabb` | secondary text |
| Red (brand) | `#d7261e` | `#ee4b42` | logo, brand marks only |
| Sage / teal (accent) | `#2b7a74` | `#6fc3ba` | buttons, links, highlights |
| Navy | `#0a1522`, `#12243a` | | website hero bands |

Rules: teal is the action colour; red is for the brand mark only (in a trading UI red means
loss). Profit green / loss red stay conventional in the app (`#5cc98b` / `#f07167` on dark).

Fonts (Google Fonts): **Newsreader** (headings), **IBM Plex Sans** (body), **IBM Plex Mono**
(numbers, code). Type rule, the same on the website and in the app: page and section titles
(h1, h2) in Newsreader weight 500 (600 for the small page titles inside the products); card
titles on public pages in Newsreader 500; text, labels and buttons in IBM Plex Sans; prices,
numbers and small eyebrow labels in IBM Plex Mono. In the app this is enforced in
`src/app/globals.css`, so page code should not set another font on headings.

Logos: the Saras crane on the website and for the Saras Trader Suite on the app's public
pages (`public/images/saras-crane.webp`, `SuiteLogo`); inside the app each product shows its
own mark (MagixPrism triangle `public/images/saras-prism-mark.png`, Magix hat
`public/images/saras-magix-mark.png`). Suite brand line: "Learn. Practise. Perform."

## Website

**Hosting:** GitHub Pages from `main`, custom domain via `CNAME` (`saras-trader.com`), `.nojekyll` present.
Push to `main` = live in about a minute once Pages is switched on.

**Structure:** one `index.html` (page, styles and script) plus the pictures in `images/`, no build step. It was
split out of `mohanw/saras-global-site` on 7 December 2026, with that repository's history kept.
- Pages are `<section class="pg" id="...">` blocks; a small hash router (`route()`) shows one at a
  time: `#home`, `#frameworks` (indicator library), `#markets` (Instrument), `#observatory`, `#rank` (Asset Ranking: description and sign-in button; the tool itself is in the app), `#suite` (Trader Suite overview, free trial and price line), `#simulator`, `#trader`, `#prism`, `#portfolio` (MagixPortfolio, the fourth product since 13 Dec 2026), `#publications` (articles, research papers and videos, since 31 Dec 2026), `#academy` (Trading Academy, free for members in the app; since 24 Dec 2026), `#faq` (suite, indicators and glossary), `#contact`, `#privacy`, `#risk`.
- Sub-menus: Indicators (`#sub`: frameworks, markets, observatory, rank; the menu shows one "Asset Ranking" link to `#rank`) and Trader Suite (`#sub2`: suite, simulator, trader, prism, portfolio, academy). The `G` list in the script says which pages belong to which sub-menu.
- Each page except home gets a dark "band" header automatically; its eyebrow text comes from the
  `labels` map in the script. The band runs the full width and its text starts on the same left line as the home page (`.phero`, 1 Jan 2027).
- Sign-in, sign-up and the products themselves are on the app at `https://app.saras-trader.com`.
- **Pictures:** separate files in `images/`, never base64 inside the page (26 Dec 2026). Below the first screen use `loading="lazy"`
  (written before `src`) with `width` and `height`; big ones also get a 900 px wide copy (`<name>-900.webp`) in `srcset`. Indicator screenshots
  are in `images/indicators/` and listed in `IMG` in the script as `[name, width, height]`.
- **Home video (31 Dec 2026):** the hero shows the full tour of the suite (YouTube `qeulvX5Pg4M`) behind our own picture (`images/suite-tour.webp`, `.tour`).
  The player (youtube-nocookie.com, allowed in the CSP `frame-src`) loads only after play is pressed and stops when another page is opened; `#privacy` says so.
  For a new video change the id in the link and in the script, and the picture.
- CSS tokens on `:root`, dark mode via `prefers-color-scheme` and `data-theme`. Building blocks:
  `.panel`, `.two`, `.cols`, `.btn` / `.btn.pri`, `.eyebrow`, `.lead`, `.note`, `ol.flow`, `.rs`
  (red first letter "S"), and `.tryit`, the free trial and price panel.
- **Prices (Mohan, 22 Dec 2026; rupees at ₹94 per dollar since 24 Dec):** the site shows one line only, "Free for 14 days, then from $9 a month (₹849 in India)", in the
  `.tryit` panel on `#suite` and each product page and in the FAQ. Plan cards and all other prices are in the app, for signed-in members.
  Buttons that lead to the app are teal.
- **Analytics:** Google Analytics 4 (`G-XQ0J9GGQZE`, shared with saras-global.com) with Consent Mode;
  default denied, banner `#sgck` stores the choice in `localStorage` `sg_consent`; `route()` sends one
  `page_view` per section (`sgPV`).
- **Visit counter:** footer `#vc`; POSTs once per session (`sessionStorage` `sg_v`) to
  `https://app.saras-trader.com/api/visits`, otherwise GETs; hidden if the call fails. The app keeps a
  separate count for each site, picked from the request's Origin.
- **Contact:** email only for now. The app's contact endpoint accepts saras-global.com only
  (`CONTACT_ALLOWED_ORIGINS`) and replies from info@saras-global.com.
- **Indicator library:** `LIB`, `IMG` (screenshots) and `CAP` in the script; quiz, Instrument picker,
  position size calculator and Observatory are drawn by the script too.

**Asset Ranking (`#rank`):** a short description with "Sign in to view". The tool itself is in the app, for signed-in members, at
`https://app.saras-trader.com/asset-ranking`. Edit the text in `scripts/asset-ranking-teaser.html` and copy it in with
`python scripts/build_rank_page.py index.html --site saras-trader` (and `--site saras-global` into saras-global.com).
Old `#consolidation` and `#trigger` links open `#rank`. This repository is public: ranking and scan code, rules and lists are
kept in the private app repository and never go here, branches and pull requests included (Mohan, 27 Dec 2026).

**Publications (`#publications`, 31 Dec 2026):** one list for all three websites, `publications/list.json` in this repository. saras-global.com and
sarasfintech.com load it from `https://saras-trader.com/publications/list.json`, so a new publication is added once, here.
- One page per topic, in the format of the app's How to guides (Mohan, 31 Dec 2026): title, video, contents, full text. An article and its video are one entry: `video` in `article.json`
  puts the player at the top, and `"video": true` in the list entry shows it on the card.
- New video without an article: add an entry (`heading`, `kind`, `title`, `summary`, `date`, `url`, `picture`; `length` is optional). `kind` is Article, Research paper or Video and makes the
  filter buttons, shown from four entries on. `heading` is the topic; a new topic also goes in `headings`, which sets the order. Newest comes first inside a topic.
- New article: write `publications/<slug>/article.json` (copy an existing one), run
  `python -I scripts/build_article.py <file.docx> publications/<slug>/article.json`, then add the list entry. It needs pandoc and Pillow. Never edit the built `index.html`.
  Articles have their own address, `https://saras-trader.com/publications/<slug>/`, and share `publications/article.css` and `scripts/article-template.html`.
- Look of the page: edit `scripts/publications-section.html` and copy it into each site with `scripts/build_publications_page.py`.
- Before publishing look for buttons in pictures that don't work on a page, other people's charts and data, and maps. This repository is public: a pushed branch is already readable, so
  show Mohan a private preview first.

**Security tags:** the `<head>` starts with a Content-Security-Policy meta tag, a referrer policy and a
small script that hides the page when another site puts it in a frame (GitHub Pages can't send headers).
A new outside script, font, frame or API host must be added to that policy, or the browser blocks it.

**Editing tips:** the file is large; change it with exact string replacement (Python
`str.replace` with an assertion on the count), never broad regexes. Check with Playwright at
1440 px and 390 px (no horizontal overflow, no page errors) before pushing.

**To add a page:** add a `<section class="pg" id="newid">`, a menu link in `#nav` (and footer),
`newid:"Label"` in `labels`, and if it sits under a sub-menu add it to `G` and the sub-menu.

The full technology handover guide is kept privately in the Saras-Prism repository at
`docs/SARAS-STACK.md`.
