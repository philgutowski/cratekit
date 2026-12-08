---
title: The menu bar app cannot tell which paired phone a Tailscale device is, so it names every iPhone or iPad offline
found: at the build of #1397, U1079, 2026-12-08.
issue: no
---

**The mechanism.** The swipe service listens on loopback behind `tailscale
serve` and records nothing of the tailnet about a phone: a paired phone has an
id, a label and its last sync, never a tailnet address or device name. So
`PhoneReach` (`app/Sources/CrateEngine/Tailscale.swift`) cannot match a phone
away over a day to the Tailscale peer that is offline. It names every iOS peer
Tailscale shows offline, as the brief's fallback asks, and guesses none. Whether
`tailscale serve` forwards the client's tailnet address to the service (an
`X-Forwarded-For` header, or Tailscale's own identity headers) could not be
checked in a container with no Tailscale.

**Measured cost.** Not driven live. With one phone and one iPhone on the
tailnet the sentence names the right device. With an iPad or a second phone
offline as well, the person reads every offline device's name and the one
step, which still brings the right phone back, at the cost of a longer
sentence.

**Closes when:** a live sitting reads what `tailscale serve` forwards to the
service, and if it carries the client's address, the service records it at
each sync, `crate swipe phones` lists it and the menu matches by it. Ledger
only: the fallback is truthful and the brief allows it.
