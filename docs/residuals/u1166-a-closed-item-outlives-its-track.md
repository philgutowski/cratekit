---
title: An item intake missing closed with a set's track stays accepted after a person takes that track off the playlist
found: at the review of #1653, U1166, 2026-12-21.
issue: no
---

**The mechanism.** `set_left_out.close` answers a skipped row's open review item accepted with the track the set holds, as the card asks. If a person later takes that track off the set playlist, the next `intake missing --list` no longer skips the row, reads the acceptance as any answer, and lists the track for download as "accepted in review", while `export set` reports it as taken off and not put back. No person chose it.

**Measured cost.** Driven by the review on fakes: one track listed for download that the person had removed from the set. A row with no item gets the same listing today, so the cost is the wording and the download of a removed track, not a new kind of write.

**Closes when:** a machine closed item is cleared or held when its track leaves the playlist, or the listing names it as the set's answer rather than a person's. Ledger only.
