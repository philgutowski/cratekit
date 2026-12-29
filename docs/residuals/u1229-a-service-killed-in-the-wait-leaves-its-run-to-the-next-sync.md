---
title: A swipe service killed during the minute it waits before an unattended apply starts no run when it is back, so the answers wait for the next sync
found: at the build of #2011, U1229, 2026-12-29.
issue: no
---

**The mechanism.** A batch asks for one run, which starts once the answers have
stopped for a minute, five at most. The ask is held in the process. A service
stopped with Ctrl-C runs it before it ends; one killed, restarted by launchd or
cut off with the Mac does not, and starting the service asks for no run, since
that would be a new trigger for the one write with no person at its gate.

**Measured cost.** Driven: nothing is lost and nothing applied twice. The
answers stay waiting in the store, the History says `waits for the next sync`,
and the next batch, an Approve, or the menu bar app at a rekordbox quit where
that is what they wait on, applies them once. Before U1229 the same gap was the
seconds a run took to begin.

**Closes when:** Phillip says whether a service that starts with an ask left
over may run it. Ledger only.
