---
title: A favourite the library keeps under a differently spelled name does not keep a disliked twin's heart
found: at round two of the review of #1166, U1002, 2026-12-01.
issue: no
---

**The mechanism.** `swipe apply` records a removed favourite as no favourite,
so its heart stays, when a favourite the library keeps carries the same
folded artist and title (`swipe/apply.py`, `favourites_among`). A kept twin
with no artist where the removed row names one, or titled with its mix
("track 1 (Original Mix)"), does not agree, so the removed row is recorded a
favourite and `swipe unheart` may take a heart the twin also stands for.

**Measured cost.** Driven to the record only: both runs recorded the removed
row a favourite. The unheart half was not driven for these inputs. A heart
taken this way leaves the ledger's recorded hearts, so the next `sync
favorites` hearts it again if it matches the twin; that heal was not driven.

**Closes when:** the comparison reads the twin's ISRC from its file, or
Phillip asks for a looser name test. Ledger only.
