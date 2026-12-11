"""Reading FAA airworthiness directives from the Federal Register.

The Federal Register API returns one JSON document per rule, so reading a
page is a single GET and no scraping. Each record is mapped onto the same
``Directive`` value the EASA archive produces, which lets both sources share
search and storage.
"""

from __future__ import annotations

import json
import re
import urllib.parse
import urllib.request
from datetime import date

from . import __version__
from .models import Directive
from .sources import SourceError

FAA_API_URL = "https://www.federalregister.gov/api/v1/documents.json"
USER_AGENT = f"adwatch/{__version__}"

_MAX_PER_PAGE = 100
_MAX_SUBJECT = 200
_TIMEOUT = 60.0
_FIELDS = (
    "title",
    "abstract",
    "document_number",
    "publication_date",
    "effective_on",
    "docket_ids",
    "html_url",
)

_AD_NUMBER = re.compile(r"\bAD[\s\u2010-\u2015-]*(\d{4})\s*-\s*(\d{2})\s*-\s*(\d{2})\b")
_TITLE_PREFIX = re.compile(
    r"airworthiness\s+directives?\s*[;:\u2013\u2014]\s*",
    re.IGNORECASE,
)
_MODEL_GROUP = re.compile(
    r"\bModels?\s+([^.;()]{1,600}?)"
    r"(?=\s*(?:airplanes?|aircraft|rotorcraft|helicopters?|engines?|propellers?)\b|[.;()]|$)",
    re.IGNORECASE,
)
_MODEL_SPLIT = re.compile(r"\s*(?:,|/|&|\band\b|\bor\b)\s*", re.IGNORECASE)
_MODEL_LEAD = re.compile(r"models?\s+", re.IGNORECASE)
_MODEL_TOKEN = re.compile(r"[0-9A-Z][0-9A-Za-z]*(?:(?:[-/]|\s)[0-9A-Z][0-9A-Za-z]*)*")
_ABBREVIATIONS = frozenset(
    {
        "u.s.",
        "u.s.c.",
        "no.",
        "nos.",
        "inc.",
        "corp.",
        "ltd.",
        "co.",
        "sec.",
        "para.",
        "approx.",
        "fig.",
        "vs.",
        "e.g.",
        "i.e.",
    }
)


def _text(raw: object) -> str:
    """Trimmed, single-spaced text; ``None`` becomes an empty string."""
    if raw is None:
        return ""
    return " ".join(str(raw).split())


def _parse_date(raw: object) -> date | None:
    """Federal Register dates are ISO; anything else counts as unknown."""
    text = _text(raw)
    if len(text) < 10:
        return None
    try:
        return date.fromisoformat(text[:10])
    except ValueError:
        return None


def _class_number(docket_ids: object, document_number: str) -> str:
    """``AD 2026-25-03`` from the docket ids, else ``FR-<document_number>``."""
    candidates = docket_ids if isinstance(docket_ids, list) else [docket_ids]
    for raw in candidates:
        found = _AD_NUMBER.search(_text(raw))
        if found:
            return "AD" + "-".join(found.groups())
    return f"FR-{document_number}" if document_number else ""


def _holder_of(title: str) -> str:
    """Title text after ``Airworthiness Directives;`` names the design holder."""
    match = _TITLE_PREFIX.search(title)
    rest = title[match.end() :] if match else title
    return rest.strip(" ;:-\u2013\u2014")


def _first_sentence(text: str) -> str:
    """Cut after the first sentence end that is not an abbreviation or initial."""
    words = text.split()
    for index, word in enumerate(words):
        if not word.endswith((".", "!", "?")):
            continue
        if word.lower() in _ABBREVIATIONS:
            continue
        if len(word) <= 2 and word[0].isupper():
            continue
        return " ".join(words[: index + 1])
    return text


def _clip(text: str, limit: int = _MAX_SUBJECT) -> str:
    """Hard cap on stored subject length, cut on a word boundary."""
    if len(text) <= limit:
        return text
    cut = text[: limit - 3].rstrip(" ,;:")
    if " " in cut:
        cut = cut[: cut.rfind(" ")].rstrip(" ,;:")
    return cut + "..."


def _models_of(abstract: str) -> tuple[str, ...]:
    """Every ``Model <designation>`` the abstract names, in reading order."""
    found: list[str] = []
    for group in _MODEL_GROUP.findall(abstract):
        for part in _MODEL_SPLIT.split(group):
            token = _MODEL_LEAD.sub("", part.strip()).strip(" ,;:-")
            if not token or not any(ch.isdigit() for ch in token):
                continue
            if _MODEL_TOKEN.fullmatch(token):
                found.append(token)
    return tuple(dict.fromkeys(found))


def _url(page: int = 1, per_page: int = 100) -> str:
    """Federal Register search URL for one page of FAA airworthiness rules."""
    params = [
        ("conditions[term]", "airworthiness directive"),
        ("conditions[agencies][]", "federal-aviation-administration"),
        ("conditions[type][]", "RULE"),
        ("order", "newest"),
        ("page", str(max(1, int(page)))),
        ("per_page", str(min(max(1, int(per_page)), _MAX_PER_PAGE))),
    ]
    params.extend(("fields[]", name) for name in _FIELDS)
    return FAA_API_URL + "?" + urllib.parse.urlencode(params)


def fetch_page(page: int = 1, per_page: int = 100, *, timeout: float = _TIMEOUT) -> bytes:
    """Download one result page as raw JSON bytes."""
    url = _url(page, per_page)
    request = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
    try:
        with urllib.request.urlopen(request, timeout=timeout) as response:
            return response.read()
    except OSError as exc:  # URLError, timeouts, HTTP errors
        raise SourceError(f"could not read {url}: {exc}") from exc


def parse_faa(payload: object) -> list[Directive]:
    """Turn one API page into directives, dropping rows without a class number."""
    rows = payload.get("results") if isinstance(payload, dict) else payload
    if not isinstance(rows, list):
        raise SourceError("FAA payload has no 'results' list")

    directives: list[Directive] = []
    for row in rows:
        if not isinstance(row, dict):
            continue
        title = _text(row.get("title"))
        abstract = _text(row.get("abstract"))
        class_number = _class_number(row.get("docket_ids"), _text(row.get("document_number")))
        if not class_number or not title:
            continue
        html_url = _text(row.get("html_url"))
        directives.append(
            Directive(
                class_number=class_number,
                ad_class="AD",
                subject=_clip(_first_sentence(abstract or title)),
                holder=_holder_of(title),
                models=_models_of(abstract),
                summary=abstract,
                subject_kind="abstract",
                issue_date=_parse_date(row.get("publication_date")),
                effective_date=_parse_date(row.get("effective_on")),
                documents=(html_url,) if html_url else (),
            )
        )
    return directives


def load_faa(pages: int = 1, per_page: int = 100) -> list[Directive]:
    """Read up to ``pages`` result pages, newest first."""
    directives: list[Directive] = []
    for page in range(1, max(1, int(pages)) + 1):
        raw = fetch_page(page, per_page)
        try:
            payload = json.loads(raw)
        except json.JSONDecodeError as exc:
            raise SourceError(f"FAA source is not valid JSON: {exc}") from exc
        rows = parse_faa(payload)
        if not rows:
            break
        directives.extend(rows)
    return directives
