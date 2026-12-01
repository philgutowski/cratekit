---
title: A re-pair that mints a new phone id would park every answer sent before it and not yet read back
found: at the review of #1159, U995, 2026-12-01.
issue: no
---

**The mechanism.** The contract asks the service to refuse a batch whose
answers name a phone other than the token's. The phone stamps an answer's
phone when it first sends it and keeps that stamp on a resend, so the id is
stable. After a 401 and a re-pair that gives the phone a new id, an answer
sent under the old id and not yet read back would be refused, and the phone
parks an answer refused alone.

**Measured cost.** Argued, not driven: neither the service nor its re-pair
exists. The answers would show in History as refused, with Remove.

**Closes when:** U993 says whether a re-pair keeps a phone's id, or accepts
an answer under an id it issued earlier to the same phone. Ledger only.
