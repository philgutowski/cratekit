---
title: The unattended run's rehearsal redirects the process environment while the service's routes keep answering
found: at the review of #1158, U994, 2026-12-01.
issue: no
---

**The mechanism.** `crate swipe serve` now dispatches `swipe apply` in its own
process, on the runner's thread. The rehearsal (`intake/rehearsal.py`,
`redirected`) sets the configuration and state directories in `os.environ` and
resets the configuration cache for the whole process, while the HTTP threads
keep answering phones.

**Measured cost.** None found: the routes read the clip folder, the answers
store and the taxonomy from paths fixed when the service started. Not driven
with a request landing inside a rehearsal.

**Closes when:** the run is dispatched in a child process, or the routes pause
while a run rehearses, or a test lands a request inside a rehearsal and reads
the right store. Ledger only.
