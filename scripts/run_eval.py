"""Run the agent several times on the test company and score each run.

python scripts/run_eval.py            3 runs
python scripts/run_eval.py --runs 1   1 run
"""
import argparse
import contextlib
import io
import json
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime

import yaml

from fineprint import config
from fineprint.eval.repeat import SCORES, run_once, summarize

parser = argparse.ArgumentParser()
parser.add_argument("--runs", type=int, default=3)
count = max(1, parser.parse_args().runs)

config.UPLOAD_DIR = config.ROOT / "data" / "eval" / "package"
KEY = yaml.safe_load((config.ROOT / "data" / "eval" / "answer_key.yaml").read_text(encoding="utf-8"))
group = f"eval-{datetime.now():%Y%m%d-%H%M%S}"
folder = config.RUN_DIR / group


def git(*command: str) -> str:
    return subprocess.run(["git", *command], cwd=config.ROOT, capture_output=True, text=True).stdout.strip()


code = git("rev-parse", "--short", "HEAD") + (" + uncommitted changes" if git("diff", "HEAD") else "")
# SCNet can do several runs at once. Ollama on a laptop does one at a time.
together = min(count, 3) if config.LLM_PROVIDER == "scnet" else 1
print(f"{count} runs of {config.LLM_MODEL} on {config.LLM_PROVIDER}, code {code}. This can take several minutes...")

results = []
with contextlib.redirect_stdout(io.StringIO()):  # progress lines of several runs would mix
    with ThreadPoolExecutor(together) as pool:
        for r in pool.map(lambda _: run_once(KEY, folder, group), range(count)):
            results.append(r)
            print(f"  run {len(results)} of {count} is done in {r['seconds']}s", file=sys.stderr)

for number, r in enumerate(results, 1):
    tokens = f"{r['tokens']['input']:,} tokens in, {r['tokens']['output']:,} out"
    print(f"\nRun {number}: {r['seconds']}s, {tokens}")
    if r["error"]:
        print(f"  Failed: {r['error'][:300]}")
        continue
    print(f"  Errors found: {r['errors_found']} of {r['errors_total']}. Missed: {r['errors_missed'] or 'none'}")
    print(f"  Red flags found: {r['flags_found']} of {r['flags_total']}. Missed: {r['flags_missed'] or 'none'}")
    print(f"  False alarms: {r['false_alarms'] or 'none'}. Unclear: {r['unclear'] or 'none'}")
    print(f"  Precision: {r['precision']}. Valid citations: {r['valid_citations']}")
    for name, reason in r["not_checked"].items():
        print(f"  Not checked: {name}: {reason[:200]}")

summary = summarize(results)
print(f"\nAll runs: {summary['finished']} of {count} finished")
for name in SCORES:
    if name in summary:
        s = summary[name]
        print(f"  {name}: average {s['average']}, lowest {s['lowest']}, highest {s['highest']}")
for name in ("errors_missed", "flags_missed", "false_alarms"):
    print(f"  {name} (in how many runs): {summary[name] or 'none'}")

settings = {"model": config.LLM_MODEL, "provider": config.LLM_PROVIDER, "code": code}
folder.mkdir(parents=True, exist_ok=True)
(folder / "summary.json").write_text(
    json.dumps({**settings, "summary": summary, "runs": results}, indent=2), encoding="utf-8"
)
print(f"\nSaved in {folder}")
if config.LANGFUSE_PUBLIC_KEY and config.LANGFUSE_SECRET_KEY:
    print(f"In Langfuse, open Sessions and look for {group}")
