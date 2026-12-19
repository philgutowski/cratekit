---
title: A whole account mirror plan still passes one command's ceiling at the default, and a night pass's line still holds the whole pass to one ceiling
found: at the build of R-2813 (#1639), 2026-12-19.
issue: yes
---

**The mechanism.** R-2813 gave the account mirror a sync pass plans last a call
ceiling scope of its own beside the pass's (`provider_gate.own_scope`), at the
pass's ceiling value, so the pass's download no longer eats the mirror's
allowance. It changed no configured number. A whole mirror plan has cost about
677 to 805 calls at past sittings (`docs/cutover.md`), more than one command's
ceiling of 500 (`[provider] calls_per_command`), so at the default a pass whose
mirror has much to plan still ends its mirror row with a warning that its own
call ceiling stopped it. Under `sync night`, `provider_gate.night` holds the
night's line at open to the lower of what is left of `[provider] night_calls`
and one command's ceiling, so the whole night pass, mirror included, still
has at most 500 calls, and the mirror there has what the pass left of that line.

**Measured cost.** Driven on fakes with a real gate on a fake clock
(`tests/test_sync_land_mirror_ceiling.py`): a mirror plan of 700 calls stops at
500 under its own ceiling, a warn row naming that ceiling; under a night's line
of 600 a pass that spent 450 leaves the mirror 50. Not driven on the live
account. A person pays a mirror that is planned only by hand (`crate --calls
1500 organize --only mirror --if-writes`, as the crate-sync skill says) on a
pass with much to mirror: the goal of #1639, no step to remember, is met only
when the plan fits one ceiling. The review of R-2813 drove the cost it adds:
a default pass that spent 450 and whose mirror plan needs 700 now spends 950
calls and leaves the mirror unplanned, where before R-2813 it spent 500, and
the next pass at the same ceiling spends its 500 again, since a stopped plan
keeps nothing. So each such pass takes up to a further 500 calls of the hour's
read line (1,125 of 1,500 at the default reserve share) for no plan; two
syncs in an hour can reach the line. One remedy beside the options below:
skip the mirror's plan when the last one stopped at the same ceiling.

**Closes when:** Phillip picks the number, since each way changes a configured
number or adds one: (a) a `[provider] mirror_calls` key, say 1000, the
mirror's own ceiling, held under the hour's line (recommended: it widens the
mirror alone); (b) raise `[provider] calls_per_command` for every command;
(c) let the pass raise the mirror's ceiling by `organize`'s own estimate of
its plan, held under the hour's line; and for `sync night`, whether the
night's line keeps its one ceiling cap or the mirror's line joins it. It
earns an issue under the board bar's (c): a workflow the card asked to finish
with no step to remember still needs one.
