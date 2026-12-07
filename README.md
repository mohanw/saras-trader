# saras-global.com

Website of Saras Global (Saras Global Ventures LTD and Saras Fintech).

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

## Website — saras-global.com (`mohanw/saras-global-site`)

**Hosting:** GitHub Pages from `main`, custom domain via `CNAME` (`saras-global.com`),
`.nojekyll` present. Push to `main` = live in about a minute.

**Structure:** one self-contained `index.html` (~1.5 MB, includes base64 images). No build step.
- Pages are `<section class="pg" id="...">` blocks; a small hash router (`route()`) shows one at a
  time (`#home`, `#about`, `#research`, `#investing` (Approach), `#technology`, `#fintech`,
  `#culture`, `#observatory`, `#frameworks` (Saras-Trader library), `#markets` (Instrument),
  `#suite` (Saras Trader Suite overview and plans), `#simulator` (MagixSimulator), `#trader` (MagixTrader),
  `#prism` (MagixPrism, formerly Saras-Prism; old `#tradefx` redirects), `#faq`, `#privacy`, `#contact`, `#risk`,
  `#today` (Market)).
- Main menu: Market, Technology, Research, Saras-Trader, Trader Suite, Approach, Culture, Contact,
  About us, Saras Fintech. Saras-Trader has a sub-menu (`#sub`, list `ST` in the script); Trader Suite
  has one too (`#sub2`, list `SU`: suite, simulator, trader, prism).
- Plans are shown as `.plans` cards (trial, Pro, Annual, Elite) on `#suite` and each product page;
  `#suite` also has the "Build your suite" price calculator (`#suite-calc`, prices in the script).
- Each page gets a dark "band" header automatically; its eyebrow text comes from the `labels`
  map in the script.
- CSS tokens on `:root` (section 1), dark mode via `prefers-color-scheme` and `data-theme`.
- Building blocks: `.panel`, `.two`, `.cols`, `.three`, `.btn` / `.btn.pri`, `.eyebrow`,
  `.lead`, `.note`, `ol.flow`, `.rs` (red first letter "S").
- **Market page:** data in `<script type="application/json" id="today-data">` (schema in the
  scheduled task's prompt); rendered by the script; TradingView widgets load lazily.
- **Analytics:** Google Analytics 4 (`G-XQ0J9GGQZE`) with Consent Mode; default denied, banner `#sgck` stores the choice in `localStorage` `sg_consent`; `route()` sends one `page_view` per section as `/<id>` (`sgPV`). Keep "Page changes based on browser history events" off in the GA stream's enhanced measurement.
- **Visit counter:** footer `#vc`; POSTs once per session (`sessionStorage` `sg_v`) to `https://app.saras-global.com/api/visits`, otherwise GETs; hidden if the call fails.
- **Contact form:** posts to the Saras-Prism app's contact endpoint, which emails the team and
  sends the visitor a copy.

**Editing tips:** the file is large; change it with exact string replacement (Python
`str.replace` with an assertion on the count), never broad regexes. Check with Playwright at
1440 px and 390 px (no horizontal overflow, no page errors) before pushing.

**To add a page:** add a `<section class="pg" id="newid">`, add the menu link in `#nav` (and
footer), add `newid:"Label"` to `labels`, and if it belongs under Saras-Trader add it to `ST` and
`#sub`.

---


The full technology handover guide (app, services, environment) is kept privately in the
Saras-Prism repository at `docs/SARAS-STACK.md`.
