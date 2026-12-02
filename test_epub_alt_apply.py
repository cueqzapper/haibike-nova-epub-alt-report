import csv, json, os, subprocess, sys, tempfile, zipfile
here = os.path.dirname(os.path.abspath(__file__)); os.chdir(tempfile.mkdtemp())
PAGE = '''<?xml version="1.0"?><html xmlns="http://www.w3.org/1999/xhtml" lang="en"><body>
<!-- <img src="a.png"/> --><p>a &amp; b</p><img src="a.png"/><img class="x" src='b&amp;c.png' alt='image' />
<img src="a.png" alt="A good text"/><img src="a.png"/><img src="d.png" alt="" /><img src="e.png" alt="scan_1.jpg"></img></body></html>'''
with zipfile.ZipFile("b.epub", "w") as z:
    z.writestr("mimetype", "application/epub+zip", zipfile.ZIP_STORED)
    z.writestr("META-INF/container.xml", '<container xmlns="urn:oasis:names:tc:opendocument:xmlns:container"><rootfiles><rootfile full-path="c.opf"/></rootfiles></container>', zipfile.ZIP_DEFLATED)
    z.writestr("c.opf", '<package xmlns="http://www.idpf.org/2007/opf" version="3.0"><metadata/><manifest><item id="a" href="p.xhtml" media-type="application/xhtml+xml"/></manifest><spine><itemref idref="a"/></spine></package>', zipfile.ZIP_DEFLATED)
    z.writestr("p.xhtml", PAGE, zipfile.ZIP_DEFLATED)
def run(tool, *a):
    r = subprocess.run([sys.executable, os.path.join(here, tool), *a], capture_output=True, text=True); return r.returncode, json.loads(r.stdout)
run("epub_alt_report.py", "b.epub", "--csv", "w.csv")
rows = list(csv.DictReader(open("w.csv"))); assert [r["src"] for r in rows] == ["a.png", "b&c.png", "a.png", "d.png", "e.png"], rows
def save(v):
    for r, (t, d) in zip(rows, v): r["new_description"], r["decoration_yes_no"] = t, d
    with open("w2.csv", "w", newline="") as f: c = csv.DictWriter(f, rows[0]); c.writeheader(); c.writerows(rows)
save([("First", ""), ('Map with "A" < B & C', ""), ("Third", ""), ("", "yes"), ("", "")])
c, j = run("epub_alt_apply.py", "b.epub", "w2.csv", "n.epub"); assert c == 1 and j["rows_applied"] == 4 and j["rows_still_open"] == [6], j
new = zipfile.ZipFile("n.epub"); old = zipfile.ZipFile("b.epub"); t = new.read("p.xhtml").decode()
assert t == PAGE.replace('<p>a &amp; b</p><img src="a.png"/>', '<p>a &amp; b</p><img src="a.png" alt="First"/>').replace("alt='image' />", 'alt="Map with &quot;A&quot; &lt; B &amp; C" />').replace('text"/><img src="a.png"/>', 'text"/><img src="a.png" alt="Third"/>').replace('src="d.png" alt="" />', 'src="d.png" alt="" role="presentation"/>'), t
assert new.namelist() == old.namelist() and new.infolist()[0].compress_type == zipfile.ZIP_STORED and all(new.read(n) == old.read(n) for n in old.namelist() if n != "p.xhtml")
c, j = run("epub_alt_report.py", "n.epub"); assert j["image_status"] == {"has_text": 4, "decorative": 1, "empty": 0, "useless": 1, "missing": 0}, j
assert run("epub_alt_apply.py", "b.epub", "w2.csv", "n.epub")[0] == 2                 # never overwrites
save([("x", "yes")] + [("", "")] * 4); assert run("epub_alt_apply.py", "b.epub", "w2.csv", "q.epub")[0] == 2 and not os.path.exists("q.epub")
rows[0]["src"] = "zz.png"; save([("x", "")] + [("", "")] * 4); assert run("epub_alt_apply.py", "b.epub", "w2.csv", "q.epub")[0] == 2 and not os.path.exists("q.epub.part")
print("all tests passed")
