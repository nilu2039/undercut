"""Split extracted regulation lines into article chunks. Hand-written on purpose.

Structure of an FIA regulations section (e.g. Section B, Sporting):

    ARTICLE B1: ORGANISATION OF A COMPETITION      part heading
    B1.3   Officials                                heading article (title only, has children)
    B1.3.1 From among holders of ... the FIA:       numbered paragraph -> one chunk
           a. A minimum of three ... stewards ...   list item          -> chunk B1.3.1a
           b. A Race Director.                      list item          -> chunk B1.3.1b
    APPENDIX B1: DEFINITIONS                        appendix, no IDs   -> size-bounded chunks
    APPENDIX B5: APPROVED CHANGES ... SUBSEQUENT YEARS   -> stop: future-year wording

Output rules:
- One chunk per numbered paragraph. Articles that are nothing but a title (B1.3 Officials)
  are not chunks. `title` is a breadcrumb of heading titles down to the article's own
  subtitle, e.g. B5.13.2 -> "Safety Car (SC) › During a SC Deployment".
- First-level lettered items also become chunks (`B1.3.1a`, parent `B1.3.1`), because the
  stewards cite them that way. The paragraph chunk keeps the full text, items included.
- No 2026 PDF prints a letter-suffixed article heading: `B1.6.3a`-style references are
  lettered items. If one ever appears and collides with an item ID, the article wins.
"""

from __future__ import annotations

import logging
import re
from dataclasses import dataclass, field

from undercut.regulations.extract import ITEM_MARKER, ITEM_X, RIGHT_COLUMN_X, Line

log = logging.getLogger(__name__)

LETTER_ITEM = re.compile(r"^([a-z])\.\s+(.*)$", re.S)
FUTURE_YEARS = re.compile(r"SUBSEQUENT YEARS", re.I)
APPENDIX_CHUNK_CHARS = 2500


def parent_of(article: str) -> str | None:
    """B1.6.3a -> B1.6.3, B1.6.3 -> B1.6, B1.6 -> None (top-level articles have no parent)."""
    if re.search(r"\d[a-z]$", article):
        return article[:-1]
    head, _, _ = article.rpartition(".")
    return head if "." in head else None


@dataclass
class Chunk:
    article: str
    parent_article: str | None
    title: str | None
    text: str
    part: str  # "ARTICLE B1: ORGANISATION OF A COMPETITION"
    kind: str  # article | item | appendix
    pages: list[int] = field(default_factory=list[int])
    pink: str = ""  # text marked as inserted/changed since the previous issue
    deleted: str = ""  # struck-through text: wording removed in this issue
    id_is_pink: bool = False


@dataclass
class _Open:
    article: str  # as stored; "-2" appended if the PDF reuses a number
    source_id: str  # as printed in the PDF
    part: str
    first: Line
    has_title: bool
    lines: list[Line] = field(default_factory=list[Line])


TITLE_MAX_CHARS = 120
TITLE_MAX_X1 = 470.0  # pt; body text wraps at ~550pt
PARAGRAPH_GAP = 18.5  # pt between line tops


def own_title(first: Line, nxt: Line | None) -> str | None:
    """The article's subtitle, if its first line is one ("B1.3 Officials").

    A title has no closing punctuation, ends well short of the right margin (wrapped prose
    runs to it), and is followed by a new sentence, a quoted term, a list, a table,
    another article, or nothing.
    """
    body = first.body
    if not body or len(body) > TITLE_MAX_CHARS or body[-1] in ".,;:" or not body[0].isupper():
        return None
    if first.x1 and first.x1 > TITLE_MAX_X1:
        return None
    if nxt is None or nxt.article_id or nxt.part or nxt.kind == "table":
        return body
    starts_new = nxt.text[:1].isupper() or nxt.text[:1] in '“"(' or ITEM_MARKER.match(nxt.text + " ")
    return body if starts_new else None


def paragraphs(lines: list[Line]) -> list[str]:
    """Join wrapped lines into paragraphs; list items and tables start new paragraphs.

    Text back at the item indent after a list item ("And may nominate:") is a new
    paragraph, not a continuation of the item (item continuations are indented further).
    A vertical gap wider than normal line spacing (~15.5pt; paragraphs ~21.5pt) also
    starts a new paragraph, which is what separates entries in the Definitions appendices.
    """
    paras: list[str] = []
    in_item = False
    prev: Line | None = None
    for ln in lines:
        text = ln.body if ln.article_id else ln.text
        if not text:
            continue
        is_marker = bool(ITEM_MARKER.match(text + " "))
        starts_new = ln.kind == "table" or is_marker or not paras
        if paras and paras[-1].startswith("|"):  # never append prose to a table
            starts_new = True
        if in_item and not is_marker and ln.x <= ITEM_X[1]:
            starts_new = True
        if prev is not None and prev.page == ln.page and ln.y - prev.y > PARAGRAPH_GAP:
            starts_new = True
        prev = ln
        if is_marker:
            in_item = True
        elif starts_new:
            in_item = False
        if starts_new:
            paras.append(text)
        elif paras[-1].endswith("-") and not paras[-1].endswith(" -"):
            paras[-1] = paras[-1][:-1] + text  # re-join a hyphenated line break
        else:
            paras[-1] += " " + text
    return paras


def _items(lines: list[Line]) -> list[tuple[str, str]]:
    """First-level lettered items of a paragraph: [("a", text incl. sub-items), ...]."""
    items: list[tuple[str, list[Line]]] = []
    attached = False  # are indented lines still continuing the last item?
    for ln in lines[1:]:
        at_item_indent = ITEM_X[0] <= ln.x <= ITEM_X[1] or ln.x >= RIGHT_COLUMN_X  # 2-column lists
        is_item = ln.kind == "body" and at_item_indent and LETTER_ITEM.match(ln.text)
        if is_item:
            items.append((ln.text[0], [ln]))
            attached = True
        elif items and attached and ITEM_X[1] < ln.x < RIGHT_COLUMN_X:
            items[-1][1].append(ln)  # continuation or sub-item ("i.", "ii.")
        else:
            attached = False  # paragraph text between list blocks ("And may nominate:")
    # A list is only a list if it starts at "a" and runs in order; this rejects
    # sentences that merely begin with a letter and a full stop.
    letters = [letter for letter, _ in items]
    if not letters or letters != [chr(ord("a") + i) for i in range(len(letters))]:
        return []
    return [(letter, "\n".join(paragraphs(group))) for letter, group in items]


def breadcrumb(article: str, titles: dict[str, str]) -> str | None:
    chain: list[str] = []
    a: str | None = article
    while a:
        if a in titles:
            chain.append(titles[a])
        a = parent_of(a)
    return " › ".join(reversed(chain)) or None


def _close(cur: _Open, titles: dict[str, str]) -> list[Chunk]:
    lines = [cur.first, *cur.lines]
    body_lines = [ln for ln in lines if ln.kind != "annotation"]
    if cur.has_title:  # the first line is the subtitle, not body text
        body_lines = body_lines[1:]
    text = "\n".join(paragraphs(body_lines))
    pages = sorted({ln.page for ln in lines})
    pink = " ".join(ln.pink for ln in lines if ln.pink and ln.kind != "annotation")
    deleted = " ".join(ln.deleted for ln in lines if ln.deleted)
    if not text:
        if not deleted:
            return []  # title-only heading article
        # Every word is struck through: the article was deleted in this issue.
        return [
            Chunk(cur.article, parent_of(cur.source_id), None, "", cur.part, "removed", pages, deleted=deleted)
        ]
    parent = parent_of(cur.source_id)
    own = [cur.first.body] if cur.has_title else []
    title = " › ".join(filter(None, [breadcrumb(parent, titles) if parent else None, *own])) or None
    item_title = title
    chunk = Chunk(
        article=cur.article,
        parent_article=parent,
        title=title,
        text=text,
        part=cur.part,
        kind="article",
        pages=pages,
        pink=pink,
        deleted=deleted,
        id_is_pink=cur.first.id_is_pink,
    )
    out = [chunk]
    # _items skips its first line (the paragraph lead-in); keep the ID line in front.
    for letter, item_text in _items([cur.first, *[ln for ln in body_lines if ln is not cur.first]]):
        out.append(
            Chunk(
                article=cur.article + letter,
                parent_article=cur.article,
                title=item_title,
                text=item_text,
                part=cur.part,
                kind="item",
                pages=pages,
            )
        )
    return out


def _appendix_chunks(part: str, appendix_id: str, title: str, lines: list[Line]) -> list[Chunk]:
    paras = paragraphs([ln for ln in lines if ln.kind != "annotation"])
    groups: list[list[str]] = [[]]
    for p in paras:
        if groups[-1] and sum(len(x) for x in groups[-1]) + len(p) > APPENDIX_CHUNK_CHARS:
            groups.append([])
        groups[-1].append(p)
    groups = [g for g in groups if g]
    base = f"APPENDIX {appendix_id}"
    return [
        Chunk(
            article=base if len(groups) == 1 else f"{base}.{i}",
            parent_article=None if len(groups) == 1 else base,
            title=title,
            text="\n".join(g),
            part=part,
            kind="appendix",
            pages=sorted({ln.page for ln in lines}),
        )
        for i, g in enumerate(groups, start=1)
    ]


def _content_start(lines: list[Line]) -> int:
    """Index of the part heading just before the first article ID (skips contents pages)."""
    first_id = next((i for i, ln in enumerate(lines) if ln.article_id), None)
    if first_id is None:
        return 0
    return max((i for i in range(first_id) if lines[i].part), default=first_id)


def split(lines: list[Line]) -> list[Chunk]:
    lines = lines[_content_start(lines) :]

    # Pass 1: every article's own title, for breadcrumbs (first occurrence of an ID wins).
    titles: dict[str, str] = {}
    titled_lines: set[int] = set()
    for i, ln in enumerate(lines):
        if ln.article_id:
            nxt = next((x for x in lines[i + 1 :] if x.kind != "annotation" and x.text), None)
            if t := own_title(ln, nxt):
                titles.setdefault(ln.article_id, t)
                titled_lines.add(id(ln))

    # Pass 2: group lines under articles / appendices.
    chunks: list[Chunk] = []
    used: dict[str, int] = {}  # article ID -> times seen (the PDFs occasionally reuse a number)
    part = ""
    cur: _Open | None = None
    appendix: tuple[str, str, list[Line]] | None = None  # (id, title, lines)

    def flush() -> None:
        nonlocal cur, appendix
        if cur is not None:
            chunks.extend(_close(cur, titles))
            cur = None
        if appendix is not None:
            chunks.extend(_appendix_chunks(part, *appendix))
            appendix = None

    for ln in lines:
        if ln.part:
            flush()
            kind, pid, ptitle = ln.part
            if kind == "APPENDIX" and FUTURE_YEARS.search(ptitle):
                break
            part = f"{kind} {pid}: {ptitle}"
            if kind == "APPENDIX":
                appendix = (pid, ptitle, [])
        elif ln.article_id and ln.id_is_struck and appendix is None:
            # A deleted article (ID struck through). It does not use up the number: the
            # FIA often deletes an article and inserts a new one under the same ID.
            flush()
            cur = _Open(article=ln.article_id, source_id=ln.article_id, part=part, first=ln, has_title=False)
        elif ln.article_id and appendix is None:
            flush()
            n = used[ln.article_id] = used.get(ln.article_id, 0) + 1
            if n > 1:
                log.warning(
                    "%s is numbered twice in the PDF (page %d); storing as %s-%d",
                    ln.article_id,
                    ln.page,
                    ln.article_id,
                    n,
                )
            article = ln.article_id if n == 1 else f"{ln.article_id}-{n}"
            cur = _Open(
                article=article, source_id=ln.article_id, part=part, first=ln, has_title=id(ln) in titled_lines
            )
        elif appendix is not None:
            appendix[2].append(ln)
        elif cur is not None:
            cur.lines.append(ln)
    flush()

    # Item IDs could collide with letter-suffixed articles; articles win. Deleted articles
    # are kept aside: they may share their ID with the article that replaced them.
    removed = [c for c in chunks if c.kind == "removed"]
    seen: dict[str, Chunk] = {}
    for c in chunks:
        if c.kind == "removed":
            continue
        if c.article in seen:
            if c.kind == "item":
                continue
            if seen[c.article].kind == "item":
                seen[c.article] = c
                continue
            log.warning("duplicate article %s (pages %s and %s)", c.article, seen[c.article].pages, c.pages)
            continue
        seen[c.article] = c
    return list(seen.values()) + removed
