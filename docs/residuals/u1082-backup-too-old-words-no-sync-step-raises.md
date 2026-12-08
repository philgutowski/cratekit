---
title: The menu bar app's words for a sync refused on a backup too old answer a reason no sync land step raises today
found: at the review of #1408, U1082, 2026-12-08.
issue: no
---

**The mechanism.** The brief asks for plain words when a pass is refused for a backup too old, so `SyncWords.refusals` keys `backup-acknowledgment-backup-too-old`. That reason is raised only by `session_ack.record_acknowledgment`, which no `sync land` step calls; a pass with an old backup stops at the acknowledgment instead, said as waiting for your approval. `tests/test_app_sync_words.py` holds each key to a reason the engine declares, not to one `sync land` raises.

**Measured cost.** None to a person: the words are never shown wrongly, only never shown. The test claims more than it checks.

**Closes when:** a pass's own refusal for backup age is recorded as a fixture and the test reads its reason, or the key is dropped. Ledger only.
