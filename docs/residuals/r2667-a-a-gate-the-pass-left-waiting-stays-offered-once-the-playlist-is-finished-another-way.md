---
title: A mark or twin gate the pass left waiting stays offered once the playlist is finished another way
found: at the review of #1514, R-2667, 2026-12-12.
issue: yes
---

**The mechanism.** `crate sync land --pairs` dispatches `sync mark --job` and `sync twins --job` for an owned whole playlist and leaves each run at its gate (`cli/sync_owned_step.py`). A row already marked or paired is never dispatched again, so a run left waiting is never planned again in place. When the playlist is marked by a later landing's `sync mark --pass`, or its twin made by hand with `crate sync twins --job` in a new run (GUIDE and the crate-sync skill name that command), the old run keeps its offer and its open gate: `twins_cli.sync_twins` and `mark_cli.sync_mark` do not withdraw an offer when a run that showed its gate plans to nothing, as `sync pair` does (`pair_cli.py`, U1089).

**Measured cost.** Driven in the review through `plan_owned`: the twin made by hand in a new run, the pass's run still listed by `crate status` with `sync.twins.approve` open, and a re-dispatch in place answering `same` while the gate stays open. The menu bar app's approval window keeps offering a twin that exists; its Approve writes nothing.

**Closes when:** both verbs withdraw the offer, screen and open gate of a run that plans to nothing, and the step re-dispatches in place a waiting unanswered run of a row now done.
