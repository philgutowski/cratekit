---
title: A second app pass stopped while the first held the landing cannot be continued after the first lands, and its fix names the same refused command
found: at attended sitting 126, 2026-12-10, A261 (#1411).
issue: no
---

**The mechanism.** A second Sync now at 02:53Z started pass 2026-12-11T02:31:01Z-c81ca382c4d6f69f while the first pass's landing was still open, and it stopped in 50 s. The app's windows showed no new reason; Details still showed the first pass's refusal. After the first pass landed the 55 tracks, `crate sync land --pass-run 2026-12-11T02:31:01Z-c81ca382c4d6f69f` failed `intake-list-unusable`: the second pass's synced manifest already exists, naming the 55 tracks that are no longer missing. The fix it prints ends "continue the pass with" that same command, which refuses again.

**Measured cost.** One pass left open with no way forward but moving its manifest aside by hand; nothing was written. Whether the night pass trips on it is not read.

**Closes when:** a pass whose missing tracks another pass landed meanwhile continues by dropping them, or ends `nothing-new`, and the app's stopped ending names its own run's cause rather than the earlier one. Ledger only until a night is seen to stall on such a pass.
