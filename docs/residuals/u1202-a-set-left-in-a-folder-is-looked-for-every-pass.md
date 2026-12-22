---
title: A set playlist a person keeps in their own folder costs a listing of every account folder on each pass
found: at the review of #1734, U1202, 2026-12-22.
issue: no
---

**The mechanism.** A set whose tracks the library holds is looked for in the
account's folders before it is filed, so one a person put in a folder of
their own is left there. It is never marked, so every pass proves it again and
walks the folders again. The filing step makes the same walk in the same area
of its own accord, and the two do not share it.

**Measured cost.** On a fake account of 41 root folders, 40 folder listings a
pass while one such set stands, and as many again for the nested folders.
Several such sets cost one walk between them.

**Closes when:** the set step and the filing read one walk, or a set left in a
person's folder is remembered as theirs. Ledger only.
