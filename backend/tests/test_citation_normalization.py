"""Test citation ID normalization."""
import pytest
from app.rag.service import normalize_citation_id


def test_normalize_unicode_nonbreaking_hyphen():
    """Test that U+2011 non-breaking hyphen is normalized to regular hyphen."""
    assert normalize_citation_id("orb‑001") == "orb-001"
    assert normalize_citation_id("solar‑storms") == "solar-storms"
    assert normalize_citation_id("nasa‑scan‑006") == "nasa-scan-006"


def test_normalize_unicode_en_dash():
    """Test that U+2013 en dash is normalized to regular hyphen."""
    assert normalize_citation_id("orb–001") == "orb-001"


def test_normalize_unicode_em_dash():
    """Test that U+2014 em dash is normalized to regular hyphen."""
    assert normalize_citation_id("orb—001") == "orb-001"


def test_normalize_unicode_minus_sign():
    """Test that U+2212 minus sign is normalized to regular hyphen."""
    assert normalize_citation_id("orb−001") == "orb-001"


def test_normalize_trailing_whitespace():
    """Test that trailing whitespace is stripped."""
    assert normalize_citation_id(" orb-001 ") == "orb-001"
    assert normalize_citation_id("orb-001\n") == "orb-001"


def test_normalize_regular_hyphen_unchanged():
    """Test that regular hyphens are unchanged."""
    assert normalize_citation_id("orb-001") == "orb-001"


def test_normalize_formula_unaffected():
    """Test that mathematical formulas are not chunk IDs and pass through."""
    formula = r"v = \sqrt{\frac{\mu}{r}}"
    assert normalize_citation_id(formula) == formula


def test_normalize_multiple_unicode_dashes():
    """Test that multiple Unicode dashes are all normalized."""
    assert normalize_citation_id("nasa‑scan‑006") == "nasa-scan-006"
    assert normalize_citation_id("noaa‑geomagnetic‑storms‑001") == "noaa-geomagnetic-storms-001"
