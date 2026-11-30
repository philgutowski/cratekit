---
title: U978's probe and record leave eight edges, from an integrity refusal naming doctor to a withdrawal keyed by version over any file opened
found: at the round one review of #1110, U978, 2026-11-30.
issue: no
---

**The mechanism.** Four edges of `core/rb_versions.py`, each driven by the
review only through a seam or an injected failure:

- A failed integrity check or canary maps to `revalidate-pins`, rendered
  `crate doctor`, and doctor's failing `rekordbox.pins` line names the same
  command, so the remedy points at itself (`REMEDY_BY_CHECK`).
- A copy that cannot be made (no temporary folder, a full disk) or a record
  that cannot be written at the verb's apply leaves as a raw `OSError`,
  `internal-error` exit 1, not a refusal; the landing's integrity copy measures
  room first (`session.assert_room_for_check`, R-1677) and the probe's does not.
  An acceptance whose record cannot be written still lets the write through
  and probes again at the next open.
- `after_commit` runs after any landed `commit_guarded`, so a commit with
  nothing pending confirms an accepted version and records the pinned
  version's baseline as a first write.
- The record has no lock of its own: two processes accepting at once can lose
  one acceptance, which costs one more probe.
- The record is keyed by version, and a write intent open of ANOTHER file
  under an accepted version whose schema differs withdraws the live library's
  acceptance and its confirmation date (round two, driven with a second suite
  database; no shipped caller found that opens another file for a write, two
  read and not driven).
- Under the pin, doctor never reads the record, so an unreadable one is
  reported by nothing until the next update, and setup notes it as "already
  present" and leaves it (round two, a hand written file; no writer of the
  record was found to produce one).
- A refused entry whose `checks` is not a table loads as readable and breaks
  doctor's line with a report-defect (round two, a hand written record).
- A withdrawal whose record cannot be written leaves doctor reading ok while
  every write intent open refuses; one failed schema read on the live handle
  ("database is locked") withdraws an acceptance, and the next open accepts
  again unconfirmed (round two, injected).

**Measured cost.** Not driven through a shipped verb: the integrity failure is
the suite's torn index, the copy failures are injected, and no verb was found
that commits an empty session (`write/metadata_cli.py` was read, not driven).
A person told "a write confirmed it" over an empty commit is told something
false; nothing is written wrong.

**Closes when:** the integrity and canary refusals name an act (a restore
from a snapshot after a person looks, or an answer), the probe measures room
and wraps a failed copy or record write as a refusal, `after_commit` asks
whether the commit wrote a row, the record is written under a lock beside it
and keyed by the database as well as the version, doctor reads it under the
pin too, its entries are validated whole, and a read failure on the live
handle is retried before it withdraws. Ledger only.
