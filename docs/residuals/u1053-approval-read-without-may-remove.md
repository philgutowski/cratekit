---
title: Sift reads an approval reply without may_remove as never removes, holding back the Approve for any plan that deletes
found: at the review of #1328, U1053, 2026-12-02.
issue: no
---

**The mechanism.** `neverRemoves` in `src/cratekit/swipe/web/app.js` treats a plan that deletes as not approvable unless the approval read says `may_remove: true`, so a reply without the field offers no Approve and sends none for such a plan.

**Measured cost.** None reachable: the service always sends the field (U1053) and the phone's shell is served by the same Mac, so an older Mac never answers a newer shell. Driven by the review with a stood in reply; no producer driven.

**Closes when:** a Mac and a shell of different versions can meet, at which point the phone should say the Mac must be updated. Ledger only.
