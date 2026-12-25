"""Score the latest agent run against the answer key. Run scripts/run_agent.py first."""
import json

import yaml

from fineprint import config
from fineprint.contract import Finding
from fineprint.eval.score import score

config.UPLOAD_DIR = config.ROOT / "data" / "eval" / "package"
KEY = config.ROOT / "data" / "eval" / "answer_key.yaml"

logs = sorted(config.RUN_DIR.glob("*.jsonl"))
if not logs:
    raise SystemExit("No runs yet. Run scripts/run_agent.py first.")

events = [json.loads(line) for line in logs[-1].read_text(encoding="utf-8").splitlines()]
finished = [e for e in events if e["event"] == "finished"]
if not finished:
    raise SystemExit(f"{logs[-1].name} did not finish, so it cannot be scored.")

findings = [Finding.model_validate(f) for f in finished[-1]["findings"]]
print(f"Run: {logs[-1].name}")
for name, value in score(findings, yaml.safe_load(KEY.read_text(encoding="utf-8"))).items():
    print(f"  {name}: {value}")
