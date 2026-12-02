# epub-alt-report

Shows which images in an EPUB still need a description, and what the book says about its accessibility. It also writes a worklist (CSV) with caption and nearby text, so an editor can fill in the missing descriptions.

## Use

Python 3.9 or newer, no packages to install, no network.

```
python3 epub_alt_report.py book.epub
python3 epub_alt_report.py book.epub --csv worklist.csv
```

Each image gets one status:

| Status | Meaning |
|---|---|
| `has_text` | There is a description. Nobody checked if it is good. |
| `decorative` | Marked with `role="presentation"`, `role="none"` or `aria-hidden="true"`. |
| `empty` | `alt=""`. Right for decoration, wrong for a figure. A person must decide. |
| `useless` | Only a word like "image", a number, or a file name. |
| `missing` | No `alt` at all. |

The report also lists missing schema.org accessibility metadata, conformance statements and pages without a language.

Exit code: `0` nothing to look at, `1` something to look at, `2` error or incomplete. Incomplete means that part of the reading order is missing from the file or is not XHTML (`complete: false`, listed in `files_not_found` and `spine_not_read`). The rest is still reported.

## Limits

- This is not a conformance check. Use [Ace by DAISY](https://daisy.github.io/ace/) for that.
- A book can mark every image as decorative and still get exit code 0 for images. Look at the `decorative` count.
- Only `<img>` is read. Inline SVG and MathML are not.
- The EPUB is never changed.

Tried on 37 openly available scholarly EPUBs from 15 publishers (1,811 images): no crash, and the image count matched a separate count for every book.

## Test

`python3 test_epub_alt_report.py`

MIT licence.
