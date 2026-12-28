"""What the main agent may do in the app. AREA 1.

The agent can only pick from this list. It never does a change itself: it makes a card that says
what will happen, and the server does it after the user has pressed Approve. Code checks the name,
the arguments and the moment, so a wrong reply of the model cannot do anything else.

To add an action: add it here, and add how it is done to DO in api/server.py. A test compares the two.
"""
from __future__ import annotations

import re
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field, ValidationError, field_validator

from fineprint.outputs.designs import DESIGNS

BEFORE = ("not_started", "waiting_for_accounts", "failed", "stopped")
REVIEWED = ("waiting_for_review", "done")


class CannotDo(Exception):
    """The message says why, for the user and for the model."""


class Arguments(BaseModel):
    model_config = ConfigDict(extra="forbid")


class Nothing(Arguments):
    pass


class CompanyName(Arguments):
    company: str = Field(min_length=2, max_length=100)


class FoundLink(Arguments):
    url: str = Field(description="One that the report search found")


class FileName(Arguments):
    name: str = Field(description="As it is in the list of sources")


class OutputName(Arguments):
    kind: Literal["memo", "slides"]


class DesignName(Arguments):
    design: str

    @field_validator("design")
    @classmethod
    def must_exist(cls, design: str) -> str:
        if design not in DESIGNS:
            raise ValueError(f"choose from {', '.join(DESIGNS)}")
        return design


class NewName(Arguments):
    name: str = Field(min_length=1, max_length=100)


class Action(BaseModel):
    title: str = Field(description="On the card. {} is filled with an argument")
    effect: str = Field(description="What changes, in one sentence for the user")
    arguments: type[Arguments] = Nothing
    when: tuple[str, ...] = Field(description="The states of a research in which it makes sense")
    uses_credit: bool = Field(default=False, description="It calls the model many times, or a paid search")


ACTIONS: dict[str, Action] = {
    "start_review": Action(
        title="Check this application", when=BEFORE, uses_credit=True,
        effect="The agent reads every file and lists what it finds. If there is no audited annual report, it asks for it first.",
    ),
    "start_without_report": Action(
        title="Go on without the audited annual report", when=BEFORE, uses_credit=True,
        effect="The agent checks the files that are here. The missing report becomes a red flag.",
    ),
    "check_again": Action(
        title="Check again with the new files", when=REVIEWED, uses_credit=True,
        effect="The agent reads every file from the start. The new result replaces this one.",
    ),
    "find_report": Action(
        title="Search the web for the annual report of {company}", when=(*BEFORE, *REVIEWED), uses_credit=True, arguments=CompanyName,
        effect="The company name is sent to the search service. Nothing is added until you pick a result.",
    ),
    "add_report": Action(
        title="Add this annual report", when=(*BEFORE, *REVIEWED), arguments=FoundLink,
        effect="It is downloaded from {url} and listed under Sources.",
    ),
    "remove_file": Action(
        title="Remove {name}", when=(*BEFORE, *REVIEWED), arguments=FileName,
        effect="The file is deleted from this research. A file that a review has used cannot be removed.",
    ),
    "write_report": Action(
        title="Write the report", when=("waiting_for_review",), uses_credit=True,
        effect="The findings that you kept are written, and the memo and slides are made. You cannot change your answers after this.",
    ),
    "make_file": Action(
        title="Make the {kind}", when=("done",), arguments=OutputName, effect="It is made from this report, and appears in the Studio.",
    ),
    "change_design": Action(
        title="Change the design to {design}", when=(*BEFORE, *REVIEWED), arguments=DesignName,
        effect="The memo and the slides get another look. Their content stays the same.",
    ),
    "rename": Action(
        title="Rename this research to {name}", when=(*BEFORE, *REVIEWED), arguments=NewName, effect="Only the name at the top changes.",
    ),
}


class Card(BaseModel):
    """A change that waits for the user. Only the server moves it on, never the model."""

    action: str
    arguments: dict[str, Any] = Field(default_factory=dict)
    title: str
    effect: str
    uses_credit: bool = False
    status: Literal["waiting", "working", "approved", "cancelled", "failed"] = "waiting"
    asks_names: bool = Field(default=False, description="The user must also confirm that the names in the files may be sent")
    problem: str = ""
    before: str = Field(default="", description="The design or name it replaced, so the agent can suggest going back")


def make_card(name: str, arguments: dict[str, Any], status: str) -> Card:
    """The card for an action, or CannotDo. status: of the research, now."""
    action = ACTIONS.get(name)
    if action is None:
        raise CannotDo(f"there is no action '{name}'. Choose from {', '.join(ACTIONS)}")
    if status not in action.when:
        raise CannotDo(f"'{_fill(action.title, arguments)}' is not possible now, because the research is {status.replace('_', ' ')}")
    try:
        checked = action.arguments.model_validate(arguments).model_dump()
    except ValidationError as error:
        first = error.errors()[0]
        raise CannotDo(f"{' '.join(map(str, first['loc'])) or name}: {first['msg']}") from error
    shown = checked | ({"design": DESIGNS[checked["design"]]} if "design" in checked else {})
    return Card(
        action=name, arguments=checked, title=_fill(action.title, shown), effect=_fill(action.effect, shown),
        uses_credit=action.uses_credit,
    )


def _fill(words: str, values: dict[str, Any]) -> str:
    """In one go and not with str.format, because a value can hold braces too."""
    return re.sub(r"\{(\w+)\}", lambda found: str(values.get(found[1], found[0])), words)
