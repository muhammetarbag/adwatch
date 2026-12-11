"""Core value types."""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from datetime import date

from .normalize import fold

_REVISION = re.compile(r"^(?P<base>.+?)R(?P<rev>\d{1,2})$")
_US_NUMBER = re.compile(r"^US-(\d{4}-\d{2}-\d{2})$")
_PROPOSED = frozenset({"PAD", "ADR"})


def base_of(class_number: str) -> str:
    """``2021-0139R2`` is revision 2 of ``2021-0139``."""
    match = _REVISION.match(class_number.strip())
    return match.group("base") if match else class_number.strip()


def revision_of(class_number: str) -> int:
    """Revision number carried by the publication number, 0 when it has none."""
    match = _REVISION.match(class_number.strip())
    return int(match.group("rev")) if match else 0


def canonical_key(class_number: str) -> str:
    """Identify the same publication across sources.

    EASA republishes FAA directives as ``US-2026-25-03``; the Federal Register
    calls the same one ``AD2026-25-03``. Both collapse to one key so a query
    never shows the same directive twice.
    """
    folded = fold(class_number)
    match = _US_NUMBER.match(folded)
    return "AD" + match.group(1) if match else folded


def is_proposed(ad_class: str, effective_date: date | None) -> bool:
    """True when the publication is not in force yet.

    Proposed (``PAD``) and review (``ADR``) documents carry no effective date in
    the archive: every one of the 203 such rows today has an empty date, while
    every AD and EAD row has one.
    """
    return ad_class.upper() in _PROPOSED or effective_date is None


@dataclass(frozen=True, slots=True)
class Directive:
    """One published airworthiness publication, from EASA or the FAA."""

    class_number: str
    ad_class: str
    subject: str
    holder: str
    models: tuple[str, ...] = ()
    issue_date: date | None = None
    effective_date: date | None = None
    documents: tuple[str, ...] = field(default=())
    summary: str = ""
    subject_kind: str = "title"
    origin: str = "easa"
    base_number: str = ""
    revision: int = -1
    in_force: bool | None = None
    superseded_by: str = ""

    def __post_init__(self) -> None:
        if not self.base_number:
            object.__setattr__(self, "base_number", base_of(self.class_number))
        if self.revision < 0:
            object.__setattr__(self, "revision", revision_of(self.class_number))
        if self.in_force is None:
            object.__setattr__(
                self, "in_force", not is_proposed(self.ad_class, self.effective_date)
            )

    @property
    def key(self) -> str:
        """Cross-source identity of this publication."""
        return canonical_key(self.class_number)

    def as_row(self) -> tuple[str, str, str, str, str, str, str, str, str, str, str, str, int, int]:
        """Flatten for storage. Dates use ISO so string order is date order."""
        return (
            self.class_number,
            self.ad_class,
            self.issue_date.isoformat() if self.issue_date else "",
            self.effective_date.isoformat() if self.effective_date else "",
            self.subject,
            self.subject_kind,
            self.summary,
            self.holder,
            "\x1f".join(self.models),
            "\x1f".join(self.documents),
            self.origin,
            self.base_number,
            self.revision,
            1 if self.in_force else 0,
        )

    @classmethod
    def from_row(cls, row: tuple[object, ...]) -> Directive:
        (
            class_number,
            ad_class,
            issued,
            effective,
            subject,
            subject_kind,
            summary,
            holder,
            models,
            documents,
            origin,
            base_number,
            revision,
            in_force,
        ) = row
        return cls(
            class_number=str(class_number),
            ad_class=str(ad_class),
            subject=str(subject),
            holder=str(holder),
            models=tuple(m for m in str(models).split("\x1f") if m),
            issue_date=date.fromisoformat(str(issued)) if issued else None,
            effective_date=date.fromisoformat(str(effective)) if effective else None,
            documents=tuple(d for d in str(documents).split("\x1f") if d),
            summary=str(summary),
            subject_kind=str(subject_kind) or "title",
            origin=str(origin),
            base_number=str(base_number),
            revision=int(revision),
            in_force=bool(int(in_force)),
        )
