---
title: A revoke that lands while `swipe apply` runs leaves a removed track's answer kept, with a false reason and no off account record
found: at the review of #1193, R-2270, 2026-12-01.
issue: no
---

**The mechanism.** `crate swipe phones --revoke` takes no lock that `crate swipe apply` holds. If the revoke commits after the apply pass has removed a row and before `store.settle_pass` moves its answer (`swipe/apply.py`), the revoke keeps the answer with `REVOKED` as its reason, `settle_pass` then reads it as settled, the off account record U991 writes beside an applied answer is never written, and every later `swipe apply` warns that the dislike was undone on the phone afterwards.

**Measured cost.** Driven only by a monkeypatch that runs the revoke inside `settle_pass`; two real processes were not raced. A person pays a false verdict and warning, and the track stays on the account's playlists. A revoke between the gate and the approval, or during the rehearsal, was driven and is safe (no op, or a stale decision with nothing written).

**Closes when:** `settle_pass` treats an answer kept with `REVOKED` after its removal as applied, or the revoke and the apply pass share a store lock, with a test of the interleaving. Ledger only: no row or file is lost, the removal itself was approved at the gate.
