---
title: The glance reads whether answers apply on their own from the setting, the phone from the running service
found: at the review of #1204, U1009, 2026-12-01.
issue: no
---

**The mechanism.** `swipe/status.py`'s `facts` takes `on`, whether a phone's
sync applies on its own. `crate status`'s glance passes `swipe.auto_apply` as
the configuration reads it now; `crate swipe serve` passes whether it built a
runner, which it does once, when it starts. A setting turned on while the
service runs reads `none` in the glance and `needs_person` on the phone, and
nothing applies the answers until the service is restarted. Turned off, both
read `needs_person`, since U994's run keeps an `off` outcome.

**Measured cost.** Driven by the review as a unit probe only. No menu bar
app reads the glance yet (U1011 is on hold), so nobody sees the glance's
word today.

**Closes when:** the service records whether its runner is live where the
glance can read it, or reads the setting before each run decides, so both
read one fact. Ledger only.
