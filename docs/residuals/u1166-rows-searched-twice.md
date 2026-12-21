---
title: intake missing --list on a recorded set searches its rows once for the set's match and again for its own offer
found: at the review of #1653, U1166, 2026-12-21.
issue: no
---

**The mechanism.** `set_left_out.on_set` matches every missing row through `set_match.match_rows`, a provider search per row with no identifier, so it can tell a row the set holds. A row not passed over is then searched again by `intake missing`'s own offer, which reads one page where the set reads several.

**Measured cost.** Five missing rows cost seven searches in the review's probe; on a long tracklist about twice the provider calls of a run with no recorded set. Not driven against a live rate limit.

**Closes when:** the set's search answer is handed to the offer, or the offer reads pages as the set does and the two share one answer. Ledger only.
