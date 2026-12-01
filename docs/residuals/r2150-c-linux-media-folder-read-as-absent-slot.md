---
title: On Linux a new folder under an ordinary folder in /media is refused as a drive that is away
found: at the review of #1133, R-2150, 2026-12-01.
issue: no
---

**The mechanism.** U982's absent slot rule, which `config.mkdir_mounted` now asks for every destination, reads Linux's two rows (`/media` at depths one and two). A destination under `/media/nas`, an ordinary folder there, whose deeper slot is absent, refuses with `library-volume-not-mounted`.

**Measured cost.** Driven through the real dispatcher with the two rows pointed at a temporary folder: `skills install` into `nas/agent/skills` exits 22 on the branch and 0 on the base. The real `/media` was not driven. macOS has one depth and does not meet it, and Cratekit's user is on macOS.

**Closes when:** a slot at depth two is asked only when depth one holds a volume or is absent, with a test over the two row table. Ledger only.
