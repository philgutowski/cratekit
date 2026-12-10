---
title: "SQLAlchemy 2.1 flushes the session on a textual read and 2.0 does not, so a writer's reading before holds work already pending on one version and not the other"
date: 2026-12-10
category: integration-issues
module: "src/cratekit/sync/twins.py, src/cratekit/core/rb_nodes.py, tests/test_sync_twins.py"
problem_type: integration_issue
component: database
severity: medium
root_cause: environment_constraint
resolution_type: code_fix
applies_when:
  - "A refusal's reason or message differs between the Mac and the cloud container"
  - "A writer compares a reading of the tables before its write with one after, read through session.execute(text(...))"
  - "A read sits between work pending on the handle and the reading before"
symptoms:
  - "Tests asserting adds-only-violated read whitelist-violation on the Mac, from the twins' own SQL check"
  - "The twins' check sees no change on Linux for a row rewritten before the write"
tags:
  - sqlalchemy
  - autoflush
  - platform-difference
  - guarded-writer
  - whitelist
---

# SQLAlchemy 2.1 flushes on a textual read, so a reading before holds pending work

## What happened

After U1098, the Mac's battery still read four `tests/test_sync_twins.py`
tests red: each refused with the twins' own check, "read from SQL before the
commit", where Linux reached the guarded commit's checks.

## The cause

Nothing pins SQLAlchemy, so each venv resolves its own: the Mac had 2.0.51,
the cloud container 2.1.10. SQLAlchemy 2.1 autoflushes the session on
`Session.execute(text(...))`; 2.0 autoflushes only for ORM statements. The
tests rewrite a row and leave it pending before `twins.write`. On 2.1,
`recheck`'s textual read (`_live_top_folders`) flushed it, so `node_tables`,
read after, already held it and the twins' comparison saw no change. On 2.0
nothing flushed before that reading, so the comparison caught it. Installing
SQLAlchemy 2.0.51 aside (`uv pip install --target <dir>`, then `PYTHONPATH`)
reproduced the Mac's four failures on Linux exactly. The OS, the temporary
folder's link and the binding's buffer played no part.

## The fix

The twins write takes its reading before first, inside the session's
`no_autoflush`, so it is the database as committed on every version and
work pending on the handle is judged with the write. A test forces a flush
inside `recheck` so the order is pinned on 2.0 as well.

## Do this

- Take a reading before as the first thing a write does, with the automatic
  flush suspended; a read in between may flush, depending on the version.
- When a refusal differs between platforms, compare the resolved versions of
  every unpinned dependency (`python -c "import sqlalchemy; print(sqlalchemy.__version__)"`)
  before reading the code for an OS difference.
- Reproduce another version on Linux by installing it to a scratch target and
  putting it first on `PYTHONPATH`, never by changing the shared venv.
