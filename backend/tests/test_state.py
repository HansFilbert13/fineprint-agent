import pytest
from pydantic import ValidationError

from fineprint.agent.state import Claim, Evidence, RunState
from fineprint.contract import Citation


def make_claim():
    citation = Citation(
        source_id="loan-application",
        kind="upload",
        locator="p.3",
        quote="Revenue was HK$120 million",
        tier=1,
    )
    evidence = Evidence(citation=citation, origin="borrower", supports=True)
    return Claim(claim_id="c1", text="Revenue was HK$120m", evidence=[evidence])


def test_new_claim_starts_unverified():
    claim = make_claim()
    assert claim.status == "unverifiable"
    assert claim.human_decision is None


def test_state_can_be_saved_and_loaded():
    state = RunState(request="Check ABC Ltd", claims=[make_claim()])
    assert RunState.model_validate_json(state.model_dump_json()) == state


def test_unknown_status_is_rejected():
    with pytest.raises(ValidationError):
        Claim(claim_id="c1", text="x", status="probably fine")