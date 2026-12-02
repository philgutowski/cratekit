---
title: Sift's unsaved warning counts a removal as an answer
found: at the build of #1304, U1042, 2026-12-02.
issue: no
---

**The mechanism.** The deck's stop line, `Answers cannot be saved on this phone: N answers unsaved.`, counts an undo, Remove or replacement that neither store took as one unsaved answer, since a start would bring that answer back. The words say answer for both; the conservative call was one line and one count rather than a second sentence for removals.

**Measured cost.** Words only: the count is right, and the deck stops either way.

**Closes when:** the line names removals apart, if Phillip finds the single count unclear. Ledger only.
