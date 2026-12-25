# fineprint-agent

A skeptical second reader for HK credit due diligence. It checks what a borrower says against what the filings show, and flags what the disclosures leave out.

Entry for the Hong Kong AI Agents Challenge, Finance and Business track, scenario 1 (information research and rapid decision-making). Deadline 3 Jan 2027, we aim to submit on 2 Jan.

## How it fits together

The agent is a LangGraph workflow. It has eight tools and two information lanes:

- **Upload lane:** documents the user uploads (annual reports, loan applications).
- **Web lane:** allowlisted sites only, every page saved as a snapshot.

The LLM reads, plans and judges. It never writes the output files and never does arithmetic. Code builds the memo and slides from structured findings, and every claim carries a citation.

## Areas and folders

Each area owns its own folder, so people rarely edit the same file.

| # | Area | Folder or file | Owner |
|---|---|---|---|
| 1 | Core agent | `src/fineprint/agent/` | TBD |
| 2 | Document tools | `src/fineprint/tools/documents.py` | TBD |
| 3 | Web lane | `src/fineprint/tools/web.py`, `data/allowlist.yaml` | TBD |
| 4 | Finance logic | `src/fineprint/tools/finance.py`, `data/rules/` | TBD |
| 5 | Test set, outputs, UI | `src/fineprint/eval/`, `src/fineprint/outputs/`, `data/eval/` | TBD |

The shared contract is `src/fineprint/contract.py`. Every tool returns a `ToolResult` with `Citation` objects. Do not change field names there without telling the team.

## Run the tests

```bash
python -m venv .venv && source .venv/bin/activate
pip install -e ".[dev]"
pytest
```

## Get the memo and the slides

`scripts/run_agent.py` and `scripts/check_company.py` write a Word memo and a PowerPoint deck in `data/runs/` when the review is done. Install what they need with `pip install -e ".[outputs]"`. A PDF copy is added if LibreOffice is installed.

```bash
python scripts/make_outputs.py            # make them again from the newest finished run, without a model
python scripts/make_outputs.py --sample   # see the layout, with prepared answers
```

A file marked SAMPLE is not a result of the agent. Never show it as one.

Optional: to read scanned pages, install Tesseract (`brew install tesseract tesseract-lang` on a Mac). Without it, a scanned page is reported and not read.

Four test files pass today (contract, calculate, allowlist, tool registry). The other tools raise `NotImplementedError` until their owner builds them.

## Rules for everyone

1. Never commit an API key. Keys go in `.env`, which git ignores.
2. Never commit real borrower data or the handbook text. The test borrower package is synthetic.
3. Add a web domain to `data/allowlist.yaml` only after the team agrees and you have read the site's terms.
4. Work on a branch, open a pull request, and have one other person review it. See `CONTRIBUTING.md`.

## Open decisions

- **HKEX data:** off the allowlist until the organizers reply.
- **LLM provider:** not chosen. Keep provider code behind one module.
- **Judiciary Legal Reference System:** the page failed to load and the terms are unchecked.
- **Companies Registry and Official Receiver searches:** need a login or payment, so they sit in the upload lane.
