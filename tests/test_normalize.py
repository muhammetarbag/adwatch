"""Designation folding and matching."""

from __future__ import annotations

from adwatch.normalize import (
    designation_matches,
    fold,
    holder_matches,
    holder_of,
    is_prefix_at_boundary,
    match_kind,
    model_matches,
    models_of,
    search_keys,
)


def test_fold_unifies_case_and_dashes() -> None:
    assert fold("a330\u2013341") == "A330-341"
    assert fold("  Trent   1000 ") == "TRENT 1000"


def test_holder_of_takes_first_line() -> None:
    assert holder_of("AIRBUS S.A.S.\nA330/A330-841") == "AIRBUS S.A.S."
    assert holder_of("") == ""
    assert holder_of("\n\nAIRBUS\nA330") == "AIRBUS"


def test_models_of_splits_lines_and_slashes() -> None:
    assert models_of("AIRBUS\nA330/A330-841/A330-941") == ("A330", "A330-841", "A330-941")
    assert models_of("AIRBUS\nMBB-BK 117/MBB-BK 117 D-2") == ("MBB-BK 117", "MBB-BK 117 D-2")


def test_models_of_is_empty_without_designations() -> None:
    assert models_of("AIRBUS") == ()
    assert models_of("") == ()


def test_search_keys_expands_parenthesis() -> None:
    keys = search_keys("EMB-505 (Phenom 300)")
    assert "EMB-505 (PHENOM 300)" in keys
    assert "PHENOM 300" in keys
    assert "EMB-505" in keys


def test_prefix_needs_a_token_boundary() -> None:
    assert is_prefix_at_boundary("A320", "A320-214")
    assert is_prefix_at_boundary("AS 350", "AS 350 B3")
    assert is_prefix_at_boundary("A330", "A330")
    assert not is_prefix_at_boundary("A320", "A3200")
    assert not is_prefix_at_boundary("", "A320")


def test_designation_matches_both_directions() -> None:
    assert designation_matches("A330", "A330-841")
    assert designation_matches("A330-841", "A330")
    assert not designation_matches("A340", "A330")


def test_model_matches_family_and_variant() -> None:
    models = ("A330", "A330-841", "A330-941")
    assert model_matches("A330-841", models)
    assert model_matches("A330", models)
    assert model_matches("a330\u2013941", models)
    assert not model_matches("A340-300", models)


def test_model_matches_inside_parenthesis() -> None:
    models = ("EMB-505 (Phenom 300)",)
    assert model_matches("Phenom 300", models)
    assert model_matches("EMB-505", models)


def test_model_matches_empty_query() -> None:
    assert not model_matches("", ("A330",))


def test_match_kind_separates_exact_from_family() -> None:
    models = ("A330", "A330-841")
    assert match_kind("A330-841", models) == "exact"
    assert match_kind("A330-941", models) == "family"
    assert match_kind("B737", models) is None
    assert match_kind("", models) is None


def test_boeing_prefix_is_optional() -> None:
    assert "737-800" in search_keys("B737-800")
    assert "737-800" in search_keys("b737-800")
    assert model_matches("B737-800", ("737-800",))
    assert model_matches("737-800", ("B737-800",))


def test_other_leading_letters_are_kept() -> None:
    assert search_keys("A320") == ("A320",)
    assert search_keys("Bell 505") == ("BELL 505",)


def test_holder_matches_tokens() -> None:
    holder = "ROLLS-ROYCE DEUTSCHLAND Ltd & Co KG"
    assert holder_matches("ROLLS-ROYCE", holder)
    assert holder_matches("rolls royce", holder)
    assert holder_matches("AIRBUS", "AIRBUS S.A.S.")
    assert not holder_matches("BOEING", "AIRBUS S.A.S.")


def test_holder_matches_empty_query_accepts() -> None:
    assert holder_matches("", "AIRBUS S.A.S.")
