---
title: The Tailscale command line setting rests on Tailscale's documentation, not on a run of the Mac app's binary
found: at the review of #1295, U1039, 2026-12-02.
issue: no
---

**The mechanism.** `swipe_login.tailscale_status` runs the found `tailscale` with `TAILSCALE_BE_CLI=1`, the setting Tailscale's CLI page documents for forcing the Mac app's binary to act as its command line tool when a script would otherwise open the app. The suite proves the setting reaches the binary through a fake `Tailscale`; no run of the real binary from a process with no terminal was possible in the cloud container. Without a terminal the binary may also read its input; the seam leaves input as the caller gave it, since the suite could not tell a closed input from pytest's own.

**Measured cost.** Not driven. If the setting is not honoured by the installed Tailscale version, the swipe menu keeps reading a timeout and Tailscale's window keeps appearing, as before this unit.

**Closes when:** U969 (#1088) opens the menu bar app's menu several times with Tailscale's window watched and the swipe menu names the address. Ledger only.
