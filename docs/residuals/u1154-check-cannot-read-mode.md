---
title: analyze check cannot tell a dyn row whose Dynamic run happened from one whose run never did, so it names every dyn row on a constant grid as owed one
found: at the build of #1611, U1154, 2026-12-19.
issue: no
---

**The mechanism.** `crate analyze check` names every analysed row marked `dyn`
whose grid reads one tempo (`dyn_constant`, the warning
`analysis-check-dyn-constant`), saying a Dynamic run is owed unless the
visit's record says one ran. Which analysis mode rekordbox used for a row is
not read (the card left it out of scope), and a Dynamic run can find one
tempo, so the check cannot tell the two apart and leaves it to the person
reading the visit's record. `inbox analyzed --leave` keeps no memory either:
a row left for its Dynamic run is told apart from a row left for another
reason only by the warning's words, and the next visit's check names it
again whatever that visit did. The warning's advice, `crate inbox analyzed
--leave`, helps only before the clear: a check run over a landing with
`--session` or `--pass` after its rows left INBOX / Analyze still names them,
and a leave of one is refused `analyzed-leave-unmatched` (review round one,
driven).

**Measured cost.** None on the library: the warning never changes the verdict
or the exit status, and nothing is cleared on it. A person reads the record
to answer it, every visit, for a row Dynamic already read as one tempo.

**Closes when:** the check reads which mode rekordbox analysed a row in (from
the analysis files or the database, if either carries it), or a visit records
its Dynamic run where the check can read it. Ledger only: the cost is a line
to read, never a loss or a false clean report.
