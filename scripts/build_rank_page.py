"""Copy the Asset Ranking page (scripts/asset-ranking-teaser.html) into a
site's index.html. Run again after editing the page; it replaces the old copy.

    python scripts/build_rank_page.py index.html --site saras-trader
    python scripts/build_rank_page.py ../saras-global-site/index.html --site saras-global

Since 15 Dec 2026 Asset Ranking (Stock Rank, Consolidation, Smart Trigger) is
part of the Saras Trader Suite, for signed-in members only, at
https://app.saras-trader.com/asset-ranking. The websites show a short
description with a sign-in button, and the results are no longer published
on the sites. The first run on a site that still has the old pages removes
them (the Consolidation and Smart Trigger sections, their styles and scripts).
"""
import argparse
import re
from pathlib import Path

SRC = Path(__file__).with_name("asset-ranking-teaser.html")
START = "<!-- stock-rank:{part} -->"
END = "<!-- /stock-rank:{part} -->"
OLD_PARTS = ("setups-css", "setups-section", "setups-script")
# saras-global.com read the old data files from saras-trader.com; the page no longer loads anything.
CSP = {"saras-global": ("connect-src 'self' https://app.saras-global.com https://saras-trader.com",
                        "connect-src 'self' https://app.saras-global.com")}


def part(text, name):
    m = re.search(rf"<!--{name}-->\n(.*?)<!--/{name}-->", text, re.S)
    assert m, name
    return m.group(1)


def put(html, name, block):
    """Replace the marked block (the site must already have it)."""
    s, e = START.format(part=name), END.format(part=name)
    assert html.count(s) == 1 and html.count(e) == 1, (name, html.count(s))
    a, b = html.index(s), html.index(e) + len(e) + 1
    return html[:a] + f"{s}\n{block}{e}\n" + html[b:]


def drop(html, name):
    """Remove a marked block, if present."""
    s, e = START.format(part=name), END.format(part=name)
    if s not in html:
        return html
    a, b = html.index(s), html.index(e) + len(e) + 1
    return html[:a] + html[b:]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("index")
    ap.add_argument("--site", choices=["saras-trader", "saras-global"], required=True)
    a = ap.parse_args()
    path = Path(a.index)
    html = path.read_text(encoding="utf-8")
    src = SRC.read_text(encoding="utf-8")

    html = put(html, "css", part(src, "CSS"))
    html = put(html, "section", part(src, "SECTION"))
    html = put(html, "script", part(src, "SCRIPT"))
    for name in OLD_PARTS:
        html = drop(html, name)
    if a.site in CSP:
        old, new = CSP[a.site]
        html = html.replace(old, new)
    path.write_text(html, encoding="utf-8")
    print(f"{path}: Asset Ranking sign-in page written for {a.site}")


if __name__ == "__main__":
    main()
