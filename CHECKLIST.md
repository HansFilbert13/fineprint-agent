# Fine Print: project checklist

Last updated 22 Dec 2026. Deadline **3 Jan 2027, 23:59 HKT**. We aim to send on **2 Jan**.

Steps marked **(Nelson)** are issue #1. Dates come from the GitHub issues.

## 0. Setup

- [x] Clone the repo
- [x] Python 3.12 environment in `.venv` with the dev and agent extras
- [x] Existing tests pass (13)
- [ ] Create branch `area1/agent-skeleton` (Nelson)

## 1. Agree the rules (by 24 Dec)

Decided by Nelson, still to share with the team:

- [x] The workflow pauses so a human can check the findings before any file is built
- [x] Uploaded files are tier 1, but still need cross-checking against other sources
- [x] Audited financial statements and notes count as a separate origin from the borrower

Still open:

- [ ] Team agrees the three rules above
- [ ] Team agrees one set of labels: `verified`, `single_source`, `contradicted`, `unverifiable`
- [ ] Decide how to report missing disclosures, which have no quote to cite
- [ ] Agree the `Finding` format (on hold; blocks the memo, slides, UI and scorer)
- [ ] Agree adding `origin` to `Citation` in `contract.py`

## 2. Core agent, issue #1 (Nelson)

Skeleton with fake tools, by 24 Dec:

- [ ] State models: request, plan, claims, findings (`agent/state.py`)
- [ ] Fake LLM and fake tools, so everything runs without a key
- [ ] `verify.py`: quote check
- [ ] `verify.py`: claim labels, using tier and origin
- [ ] Tests: missing quote, single source, two independent sources, contradiction, two files by the same borrower
- [ ] Researcher node, with a cap on tool calls
- [ ] Skeptic node, which sees only claims and citations
- [ ] Human pause: confirm or reject each finding, then resume
- [ ] Writer node
- [ ] `run()` entry point, including how to resume after the pause
- [ ] Trace log saved as JSON for every run
- [ ] Full graph passes in `pytest`
- [ ] Pull request opened and reviewed

Real version, by 27 Dec, polished by 30 Dec:

- [ ] LLM client in one module, with model, base URL and key as settings
- [ ] Test tool calling on the chosen model
- [ ] Connect the real tools from issues #2, #3 and #4
- [ ] Run on the synthetic borrower package and fix what fails

## 3. Tools and test data (teammates, 23 to 27 Dec)

- [ ] #2 Document tools: list, page, search, table (dixon-cloud)
- [ ] #3 Web tools: search, fetch, snapshots (dixon-cloud)
- [ ] #4 At least 10 red-flag rules, 8 contradiction checks, `compare_numbers` (Hans)
- [ ] #5 Synthetic borrower package, first draft with 8 errors, by 23 Dec (Hans)
- [ ] #5 Full package, answer key and scorer, by 27 Dec (Hans)

## 4. Model access (Hans)

- [ ] SCNet.AI email arrives and the voucher is claimed
- [ ] Check that the voucher pays for model calls
- [ ] Share the key privately, never in the repo
- [ ] If there is no key by 26 Dec, decide on the fallback plan

## 5. Outputs and screen

- [ ] #6 Find an owner by 28 Dec
- [ ] #6 Word memo and PDF, with a citation on every finding, by 28 Dec
- [ ] #6 Slides (cut these first if time runs short)
- [ ] #8 Simple Streamlit screen for the demo (can wait until after 3 Jan)

## 6. Put it together (27 Dec to 1 Jan)

- [ ] One full run: upload, research, checks, human pause, memo
- [ ] Measure errors found, false alarms and citation accuracy
- [ ] Freeze features by 30 Dec
- [ ] Record the demo video, by 31 Dec

## 7. Submit (Hans, everyone reviews)

- [ ] Organizers confirm the application number and subject line
- [ ] Ask the organizers whether HKEX data is allowed
- [ ] Proposal draft by 28 Dec, in PPT, max 10 pages and 10 MB
- [ ] Proposal covers safety and privacy, resources and cost, and limits
- [ ] Only measured numbers appear in the proposal
- [ ] Everyone reviews the proposal and video, 1 Jan
- [ ] Email to aiagent_contest@cyberport.hk, 2 Jan
- [ ] Save proof of sending

## 8. If we are shortlisted (after 29 Jan)

- [ ] Runnable prototype with the full screen
- [ ] Full technical proposal, pitch deck and updated demo video
- [ ] Online presentation and defense, 22 to 28 Feb
- [ ] Final in March, with slides in English
