"""Core value types."""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import date


@dataclass(frozen=True, slots=True)
class Directive:
    """One published airworthiness publication as EASA exports it."""

    class_number: str
    ad_class: str
    subject: str
    holder: str
    models: tuple[str, ...] = ()
    issue_date: date | None = None
    effective_date: date | None = None
    documents: tuple[str, ...] = field(default=())

    def as_row(self) -> tuple[str, str, str, str, str, str, str, str]:
        """Flatten for storage. Dates use ISO so string order is date order."""
        return (
            self.class_number,
            self.ad_class,
            self.issue_date.isoformat() if self.issue_date else "",
            self.effective_date.isoformat() if self.effective_date else "",
            self.subject,
            self.holder,
            "\x1f".join(self.models),
            "\x1f".join(self.documents),
        )

    @classmethod
    def from_row(cls, row: tuple[str, str, str, str, str, str, str, str]) -> Directive:
        class_number, ad_class, issued, effective, subject, holder, models, documents = row
        return cls(
            class_number=class_number,
            ad_class=ad_class,
            subject=subject,
            holder=holder,
            models=tuple(m for m in models.split("\x1f") if m),
            issue_date=date.fromisoformat(issued) if issued else None,
            effective_date=date.fromisoformat(effective) if effective else None,
            documents=tuple(d for d in documents.split("\x1f") if d),
        )
