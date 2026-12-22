---
title: Discogs' second question reads one act named with a spaced "&" or a comma as several artists, and a title's "Ft" for feet as a credit
found: at the review of #1700, U1197, 2026-12-22.
issue: no
---

**The mechanism.** After a miss `titles.first_credited` splits a credit at a spaced "&" or a comma, and nothing in the text tells the duo "Salt & Harbor", or "Marlow, The Potter", from two artists. The second question asks "Salt", and a release by an artist called exactly "Salt" that carries the same title passes the shared matcher and the whole name guard. In the same way `titles.without_feature_credit` reads the "Ft" of "Ten Ft Tall" as a feature credit, as the shared matcher does, and asks "Ten".

**Measured cost.** Driven with fakes through `tag folder`: the file takes the other recording's genre, where it stayed untagged before U1197. Whether Discogs holds such a release for a real file was not measured, since no container calls it. The file's record says `question: second` and what was asked, so a pass can be read for it.

**Closes when:** a pass's matches with `question` `second` are read at a sitting and either none is wrong this way, or the acts it names are guarded. Ledger only, since the producer is unmeasured.
