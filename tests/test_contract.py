import pytest
from pydantic import ValidationError

from fineprint.contract import Citation, failure, success


def test_success_and_failure_shapes():
    ok = success({"x": 1})
    assert ok.ok and ok.error is None and ok.citations == []
    bad = failure("nope")
    assert not bad.ok and bad.error == "nope"


def test_citation_quote_is_capped():
    with pytest.raises(ValidationError):
        Citation(source_id="doc1", kind="upload", locator="p.1", quote="x" * 401)


def test_citation_roundtrip():
    c = Citation(source_id="doc1", kind="upload", locator="p.3", quote="Revenue was HK$10m")
    assert Citation.model_validate(c.model_dump()) == c
