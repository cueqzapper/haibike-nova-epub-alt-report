#!/usr/bin/env python3
"""epub-alt-report: which images in an EPUB need a description, and what does the file say about accessibility?

Usage: epub_alt_report.py book.epub [--csv worklist.csv]
Prints JSON. --csv writes one row per image that a person should look at, with caption and nearby text.
Exit code 0 = nothing to look at, 1 = something to look at, 2 = error or incomplete: part of the reading order
could not be read ("complete": false, see "files_not_found" and "spine_not_read"). The report is still printed then.
Standard library only, no network. The EPUB is read as data and never changed.
"""
import csv, json, posixpath, re, sys, zipfile
from html.parser import HTMLParser
from urllib.parse import unquote
from xml.etree import ElementTree as ET

OPF = "{http://www.idpf.org/2007/opf}"
FIELDS = ("accessMode", "accessModeSufficient", "accessibilityFeature", "accessibilityHazard", "accessibilitySummary")
USELESS = re.compile(r"(image|img|figure|fig\.?|picture|photo|illustration|cover|untitled)?[\s_.\-]*\d*[\d.]*"
                     r"|[^\s]+\.(jpe?g|png|gif|svg|webp|tiff?)", re.I)
VOID = {"area", "base", "br", "col", "embed", "hr", "img", "input", "link", "meta", "source", "track", "wbr"}

def judge(alt, decorative):
    if decorative: return "decorative"
    if alt is None: return "missing"
    if not alt.strip(): return "empty"
    return "useless" if USELESS.fullmatch(alt.strip()) else "has_text"

class Page(HTMLParser):
    def __init__(self):
        super().__init__(); self.lang = None; self.images = []; self.stack = []; self.last = ""; self.text = []
        self.figures = []; self.caption = None   # figures: open <figure> elements, innermost last, as [images, caption]
    def handle_starttag(self, tag, attrs):
        a = dict(attrs)
        if tag == "html": self.lang = a.get("xml:lang") or a.get("lang")
        if tag in ("p", "h1", "h2", "h3", "h4", "li"): self.text = []
        if tag == "figure": self.figures.append([[], ""])
        if tag == "figcaption": self.caption = []
        if tag == "img":
            # alt without a value (alt) is the same as alt=""
            alt = (a["alt"] or "") if "alt" in a else None
            deco = a.get("role") in ("presentation", "none") or a.get("aria-hidden") == "true"
            im = {"src": a.get("src") or "", "alt": alt, "status": judge(alt, deco), "caption": "", "text_before": self.last[-300:]}
            self.images.append(im)
            for f in self.figures: f[0].append(im)
    def handle_startendtag(self, tag, attrs):
        self.handle_starttag(tag, attrs)
        if tag not in VOID: self.handle_endtag(tag)
    def handle_endtag(self, tag):
        if tag in ("p", "h1", "h2", "h3", "h4", "li"):
            t = " ".join("".join(self.text).split())
            if t: self.last = t
            self.text = []
        if tag == "figcaption" and self.caption is not None:
            cap = " ".join("".join(self.caption).split())
            if self.figures: self.figures[-1][1] = cap
            self.caption = None
        if tag == "figure": self.end_figure()
    def end_figure(self):
        # the caption may stand before or after the images, so it is given out when the figure ends
        if not self.figures: return
        images, cap = self.figures.pop()
        for im in images: im["caption"] = im["caption"] or cap   # an inner figure's own caption wins
    def close(self):
        super().close()
        while self.figures: self.end_figure()
    def handle_data(self, d):
        self.text.append(d)
        if self.caption is not None: self.caption.append(d)

def report(path):
    with zipfile.ZipFile(path) as z:
        box = ET.fromstring(z.read("META-INF/container.xml"))
        opf = next(e.get("full-path") for e in box.iter() if e.tag.endswith("rootfile"))
        root = ET.fromstring(z.read(opf)); base = posixpath.dirname(opf)
        meta = {}
        for m in root.iter(OPF + "meta"):
            key = m.get("property") or m.get("name") or ""
            val = (m.text or "").strip() or (m.get("content") or "").strip()
            if key.startswith("schema:") and key[7:] in FIELDS: meta.setdefault(key[7:], []).append(val)
            if key == "dcterms:conformsTo": meta.setdefault("conformsTo", []).append(val)
        for l in root.iter(OPF + "link"):
            if l.get("rel") == "dcterms:conformsTo": meta.setdefault("conformsTo", []).append(l.get("href"))
        items = {i.get("id"): i for i in root.iter(OPF + "item")}
        images, nolang, missing_files, unread, pages = [], [], [], [], 0
        for ref in root.iter(OPF + "itemref"):
            it = items.get(ref.get("idref"))
            if it is None or not it.get("href"): unread.append(f"{ref.get('idref')}: not in manifest"); continue
            if it.get("media-type") != "application/xhtml+xml": unread.append(f"{it.get('href')}: {it.get('media-type')}"); continue
            name = posixpath.normpath(posixpath.join(base, unquote(it.get("href"))))
            try: src = z.read(name).decode("utf-8", "replace")
            except KeyError: missing_files.append(name); continue
            p = Page(); p.feed(src); p.close(); pages += 1
            if not p.lang: nolang.append(name)
            for im in p.images: images.append({"page": name, **im})
    count = {k: sum(i["status"] == k for i in images) for k in ("has_text", "decorative", "empty", "useless", "missing")}
    if not pages and not missing_files and not unread: unread.append("the reading order is empty")
    return {"epub_version": root.get("version"), "complete": not (missing_files or unread), "pages": pages, "images": len(images), "image_status": count,
            "accessibility_metadata": meta, "missing_metadata": [f for f in FIELDS if f not in meta and f != "accessModeSufficient"],
            "pages_without_language": nolang, "files_not_found": missing_files, "spine_not_read": unread,
            "note": "'empty' is right for decoration; a person must decide. 'has_text' does not mean the text is good. This is not a conformance check."}, images

def main(a):
    if not a or a[0].startswith("-"): print(__doc__); return 2
    rep, images = report(a[0])
    todo = [i for i in images if i["status"] in ("empty", "useless", "missing")]
    if "--csv" in a:
        with open(a[a.index("--csv") + 1], "w", newline="", encoding="utf-8") as f:
            w = csv.DictWriter(f, ["page", "src", "status", "alt", "caption", "text_before", "new_description", "decoration_yes_no"])
            w.writeheader()
            for i in todo:
                # leading = + - @ would run as a formula in a spreadsheet
                w.writerow({k: "'" + v if isinstance(v, str) and v[:1] in "=+-@" and v else v for k, v in i.items()})
    print(json.dumps(rep, indent=1, ensure_ascii=False))
    if not rep["complete"]: return 2
    return 1 if todo or rep["missing_metadata"] or rep["pages_without_language"] else 0

if __name__ == "__main__":
    try: sys.exit(main(sys.argv[1:]))
    except (OSError, zipfile.BadZipFile, KeyError, ET.ParseError, StopIteration, IndexError) as e:
        print(json.dumps({"error": f"{type(e).__name__}: {e}"})); sys.exit(2)
