# fineprint-agent

A skeptical second reader for HK credit due diligence. It checks what a borrower says against what the filings show, and flags what the disclosures leave out.

Entry for the Hong Kong AI Agents Challenge, Finance and Business track, scenario 1 (information research and rapid decision-making). Deadline 3 Jan 2027, we aim to submit on 2 Jan.

## How it fits together

The agent is a LangGraph workflow. It has eight tools and two information lanes:

- **Upload lane:** documents the user uploads (annual reports, loan applications).
- **Web lane:** allowlisted sites only, every page saved as a snapshot.

The LLM reads, plans and judges. It never writes the output files and never does arithmetic. Code builds the memo and slides from structured findings, and every claim carries a citation.

## Folders

- `backend/`: the agent, its tools, tests, scripts and data (Python).
- `frontend/`: the screens (Next.js, React and TypeScript).

## Areas and folders

Each area owns its own folder, so people rarely edit the same file.

| # | Area | Folder or file | Owner |
|---|---|---|---|
| 1 | Core agent | `backend/src/fineprint/agent/` | TBD |
| 2 | Document tools | `backend/src/fineprint/tools/documents.py` | TBD |
| 3 | Web lane | `backend/src/fineprint/tools/web.py`, `backend/data/allowlist.yaml` | TBD |
| 4 | Finance logic | `backend/src/fineprint/tools/finance.py`, `backend/data/rules/` | TBD |
| 5 | Test set, outputs, UI | `backend/src/fineprint/eval/`, `backend/src/fineprint/outputs/`, `backend/data/eval/`, `frontend/` | TBD |

The shared contract is `backend/src/fineprint/contract.py`. Every tool returns a `ToolResult` with `Citation` objects. Do not change field names there without telling the team.

## Run the tests

Run every Python command inside `backend/`. Your `.env` belongs there too.

```bash
cd backend
python -m venv .venv && source .venv/bin/activate
pip install -e ".[dev]"
pytest
```

## Run the app

It needs two terminals. First the server, from `backend/`:

```bash
pip install -e ".[agent,documents,web,outputs,api]"
python scripts/serve.py --practice   # prepared answers for the example company. Free, no model
python scripts/serve.py              # the real agent, with the model in .env. Every review uses API credit
```

Then the screens, from `frontend/`:

```bash
npm install
npm run dev                          # open http://localhost:3000
```

Every research is saved on this computer in `backend/data/fineprint.db`, so it is still there after a restart. The file is not encrypted and holds text from the uploaded files. Git ignores it, so never add it by hand. Deleting a research on the home page also deletes its uploaded files, log, memo and slides. Practice runs have their own file, `fineprint-practice.db`.

Before anything goes to an online model, names and personal details are replaced by codes such as `[PERSON_1]`, and put back in the answer on this computer. See `backend/src/fineprint/agent/privacy.py`. Figures are not hidden, and code cannot find every name, so check the list on the page before you start a review. It is on unless you switch it off for a research, and the memo says which one it was. With Ollama nothing leaves the computer, so nothing is hidden. A web search still sends the name of the borrower to the search service.

A run from before the database can be added with `python scripts/import_run.py data/runs/NAME.jsonl --name "Name on the card"`.

## Get the memo and the slides

`scripts/run_agent.py` and `scripts/check_company.py` write a Word memo and a PowerPoint deck in `backend/data/runs/` when the review is done. Install what they need with `pip install -e ".[outputs]"`. A PDF copy is added if LibreOffice is installed.

```bash
python scripts/make_outputs.py            # make them again from the newest finished run, without a model
python scripts/make_outputs.py --sample   # see the layout, with prepared answers
python scripts/make_outputs.py --design redline   # in another design, or --design all
```

There are 18 designs with the same content, in three groups of six: Classic, Graphic and Photo. The default is `house-style`, and `backend/src/fineprint/outputs/designs/__init__.py` lists them all. On the website you choose one when you start a research, and you can change it in the Studio panel when the review is done. The photos are in `backend/src/fineprint/outputs/photos/`. Read the note there before you share a document that shows one.

A file marked SAMPLE is not a result of the agent. Never show it as one.

Optional: to read scanned pages, install Tesseract (`brew install tesseract tesseract-lang` on a Mac). Without it, a scanned page is reported and not read.

Four test files pass today (contract, calculate, allowlist, tool registry). The other tools raise `NotImplementedError` until their owner builds them.

## Rules for everyone

1. Never commit an API key. Keys go in `.env`, which git ignores.
2. Never commit real borrower data or the handbook text. The test borrower package is synthetic.
3. Add a web domain to `backend/data/allowlist.yaml` only after the team agrees and you have read the site's terms.
4. Work on a branch, open a pull request, and have one other person review it. See `CONTRIBUTING.md`.

## Open decisions

- **HKEX data:** off the allowlist until the organizers reply.
- **LLM provider:** not chosen. Keep provider code behind one module.
- **Judiciary Legal Reference System:** the page failed to load and the terms are unchecked.
- **Companies Registry and Official Receiver searches:** need a login or payment, so they sit in the upload lane.
