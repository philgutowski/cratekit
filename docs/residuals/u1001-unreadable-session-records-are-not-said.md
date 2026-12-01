---
title: swipe unlist does not say when session records could not be read, and a version then matches by name alone
found: at the review of #1165, U1001, 2026-12-01.
issue: no
---

**The mechanism.** `swipe_unlist` drops the unreadable records
`session.scan_log` returns (`swipe/unlist_cli.py`). A version whose download
report sat in one is matched by its artist and full title only, where
`sync removed` warns with its records unreadable cause.

**Measured cost.** Not driven. With no provider id or ISRC, the version can
be left as a doubt, or missed where the account spells its title
differently, and then settle with a clean report.

**Closes when:** the verb warns, as `sync removed` does, and settles nothing
while a record is unreadable. Ledger only.
