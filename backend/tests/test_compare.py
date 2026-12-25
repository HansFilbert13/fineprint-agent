import pytest

from fineprint.tools.finance import compare_numbers

UNIT = "HKD thousands FY2025"


def compare(claimed, documented, **options):
    return compare_numbers(claimed, documented, UNIT, UNIT, **options)


def test_the_planted_errors_are_mismatches():
    assert compare(212000, 184000).data["mismatch"]  # revenue
    assert compare(78000, 110000).data["mismatch"]  # borrowings


def test_one_percent_is_allowed_but_two_is_not():
    assert not compare(101, 100).data["mismatch"]
    assert compare(102, 100).data["mismatch"]


def test_profit_claimed_but_loss_documented():
    assert compare(50, -50).data == {"difference": 2.0, "mismatch": True}


def test_documented_zero():
    assert compare(5, 0).data == {"difference": None, "mismatch": True}
    assert not compare(0, 0).data["mismatch"]


def test_tolerance_can_be_changed():
    assert not compare(104, 100, tolerance=0.05).data["mismatch"]


def test_different_units_are_not_compared():
    for other in ("USD thousands FY2025", "HKD thousands FY2024", "HKD FY2025", "thousands"):
        assert not compare_numbers(184000, 184000, other, UNIT).ok, other


def test_the_same_unit_can_be_written_in_many_ways():
    for amount, unit in (
        (184000, "HK$'000 FY2025"), (184000, "2025 千港元"), (184, "HKD millions FY2025"), (184, "2025 百萬港元"),
    ):
        assert compare_numbers(amount, 184000, unit, UNIT).data == {"difference": 0.0, "mismatch": False}, unit
    assert compare_numbers(212, 184000, "HKD millions FY2025", UNIT).data["mismatch"]


@pytest.mark.parametrize("claimed, tolerance", [(float("nan"), 0.01), (100, -1)])
def test_bad_numbers_are_refused(claimed, tolerance):
    assert not compare(claimed, 100, tolerance=tolerance).ok