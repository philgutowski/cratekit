---
title: The app's backup check before Approve runs when the gate screen opens, not again at the tap
found: at the review of #1692, U1177, 2026-12-22.
issue: no
---

**The mechanism.** `GateSession.shown` runs `crate session ack --as app` once,
when it reads a writing gate's screen, and holds Approve over a check that did
not mint; `answer` does not run it again. Since that check mints a fresh
acknowledgment when none is valid, R-2645's case, an acknowledgment expired
before the window opened, now shows Approve over a record minted at the open.
A window left open past twelve hours, or past the moment a backup turns five
days, still offers Approve, and the write then refuses
`backup-acknowledgment-backup-too-old` or `backup-acknowledgment-missing` with
its remedy.

**Measured cost.** Not driven, no Swift toolchain in the container: one refused
answer, with the remedy, nothing written.

**Closes when:** the answer's task runs the check before it sends `run decide`
and shows the held screen instead when it does not mint, the call not counted
as sent. Ledger only.
