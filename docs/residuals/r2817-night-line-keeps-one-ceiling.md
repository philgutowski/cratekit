---
title: A night pass's line still holds the whole pass, mirror included, to one command's ceiling, so the night pass cannot plan a whole account mirror
found: at the build of R-2817 (#1643), 2026-12-19.
issue: yes
---

**The mechanism.** `provider_gate.night` holds a `sync night` firing to the
lower of what is left of `[provider] night_calls` (1,200) and one command's
ceiling, `[provider] calls_per_command` (500). R-2817 gave the account mirror
a ceiling of its own, `[provider] mirror_calls` (1,000), but the night's line
is asked before any ceiling, so under `sync night` the mirror still has only
what the pass left of 500. A whole mirror plan has cost about 677 to 805
calls, so the night pass never plans a whole mirror; its row now names that
the cap stopped it (`night_capped`), and the attended pass or the app's Sync
plans it. Widening the night's spend is a configured number's change the card
did not settle, so the cap was kept, decided by the standing rule to take the
conservative option.

**Measured cost.** Driven on a real gate and fake clock under
`crate sync land --pairs` inside a night line of 600 (`tests/test_sync_land_mirror_ceiling.py`):
the line is 500, capped, and the mirror stops at 50 calls after a pass that
spent 450, a warn row naming the cap. A stop by the night's line is not
recorded as a stop at the mirror's ceiling, so every firing plans the mirror
again and spends what it has left of its line on a plan that cannot finish,
as before this unit. No live night was run.

**Closes when:** Phillip decides whether the night's line lets the mirror
reach its own ceiling (for example the line as the lower of the night's
remainder and one command's ceiling plus the mirror's), or keeps the cap.
It earns an issue under the board bar's (c): an unattended night pass cannot
finish the account mirror.
