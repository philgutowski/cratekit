---
title: An add whose read back fails, rather than being served stale, still drops the tracks the provider's answer named
found: round one's review of R-2941, #1794, 2026-12-23.
issue: yes
---

**The mechanism.** `TidalAccount.add_tracks` reads the playlist back when an answer
left a track out. A read back that raises, a connection lost or a budget spent, ends
the call, and with it what the answers had named, which no caller then records.

**Measured cost.** Driven by the reviewer through `export set` on the stand in: three
asked, two landed and named, the third not addable, the read back refused by a
connection error. The verb says no track was added and its ledger holds nothing. The
rerun records the third refused and never records the other two as added, so a prune
leaves them. By reading, not driven: `sync pair` stops there with no snapshot moved
and nothing kept of what the write left, so a new sync would trust a list from before it.

**Closes when:** a read back that fails leaves what the answers named landed and the
rest unconfirmed, still raising a stop the caller must see, driven through
`export set` and `sync pair`.
