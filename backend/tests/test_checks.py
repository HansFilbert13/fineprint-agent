from typing import get_args

from fineprint.agent.checks import CHECK_SEVERITY, CHECKS
from fineprint.contract import Severity


def test_every_check_has_a_valid_severity():
    assert CHECK_SEVERITY.keys() == CHECKS.keys()
    assert set(CHECK_SEVERITY.values()) <= set(get_args(Severity))