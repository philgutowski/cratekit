---
title: A removal refused over a stale or short count stops the whole sync pair write, where a refused order stops its pair alone
found: building #1711, U1201, 2026-12-22.
issue: no
---

**The mechanism.** `_write_account` (`sync/pair_write.py`) catches an order
the account refuses and stops that pair alone (`ORDER_REFUSALS`). It calls
`remove_tracks` outside that catch, so a playlist whose count is stale, or
short for a track the account cannot play, refuses its removal and every
later pair of the run waits. This was so before U1201, which changed only the
words of the stale case and spares a continue the removal that already landed.

**Measured cost.** Driven on the fake provider with one pair: a continue of a
run recorded before U1201 refuses at the removal with nothing sent. With
later pairs behind it, not driven.

**Closes when:** a refused removal with nothing sent stops its pair alone, as
a refused order does. Ledger only until a sitting meets it.
