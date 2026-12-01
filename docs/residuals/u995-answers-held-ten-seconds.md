---
title: The phone holds each answer ten seconds before sending it, and its undo reaches only an answer not yet sent
found: at the build of #1159, U995, 2026-12-01.
issue: no
---

**The mechanism.** The card asks for an undo of an answer not yet sent and
says nothing of when an answer is sent. `outbox.js` holds each answer
`HOLD_MS`, ten seconds, then sends it with every other due one, so the undo
has a window; once sent, the history shows the Mac's state and offers no
undo, and no `undo` kind is ever sent, though the engine reads one.
Conservative call, taken because decision 3 says undo exists on the phone
until it syncs.

**Measured cost.** A person who changes their mind more than ten seconds
later cannot take the answer back from the phone; a dislike sent is applied
at the next sync. Not driven against a real applier, which is not built.

**Closes when:** Phillip says how long the window is, or whether a sent but
unapplied answer is undone by sending the `undo` kind. Ledger only.
