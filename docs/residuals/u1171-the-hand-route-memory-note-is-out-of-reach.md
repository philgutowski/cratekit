---
title: The hand route note in the local memory still points at the catch all batch, out of a cloud session's reach
found: at the build of #1664, U1171, 2026-12-22.
issue: no
---

**The mechanism.** The card asks that "the hand route note in memory points here". That note lives in a local session's memory on Phillip's machine, which no cloud session can read or write; GUIDE and the crate-sync skill name both forms (`intake land --jobs`, `inbox split`) and were corrected in the same pull request.

**Measured cost.** Not driven. A local session reading the old note may land hand taken playlists as one batch until it is corrected, which `inbox split` then puts right.

**Closes when:** a local session points the note at GUIDE's two U1171 paragraphs. Ledger only.
