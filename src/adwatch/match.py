"""Applicability queries over a local mirror.

Matching happens in Python rather than SQL because designations need folding
and boundary-aware prefix comparison; the mirror is small enough that a full
scan is instant.
"""

from __future__ import annotations

from collections.abc import Iterable
from dataclasses import dataclass
from datetime import date

from .models import Directive
from .normalize import holder_matches, match_kind


@dataclass(frozen=True, slots=True)
class Query:
    """What the caller knows about the aircraft."""

    holder: str | None = None
    model: str | None = None
    classes: frozenset[str] = frozenset()
    since: date | None = None
    due_before: date | None = None
    exact: bool = False

    def describe(self) -> str:
        parts: list[str] = []
        if self.model:
            parts.append(f"model {self.model}")
        if self.holder:
            parts.append(f"holder {self.holder}")
        if self.classes:
            parts.append("class " + ",".join(sorted(self.classes)))
        if self.since:
            parts.append(f"issued since {self.since.isoformat()}")
        if self.due_before:
            parts.append(f"effective on or before {self.due_before.isoformat()}")
        if self.exact and self.model:
            parts.append("exact type only")
        return ", ".join(parts) or "everything"


def matches(directive: Directive, query: Query) -> bool:
    """True when ``directive`` applies to the queried aircraft."""
    if query.classes and directive.ad_class.upper() not in query.classes:
        return False
    if query.since is not None and (directive.issue_date or date.min) < query.since:
        return False
    if query.due_before is not None and (
        directive.effective_date is None or directive.effective_date > query.due_before
    ):
        return False
    if query.holder and not holder_matches(query.holder, directive.holder):
        return False
    if query.model:
        kind = match_kind(query.model, directive.models)
        if kind is None or (query.exact and kind != "exact"):
            return False
    return True


def select(directives: Iterable[Directive], query: Query) -> list[Directive]:
    """Newest first, so the most recent publication is the one you read."""
    selected = [d for d in directives if matches(d, query)]
    selected.sort(key=lambda d: (d.issue_date or date.min, d.class_number), reverse=True)
    return selected
