---
title: A rehearsal that begins or ends while a swipe pass is part way through still calls the state the pass writes its own write
found: building #1819, R-3001, 2026-12-23.
issue: no
---

**The mechanism.** R-3001 lets a swipe pass's session record vouch for the
library state the pass wrote only where the record is new since the rehearsal
began and holds a step. A pass opens its record, takes its snapshot, and notes
its first step at its first file, so a rehearsal that ends before that finds a
record with no step and a snapshot no record names yet. One that begins after
the record was opened finds the record there already, and changed. Both keep
the defect. So does a pass that raised, whose record is abandoned, since any
process may abandon a dead one's, and a library's very first gated session,
which also writes `local/volume.json` before its record opens. It is the wider
form of R-3002, which is the instant between one file and its note.

Two writes of a pass are named by no record, found at the review of #1819: a
prune that fails part way, which names none of the captures it had taken, and
the flag a pass raises in `coupled/tree_convergence.json` before its session
opens, where it finds the database restored outside Cratekit. And a record the
rehearsal's body rewrote other than through `session.write_record`, as no code
here does, is still read as the pass's.

**Measured cost.** Driven by asking the check over a record with no step, over
one the library held before, over an abandoned one, over a prune made to fail at
its second capture, and beside a database whose update count was put back: `internal-error`, the
rehearsal's own write. Nothing is lost, and the refusal is the one given before
R-3001. How long a pass spends before its first step on the library's volume,
which is the copy of the database, is unmeasured.

**Closes when:** the holder a record names, another process still running, is
read as evidence for a pass under way, with the snapshot tied to it before it is
attached. Ledger only until it is seen: it needs the two to overlap by an edge.
