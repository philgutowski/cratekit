---
title: A refusal kept over a stopped pass is shown by the menu bar as the reason that pass stopped
found: at the review of #1361, U1069, 2026-12-03.
issue: no
---

**The mechanism.** `_refused` keeps an owed record whole and puts the refused firing's words in front of its line. The record's `outcome` stays `stopped`, so `MenuSummary.nightAction` titles it `Night pass stopped:` with the first clause's cause, which is now the refusal's. A pass stopped on the night's budget, then refused offline, reads `Night pass stopped: no internet at 03:00, no calls`.

**Measured cost.** Driven in a scratch test at the review: the record's line and outcome as above; the Swift app was not run. The pass still continues at the next firing, and `--last` and doctor say both the refusal and `still owed`. The shape predates U1069 for every refusal kept over an owed record (U982); U1069 adds one instance.

**Closes when:** the menu reads `firing.outcome` for the verb when the top outcome is owed, or the line keeps the owed pass's cause first. Ledger only: the words are true of the latest firing and nothing is lost.
