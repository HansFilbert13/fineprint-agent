"""Add a finished run from before the database to the home page. No model is used.

python scripts/import_run.py data/runs/NAME.jsonl --name "Chi Ho loan"

Stop the server first. The uploaded files must still be where they were. The log on the
screen shows less than for a new run, because the requests to the model were not saved.
"""
import argparse
import json
from datetime import datetime
from pathlib import Path

from fineprint import config
from fineprint.agent.graph import build_graph
from fineprint.agent.researcher import Answer, NextStep, Plan
from fineprint.agent.state import Claim, RunState, Source
from fineprint.api.activity import describe
from fineprint.api.server import _describe_files
from fineprint.api.store import Record, Store
from fineprint.contract import Citation
from fineprint.outputs.designs import DEFAULT_DESIGN
from fineprint.tools.documents import ignored_files, list_documents

parser = argparse.ArgumentParser()
parser.add_argument("log", type=Path)
parser.add_argument("--name", required=True, help="the name on the card")
args = parser.parse_args()

log = args.log.resolve()
events = [json.loads(line) for line in log.read_text(encoding="utf-8").splitlines() if line.strip()]


def last(name: str) -> dict:
    found = next((event for event in reversed(events) if event["event"] == name), None)
    if not found:
        raise SystemExit(f"{log.name} has no '{name}' in it, so it is not a finished run.")
    return found


done, folder = last("finished"), Path(last("settings")["folder"])
if last("settings").get("sample"):
    raise SystemExit("This is a practice run, not a result of the agent.")
if not folder.is_dir():
    raise SystemExit(f"Its uploaded files are gone: {folder}")
store = Store(config.DB_PATH)
if any((record := store.get(card.id)) and log.stem in record.run_ids for card in store.summaries()):
    raise SystemExit("This run is already on the home page.")

config.UPLOAD_DIR = folder
documents, ignored = list_documents().data, ignored_files()
claims = [Claim.model_validate(claim) for claim in last("waiting_for_human")["claims"]]
decisions = last("decisions")["decisions"]
# Files from before there were designs have no design in their name.
outputs = [path for kind in ("memo", "slides") for path in sorted(log.parent.glob(f"{log.stem}-{DEFAULT_DESIGN}-{kind}.*"))]
outputs = outputs or [path for kind in ("memo", "slides") for path in sorted(log.parent.glob(f"{log.stem}-{kind}.*"))]
record = Record(
    id=log.stem, name=args.name, status="done", outputs=["memo", "slides"],
    created_at=datetime.fromisoformat(events[0]["time"]), updated_at=datetime.fromisoformat(done["time"]),
    is_example=folder.parent != config.ROOT / "data" / "uploads",
    documents=documents, ignored=ignored, claims=claims, decisions=decisions,
    findings=done["findings"], passed=done["passed"], not_checked=done["not_checked"], measures=done["measures"], ratios=done.get("ratios", []),
    folder=folder, run_ids=[log.stem], log=log, **_describe_files(log.stem, outputs),
)

# What the agent had read, so questions about the review can still be answered.
sources = [
    Source(citation=Citation.model_validate(event["result"]["citations"][0]), text=event["result"]["data"], is_page=True)
    for event in events
    if event["event"] == "tool" and event["tool"] == "get_page" and event["result"]["citations"]
]
state = RunState(request=events[0]["request"], sources=sources, claims=claims, findings=record.findings)
app = build_graph(None, {}, store.saver)  # type: ignore[arg-type]  # no step is run
app.update_state({"configurable": {"thread_id": log.stem}}, {name: getattr(state, name) for name in RunState.model_fields}, as_node="writer")

store.add(record)
for event in events:
    details = {"request": "Not saved in this older run."} | event
    if event.get("role") == "researcher" and isinstance(reply := event.get("reply"), dict):
        kind = Plan if "checks" in reply else NextStep if "tool_call" in reply else Answer
        details["reply"] = kind.model_validate(reply)
    if found := describe(event["event"], details, store.steps(record.id)):
        store.add_step(record.id, *found)
print(f"Added “{record.name}”: {len(record.findings)} findings, {len(sources)} pages, {len(record.files)} files.")
