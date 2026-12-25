---
title: A sync finishing a stopped sync pair that adds a track to Tidal and moves it, planned from an old list, leaves an order nobody made on Tidal, which the next sync brings into rekordbox
found: at the review of R-3086, #1904, 2026-12-25.
issue: yes
---

**The mechanism.** Where the new track is not wanted last, the write sends moves beside the add, planned from the list the plan read. Over an old one they put the tracks they name where they should go and leave the rest in the order Tidal really holds. The write keeps the order it meant to leave, so what Tidal then stands in is none known, and two readings make it a person's.

**Measured cost.** Driven on fakes through `sync pair`, the same before R-3086 and after, Tidal's list set by hand to what the one move does to it. Finished as 4, 3, 2, 1; rekordbox put to 5, 2, 1, 3, 4 with 5 new, served 2, 1, 3, 4 throughout: both sides end 5, 4, 3, 2, 1. After a second stop, 5, 4, 2, 1, 3. No track is lost. It needs the old list at every reading of that sync, the one after its moves among them.

**Closes when:** an order such moves can have made of the one last kept for Tidal is not read as a person's; driven through `sync pair`. An issue: an order nobody made goes into rekordbox and the pair is said synced.
