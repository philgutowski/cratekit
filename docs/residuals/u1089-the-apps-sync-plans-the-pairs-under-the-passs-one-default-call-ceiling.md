---
title: The app's Sync plans the paired playlists under the pass's one default call ceiling, so a large set of pairs may go unplanned on every Sync
found: at the review of the U1089 branch, #1427, 2026-12-09.
issue: no
---

**The mechanism.** `crate sync land --pairs` dispatches `sync pair` inside
the pass's own command scope (a nested scope yields the outer one), and the
menu bar app's Sync gives no `--calls`, so the pass and the pair plan share
`[provider] calls_per_command` (500 by default). A pass that spends its
ceiling on its own steps, or a plan of many pairs, parks the pair step: the
pass ends as it would, with a `warn` row and `summary.pairs.state`
`not-planned`, and nothing is planned for the pairs.

**Measured cost.** Not driven. The cutover record (A88, 2026-11-07) counted
773 calls for a quiet plan of 183 pairs, above the default ceiling; Phillip's
configured ceiling and pair count today are unmeasured here. The night pass
is held to its own line the same way. The report is honest (the row names the
stop), so the cost is a pair sync that waits for an attended `crate sync
pair`, never a false report or a write.

**Closes when:** the pass gives the pair step a ceiling of its own sized to
the pairs (as `pair_calls` already estimates), or the app passes one, and a
pass over a few hundred pairs is shown to plan them.
