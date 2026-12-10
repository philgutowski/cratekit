---
title: When one of the app's portions backs up and the next is refused, Library says only the refusal
found: at the review of #1463, U1102, 2026-12-10.
issue: no
---

**The mechanism.** `BackupController.start(portions:)` in
`app/Sources/CrateEngine/BackupRun.swift` runs every owed portion and ends on
the first that was not backed up, so the lines of a portion that did back up
are dropped from its ending. The files portion also runs right after a
database portion refused because rekordbox opened, which the verb allows since
only the database portion needs rekordbox closed.

**Measured cost.** Read off the App workflow's green
`testAPortionRefusedStillRunsTheRestAndSaysTheRefusal`. Library says `Not backed
up: ...` while the backup age line, read again from status when the run ends,
shows the portion that did back up as fresh. Nothing is lost or misstated about
the library.

**Closes when:** the ending carries both, the ages backed up and the refusal.
Ledger only: a wording.
