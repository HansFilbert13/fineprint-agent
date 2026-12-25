# How we work

## Tasks

Every task is a GitHub issue with a "done when" line. Assign yourself before you start. Move the card on the Project board: Todo, In progress, Review, Done.

## Branches and pull requests

1. `git checkout -b area2/get-page` (area number, then a short name).
2. Keep changes inside your own area's files. If you need a change in `contract.py` or in someone else's folder, ask in the team chat first.
3. Run `pytest` in `backend/` before you push.
4. Open a pull request into `main`. One other person reviews and merges it. Do not push straight to `main`.

## A tool is done when

- It returns a `ToolResult`, with a `Citation` for every fact it reads.
- It has a docstring (the LLM reads it to decide when to call the tool).
- It has tests that run without any API key, mocking outside calls.
- The issue's "done when" line is true.

## Secrets and data

No API keys, no real borrower data, no handbook text in the repo. If you commit one by mistake, tell the team at once so the key can be replaced.
