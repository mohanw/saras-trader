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
  time: `#home`, `#frameworks` (indicator library), `#markets` (Instrument), `#observatory`, `#rank` (Asset Ranking: description and sign-in button; the tool itself is in the app), `#suite` (Trader Suite overview, free trial and price line), `#simulator`, `#trader`, `#prism`, `#portfolio` (MagixPortfolio, the fourth product since 13 Dec 2026), `#academy` (Trading Academy, free for members in the app; since 24 Dec 2026), `#faq` (suite, indicators and glossary), `#contact`, `#privacy`, `#risk`.
- Sub-menus: Indicators (`#sub`: frameworks, markets, observatory, rank; the menu shows one "Asset Ranking" link to `#rank`) and Trader Suite (`#sub2`: suite, simulator, trader, prism, portfolio, academy). The `G` list in the script says which pages belong to which sub-menu.
- Each page except home gets a dark "band" header automatically; its eyebrow text comes from the
  `labels` map in the script.
- Sign-in, sign-up and the products themselves are on the app at `https://app.saras-trader.com`.
- **Pictures:** separate files in `images/`, never base64 inside the page (26 Dec 2026). Below the first screen use `loading="lazy"`
  (written before `src`) with `width` and `height`; big ones also get a 900 px wide copy (`<name>-900.webp`) in `srcset`. Indicator screenshots
  are in `images/indicators/` and listed in `IMG` in the script as `[name, width, height]`.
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

**Stock Rank (`#rank`):** momentum ranking of the India 200 (Nifty 200) and US 200 (largest S&P 500
companies), ported from Mohan's "Research Ranking v7" sheets: returns over 4 look-backs blended 40/20/20/20,
percentile rank 1–99, rank above 80 now and at the last two week ends = "Leading". `scripts/stock_rank.py`
builds `data/stock-rank.json` (prices from Yahoo Finance via `yfinance`); the "Stock Rank data" workflow
(`.github/workflows/stock-rank.yml`) runs it after the NSE and US closes and refreshes the stock lists
(`data/universe-*.csv`) on the 1st of each month.

**Login only since 15 Dec 2026 (Mohan):** Asset Ranking is a supporting tool of the Saras Trader Suite, open to
every signed-in member at `https://app.saras-trader.com/asset-ranking` (pages and data API in `mohanw/saras-magix`).
The workflow sends `data/stock-rank.json` and `data/setups.json` to `POST /api/asset-ranking?set=rank|setups` with the
`ASSET_RANKING_TOKEN` secret (same value as the app's Vercel setting) and never commits or uploads them (both are in
`.gitignore`; this repository is public). When more than 5% of a market's stocks have no latest close yet (usual for India in the early-morning run), that market is
left out of the upload and the app keeps its last ranking (`MIN_LATEST_SHARE`). Only changed stock lists are committed. The websites show a short description
with "Sign in to view": `scripts/asset-ranking-teaser.html`, copied in by
`python scripts/build_rank_page.py index.html --site saras-trader` (and `--site saras-global` into saras-global.com).
Old `#consolidation` and `#trigger` links open `#rank`.
Tests: `python -m pytest scripts/tests` (the rank is checked against the sheet's own numbers).
Labels stay neutral (Leading, Emerging, Fading): no buy or sell wording.

**Up / Down switch** (13 Dec 2026, Mohan's name for it): each Asset Ranking view has an Up / Down choice, kept in
`sessionStorage` `sr_dir` across views and markets. Down mirrors each screen: Stock Rank "Lagging" (rank below 20
at three week ends in a row and price below the 200-day average; also Weakening and Recovering), Consolidation
"Topping" (52-week high after the low, all five averages within 5%; `topping` in setups.json) and Smart Trigger
"Breakdown" (a close below the base low in the last 5 sessions, medium rank <= 50 and falling or short rank < 20;
`breakdown`). In India 200 the Down side lists only F&O stocks: the job reads NSE's lot-size file each run and keeps
`data/fno-india.csv` as the fallback (rows carry `fno`). Labels stay neutral: no sell or short wording.

**Global 200** (third market tab on all three pages, 13 Dec 2026): about 200 (198 on 13 Dec) hand-picked world, sector,
industry and theme indices in `data/universe-global.csv` (columns symbol, name, group in `sector`, TradingView
symbol in `tv`). Yahoo index tickers where they exist, otherwise an ETF that tracks the index. Each is measured
in its own currency; the "Country ETFs in USD" group shows the main markets in dollars. The list is edited by
hand (never refreshed by the job). Closes are carried over up to 5 missing sessions so markets with different
holidays compare the same dates.

**Crypto 50** (fourth market tab, 13 Dec 2026): 50 large crypto assets by market value, without stablecoins,
in `data/universe-crypto.csv` (chosen by hand, Yahoo `XXX-USD` tickers, TradingView `CRYPTO:XXXUSD`). Only
weekday closes are kept, so look-backs count the same sessions as the other markets. Prices below 1 keep 4
significant digits. Coins under $0.0001 (SHIB, PEPE, BONK) take their prices from Binance (`data-api.binance.vision`, USDT pairs), because Yahoo
rounds to 6 decimals; if Binance can't be reached they are left out of that run (`fix_tiny_prices`, 27 Dec 2026).

**AI 100, World Indices 50 and Commodities** (27 Dec 2026, Mohan): three more markets on all four views, lists edited by hand.
- `data/universe-ai.csv`: 100 companies from all countries whose products AI runs on, is built with or is sold as, in seven groups; market value of
  about $5 billion or more when chosen; one listing each. Review every quarter. New listings (Anthropic) start with their 60th session.
- `data/universe-indices.csv`: 50 stock market indices of 43 countries, a fund where Yahoo has no index history. They stay in Global 200 too.
- `data/universe-commodities.csv`: 24 single-commodity funds in US dollars, not futures: a continuous future jumps when its contract changes
  (lean hogs -18% in one day on 15 Aug 2025). KRBN is not used for carbon: Yahoo did not record its yearly payout, which looks like a 12% fall.
  Commodities without a fund that has a year of prices on Yahoo (heating oil, soybean oil, lumber, orange juice, iron ore, rice) are left out.

**Wrong prices from Yahoo:** a price of zero counts as missing (`drop_bad_prices`), and so do up to 5 sessions that are wrong by a factor of 3 or
more and then return (`drop_spikes`; the TOPIX ETF on 30 and 31 March 2026, around its 10:1 split).

**Consolidation and Smart Trigger:** the same job also writes
`data/setups.json` (`scripts/setups.py`, same India 200 / US 200 prices). Consolidation is Mohan's
"SP500 Consolidated Breakout Strategy" sheet as it is: 52-week low after the 52-week high, all five
averages (5/20/50/100/200) within 5% of the price, score = that + averages below the price (0..6), sorted
by score, then largest fall, then price. The sheet's trade rules (5% target, monthly top-ups below -20%)
are not shown. Smart Trigger (review of 13 Dec 2026) adds a breakout and a rank check: a base
(10 of 20 sessions passing the test), a close above the base top in the last 5 sessions, and medium rank
>= 50 and rising or short rank > 80. States: Triggered, Unconfirmed, Near trigger, Back in base. Both views
are in the app with Stock Rank (see above).

**Zone Reclaim** (all markets, Up side only, experimental, 27 Dec 2026): `scripts/zone_reclaim.py`, run by the same job,
adds a `zone` list to each market in `data/setups.json`. Weekly candles, finished weeks only. Zone = the body of a
green week at least 1x ATR(14) of the week before, valid for 26 weeks; broken = a weekly close below the zone low;
reclaim = a green week that closes back inside the zone with Stochastic (5,3,3) crossing up from below 25 in that week
or the one before; the price then has 2 weeks to return to the zone low; it ends at the zone top, at the low of the
reclaim week or after 12 weeks. States: Reclaimed, Retested, Zone broken, Reached zone top, Failed, No retest, Timed out
(ended ones stay 2 weeks). The rules are frozen (Mohan): do not tune them. They were tested on NSE stocks only, and the page says so.
A week is finished after Friday's close in India, on Friday 22:00 UTC for the other markets, and at the end of Sunday (UTC) for Crypto,
whose weekly candles include the weekend (`WEEK_ENDS`). Coins under $0.0001 (SHIB, PEPE, BONK) are left out: their prices have only 1 to 3 digits, too few for weekly levels. The edge is not proven, so the page shows no
win rates or returns.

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
