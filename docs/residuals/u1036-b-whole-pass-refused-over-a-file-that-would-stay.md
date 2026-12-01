---
title: The Trash check refuses a whole swipe pass over a file the deletion pass would have left in place
found: at the review of #1280, U1036, 2026-12-01.
issue: no
---

**The mechanism.** The check asks the Trash of every leaving row's file on disk, not only those the deletion pass's categoriser would call deletable, so a row whose size the pass cannot prove, plus an unreachable Trash, refuses the pass, favourites included, though nothing would move.

**Measured cost.** Driven at the round one review (a NULL FileSize): a pass blocked with a fix named, nothing lost. Conservative by design; GUIDE says the check is over every file on disk.

**Closes when:** the check reads the categoriser's verdict, or this is kept as the conservative call.
