---
title: A held pair read whose track the service relinked is trusted until a write refuses it
found: at the review of #1593, U1144, 2026-12-18.
issue: no
---

**The mechanism.** A held read in `sync_removed_reads.json` is taken while the account lists the playlist with the count and last updated stamp it was read under (`sync/pair_held.py::PairReads.take`). The service relinks a track to a new release without moving either, so the plan is made from the old read, and only the check before the write, which reads every list afresh, finds it. U1144 lets that read go on the refusal, so the next plan is right; it does not find the swap before the gates, and the plan does not say which pairs it could not vouch for. Nothing the listing serves tells a relink apart at no read.

**Measured cost.** One refused write per pass in which a held list was relinked since its read: in sitting 133, a check of 852 calls and a second plan of about 100, against the hour's line of 3,375. Driven by `tests/test_sync_pair_let_go.py`, which refuses once and then writes.

**Closes when:** a signal of a relink at no read is found on the provider's listing, or a sampled reread before the gates is measured worth its calls at an attended pass. Ledger only.
