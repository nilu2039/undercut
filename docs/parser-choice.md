# Parser choice (30 Nov 2026)

**Decision:** pymupdf4llm (OCR off) for stewards' decisions and regulations; plain
`pymupdf.get_text()` for decision header fields and for text colour; pdfplumber for the
Penalty Guidelines table. Docling dropped.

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
