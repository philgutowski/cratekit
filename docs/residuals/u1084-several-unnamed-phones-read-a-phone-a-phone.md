---
title: Several phones Tailscale names only by localhost read "A phone, a phone and a phone are off Tailscale"
found: at the review of #1415, U1084, 2026-12-08.
issue: no
---

**The mechanism.** `TailscaleStatus.name` says a peer with no MagicDNS label and a host name of `localhost` as `a phone`, and `PhoneReach.sentences` lists every offline iOS peer by name, so two or more such peers repeat the words.

**Measured cost.** Driven on hand made status fixtures with three iOS peers offline and no `DNSName`, an empty one or a null one: the sentence reads `A phone, a phone and a phone are off Tailscale`. Awkward, not false. Whether Tailscale ever reports an iOS peer with no `DNSName` was not measured; the sitting 122 read had one.

**Closes when:** the list counts repeated unnamed phones (`2 phones`), or a status read at a sitting shows every iOS peer carries a `DNSName`. Ledger only.
