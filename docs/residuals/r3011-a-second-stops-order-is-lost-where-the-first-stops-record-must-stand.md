---
title: A row put among a pair's tracks between two stopped syncs goes last when its add landed and raised and the first stop's record has to stand
found: both rounds of the review of R-3011, #1828, 2026-12-23.
issue: yes
---

**The mechanism.** A plan reads one stopped write of a pair. Two kinds of earlier one are
never hidden by a later run's record, so the order that run owes beside a failed add is not
read: one whose moves were sent, since only it says how far they got (R-1394,
`pair_stopped.stopped_writes`), and one that committed rekordbox where the later run skipped
it, since only it says what it put there (`pair_write._said_by_the_stopped`).

**Measured cost.** Driven on fakes through `sync pair`, the same before R-3011. Order 1, 3, 2
owed at a first stop, then 4 put second and the second sync, rekordbox skipped at its gate,
stopped at an add that landed: the next sync said the pair synced and left both sides 1, 3, 2,
4. The same for a row put second over a pending order the account led. An add that did not
land keeps the order. Keeping the later record instead brings back a track a person took off,
in 4 of 4 drives. No track is lost.

**Closes when:** the two records are read together, the earlier one's moves and fold beside
the later one's order, driven through `sync pair`. An issue: the pair is said to be synced
and the order a person made is undone.
