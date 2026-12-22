---
title: A playlist whose batch was filed after the same change was made on both sides is kept and named as holding an untaken edit
found: at the review of #1745, R-2917, 2026-12-22.
issue: no
---

**The mechanism.** The guard R-2917 added compares a departed batch's playlist with the mirror's
snapshot alone, not with the batch where it now sits. A track put in both the account's playlist
and the rekordbox batch, with the batch then filed before any mirror run took a new snapshot,
reads as a track put in on the account, so the playlist is left and named though nothing is owed.

**Measured cost.** One playlist left on the account until a person deletes it; the line says to
make the change only if the batch does not hold it. Driven by the reviewer; nothing is lost.

**Closes when:** the guard reads the filed batch's own tracks and lets the playlist go when they
already hold every change. Ledger only.
