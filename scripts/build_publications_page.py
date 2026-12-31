#!/usr/bin/env python3
"""Copy the Publications page (scripts/publications-section.html) into a website's index.html.

    python scripts/build_publications_page.py index.html --site saras-trader
    python scripts/build_publications_page.py ../saras-global-site/index.html --site saras-global
    python scripts/build_publications_page.py ../sarasfintech/index.html --site sarasfintech

Only needed after a change to the look of the page. A new publication is a new entry in publications/list.json.
"""
import argparse, pathlib, re
a = argparse.ArgumentParser(); a.add_argument("file"); a.add_argument("--site", required=True, choices=["saras-trader", "saras-global", "sarasfintech"])
a = a.parse_args()
src = (pathlib.Path(__file__).parent / "publications-section.html").read_text()
src = src.replace("{{BASE}}", "" if a.site == "saras-trader" else "https://saras-trader.com/")
f = pathlib.Path(a.file); s = f.read_text()
before = {"css": "</head>", "page": '<section class="pg" id="contact">', "script": "</body>"}
for part, anchor in before.items():
    block = re.search(rf"<!-- publications:{part} -->.*?<!-- /publications:{part} -->\n", src, re.S)[0]
    old = re.findall(rf"<!-- publications:{part} -->.*?<!-- /publications:{part} -->\n", s, re.S)
    assert len(old) <= 1
    if old: s = s.replace(old[0], block)
    else:
        assert s.count(anchor) == 1, (anchor, s.count(anchor)); s = s.replace(anchor, block + anchor)
f.write_text(s); print("ok", f)
