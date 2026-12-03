---
title: A missing keep folder reads on the phone as the plan refused, without naming the folder
found: at the build of #1344, U1059, 2026-12-03.
issue: no
---

**The mechanism.** `swipe.auto_apply.classify` has no entry for `keep-folder-unresolved`, so an unattended pass that a missing or doubled keep folder refused shows the waiting answers as "waits: the plan refused, so nothing was written". The refusal's own message names the folder and the fix; the phone's line does not.

**Measured cost.** Read from the code, not driven on a phone. Nothing is written either way; the person learns which folder only by running `crate swipe plan`.

**Closes when:** the classifier gives the reason its own line naming the folder. Ledger only.
