---
title: intake missing --list finds a set made under export set --name only when told --set
found: at the review of #1653, U1166, 2026-12-21.
issue: no
---

**The mechanism.** The ledger records a set by its playlist name, not by the tracklist it was made from, so `intake missing --list` looks the set up by the tracklist's own name, as `export set` names it by default. A set made with `--name` is found only when the same name is given as `--set`; without it the tracklist reads as having no recorded set and every row is offered as before.

**Measured cost.** Not driven live. The safe half holds: an unknown `--set` is refused, and no recorded set means no account call and the old behaviour.

**Closes when:** the ledger records a set's tracklist, or a run of `export set` is found by its list. Ledger only.
