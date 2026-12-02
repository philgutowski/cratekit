---
title: As many as fit holds 1000 in all on a browser that gives no storage estimate
found: at the build of #1313, U1047, 2026-12-02.
issue: no
---

**The mechanism.** With no `navigator.storage.estimate`, `fits()` has no margin to read, so As many as fit holds `FIT_FALLBACK`, 1000, the old largest size, across every source. The ready line then names no space. iOS 17 and later give an estimate, so the card's phone never takes this path.

**Measured cost.** Fewer tracks than the phone could keep on such a browser; nothing lost. Driven by `no_estimate_fit` with the estimate removed.

**Closes when:** never needed on a current iPhone. Ledger only.
