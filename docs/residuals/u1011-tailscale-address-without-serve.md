---
title: crate swipe serve --installed shows the Mac's Tailscale address without checking that tailscale serve fronts the swipe port
found: at the review of #1206, U1011, 2026-12-01.
issue: no
---

**The mechanism.** `tailscale_address` reads `BackendState` and the MagicDNS name from `tailscale status --json`, and the check row reads `ok` and the menu says "Phones reach it at" whenever the tailnet runs and the name exists. Nothing reads `tailscale serve status`, so a front that was reset, or points at another port, is not seen.

**Measured cost.** Driven on the Python seam in the review: a running tailnet with a name and no serve configured gives an `ok` row. A person told the phone can reach the Mac when it cannot would look elsewhere first; the swipe row's own answering line is still true. The card asked for the address only.

**Closes when:** `--installed` reads `tailscale serve status --json` and says whether the HTTPS front proxies the service's port, with the menu line worded on it. Ledger only.
