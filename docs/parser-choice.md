# Parser choice (30 Nov 2026)

**Decision:** pymupdf4llm (OCR off) for stewards' decisions; raw pymupdf spans for the
regulations and the Driving Standards Guidelines; plain `pymupdf.get_text()` for decision
header fields; pdfplumber words for the Penalty Guidelines table. Docling dropped.

> Revised during the regulation pipeline (same day): regulations moved from pymupdf4llm
> Markdown to pymupdf spans. See "Regulations: why spans, not Markdown" below.

## What was compared

Docling (`do_ocr=False`, table structure on) vs pymupdf4llm 2.2 on five Las Vegas GP 2026
decisions (long narrative penalty, collision, deleted-lap-times table, no-further-action
decision, one-page PU grid penalty) and Regulations Section B Issue 09 (101 pages).
Apple Silicon, Python 3.12.

| | one-time load | decisions, s/page | Section B (101 pp) |
|---|---:|---:|---:|
| Docling | 51 s | 0.33–1.80 | 31 s |
| pymupdf4llm | 0.1 s | 0.37–2.59* | 15 s |

\* measured with pymupdf4llm's default `use_ocr=True`; with OCR off it is faster again
(Penalty Guidelines: 6.3 s → 2.4 s).

## Findings

- **Decision headers:** Docling interleaves the two-column header block
  (`To The Stewards` / `The Team Manager, Oracle Red Bull Racing Document 64`).
  pymupdf4llm keeps it as a table; `pymupdf.get_text()` gives clean label/value lines.
- **Tables:** both render the deleted-lap-times table correctly.
- **Regulations:** Docling drops page furniture and emits `## B1.3` headings, but flattens
  `a.`/`b.` list items to the article's level. pymupdf4llm keeps the nesting and leaves the
  footer in — one fixed regex removes it. Neither keeps text colour, so pink change marks
  come from pymupdf spans either way.
- **Penalty Guidelines (13-page table):** pymupdf4llm collapses 8 columns to 6 on the
  "Causing a collision" page and splits some wrapped rows. pdfplumber keeps 8 columns on
  every page; wrapped lines come back as separate rows to be merged.
- **OCR trap:** pymupdf4llm ≥ 2 defaults to `use_ocr=True` and OCR'd 7 of 13 Penalty
  Guidelines pages, inserting struck-through watermark text into table cells. All calls
  go through `undercut.parsing.pdf.to_markdown`, which forces `use_ocr=False`.

## Why one parser

Docling's only advantage here was automatic header/footer removal, which a regex covers.
It cost a ~1 GB torch install, a 51 s model load, half the throughput, and a second parser
to maintain. pymupdf is needed regardless (header text, colour spans).

## Regulations: why spans, not Markdown

Building the regulation pipeline showed that the meaning of these PDFs is in layout and
colour, which any Markdown conversion throws away:

- **Page furniture** sits at fixed heights (y < 40pt, y > 775pt on A4). Dropping it by
  position is exact; regexes over Markdown chased five variants of the same footer.
- **Annotations** (governance notes, references, comments) are red / orange / green.
  pymupdf4llm turned the colour changes into broken italics mid-word
  (`_Advi_ s _ory C_ om _mittee:_`); with spans they are simply dropped by colour.
- **Changes since the previous issue** are pink; **deletions** are pink *with a
  strikethrough* — a thin line drawn over the glyphs, visible only in the page drawings.
  Without detecting it, deleted wording ends up inside the current article text
  (e.g. B1.6.2 in Section B Issue 09 read "creates an unsafe situation for in any way that
  could endanger"). With spans + drawings, struck characters are removed from the text and
  recorded as removed wording in `regulation_changes`.
- **Structure** is positional: article IDs are bold at x ≈ 43pt (contents pages list them
  in regular weight), list items at 92pt with continuations at 113pt, paragraphs 21.5pt
  apart vs 15.5pt line spacing.

pymupdf is already the library under pymupdf4llm, so this adds no dependency. Tables inside
regulation pages still come out as Markdown via `page.find_tables()`.
