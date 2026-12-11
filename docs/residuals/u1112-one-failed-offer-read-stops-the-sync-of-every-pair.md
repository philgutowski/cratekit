---
title: One failed catalogue offer read stops a sync of every pair, where a person's removal needed no read before U1112
found: at the review of #1490, U1112, 2026-12-11, round one.
issue: no
---

**The mechanism.** `sync/pair_plan._service_edits` calls
`RemoteAccount.track_offered` for each release gone from a pair, and a read
that fails raises the provider's refusal, which `PER_PAIR_REASONS` does not
take per pair, so the whole command stops.

**Measured cost.** Driven by the review: `track_offered` raising
`unavailable-transient` in a sync of two pairs exits 41 and neither pair
syncs. It writes nothing, the conservative way, and match lookups already
stop a sync the same way; the cost is a sync blocked until the provider
answers.

**Closes when:** a failed offer read holds only its own pair, named and left
for the next sync. Ledger only.
