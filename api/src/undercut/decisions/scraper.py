"""Crawl the FIA documents listing for one season and download every F1 document PDF.

How the FIA site is laid out (checked Nov 2026):
- /documents/champions/formula-1 has a "Season" <select> whose options link to
  /documents/champions/formula-1/season/season-<year>-<id>.
- That season page has a "Championship" <select>. The F1 option narrows the event list
  to Grands Prix only (unfiltered, F2/F3 venue events like "Lusail" are mixed in).
- The most recent event's documents are inline in the page. Every other event is an
  <a class="event-title data-id-<n> use-ajax"> whose documents come from
  GET /decision-document-list/ajax/<n>, a Drupal AJAX JSON command list where one
  "insert" command holds the document-list HTML.
- Each document is <a href="/system/files/decision-document/<name>.pdf"> with a
  ".title" like "Doc 48 - Infringement - Car 18 - Unsafe act" and a published date.

Re-runs are safe: URLs already in the manifest are skipped. Whether a document is a
stewards' decision ("From: The Stewards") is decided after download, by the header parser.
"""

from __future__ import annotations

import hashlib
import json
import logging
import re
import time
from collections.abc import Iterator
from dataclasses import asdict, dataclass
from datetime import UTC, datetime
from pathlib import Path
from typing import Any
from urllib.parse import unquote, urljoin

import httpx
from bs4 import BeautifulSoup, Tag

from undercut.config import Settings, get_settings
from undercut.decisions.header import DECISION_TITLE

log = logging.getLogger(__name__)

LISTING_PATH = "/documents/champions/formula-1"
F1_CHAMPIONSHIP_LABEL = "FIA Formula One World Championship"
DOC_TITLE_RE = re.compile(r"^Doc\s+(?P<num>\d+)\s*-\s*(?P<title>.+)$", re.IGNORECASE)


@dataclass
class DocLink:
    url: str
    event: str
    doc_number: int | None
    title: str
    published: str | None  # as shown on the site, e.g. "29.11.26 20:45" (CET)


@dataclass
class ManifestEntry:
    url: str
    event: str
    filename: str  # relative to the decisions dir
    fetched_at: str
    season: int
    doc_number: int | None
    title: str
    published: str | None
    sha256: str
    bytes: int


def slugify(value: str) -> str:
    return re.sub(r"[^a-z0-9]+", "-", value.lower()).strip("-")


RATE_LIMIT_WAIT = 60.0  # seconds, when a 429 has no usable Retry-After header


def retry_after(header: str | None) -> float:
    """Seconds to wait from a Retry-After header (delta-seconds form), else RATE_LIMIT_WAIT."""
    try:
        return max(float(header), 1.0) if header else RATE_LIMIT_WAIT
    except ValueError:  # the HTTP-date form: not worth parsing for this site
        return RATE_LIMIT_WAIT


class PoliteClient:
    """httpx client that waits `delay` seconds between requests and retries transient errors."""

    def __init__(self, settings: Settings, retries: int = 3):
        self.delay = settings.scraper_delay_seconds
        self.retries = retries
        self._last = 0.0
        self._client = httpx.Client(
            base_url=settings.fia_base_url,
            headers={"User-Agent": settings.scraper_user_agent},
            timeout=30.0,
            follow_redirects=True,
        )

    def get(self, url: str) -> httpx.Response:
        for attempt in range(1, self.retries + 1):
            wait = self.delay - (time.monotonic() - self._last)
            if wait > 0:
                time.sleep(wait)
            self._last = time.monotonic()
            try:
                resp = self._client.get(url)
                if resp.status_code < 500 and resp.status_code != 429:
                    resp.raise_for_status()
                    return resp
                log.warning("HTTP %s for %s (attempt %d)", resp.status_code, url, attempt)
                if resp.status_code == 429:  # rate limited: wait as long as the server asks
                    time.sleep(retry_after(resp.headers.get("Retry-After")))
                    continue
            except httpx.TransportError as exc:
                log.warning("%s for %s (attempt %d)", exc, url, attempt)
            time.sleep(2**attempt)
        raise RuntimeError(f"giving up on {url} after {self.retries} attempts")

    def close(self) -> None:
        self._client.close()


# --- listing pages -----------------------------------------------------------------------


def _attr(tag: Tag, name: str) -> str:
    """An HTML attribute as a string (BeautifulSoup types multi-valued attributes as lists)."""
    value = tag.get(name)
    if isinstance(value, list):
        return " ".join(value)
    return value or ""


def _select_options(soup: BeautifulSoup) -> Iterator[tuple[str, str]]:
    for opt in soup.select("select option"):
        value = _attr(opt, "value")
        if value and value != "0":
            yield opt.get_text(strip=True), value


def find_season_url(listing_html: str, season: int) -> str:
    soup = BeautifulSoup(listing_html, "html.parser")
    for label, value in _select_options(soup):
        if label.upper() == f"SEASON {season}":
            return value
    raise LookupError(f"season {season} not found on the FIA listing page")


def find_f1_url(season_html: str) -> str:
    soup = BeautifulSoup(season_html, "html.parser")
    for label, value in _select_options(soup):
        if label == F1_CHAMPIONSHIP_LABEL and "/championships/" in value:
            return value
    raise LookupError("F1 championship filter not found on the season page")


def _parse_doc_rows(container: Tag | BeautifulSoup, event: str) -> list[DocLink]:
    docs: list[DocLink] = []
    for a in container.select('a[href*="/system/files/decision-document/"]'):
        title_el = a.select_one(".title")
        href = _attr(a, "href")
        raw_title = title_el.get_text(" ", strip=True) if title_el else Path(href).stem
        m = DOC_TITLE_RE.match(raw_title)
        published_el = a.select_one(".date-display-single")
        docs.append(
            DocLink(
                url=urljoin("https://www.fia.com", href),
                event=event,
                doc_number=int(m["num"]) if m else None,
                title=m["title"].strip() if m else raw_title,
                published=published_el.get_text(strip=True) if published_el else None,
            )
        )
    return docs


def parse_event_list(season_html: str) -> list[tuple[str, int | None, list[DocLink]]]:
    """Return (event name, ajax id or None, inline docs) for each event on the season page."""
    soup = BeautifulSoup(season_html, "html.parser")
    events: list[tuple[str, int | None, list[DocLink]]] = []
    for li in soup.select("ul.event-wrapper > li"):
        title = li.select_one(".event-title")
        if title is None:
            continue
        name = title.get_text(" ", strip=True)
        ajax_id = next(
            (
                int(c.removeprefix("data-id-"))
                for c in title.get_attribute_list("class")
                if c and c.startswith("data-id-")
            ),
            None,
        )
        events.append((name, ajax_id, _parse_doc_rows(li, name)))
    return events


def parse_ajax_event(payload: list[dict[str, Any]], event: str) -> list[DocLink]:
    docs: list[DocLink] = []
    for cmd in payload:
        if cmd.get("command") == "insert" and cmd.get("data"):
            docs.extend(_parse_doc_rows(BeautifulSoup(cmd["data"], "html.parser"), event))
    return docs


def collect_links(client: PoliteClient, season: int, event_filter: str | None = None) -> list[DocLink]:
    season_url = find_season_url(client.get(LISTING_PATH).text, season)
    f1_url = find_f1_url(client.get(season_url).text)
    events = parse_event_list(client.get(f1_url).text)
    log.info("season %d: %d events", season, len(events))

    links: list[DocLink] = []
    for name, ajax_id, inline_docs in events:
        if event_filter and event_filter.lower() not in name.lower():
            continue
        docs = inline_docs
        if not docs and ajax_id is not None:
            docs = parse_ajax_event(client.get(f"/decision-document-list/ajax/{ajax_id}").json(), name)
        log.info("  %s: %d documents", name, len(docs))
        links.extend(docs)
    return links


# --- manifest + download ------------------------------------------------------------------


def manifest_path(settings: Settings) -> Path:
    return settings.decisions_dir / "manifest.jsonl"


def load_manifest(path: Path) -> dict[str, dict[str, Any]]:
    if not path.exists():
        return {}
    with path.open() as f:
        return {row["url"]: row for row in map(json.loads, filter(str.strip, f))}


def target_path(settings: Settings, season: int, link: DocLink) -> Path:
    name = Path(unquote(link.url.split("?")[0])).name
    return settings.decisions_dir / str(season) / slugify(link.event) / name


def scrape(
    season: int,
    event_filter: str | None = None,
    limit: int | None = None,
    dry_run: bool = False,
    decisions_only: bool = True,
    settings: Settings | None = None,
) -> list[ManifestEntry]:
    """Download new documents. decisions_only skips titles that are not Infringement /
    Decision / Offence: fia.com rate-limits downloads, and timing sheets, grids and
    summonses are never loaded (a summons' content is repeated in its decision)."""
    settings = settings or get_settings()
    mpath = manifest_path(settings)
    seen = load_manifest(mpath)
    client = PoliteClient(settings)
    new: list[ManifestEntry] = []
    try:
        links = collect_links(client, season, event_filter)
        new_links = [link for link in links if link.url not in seen]
        todo = [link for link in new_links if DECISION_TITLE.match(link.title)] if decisions_only else new_links
        log.info(
            "%d links, %d already downloaded, %d skipped (not decisions), %d to fetch",
            len(links),
            len(links) - len(new_links),
            len(new_links) - len(todo),
            len(todo),
        )
        if limit is not None:
            todo = todo[:limit]
        if dry_run:
            for link in todo:
                print(f"{link.event}\tDoc {link.doc_number}\t{link.title}\t{link.url}")
            return []

        mpath.parent.mkdir(parents=True, exist_ok=True)
        failed = 0
        for link in todo:
            dest = target_path(settings, season, link)
            try:
                resp = client.get(link.url)
            except RuntimeError as exc:  # skip it; the next run retries URLs not in the manifest
                log.error("%s", exc)
                failed += 1
                continue
            if not resp.content.startswith(b"%PDF"):
                log.warning("not a PDF, skipping: %s", link.url)
                continue
            dest.parent.mkdir(parents=True, exist_ok=True)
            dest.write_bytes(resp.content)
            entry = ManifestEntry(
                url=link.url,
                event=link.event,
                filename=str(dest.relative_to(settings.decisions_dir)),
                fetched_at=datetime.now(UTC).isoformat(timespec="seconds"),
                season=season,
                doc_number=link.doc_number,
                title=link.title,
                published=link.published,
                sha256=hashlib.sha256(resp.content).hexdigest(),
                bytes=len(resp.content),
            )
            # Append per file so an interrupted run keeps everything it fetched.
            with mpath.open("a") as f:
                f.write(json.dumps(asdict(entry), ensure_ascii=False) + "\n")
            new.append(entry)
            log.info("saved %s", entry.filename)
        if failed:
            log.warning("%d files failed; run the scrape again to retry them", failed)
    finally:
        client.close()
    return new
