---
title: A playlist sync that stops part way through an order does not say where the order it had before is kept
found: at the review of #2006, U1224, 2026-12-29.
issue: no
---

**The mechanism.** `pair_orders.keep` writes both earlier orders before the first write, and `sync_pair` names the folder and the run in its closing message alone. A sync refused after that, its Tidal moves stopped part way for one, raises through a cause that never mentions `pair_orders`.

**Measured cost.** Driven on fakes: an order stopped before its first move left one kept file, and nothing in the whole envelope named it. The command that continues the run, or the next sync, names the folder. The file is there either way, and `docs/GUIDE.md` says where. Nothing false is said and no order is lost.

**Closes when:** a refusal raised after an order was kept names the folder and the run beside its steps, asserted on the envelope. Ledger only, by the board bar: nothing is lost and the guide holds the path.
