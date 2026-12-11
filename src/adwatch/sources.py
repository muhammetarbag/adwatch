"""Reading published airworthiness data.

EASA exposes a full archive export as one JSON document, so a mirror is a
single GET and no scraping. FAA publications come from the Federal Register
API and are added in a later step.
"""

from __future__ import annotations

import json
import re
import urllib.request
from collections.abc import Mapping
from datetime import date, datetime
from pathlib import Path
from typing import Any

from . import __version__
from .models import Directive
from .normalize import holder_of, models_of

EASA_ARCHIVE_URL = "https://www.easa.europa.eu/en/datasets/144347/export/json"
EASA_BASE = "https://www.easa.europa.eu"

_HREF = re.compile(r'href="([^"]+)"')
_DATE_FORMATS = ("%m/%d/%Y", "%Y-%m-%d", "%d/%m/%Y")


class SourceError(RuntimeError):
    """Raised when a source cannot be read or parsed."""


def parse_date(raw: str | None) -> date | None:
    """EASA writes MM/DD/YYYY; accept ISO and DD/MM/YYYY as well."""
    if not raw:
        return None
    text = raw.strip()
    if not text:
        return None
    for fmt in _DATE_FORMATS:
        try:
            return datetime.strptime(text, fmt).date()
        except ValueError:
            continue
    return None


def documents_of(raw: str | None) -> tuple[str, ...]:
    """Absolute URLs from the HTML fragment EASA ships in Documents."""
    if not raw:
        return ()
    links: list[str] = []
    for href in _HREF.findall(raw):
        link = href.strip()
        if not link:
            continue
        if link.startswith("/"):
            link = EASA_BASE + link
        links.append(link)
    return tuple(dict.fromkeys(links))


def parse_easa(payload: Mapping[str, Any]) -> list[Directive]:
    """Turn an archive export into directives, dropping unusable rows."""
    rows = payload.get("data")
    if not isinstance(rows, list):
        raise SourceError("EASA payload has no 'data' list")

    directives: list[Directive] = []
    for row in rows:
        if not isinstance(row, Mapping):
            continue
        class_number = str(row.get("Class number") or "").strip()
        subject = str(row.get("Subject") or "").strip()
        designation = str(row.get("Approval Holder / Type Designation") or "")
        if not class_number or not subject:
            continue
        directives.append(
            Directive(
                class_number=class_number,
                ad_class=str(row.get("AD class") or "").strip() or "AD",
                subject=subject,
                holder=holder_of(designation),
                models=models_of(designation),
                issue_date=parse_date(row.get("Issue Date")),
                effective_date=parse_date(row.get("Effective date")),
                documents=documents_of(row.get("Documents")),
            )
        )
    return directives


def fetch(url: str = EASA_ARCHIVE_URL, *, timeout: float = 120.0) -> bytes:
    """Download an archive export."""
    request = urllib.request.Request(
        url,
        headers={
            "User-Agent": f"adwatch/{__version__} (+https://github.com/muhammetarbag/adwatch)"
        },
    )
    try:
        with urllib.request.urlopen(request, timeout=timeout) as response:
            return response.read()
    except OSError as exc:  # URLError, timeouts, HTTP errors
        raise SourceError(f"could not read {url}: {exc}") from exc


def load_easa(path: Path | None = None, *, url: str = EASA_ARCHIVE_URL) -> list[Directive]:
    """Read directives from a saved export, or download one first."""
    if path is not None:
        try:
            raw = path.read_bytes()
        except OSError as exc:
            raise SourceError(f"could not read {path}: {exc}") from exc
    else:
        raw = fetch(url)
    try:
        payload = json.loads(raw)
    except json.JSONDecodeError as exc:
        raise SourceError(f"source is not valid JSON: {exc}") from exc
    return parse_easa(payload)
