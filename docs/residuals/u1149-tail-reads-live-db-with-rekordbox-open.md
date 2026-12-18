---
title: A long pass's tag guess and name apply read the live database in place while rekordbox may be open
found: at the build of #1598, U1149, 2026-12-18.
issue: no
---

**The mechanism.** Since U1149 a pass over 30 tracks tells the person rekordbox may be opened for the download and the tail over staging. Two tail steps read the live database in place, read only, with `require_closed=False`, as they always allowed: `tag guess` votes by the library's genres by artist (`tagging/guess_cli.py`, `_library`) and `name apply` refuses to rename a path the collection records (`write/naming_cli.py`, `_recorded`). With rekordbox open those reads may miss what rekordbox holds and has not yet written to the file, so a guess may lack a vote, and a staging file imported by hand into rekordbox during the tail could be renamed under it. Nothing is written to the database by either step, and the rehearsal and the landing read the library again behind the second check.

**Measured cost.** Not driven: no container runs rekordbox, and the producer (a person importing a staging file by hand mid tail) was not reproduced. A missed vote leaves a genre for the person, as a guess with no vote does today.

**Closes when:** the next attended pass over 30 tracks with rekordbox open is read for a guess or a rename that differs from a closed run, or the two reads take a copy behind their own check. Ledger only: unmeasured, and it closes at a sitting.
