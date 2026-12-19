---
title: A batch playlist redate renames is removed and made again on the account by the next mirror
found: at the build of #1637, U1162, 2026-12-19.
issue: no
---

**The mechanism.** `organize/account_mirror.py` ties INBOX and its batches to the account by title (U1160), so the first mirror after `crate playlist redate` renames a date first batch removes the account playlist of the old title and creates one of the new, and `organize/mirror_edits.py` skips, with its reason, an edit Phillip made on the account under the old title. The brief accepts this for U1162 and names U1160 (#1632) as where it may become a rename.

**Measured cost.** Not driven here, by the brief's scope: the account playlist's identity and any edit made on it are lost once per renamed batch; its tracks come back from rekordbox at the same run.

**Closes when:** the mirror follows a rename of an INBOX batch by its playlist id rather than its title. Ledger only.
