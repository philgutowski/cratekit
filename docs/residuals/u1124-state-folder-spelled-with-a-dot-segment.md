---
title: A state folder spelled with a leading dot segment passes the backup exclude guard
found: at the review of #1541, U1124, 2026-12-16.
issue: no
---

**The mechanism.** `_validate_backup_exclude` compares each entry with
`library.state_dirname` as written. With `state_dirname = "./.cratekit"` and
`exclude = [".cratekit"]`, `validate()` returns nothing, the mirror's excludes
gain `/.cratekit/**`, and the files backup leaves the state folder out.
`state_dirname` itself is not validated at all, which predates U1124.

**Measured cost.** Driven by the review on a fixture config: the state folder
is left out of the files mirror. No config is known to spell the state folder
this way, and the wizard writes `.cratekit`, so how reachable it is was not
measured.

**Closes when:** `state_dirname` is validated as plain names joined by single
slashes, or the exclude guard normalizes it before comparing. Ledger only: the
producer is a hand edited non standard spelling.
