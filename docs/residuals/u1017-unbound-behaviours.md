---
title: Several behaviours of crate audit titles and crate audit vocals are bound by no test
found: at review rounds one and two of #1219, U1017, 2026-12-01.
issue: no
---

**The mechanism.** Round one's mutations of the new code left survivors in `tests/test_crate_audit.py`: the soft delete filter in `vocals/audit.py`, the `no_op` outcome of `audit vocals`, the `untagged-vocal` and `tagged-under-cut` wording, the kinds' listing order past the first two, the tag in the `tag-differs` detail, and `rekordbox.closed` among `audit.titles`' doctor checks. The fix round bound the unreadable file, the title soft delete filter and `no_op`, the negative limit, the fitted cut, the track name in the detail and the order within a kind. Round two's 22 mutations of the fix left eleven more: an `unchecked` row or a hand answered row with an unreadable file, the artist half of a listed line (no test row has an artist), the content id fallback of the name, the counts line's text, the `tag-unread` and vocal `file-unreadable` wording, the listing order of `tag-unread` and of the vocal kinds, and the old adopt claim in the `no-head` detail. `test_a_title_is_sorted_by_adopt_s_own_agreement` never calls adopt, though the reviewer drove 207,900 heads through both with no disagreement.

**Measured cost.** None today: each behaviour is right at the merge, driven.

**Closes when:** a later unit touching these verbs binds each. Ledger only.
