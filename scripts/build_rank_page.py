"""Copy the Stock Rank page (scripts/stock-rank-page.html) into a site's
index.html. Run again after editing the page; it replaces the old copy.

    python scripts/build_rank_page.py index.html --site saras-trader
    python scripts/build_rank_page.py ../saras-global-site/index.html --site saras-global
"""
import argparse
import re
from pathlib import Path

SRC = Path(__file__).with_name("stock-rank-page.html")
DATA_URL = "https://saras-trader.com/data/stock-rank.json"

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


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("index")
    ap.add_argument("--site", choices=["saras-trader", "saras-global"], required=True)
    a = ap.parse_args()
    path = Path(a.index)
    html = path.read_text(encoding="utf-8")
    src = SRC.read_text(encoding="utf-8")
    css, section, script = part(src, "CSS"), part(src, "SECTION"), part(src, "SCRIPT")

    if a.site == "saras-global":
        script = script.replace('var SRC="data/stock-rank.json";', f'var SRC="{DATA_URL}";')
        html = once(html, "connect-src 'self' https://app.saras-global.com",
                    f"connect-src 'self' https://app.saras-global.com https://saras-trader.com")
        html = once(html, '<a href="#observatory">Observatory</a><a href="#evaluation">Evaluation test</a>',
                    '<a href="#observatory">Observatory</a><a href="#rank">Stock Rank</a><a href="#evaluation">Evaluation test</a>')
        html = once(html, '<a href="#observatory">Observatory</a><a href="#evaluation">Trading Evaluation Test</a>',
                    '<a href="#observatory">Observatory</a><a href="#rank">Stock Rank</a><a href="#evaluation">Trading Evaluation Test</a>')
        html = once(html, 'const ST=["frameworks","markets","observatory","evaluation","faq"]',
                    'const ST=["frameworks","markets","observatory","rank","evaluation","faq"]')
        html = once(html, 'observatory:"Saras-Trader",evaluation:', 'observatory:"Saras-Trader",rank:"Saras-Trader · Stock Rank",evaluation:')
        sec_anchor = '<section class="pg" id="evaluation">'
    else:
        html = once(html, '<a href="#markets">Instrument</a><a href="#observatory">Observatory</a></div></div>',
                    '<a href="#markets">Instrument</a><a href="#observatory">Observatory</a><a href="#rank">Stock Rank</a></div></div>')
        html = once(html, '<a href="#observatory">Observatory</a><a href="#faq">FAQ and glossary</a>',
                    '<a href="#observatory">Observatory</a><a href="#rank">Stock Rank</a><a href="#faq">FAQ and glossary</a>')
        html = once(html, '["frameworks",["frameworks", "markets", "observatory"],"sub"]',
                    '["frameworks",["frameworks", "markets", "observatory", "rank"],"sub"]')
        html = once(html, 'observatory:"Saras-Trader",suite:', 'observatory:"Saras-Trader",rank:"Saras-Trader · Stock Rank",suite:')
        sec_anchor = '<section class="pg" id="suite">'

    html = put(html, "css", css, "</head>")
    html = put(html, "section", section, sec_anchor)
    html = put(html, "script", script, "</body>")
    path.write_text(html, encoding="utf-8")
    print(f"{path}: Stock Rank page written for {a.site}")


if __name__ == "__main__":
    main()
