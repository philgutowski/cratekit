---
title: A pack at the margin makes room for a source only until it holds the size, or 100 for As many as fit
found: at the review of #1313, U1047, 2026-12-02.
issue: no
---

**The mechanism.** Round one found a pack at the margin dealt nothing for another source. The fix lets a deal at the margin make room, as a full pack does (U1045), while the chosen source holds fewer than the size, or 100 for As many as fit, which has no size of its own. A conservative bound so the pack does not churn its whole content for a source.

**Measured cost.** A playlist chosen on a pack filled to the margin by As many as fit holds up to 100 of its tracks, not as many as the room would hold were the rest let go. Driven by `margin_makes_room`.

**Closes when:** a later card asks for a larger bound. Ledger only.
