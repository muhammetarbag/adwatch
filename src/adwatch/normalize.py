"""Text folding and designation splitting.

EASA writes designations loosely: ``TRENT 1000/Trent 1000-AE3``,
``A330/A330-841``, ``EMB-505 (Phenom 300)``. The comparison has to survive
that without inventing matches, so everything is folded to an uppercase form
with unified dashes, and prefixes only count when they end on a boundary.
"""

from __future__ import annotations

import re
import unicodedata
from functools import lru_cache

_DASHES = "\u2010\u2011\u2012\u2013\u2014\u2212\u2015"
_WHITESPACE = re.compile(r"\s+")
_PAREN = re.compile(r"\(([^)]*)\)")
_BOUNDARY = frozenset("- (/,")
_BOEING_PREFIX = re.compile(r"^B(?=\d{3})")


@lru_cache(maxsize=1 << 16)
def fold(text: str) -> str:
    """Uppercase, accent-free, single-spaced, dash-unified form.

    Cached: a full mirror is 18k directives whose designations repeat heavily,
    and folding one string costs microseconds.
    """
    decomposed = unicodedata.normalize("NFKD", text or "")
    stripped = "".join(ch for ch in decomposed if not unicodedata.combining(ch))
    for dash in _DASHES:
        stripped = stripped.replace(dash, "-")
    return _WHITESPACE.sub(" ", stripped).strip().upper()


def holder_of(raw: str) -> str:
    """First line of a designation field is the approval holder."""
    for line in (raw or "").splitlines():
        if line.strip():
            return line.strip()
    return ""


def models_of(raw: str) -> tuple[str, ...]:
    """Every line after the holder, split on ``/``."""
    lines = [line.strip() for line in (raw or "").splitlines() if line.strip()]
    if len(lines) < 2:
        return ()
    found: list[str] = []
    for line in lines[1:]:
        for part in line.split("/"):
            cleaned = part.strip(" ,;")
            if cleaned:
                found.append(cleaned)
    return tuple(dict.fromkeys(found))


@lru_cache(maxsize=1 << 16)
def search_keys(model: str) -> tuple[str, ...]:
    """Keys a designation can be matched by.

    ``EMB-505 (Phenom 300)`` is reachable as the full string, as
    ``EMB-505`` and as ``Phenom 300``.
    """
    base = fold(model)
    if not base:
        return ()
    keys = [base]
    for inner in _PAREN.findall(base):
        candidate = inner.strip()
        if candidate:
            keys.append(candidate)
    outer = _WHITESPACE.sub(" ", _PAREN.sub(" ", base)).strip()
    if outer and outer != base:
        keys.append(outer)
    # FAA publishes "737-800" where engineers write "B737-800".
    stripped = _BOEING_PREFIX.sub("", base)
    if stripped != base:
        keys.append(stripped)
    return tuple(dict.fromkeys(key for key in keys if key))


def is_prefix_at_boundary(short: str, long: str) -> bool:
    """True when ``short`` prefixes ``long`` and stops on a token boundary.

    Guards ``A320`` against matching ``A3200`` while still matching
    ``A320-214`` and ``AS 350 B3``.
    """
    if not short or not long.startswith(short):
        return False
    if len(short) == len(long):
        return True
    return long[len(short)] in _BOUNDARY


def designation_matches(query: str, candidate: str) -> bool:
    """Bidirectional prefix match between two folded designations."""
    left, right = fold(query), fold(candidate)
    if not left or not right:
        return False
    return is_prefix_at_boundary(left, right) or is_prefix_at_boundary(right, left)


def match_kind(query: str, models: tuple[str, ...] | list[str]) -> str | None:
    """How a queried designation relates to the published ones.

    ``"exact"`` when a published designation equals the query, ``"family"``
    when a broader or narrower label covers it, ``None`` when nothing does.
    """
    return _match_kind(query, tuple(models))


@lru_cache(maxsize=1 << 13)
def _match_kind(query: str, models: tuple[str, ...]) -> str | None:
    """``match_kind`` over a hashable designation set, cached per query.

    18k directives carry only 3.6k distinct designation tuples, so a full
    register scan repeats most of this work.
    """
    query_keys = search_keys(query)
    if not query_keys:
        return None
    family = False
    for published in models:
        for published_key in search_keys(published):
            for query_key in query_keys:
                if query_key == published_key:
                    return "exact"
                if designation_matches(query_key, published_key):
                    family = True
    return "family" if family else None


def model_matches(query: str, models: tuple[str, ...] | list[str]) -> bool:
    """True when the queried model names any of the published designations."""
    return match_kind(query, models) is not None


def holder_matches(query: str, holder: str) -> bool:
    """Loose holder match: every query token must prefix a holder token."""
    query_tokens = fold(query).replace("-", " ").split()
    holder_tokens = fold(holder).replace("-", " ").split()
    if not query_tokens:
        return True
    if not holder_tokens:
        return False
    return all(
        any(candidate.startswith(token) for candidate in holder_tokens) for token in query_tokens
    )
