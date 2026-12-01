---
title: An installed swipe login item is reported ok while its service cannot start, and the probe accepts any page on the port
found: at the review of #1203, U1008, 2026-12-01.
issue: no
---

**The mechanism.** `crate swipe serve --install` proves only that launchd loaded the agent, not that `crate swipe serve` starts under it: with no configuration file, or with the port already held by another process, the agent exits with `config-unusable` or `swipe-serve-unavailable` and launchd starts it again about every ten seconds, appending each refusal to `schedule/swipe-serve.log`. `--installed` then reads loaded, and its probe (`cli/swipe_login.py: probe`) reads any 200 on `GET /` as the swipe service answering, so a foreign server on the port shows every row ok.

**Measured cost.** Driven by the round one reviewer on fakes: 247 and 332 bytes a start, about 2.9 MB a day at launchd's documented throttle (the rate not measured). The likely producer, a terminal `crate swipe serve` left open at install, ends well when it closes. A plain `http.server` stood in for the foreign server.

**Closes when:** install loads the configuration and checks the port before bootstrap, reads the probe again shortly after it, and the probe asks a route only the swipe service answers. Ledger only: the status says loaded truly, and the log is the place a person reads why.
