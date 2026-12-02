---
title: Two Sift tabs open at once both send an automatic Approve for one digest, and the applied tab's Stats then says it was not approved
found: at the review of #1328, U1053, 2026-12-02.
issue: no
---

**The mechanism.** The last automatic Approve is kept in local storage, but two pages of the app open at once each send their own at the same status read. The Mac applies one and refuses the other with nothing waits, and the shared outcome key, written last by the refused one, makes both tabs' Approvals note read `Not approved: nothing waits to be applied now` beside a status line that says Applied.

**Measured cost.** Driven by the round two review with two pages in one browser context and the Mac's duplicate reply emulated: nothing written twice, one misleading outcome line. The producer is two Safari tabs sharing storage; the Home Screen app has storage of its own.

**Closes when:** the outcome of a duplicate refused because the plan was already applied is not kept over an applied one, or the app holds one tab at a time. Ledger only.
