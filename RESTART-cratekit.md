# Restart: Cratekit

Verified state only. How to work is `docs/METHOD.md`. Why the rules are what
they are is `docs/history/`. **No hash is written here on purpose**, since this
file is part of the commit it would be naming.

**Each unit's own record is a file in `docs/restart/`**, named for what it
records, `u114.md` for U114, `r572.md` for R-572, `sitting35.md` for an
attended sitting. A unit writes its paragraph there and never here, so two
units built in parallel land in either order. This lists the ones added since
U124, newest first:

    git log --diff-filter=A --name-only --format= -- docs/restart

U124 moved every earlier record in one commit, so those list together after
them; the newest of those are `u118.md`, `u114.md` and `r925.md`.

This file keeps only the sections no unit owns, and `scripts/scan_repo.py`
refuses a unit's paragraph anywhere in it.

## Main, verify before trusting it

    git fetch origin main
    git status -sb                              # no ahead or behind count
    git status --porcelain                      # empty
    .venv/bin/ruff check src tests scripts      # the battery, CLAUDE.md's three commands
    .venv/bin/python -m pytest --tb=no          # run it; do not trust a count here
    .venv/bin/python scripts/scan_repo.py
    .venv/bin/python scripts/board.py audit     # read what it prints

On the Mac the suite is read as `docs/METHOD-local.md`'s standing battery; in
the cloud it is read against the base's own failures (METHOD's cloud lane).

## What is open

The board is the queue, https://github.com/users/philgutowski/projects/2, and
the issue is the brief (CLAUDE.md). A local session reads it with
`board.py next`, and the attended cards with `board.py local`, as
`docs/METHOD-local.md` says; a cloud session reads `board.py cloud`. No table
of what is open is written here, since one is out of date the hour it lands.

## Do this first

1. `CLAUDE.md`, then `docs/METHOD.md`, then, on the Mac, `docs/METHOD-local.md`.
2. The board, by the command above. `board.py next` names #29 by reach; U29 is
   attended and never a session's to take (METHOD's Do not touch).
3. Read `board.py comments N` for a live `Started`, and `board.py cloud` for the
   `on-hold` label, before taking a card (METHOD's Sharing the board), and grep `docs/solutions/` by module
   before touching an area.

## The branches

`git ls-remote --heads origin` lists them; no list is kept here. A `cloud/`
branch is a cloud thread's unit, taken with its pull request when it merges;
one with no open pull request and no card held is stale, pruned only by a
local session for Phillip (METHOD's No stale branches). A `grok/` branch is
the other builder's and is never touched, merged in or pruned. Any other
branch is asked of Phillip before it is touched.

## Standing decisions

Most of the rules that once lived here are now in `CLAUDE.md` or
`docs/METHOD.md`, which hold them: the ledger and the board, residual numbers
append only, what CI is for, the mutation table and its driver rules, the
merge bar, closing keywords, explanations batched per phase, and Do not touch.
What no other doc holds:

- **Re-pinning a population means naming what moved.** Difference the SETS
  against `main`'s own tree. A count that moved by the right amount is not a
  measurement of what moved: a pin can go from two members to a DIFFERENT two,
  so the count does not move at all while both members do.
- **A guard that goes red at a merge is usually right and out of date.** Ask
  whether the RULE moved or the TREE did, and drive the answer. Weakening a
  stale guard to get green takes the rule with it.
- **The audit's exit code is a measurement, not a constant.** Read what
  `board.py audit` printed rather than what a record predicted, and do not
  soften `contradictions()` either way.
- **A double belongs at the PRODUCER's boundary**, not at the shape it
  produces; `docs/solutions/` has the entry.
- **`.worktrees/conformance`** on the Mac stays untouched until Phillip
  removes it.
