---
title: A rekordbox version first probed in a rehearsal is probed again by the live write, so swipe apply copies the database three times after an update
found: at the review of #1456, U1099, 2026-12-10.
issue: no
---

**The mechanism.** Since U1099 a rehearsal's write open reads and writes the
area's copy of the version record (`intake/rehearsal.py`, `open_copy` and
`_carry_installation_state`), so a probe that accepts a new rekordbox version
inside the area records the acceptance there, and the area goes with it. The
live write that follows finds the version unaccepted and probes again. `crate
swipe apply` rehearses at its gate and again at its apply, so after an update
the first pass probes three times (gate rehearsal, apply rehearsal, live)
where the base probed once, and wrote the live record from the rehearsal.

**Measured cost.** Driven by the review in a container: three calls to
`rb_versions.probe` against one. Each is a full database copy and an
integrity check; the time on Phillip's library is unmeasured. Once per
rekordbox update; no write is refused or wrong. Until the live write probes,
doctor's `rekordbox.pins` reads the version as not accepted.

**Closes when:** a rehearsal's acceptance is carried back only when it is
proven equal to what a live probe would record, or the cost is measured on the
Mac and judged acceptable. Ledger only: the card's requirement that nothing in
the area reaches the live record is what makes it.
