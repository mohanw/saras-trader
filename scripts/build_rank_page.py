"""Copy the Stock Rank page (scripts/stock-rank-page.html) and the
Consolidation and Smart Trigger pages (scripts/setups-page.html) into a
site's index.html. Run again after editing a page; it replaces the old copy.

    python scripts/build_rank_page.py index.html --site saras-trader
    python scripts/build_rank_page.py ../saras-global-site/index.html --site saras-global
"""
import argparse
import re
from pathlib import Path

SRC = Path(__file__).with_name("stock-rank-page.html")
SETUPS_SRC = Path(__file__).with_name("setups-page.html")
DATA_URL = "https://saras-trader.com/data/stock-rank.json"
SETUPS_URL = "https://saras-trader.com/data/setups.json"
NEW_LINKS = '<a href="#consolidation">Consolidation</a><a href="#trigger">Smart Trigger</a>'

START = "<!-- stock-rank:{part} -->"
END = "<!-- /stock-rank:{part} -->"


def part(text, name):
    m = re.search(rf"<!--{name}-->\n(.*?)<!--/{name}-->", text, re.S)
    assert m, name
    return m.group(1)


def put(html, name, block, anchor, before=True):
    """Replace the marked block if present, else insert it at the anchor."""
    s, e = START.format(part=name), END.format(part=name)
    wrapped = f"{s}\n{block}{e}\n"
    if s in html:
        a, b = html.index(s), html.index(e) + len(e) + 1
        return html[:a] + wrapped + html[b:]
    assert html.count(anchor) == 1, (name, anchor, html.count(anchor))
    return html.replace(anchor, wrapped + anchor if before else anchor + wrapped)


def once(html, old, new):
    if new in html:
        return html
    assert html.count(old) == 1, (old, html.count(old))
    return html.replace(old, new)


RANK = '<a href="#rank">Stock Rank</a>'
LABELS = 'consolidation:"Saras-Trader · Consolidation",trigger:"Saras-Trader · Smart Trigger",'
# (old, new) menu edits per site: first those for Stock Rank, then those
# for Consolidation and Smart Trigger. Each group runs only until its
# pages are in the file, so running the builder again changes nothing.
MENU = {
    "saras-global": (
        [("connect-src 'self' https://app.saras-global.com",
          "connect-src 'self' https://app.saras-global.com https://saras-trader.com"),
         ('<a href="#observatory">Observatory</a><a href="#evaluation">Evaluation test</a>',
          '<a href="#observatory">Observatory</a>' + RANK + '<a href="#evaluation">Evaluation test</a>'),
         ('<a href="#observatory">Observatory</a><a href="#evaluation">Trading Evaluation Test</a>',
          '<a href="#observatory">Observatory</a>' + RANK + '<a href="#evaluation">Trading Evaluation Test</a>'),
         ('const ST=["frameworks","markets","observatory","evaluation","faq"]',
          'const ST=["frameworks","markets","observatory","rank","evaluation","faq"]'),
         ('observatory:"Saras-Trader",evaluation:', 'observatory:"Saras-Trader",rank:"Saras-Trader · Stock Rank",evaluation:')],
        [(RANK + '<a href="#evaluation">Evaluation test</a>', RANK + NEW_LINKS + '<a href="#evaluation">Evaluation test</a>'),
         (RANK + '<a href="#evaluation">Trading Evaluation Test</a>',
          RANK + NEW_LINKS + '<a href="#evaluation">Trading Evaluation Test</a>'),
         ('"observatory","rank","evaluation"', '"observatory","rank","consolidation","trigger","evaluation"'),
         ('rank:"Saras-Trader · Stock Rank",evaluation:', 'rank:"Saras-Trader · Stock Rank",' + LABELS + 'evaluation:')],
    ),
    "saras-trader": (
        [('<a href="#markets">Instrument</a><a href="#observatory">Observatory</a></div></div>',
          '<a href="#markets">Instrument</a><a href="#observatory">Observatory</a>' + RANK + '</div></div>'),
         ('<a href="#observatory">Observatory</a><a href="#faq">FAQ and glossary</a>',
          '<a href="#observatory">Observatory</a>' + RANK + '<a href="#faq">FAQ and glossary</a>'),
         ('["frameworks",["frameworks", "markets", "observatory"],"sub"]',
          '["frameworks",["frameworks", "markets", "observatory", "rank"],"sub"]'),
         ('observatory:"Saras-Trader",suite:', 'observatory:"Saras-Trader",rank:"Saras-Trader · Stock Rank",suite:')],
        [(RANK + '</div></div>', RANK + NEW_LINKS + '</div></div>'),
         (RANK + '<a href="#faq">FAQ and glossary</a>', RANK + NEW_LINKS + '<a href="#faq">FAQ and glossary</a>'),
         ('"observatory", "rank"],"sub"]', '"observatory", "rank", "consolidation", "trigger"],"sub"]'),
         ('rank:"Saras-Trader · Stock Rank",suite:', 'rank:"Saras-Trader · Stock Rank",' + LABELS + 'suite:')],
    ),
}
ANCHOR = {"saras-global": '<section class="pg" id="evaluation">', "saras-trader": '<section class="pg" id="suite">'}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("index")
    ap.add_argument("--site", choices=["saras-trader", "saras-global"], required=True)
    a = ap.parse_args()
    path = Path(a.index)
    html = path.read_text(encoding="utf-8")
    src = SRC.read_text(encoding="utf-8")
    css, section, script = part(src, "CSS"), part(src, "SECTION"), part(src, "SCRIPT")
    ssrc = SETUPS_SRC.read_text(encoding="utf-8")
    s_css, s_script = part(ssrc, "CSS"), part(ssrc, "SCRIPT")
    s_sections = part(ssrc, "SECTION-consolidation") + part(ssrc, "SECTION-trigger")
    if a.site == "saras-global":
        script = script.replace('var SRC="data/stock-rank.json";', f'var SRC="{DATA_URL}";')
        s_script = s_script.replace('var SRC="data/setups.json";', f'var SRC="{SETUPS_URL}";')

    rank_menu, setups_menu = MENU[a.site]
    if START.format(part="section") not in html:
        for old, new in rank_menu:
            html = once(html, old, new)
    if START.format(part="setups-section") not in html:
        for old, new in setups_menu:
            html = once(html, old, new)
    # one menu item, Asset Ranking, for the three views (13 Dec 2026)
    html = html.replace(RANK + NEW_LINKS, '<a href="#rank">Asset Ranking</a>')
    for lab in ("Stock Rank", "Consolidation", "Smart Trigger"):
        html = html.replace(f'"Saras-Trader · {lab}"', '"Saras-Trader · Asset Ranking"')
    sec_anchor = ANCHOR[a.site]

    html = put(html, "css", css, "</head>")
    html = put(html, "section", section, sec_anchor)
    html = put(html, "script", script, "</body>")
    html = put(html, "setups-css", s_css, "</head>")
    html = put(html, "setups-section", s_sections, sec_anchor)
    html = put(html, "setups-script", s_script, "</body>")
    path.write_text(html, encoding="utf-8")
    print(f"{path}: Stock Rank, Consolidation and Smart Trigger pages written for {a.site}")


if __name__ == "__main__":
    main()
