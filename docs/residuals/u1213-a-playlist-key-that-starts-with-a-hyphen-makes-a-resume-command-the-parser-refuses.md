---
title: A rekordbox playlist key that starts with a hyphen makes an export resume command the parser refuses
found: at the round one review of #1972, U1213, 2026-12-27.
issue: no
---

**The mechanism.** The resume line of a queued `export playlist` job prints the playlist as a bare word after the verb. A key that starts with a hyphen is read as an option, so the command the warning and the owed list give is refused before the verb runs. The line was built the same way before U1213, which only prints it in two more places.

**Measured cost.** The reviewer drove the parser alone. rekordbox gives numeric ids, so only a playlist named by a title that starts with a hyphen can meet it.

**Closes when:** the resume line puts the playlist where no value can be read as an option. Ledger only.
