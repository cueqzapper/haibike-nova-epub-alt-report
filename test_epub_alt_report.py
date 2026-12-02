import csv, json, os, subprocess, sys, tempfile, zipfile
here = os.path.dirname(os.path.abspath(__file__)); tmp = tempfile.mkdtemp(); book = os.path.join(tmp, "b.epub"); out = os.path.join(tmp, "o.csv")
def run(body, meta="", html='<html xmlns="http://www.w3.org/1999/xhtml" lang="en">', item="", spine=""):
    with zipfile.ZipFile(book, "w") as z:
        z.writestr("META-INF/container.xml", '<container xmlns="urn:oasis:names:tc:opendocument:xmlns:container"><rootfiles><rootfile full-path="O/c.opf"/></rootfiles></container>')
        z.writestr("O/c.opf", f'<package xmlns="http://www.idpf.org/2007/opf" version="3.0"><metadata>{meta}</metadata><manifest><item id="a" href="my%20page.xhtml" media-type="application/xhtml+xml"/>{item}</manifest><spine><itemref idref="a"/>{spine}</spine></package>')
        z.writestr("O/my page.xhtml", f"{html}<body>{body}</body></html>")
    r = subprocess.run([sys.executable, os.path.join(here, "epub_alt_report.py"), book, "--csv", out], capture_output=True, text=True)
    return r.returncode, json.loads(r.stdout), list(csv.DictReader(open(out, encoding="utf-8")))
FULL = "".join(f'<meta property="schema:{k}">x</meta>' for k in ("accessMode", "accessibilityFeature", "accessibilityHazard", "accessibilitySummary"))
c, j, rows = run('<p>=See the map.</p><figure><img src="m.png" alt="Figure 2.1"/><figcaption>Rivers of <i>Kent</i></figcaption></figure><img src="x.png"/><img src="y.png" alt=""/><img src="z.png" alt="scan_01.jpg"/><img src="d.png" role="presentation"/><img src="g.png" alt="A map of Kent with three rivers"/>')
assert c == 1 and j["image_status"] == {"has_text": 1, "decorative": 1, "empty": 1, "useless": 2, "missing": 1}, j
assert len(rows) == 4 and rows[0]["caption"] == "Rivers of Kent" and rows[0]["text_before"] == "'=See the map.", rows
assert len(j["missing_metadata"]) == 4
c, j, rows = run('<img src="g.png" alt="Map"/>', FULL); assert c == 0 and not rows and not j["missing_metadata"], j
c, j, _ = run("<p>x</p>", FULL, '<html xmlns="http://www.w3.org/1999/xhtml">'); assert c == 1 and j["pages_without_language"] == ["O/my page.xhtml"], j
for alt in ("1984", "Image", "fig. 3", "photo-12"): assert run(f'<img src="a" alt="{alt}"/>', FULL)[1]["image_status"]["useless"] == 1, alt
# caption before or after the image, two images, nested figures
for body in ('<figcaption>Cap</figcaption><img src="a"/><img src="b"/>', '<img src="a"/><img src="b"/><figcaption>Cap</figcaption>', '<img src="a"/><figcaption>Cap</figcaption><img src="b"/>'):
    assert [r["caption"] for r in run(f"<figure>{body}</figure><img src='c'/>", FULL)[2]] == ["Cap", "Cap", ""], body
rows = run('<figure><figcaption>Outer</figcaption><figure><img src="a"/><figcaption>Inner</figcaption></figure><img src="b"/></figure>', FULL)[2]
assert [r["caption"] for r in rows] == ["Inner", "Outer"], rows
# a part of the reading order that cannot be read is never a clean result
GOOD = '<img src="g.png" alt="Map"/>'
c, j, _ = run(GOOD, FULL, item='<item id="b" href="gone.xhtml" media-type="application/xhtml+xml"/>', spine='<itemref idref="b"/>')
assert c == 2 and not j["complete"] and j["files_not_found"] == ["O/gone.xhtml"], j
c, j, _ = run(GOOD, FULL, spine='<itemref idref="nowhere"/>'); assert c == 2 and j["spine_not_read"] == ["nowhere: not in manifest"], j
c, j, _ = run(GOOD, FULL, item='<item id="s" href="p.svg" media-type="image/svg+xml"/>', spine='<itemref idref="s"/>'); assert c == 2 and j["spine_not_read"] == ["p.svg: image/svg+xml"], j
c, j, _ = run(GOOD, FULL); assert c == 0 and j["complete"], j
open(book, "w").write("no zip")
assert subprocess.run([sys.executable, os.path.join(here, "epub_alt_report.py"), book], capture_output=True).returncode == 2
print("all tests passed")
