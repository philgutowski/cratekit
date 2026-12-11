---
title: U1114's kept copy guards are not each killed by a test, and no sync land test continues a pass over a kept copy
found: at the review of #1507, U1114, 2026-12-11.
issue: no
---

**The mechanism.** The reviewer's mutation of the first round's guards in `_earlier_copy_kept` and `_download_queued_over` (the manifest check, the document header comparison, the empty list check, the job's handler key, library and list path) and `written_file`'s own suffix exclusion left eight rows alive. The fix round added tests for the manifest naming the copy, a row the reader refuses, and the settled items rule, but no test drives `sync land --pass-run` itself over a kept copy; the live continuation at sitting 128 is that proof.

**Measured cost.** Maintainer facing: a later change could loosen one of these guards with the suite green. Not driven past the reviewer's table.

**Closes when:** a mutation table over the guards reads every row killed, with a sync land continuation test among them. Ledger only.
