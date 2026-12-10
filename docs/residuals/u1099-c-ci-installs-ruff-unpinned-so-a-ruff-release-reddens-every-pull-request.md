---
title: CI installs ruff unpinned, so a ruff release reddens every pull request at once
found: at the merge of #1459, U1099, 2026-12-10.
issue: no
---

**The mechanism.** `.github/workflows/ci.yml` runs `pip install ruff` with no
version, while the battery runs the ruff the local venv holds (`ruff>=0.6` in
`pyproject.toml`'s dev extra). Ruff 0.17.7, released on 2026-12-10, added F402
findings at two loops (`acquire/provider_session.py`, `label/cli.py`), so the
pull request of U1099 read red at Lint on code it did not touch, while `main`'s
last run, an hour earlier, was green and the local battery was clean.

**Measured cost.** Every open pull request fails Lint until one branch fixes
the new findings and the rest merge it; U1099 carried the two renames. No
product cost; a builder's merge waits.

**Closes when:** CI and the dev extra pin the same ruff version, moved on
purpose. Ledger only: it touches `.github/`, which a card about CI changes.
