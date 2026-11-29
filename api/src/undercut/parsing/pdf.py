"""The one place PDFs get turned into text. Every FIA PDF here is text-based, so OCR stays off.

pymupdf4llm >= 2.x defaults to use_ocr=True and OCRs any page it thinks has image text
(e.g. the FIA logo), which is slow and can inject garbage. Always go through this module.
"""

from pathlib import Path

import pymupdf
import pymupdf4llm


def to_markdown(path: str | Path) -> str:
    return pymupdf4llm.to_markdown(str(path), use_ocr=False)


def first_page_text(path: str | Path) -> str:
    """Plain text of page 1, for header fields (label line, then value line)."""
    with pymupdf.open(path) as doc:
        return doc[0].get_text()
