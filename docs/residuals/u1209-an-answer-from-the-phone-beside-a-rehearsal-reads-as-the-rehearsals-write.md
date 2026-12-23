---
title: A phone's request beside a rehearsal is still said to be the rehearsal's own write, through the library state listing
found: building #1755, U1209, 2026-12-23.
issue: yes
---

**The mechanism.** `rehearsal_scoped.state_listing` lists every file under the
live library state folder by size and time, before and after a rehearsal that
witnesses it. The phones' answers store, `swipe/answers.db`, is under that
folder in write ahead log mode, and the swipe service opens it for each
request. A request in progress at either listing shows the store's log and
shared memory files, and an answer sent during the rehearsal changes the store
itself, so the two listings differ with nothing written by the rehearsal.
U1209 corrected the same false alarm for the rekordbox database alone, as its
card asks, and left this listing as strict as it was.

**Measured cost.** Driven on a disposable library: the store opened while
`rehearsal_scoped.rehearse` ran, with no answer written, ended the rehearsal
`internal-error`, "a rehearsal changed the live library state
(local/swipe/answers.db-shm, local/swipe/answers.db-wal), which rehearsal code
must never touch; this is a defect, report it". The person is told something
false and rehearses again. Nothing is written or lost. How often the service's
requests meet a rehearsal on the Mac is unmeasured.

**Closes when:** the listing reads that store as it reads the other state
another process writes, without letting a rehearsal that wrote an answer pass
unseen, and the refusal for state another process wrote does not name the
rehearsal as its writer. It meets the board bar by (b), something false is
said.
