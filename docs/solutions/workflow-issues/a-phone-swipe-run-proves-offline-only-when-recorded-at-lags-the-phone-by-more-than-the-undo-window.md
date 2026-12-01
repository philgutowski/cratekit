---
title: "A phone swipe run proves offline only when the Mac recorded its answers well after the phone gave them, and the Home Screen app pairs apart from Safari"
date: 2026-12-01
category: workflow-issues
module: "src/cratekit/swipe/service.py, src/cratekit/swipe/store.py, src/cratekit/swipe/web/pack.js"
problem_type: workflow_issue
component: development_workflow
severity: medium
root_cause: environment_constraint
resolution_type: workflow_improvement
tags: [swipe, phone, offline, airplane-mode, pairing, tailscale, attended]
applies_when:
  - "An attended sitting checks the swipe app offline on a real iPhone (U997)"
  - "The phone app reads nothing left here, or asks for a pairing code again"
---

# What happened

At sitting 113 (U997) Phillip answered 64 times on 31 tracks with airplane
mode on, and every answer reached the Mac. The run looked offline and was
not: in the answer store every row's `recorded_at` was its `phone_time` plus
ten seconds, the app's undo window, one by one through the run. An answer
given offline is recorded in a batch when the phone reconnects, so its
`recorded_at` lags its `phone_time` by minutes and many share one second.
iOS leaves Wi-Fi on under airplane mode when Wi-Fi was on before, and
Tailscale rode the Wi-Fi.

Two more traps from the same sitting:

- **The Home Screen app pairs apart from Safari.** On an iPhone a web app
  added to the Home Screen keeps its own storage, so the token Safari got at
  pairing is not there, and the app asks for a code again. Pair inside the
  Home Screen app, and revoke the Safari pairing with
  `crate swipe phones --revoke`.
- **A source switch strands what was dealt.** The deal deals only rows with
  a clip, so the first deal under Whole library took every row that had one.
  Switching to the playlist those came from read "nothing left here": the
  phone let them go, and the Mac holds a dealt, unanswered row back from that
  phone for fourteen days. U1027 (#1247) is the fix; until it lands, cut
  clips for a second playlist rather than switching back.

# How to apply

- Read the offline claim off the store, never off the phone: open the answer
  store read only and compare `recorded_at` with `phone_time`. A lag of the
  undo window on every row means online.
- Tell the person to check the Wi-Fi icon is grey in Control Center, not only
  that airplane mode is on.
- Pick the source on the phone before its first deal, or cut clips only for
  the playlist the run uses.
- Tailscale's Mac app installs from its notarized zip into Applications with
  no administrator password (the package and the Homebrew cask ask for one);
  its command line is the binary inside the app.
