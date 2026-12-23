---
title: A rehearsal that begins or ends in the instant between a swipe pass's save of a file and its note of it still calls the file its own write
found: building #1805, R-2987, 2026-12-23.
issue: no
---

**The mechanism.** A swipe pass reads a file, saves its tags and then notes the
file as it was and as it is in its session record. A check that lists the
folder while the file is half saved, or before the note is on disk, finds a
file no note leads to, and a witness taken while it is half saved holds a file
no note starts from. Either is refused as the defect.

**Measured cost.** Driven by asking the check at the moment before the note is
written: `internal-error`, the rehearsal's own write, and
`rehearsal-library-moved` as soon as it is. On this container a save took 0.8
milliseconds and a note 0.6 to 0.9, one of each for a file; on the Mac's
library volume neither is measured. Nothing is lost: the refusal is the one the
check gave before the notes, and the rehearsal is run again. Excusing a write
still under way would excuse a rehearsal's own write to the same file, so it
stays the defect.

**Closes when:** the check can read that a pass is part way through a file and
wait for its note, or it is decided the instant is not worth it. Ledger only: a
false alarm for a moment too short to have been seen.
