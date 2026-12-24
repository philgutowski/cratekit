---
title: The ten minutes a sync pair allows its own add are counted from this machine's clock, so one more than that behind Tidal's still brings a track back, and one ahead takes a person's put back for its own for longer
found: at the build of R-3046, #1859, 2026-12-24, asked by the orchestrator.
issue: no
---

**The mechanism.** A sync about to ask Tidal for a track holds its date to ten minutes past the time this machine
reads then (R-3046, `OWN_ADD_WITHIN`), and Tidal dates the add by its own clock. Nothing compares the two. The
moment of the last whole sync, which a put back must also be later than, is this machine's as well, as before.

**Measured cost.** Driven on fakes through `sync pair`, an answered add with rekordbox skipped, branch beside the `main` it was
built from. Tidal 15 or 60 minutes ahead of this machine: its own add, taken off in rekordbox since, comes back on both sides and the
gate names it added on Tidal, as before R-3046. Five minutes ahead it stays off, where it came back. Tidal 15 minutes behind: a track a
person put back 20 minutes after that sync is taken off Tidal, where it was kept; put back 80 minutes after, it is
kept. Behind by an hour, one put back 20 minutes after was taken off before R-3046 too. How far Tidal's clock runs from a Mac's was not measured.

**Closes when:** the ask is timed by a date Tidal itself gives, a response's own or the add's (R-3045), so no clock
of this machine is read. Ledger only: it needs a Mac whose clock is set by hand and wrong by minutes.
