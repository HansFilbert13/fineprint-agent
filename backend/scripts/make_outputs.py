"""Make the memo and the slides again from a finished run. No model is needed.

python scripts/make_outputs.py                       the newest finished run
python scripts/make_outputs.py --log data/runs/NAME.jsonl
python scripts/make_outputs.py --sample              a practice run with prepared answers
python scripts/make_outputs.py --design redline      in another design, or --design all for every one
"""
import argparse
import contextlib
import io
from pathlib import Path

from fineprint import config
from fineprint.outputs.case import Case
from fineprint.outputs.designs import DEFAULT_DESIGN, DESIGNS
from fineprint.outputs.files import make_files

parser = argparse.ArgumentParser()
parser.add_argument("--log", type=Path, help="the log of a run (default: the newest finished one)")
parser.add_argument("--borrower", default="", help="only if the memo shows the wrong name")
parser.add_argument("--folder", type=Path, help="where the borrower's files are, if they moved")
parser.add_argument("--sample", action="store_true", help="show the layout with prepared answers")
parser.add_argument("--design", choices=[*DESIGNS, "all"], default=DEFAULT_DESIGN, help=f"how the files look (default: {DEFAULT_DESIGN})")
args = parser.parse_args()

if args.sample:
    from fineprint.outputs.sample import sample_run

    with contextlib.redirect_stdout(io.StringIO()):
        # In its own folder, so nobody mistakes it for a real run.
        log = sample_run(config.RUN_DIR / "sample").trace.path
else:
    # A run that crashed has a log too, but nothing to show.
    logs = sorted(config.RUN_DIR.glob("*.jsonl"), reverse=True)
    log = args.log or next((p for p in logs if '"event": "finished"' in p.read_text(encoding="utf-8")), None)
    if log is None:
        parser.error("no finished runs yet. Run scripts/run_agent.py first, or use --sample")

print("Reading the log and the accounts. A long file takes a minute or two...")
try:
    case = Case.from_log(log, args.borrower, args.folder)
except ValueError as error:
    raise SystemExit(str(error))
if args.sample:
    case.run_id = "sample"  # the same name each time, so old samples do not pile up
for design in DESIGNS if args.design == "all" else [args.design]:
    for path in make_files(case, log.parent, design=design):
        print(path)
if args.sample:
    log.unlink()
