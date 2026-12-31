#!/usr/bin/env python3
"""Turn a Word document into an article page: publications/<slug>/index.html and its pictures.

    python -I scripts/build_article.py <file.docx> publications/<slug>/article.json

article.json holds what the document does not say (title, summary, date, video, picture fixes).
Needs pandoc and Pillow. Run it again after a change to the document; never edit index.html by hand.
"""
import html, json, pathlib, re, subprocess, sys, tempfile
from PIL import Image

docx, conf = pathlib.Path(sys.argv[1]).resolve(), pathlib.Path(sys.argv[2]).resolve()
out, C = conf.parent, json.loads(conf.read_text())
SITE = "https://saras-trader.com/"
URL = f"{SITE}publications/{out.name}/"
esc = lambda s: html.escape(s, quote=True)
tmp = pathlib.Path(tempfile.mkdtemp())
body = subprocess.run(["pandoc", "-f", "docx+styles", str(docx), "-t", "html", "--wrap=none", f"--extract-media={tmp}"],
                      check=True, capture_output=True, text=True).stdout

# Title and date line come from article.json
body = body[body.index("<h2"):]
# Word styles: keep the coloured grades, drop the rest
body = re.sub(r'<span data-custom-style="Pill (Green|Red|Yellow)">(.*?)</span>', lambda m: f'<b class="pill {m[1].lower()}">{m[2]}</b>', body, flags=re.S)
body = re.sub(r'<span data-custom-style="Hyperlink">(.*?)</span>', r"\1", body, flags=re.S)
body = re.sub(r'<div data-custom-style="caption">\s*<p>(.*?)</p>\s*</div>', r"<figcaption>\1</figcaption>", body, flags=re.S)
body = re.sub(r'</?div[^>]*>\s*', "", body)
body = re.sub(r'<span data-custom-style="Table Head">(.*?)</span>', r"\1", body, flags=re.S)
body = re.sub(r'<(\w+) data-custom-style="[^"]*"', r"<\1", body)
assert "data-custom-style" not in body, re.findall(r'data-custom-style="[^"]*"', body)[:3]
body = re.sub(r"<li>\s*<p>(.*?)</p>\s*</li>", r"<li>\1</li>", body, flags=re.S)

# Pictures: WebP, with a 900 px copy for phones
(out / "img").mkdir(exist_ok=True)
for f in (out / "img").iterdir(): f.unlink()
def save(im, name):
    im.save(out / "img" / f"{name}.webp", quality=84, method=6)
    im.resize((900, round(im.height * 900 / im.width)), Image.LANCZOS).save(out / "img" / f"{name}-900.webp", quality=82, method=6)
def fig(m):
    src, alt, cap = pathlib.Path(m[1]), html.unescape(m[2]), m[3] or ""
    fix = C.get("pictures", {}).get(src.stem, {})
    if fix.get("drop"): return ""
    im = Image.open(src).convert("RGB")
    for box in fix.get("blank", []): im.paste(im.getpixel((2, 2)), tuple(box))
    if "crop" in fix: im = im.crop(fix["crop"])
    save(im, src.stem)
    alt = fix.get("alt", alt)
    if fix.get("caption"): cap = f"<figcaption>{esc(fix['caption'])}</figcaption>"
    return (f'<figure><img loading="lazy" src="img/{src.stem}.webp" srcset="img/{src.stem}-900.webp 900w, img/{src.stem}.webp {im.width}w" '
            f'sizes="(max-width:900px) 94vw, 760px" width="{im.width}" height="{im.height}" alt="{esc(alt)}">{cap}</figure>')
body = re.sub(r'<p><img src="([^"]+)"[^>]*?alt="([^"]*)"[^>]*></p>\s*(<figcaption>.*?</figcaption>)?', fig, body, flags=re.S)
assert body.count("<img") == body.count("<figure>"), "a picture was not converted"
for old, new in C.get("replace", []):
    assert body.count(old) == 1, (body.count(old), old)
    body = body.replace(old, new)

body = re.sub(r"<li>(?:<[^>]+>)*☐\s*(?:</[^>]+>)*\s*", '<li class="box">', body)

# Tables scroll sideways on phones; other sites open in a new tab
def table(m):
    head = m[0].split("</thead>")[0]; n = len(re.findall(r"<th[ >]", head))
    num = "<th>#</th>" in head
    wide = 0 if n < 3 else n * 150 if n < 6 else (n - num) * 125 + num * 46
    return f'<div class="tw" tabindex="0" role="region" aria-label="Table"><table{" class=num" if num else ""} style="min-width:{wide}px">{m[1] if not num else re.sub("<colgroup>.*?</colgroup>", "", m[1], flags=re.S)}</table></div>'
body = re.sub(r"<table[^>]*>(.*?)</table>", table, body, flags=re.S)
body = re.sub(r'<a href="(https?://[^"]+)"[^>]*>', r'<a href="\1" target="_blank" rel="noopener">', body)

V = C.get("video")
if V:
    save(Image.open(out / V["picture"]).convert("RGB"), "video")
    box = (f'<figure class="vid"><a class="play" href="https://youtu.be/{V["id"]}" data-yt="{V["id"]}" target="_blank" rel="noopener" aria-label="Play the video: {esc(V["title"])}">'
           f'<img loading="lazy" src="img/video.webp" srcset="img/video-900.webp 900w, img/video.webp 1280w" sizes="(max-width:900px) 94vw, 760px" width="1280" height="720" alt="">'
           f'<span><svg viewBox="0 0 24 24" aria-hidden="true"><path d="M6 3.5v17l14-8.5z"/></svg></span></a><figcaption>Video: {esc(V["title"])}. Plays from YouTube.</figcaption></figure>')
    assert body.count(V["before"]) == 1
    body = body.replace(V["before"], box + V["before"])

heads = re.findall(r'<h2 id="([^"]+)">(.*?)</h2>', body)
toc = "".join(f'<li><a href="#{i}">{t}</a></li>' for i, t in heads)
words = len(re.sub(r"<[^>]+>", " ", body).split())
minutes = round(words / 230 / 5) * 5 or 5
og = f"{URL}img/{C['cover']}.webp"
page = (pathlib.Path(__file__).parent / "article-template.html").read_text()
for k, v in dict(TITLE=esc(C["title"]), SUMMARY=esc(C["summary"]), URL=URL, OG=og, KIND=esc(C["kind"]), HEADING=esc(C["heading"]),
                 DATE=esc(C["date_text"]), ISO=C["date"], MINUTES=str(minutes), TOC=toc, BODY=body).items():
    page = page.replace("{{" + k + "}}", v)
assert "{{" not in page
(out / "index.html").write_text(page)
print(out / "index.html", words, "words,", minutes, "min,", body.count("<img"), "pictures,", body.count("<table"), "tables,", len(heads), "chapters")
