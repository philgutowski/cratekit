---
title: A track taken off Tidal comes back once where a row was put in for another of its recording before that, and the only sync between read a short Tidal list and had nothing to write
found: at the review of R-3354, #2089, 2026-12-30.
issue: no
---

**The mechanism.** A sync with nothing to write records nothing, and one over a short list moves no snapshot. So what is on record is what a row put in for another and the track taken off with no sync between leaves, which `pair_plan._another_put_in` reads as the person's addition, since Tidal gives no moment of a removal.

**Measured cost.** Driven on fakes through `sync pair`: a pair synced as 1, 2, 3, 4; 9, of 3's recording, put in for 3; a sync while Tidal's count was one above its list; the count right again; `t3` taken off Tidal. The next sync puts `t3` back there, where before R-3354 it took 9 out. Row 3 itself taken out and put in again ends so already, before R-3354 too. Taken off once more, it stays off. How often Tidal counts one more than it lists is not measured.

**Closes when:** a sync keeps which rows it saw beside their tracks though it writes nothing else. Ledger only: it needs a short list at the one sync between, and undoes a removal once with no track or file lost.
