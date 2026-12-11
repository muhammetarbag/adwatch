"""JSON views of core values.

Shared by the MCP server and the local HTTP surface so an agent and a browser see
the same shape for the same directive.
"""

from __future__ import annotations

from typing import Any

from .models import Directive
from .normalize import match_kind


def directive_dict(directive: Directive, model: str | None = None) -> dict[str, Any]:
    """One directive as JSON. ``match`` says how it covers ``model``."""
    return {
        "class_number": directive.class_number,
        "class": directive.ad_class,
        "subject": directive.subject,
        "holder": directive.holder,
        "models": list(directive.models),
        "match": match_kind(model, directive.models) if model else None,
        "issue_date": directive.issue_date.isoformat() if directive.issue_date else None,
        "effective_date": (
            directive.effective_date.isoformat() if directive.effective_date else None
        ),
        "documents": list(directive.documents),
    }
