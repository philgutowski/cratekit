---
title: A rehearsed first landing of a year approved after its owned twin is refused to the app until the next pass rehearses it again
found: at the review of #1687, U1172, 2026-12-22.
issue: no
---

**The mechanism.** A landing on the rehearsal rule is rehearsed on a copy that holds no `Custom Playlists <year>`. If the pass's owned twin is approved first and makes that folder, the landing refuses `decision-stale`. Planned again, its plan names the folder's row, which its rehearsal did not, so its verdict is `differs-in-writes` (`twins.folder.folder_id`). The app never applies that verdict (`land_cli.assert_app_may_apply`). The next rehearsal makes it equal, and the landing then writes into the one folder.

**Measured cost.** Driven in `tests/test_u1172_year_folder_once.py` with the threshold set to 0. The app's Approve is refused with a message naming the differing field and `crate run decide`, nothing is written, and no second folder is made. A landing that only adds is not on the rule and goes straight through, which is the usual first landing of a year. A DJ answering in the app waits for one more Sync.

**Closes when:** the landing's rehearsal verdict reads a year folder made since the rehearsal, holding none of the landing's twin names, as a path difference. Or Phillip decides one more pass is enough. Ledger only.
