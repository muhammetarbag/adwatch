"""Shared fixtures."""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from adwatch.models import Directive
from adwatch.sources import parse_easa

FIXTURES = Path(__file__).parent / "fixtures"


@pytest.fixture
def payload() -> dict:
    return json.loads((FIXTURES / "sample_easa.json").read_text(encoding="utf-8"))


@pytest.fixture
def directives(payload: dict) -> list[Directive]:
    return parse_easa(payload)


@pytest.fixture
def faa_payload() -> dict:
    return json.loads((FIXTURES / "sample_faa.json").read_text(encoding="utf-8"))
