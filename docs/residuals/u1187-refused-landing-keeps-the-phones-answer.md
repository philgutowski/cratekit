---
title: A landing a phone's Approve answered and the landing then refused keeps the phone's apply on its run and reads as no landing waiting
found: at the review of #1676, U1187, 2026-12-22.
issue: no
---

**The mechanism.** A phone's Approve of a landing (U1187) runs the menu bar app's own command, `crate run decide RUN intake.land.native apply --actor PHONE --expect-digest DIGEST --continue`. When the continued landing refuses after the answer is recorded, as a plan that moved (`decision-stale`) or a rehearsal verdict the app may not apply (`rehearsal-verdict-refused`), the run keeps the phone's `apply` and the acknowledgment the phone minted. After a verdict refusal `gates.waiting` reads the gate as answered, so the phone's Approvals card says no landing waits for a landing that never landed. Nothing is moved or written to the library in either case.

**Measured cost.** Driven at the review on the disposable native library: the phone is told the Mac's refusal in its card, then shows nothing; the landing lands once a person rehearses and answers it at the Mac (`run decide ... --actor session --continue`). The app's own Approve through `run decide` leaves the identical state (U964), so this is not new to the phone.

**Closes when:** a refused continuation clears or marks the answer it refused, for the app and the phone alike, so the gate reads as waiting again. Ledger only: no data is lost and the refusal is said.
