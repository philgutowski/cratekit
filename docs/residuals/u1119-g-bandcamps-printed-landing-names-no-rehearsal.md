---
title: The Bandcamp verb's printed landing command names no rehearsal, and nearly every native landing now needs one
found: at the review of #1521, U1119, 2026-12-12.
issue: no
---

**The mechanism.** `acquire/bandcamp_cli.py`'s `land_command` prints `crate
intake land FOLDER --label-from-tags`. Since U1119 a landing into an INBOX
holding other playlists is a change, so that command is refused
`rehearsal-required` until it is run with `--rehearse` first.

**Measured cost.** Not driven through the Bandcamp warning. The refusal names
its remedy (`--rehearse`), so the cost is one more command, R-2586's class.

**Closes when:** the printed command names the rehearsal, or Bandcamp lands
through `sync bandcamp`'s tail, which rehearses.
