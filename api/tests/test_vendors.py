import pytest

from spendwise_mcp.vendors import check_vendor_risk, normalize, similarity


@pytest.mark.parametrize(
    "raw, expected",
    [
        ("SHADOW SUPPLIES LTD", "shadow supplies"),
        ("OfficeHub Supplies Ltda.", "officehub supplies"),
        ("Café Brasília S.A.", "cafe brasilia"),
    ],
)
def test_normalize_removes_case_accents_and_legal_suffixes(raw, expected):
    assert normalize(raw) == expected


@pytest.mark.parametrize(
    "invoice_name, expected_vendor",
    [
        ("Bella Cucina Ristorante", "Bella Cucina Restaurant"),  # language variant
        ("SHADOW SUPPLIES LTD", "Shadow Supplies Ltd"),  # upper case
        ("OfficeHub Supplies Ltda.", "OfficeHub Supplies"),  # legal suffix
        ("Skyline Airlines", "Skyline Airlines"),  # exact
        ("DataViz Pro Ltd", "DataViz Pro"),
        ("QuickCash", "QuickCash Traders"),  # shortened name of a blocked vendor
    ],
)
def test_ai_extracted_names_match_the_right_vendor(invoice_name, expected_vendor):
    result = check_vendor_risk(invoice_name)
    assert result["matched"] is True
    assert result["matched_name"] == expected_vendor


def test_blocked_vendor_is_reported_with_reason():
    result = check_vendor_risk("SHADOW SUPPLIES LTD")
    assert result["is_blocked"] is True
    assert result["risk_level"] == "High"
    assert "Blocked" in result["reason"]


def test_medium_risk_vendor():
    result = check_vendor_risk("DataViz Pro")
    assert result["is_blocked"] is False
    assert result["risk_level"] == "Medium"


def test_unknown_vendor_is_not_matched():
    result = check_vendor_risk("Totally Unknown Widgets Inc")
    assert result["matched"] is False
    assert result["risk_level"] == "Unknown"


def test_short_generic_word_does_not_match():
    # "Pro" alone is too generic to be trusted as "DataViz Pro"
    assert check_vendor_risk("Pro")["matched"] is False


def test_empty_name_raises():
    with pytest.raises(ValueError):
        check_vendor_risk("   ")


def test_similarity_is_symmetric_and_bounded():
    a, b = "Bella Cucina Ristorante", "Bella Cucina Restaurant"
    assert similarity(a, b) == similarity(b, a)
    assert 0 <= similarity(a, b) <= 1
