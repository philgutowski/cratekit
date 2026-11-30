---
title: crate analyze check calls every absent vocal reading a row analysed with Vocal off, a cause it cannot know once Vocal is the standard
found: at the review of #1100, U972, 2026-11-30.
issue: no
---

**The mechanism.** U971's wording, outside this unit's diff:
`intake/check_cli.py` `vocal_line` says "analysed with Vocal off" for the
`absent` count, `intake/rekordbox_check.py` `read_vocal` gives the same as
its why, and `docs/GUIDE.md` and `CONCEPTS.md` say `absent` means analysed
with Vocal off. Under the standard of 2026-11-30 every run sets Vocal on, and
the visit skill's step 4 now says a row the wait counted may not yet carry
its vocal section, since whether rekordbox writes the `.2EX` section before
or after the `.DAT` is not known. A row read before the section lands would
read `absent` and be told it was analysed with Vocal off.

**Measured cost.** Not driven against rekordbox, which no cloud session
opens; review round one drove a `.2EX` with no vocal section to `absent` on
exit 0, 12 and 27, so the label shows whatever the verdict. If the wait does
end before the section lands, the sitting is told the settings were wrong.
It moves no verdict, exit status or write (U971 holds the reading apart).

**Closes when:** the attended trial card A243 (#1101) measures the order of
the `.DAT` and the `.2EX` vocal section; if the section can land after the
`.DAT`, `absent` is worded as "no vocal section", not a cause, in the check,
its why, the guide and CONCEPTS. The same sitting reads the skill's step 4
figure, roughly five seconds a track, which was measured with Vocal off
(review round two); the wait's stall rule is five quiet minutes, so no wrong
stop follows from it. Ledger only: it closes at an attended sitting.
