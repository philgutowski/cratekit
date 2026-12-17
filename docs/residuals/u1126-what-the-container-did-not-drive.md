---
title: U1126's Peak answer was not driven from a real phone, through restore from a backup, or in the Mac app's gate summary
found: at the build of #1543, U1126, 2026-12-17.
issue: no
---

**The mechanism.** Three paths were not run in the cloud container. (1) Peak answered from a real phone and applied with `crate swipe apply` on the live library, read in rekordbox. (2) `restore --from-backup` over a `swipe apply` session that set or took off a Peak mark; `crate restore run` of one was driven by the reviewer and puts the memberships and each mark back. (3) The Mac app's gate summary (`app/Sources/CrateEngine/GateSummary.swift`) reading a Peak row, which by its text says "peak energy, moves from ... to ...", read and not compiled here.

**Measured cost.** Not driven, each of the three. The first is the card's own verification, owed at an attended sitting.

**Closes when:** an attended sitting answers Peak on two tracks from the phone, runs `crate swipe apply`, and reads both in their genre's Peak playlist and out of High; the other two are driven in a test or on a copy. Ledger only.
