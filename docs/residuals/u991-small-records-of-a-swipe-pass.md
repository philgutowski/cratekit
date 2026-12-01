---
title: A swipe pass names sync removed as the deletion pass's first position, and records an empty version for a row with no names
found: at review round one of #1155, U991, 2026-12-01.
issue: no
---

**The mechanism.** The shared commit (`sync/removed.py: commit_removal`) gives the deletion pass its first position with the actor `sync-removed` whatever verb removed the row. And a row with no artist and no title is removed, its file stays with no tombstone (no version can be composed), and the record of the version to come off the account carries empty names.

**Measured cost.** The actor is read off the watermark, nothing acts on it. The empty record was driven by SQL only; no verb that makes such a row was driven.

**Closes when:** the shared commit takes the actor from its caller, and the account record is written only for a row with a composed version. Ledger only.
