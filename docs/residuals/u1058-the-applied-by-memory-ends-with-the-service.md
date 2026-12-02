---
title: Which phone applied a digest is remembered only while the swipe service runs, and only for a full apply
found: at the build of #1342, U1058, 2026-12-02.
issue: no
---

**The mechanism.** `service.App` keeps each digest a phone's Approve applied in memory (`_applied`), so after a restart of `crate swipe serve`, or after an Approve that ended partly applied, a second phone's Approve of that digest gets the plain stale or nothing waits refusal with no `applied_by`, which the phone says as Not approved.

**Measured cost.** Not driven: it needs a service restart, or a partly applied run, between two phones' Approves of one digest. Nothing is written twice either way; only the second phone's line is the older wording.

**Closes when:** the store records the digest beside each applied run (a schema change), or Phillip says the in memory record is enough. Ledger only.
