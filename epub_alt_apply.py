#!/usr/bin/env python3
"""epub-alt-apply: write approved image descriptions from a worklist into a COPY of an EPUB.

Usage: epub_alt_apply.py book.epub worklist.csv new.epub
worklist.csv comes from epub_alt_report.py --csv. A person fills in, per row, either
new_description or decoration_yes_no = yes. Rows with neither stay untouched and are reported.
Only the alt/role of the listed <img> tags changes; every other file is copied byte for byte.
Standard library only, no network. Exit code 0 = all rows applied, 1 = some rows open, 2 = error.
"""
import csv, html, json, os, re, sys, zipfile

IMG = re.compile(rb"<img\b(?:[^>\"']|\"[^\"]*\"|'[^']*')*>", re.I)
SKIP = re.compile(rb"<!--.*?-->|<!\[CDATA\[.*?\]\]>", re.S)

def attr(tag, name):
    m = re.search(rb"(\s)" + name + rb"\s*=\s*(\"[^\"]*\"|'[^']*')", tag, re.I)
    return m, (html.unescape(m[2][1:-1].decode("utf-8", "replace")) if m else None)

def set_attr(tag, name, value):
    new = name + b'="' + html.escape(value, quote=True).encode() + b'"'
    m, _ = attr(tag, name)
    if m: return tag[:m.start()] + m[1] + new + tag[m.end():]
    end = len(tag) - (2 if tag.endswith(b"/>") else 1)
    return tag[:end].rstrip() + b" " + new + (b"/>" if tag.endswith(b"/>") else b">")

def apply(book, worklist, out):
    if os.path.exists(out): raise ValueError("output file exists already, nothing written")
    todo, still_open = {}, []
    with open(worklist, newline="", encoding="utf-8-sig") as f:
        for n, r in enumerate(csv.DictReader(f), 2):
            # a leading apostrophe protects spreadsheets, see epub_alt_report.py
            src = r["src"][1:] if r["src"][:2] in ("'=", "'+", "'-", "'@") else r["src"]
            text = " ".join((r.get("new_description") or "").split()); deco = (r.get("decoration_yes_no") or "").strip().lower() == "yes"
            if text and deco: raise ValueError(f"row {n}: description and decoration at the same time")
            todo.setdefault(r["page"], []).append((src, r["status"], text, deco, n))
            if not text and not deco: still_open.append(n)
    done = []
    with zipfile.ZipFile(book) as z, zipfile.ZipFile(out + ".part", "w") as w:
        missing = set(todo) - set(z.namelist())
        if missing: raise ValueError("page not in the book: " + ", ".join(sorted(missing)))
        for i in z.infolist():
            data = z.read(i)
            if i.filename in todo:
                rows = list(todo[i.filename])
                off = [m.span() for m in SKIP.finditer(data)]
                def fix(m):
                    if any(a <= m.start() < b for a, b in off): return m[0]
                    tag = m[0]; src = attr(tag, rb"src")[1] or ""
                    for r in rows:
                        # rows are in page order; an image that already has a good text is not in the list
                        if r[0] == src and status(tag) == r[1]:
                            rows.remove(r)
                            if r[2]: done.append(r[4]); return set_attr(tag, b"alt", r[2])
                            if r[3]: done.append(r[4]); return set_attr(set_attr(tag, b"alt", ""), b"role", "presentation")
                            return tag
                    return tag
                data = IMG.sub(fix, data)
                lost = [r[4] for r in rows if r[2] or r[3]]
                if lost: raise ValueError(f"image of row {lost[0]} not found in {i.filename}: is this the right book?")
            w.writestr(i, data)            # keeps order, names and compression, so mimetype stays first and stored
    os.replace(out + ".part", out)
    return {"rows_applied": len(done), "rows_still_open": still_open, "written": out}

def status(tag):
    sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
    from epub_alt_report import judge
    return judge(attr(tag, rb"alt")[1], attr(tag, rb"role")[1] in ("presentation", "none") or attr(tag, rb"aria-hidden")[1] == "true")

def main(a):
    if len(a) != 3: print(__doc__); return 2
    try: r = apply(*a)
    except (OSError, ValueError, KeyError, zipfile.BadZipFile) as e:
        if os.path.exists(a[2] + ".part"): os.remove(a[2] + ".part")
        print(json.dumps({"error": f"{type(e).__name__}: {e}"})); return 2
    print(json.dumps(r, indent=1)); return 1 if r["rows_still_open"] else 0

if __name__ == "__main__": sys.exit(main(sys.argv[1:]))
