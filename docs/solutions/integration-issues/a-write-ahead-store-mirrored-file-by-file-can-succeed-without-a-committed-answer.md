---
title: A write ahead store mirrored file by file can succeed without a committed answer, and leaving out its side files alone makes that worse
date: 2026-12-29
category: integration-issues
module: "src/cratekit/modules/tools/backup_stores.py, src/cratekit/modules/tools/backup.py, src/cratekit/core/private_store.py"
problem_type: integration_issue
component: backup
root_cause: incorrect_assumption
resolution_type: code_fix
severity: high
symptoms:
  - "A files backup that sent everything ends failed, saying answers.db-shm was found removed by the walk and is there again"
  - "A mirrored store opens cleanly and lacks an answer the live one held before the backup began"
applies_when:
  - "Anything copies a SQLite database this program writes while a service or another verb may be writing it"
  - "A new store is kept under the library's state folder"
  - "A mirror that once carried a store's -wal file starts carrying the store as one file"
related_components:
  - "swipe"
  - "review"
  - "restore"
tags: [backup, sqlite, wal, shm, mirror, swipe, u1231]
---

# A write ahead store mirrored file by file can succeed without a committed answer

## Context

The failure a person saw was loud: SQLite's shared memory file beside the
swipe answers came back during the run, and the archive check refused. The
tempting fix is to leave out `-shm`, which is derived, and go on sending the
database and its `-wal`.

That passes and is wrong. The two are sent at two moments. Sent before a
checkpoint, the main file lacks what the checkpoint then moves into it; sent
after it, the log no longer holds it. The mirror's pair opens cleanly and the
answer is in neither, under a backup that says it succeeded.

## What was done

Every store is copied through SQLite's own backup into a private folder, one
moment of the store whoever writes it, checked, and sent as one file. The live
three files are out of the walk and the mirror by exact path, from the state
inventory's `store` name, never by an ending.

## The two that follow from it

- **A mirror that once held the log must lose it before the new copy lands.**
  A write ahead log beside another copy of its database is replayed over it.
  The backup archives the side files first, then sends.
- **A restore no longer overwrites the target's own log**, because the mirror
  holds none. `fold_target` folds it into its store before the copy, and does
  not delete it, since the mirror may hold no copy of that store.

## The rule

A new store under the library's state folder names its database file on its
inventory entry (`store=`). A test fails on a store class it does not know.
