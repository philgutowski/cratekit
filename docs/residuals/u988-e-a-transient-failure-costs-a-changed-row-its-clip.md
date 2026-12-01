---
title: A swipe re-cut that fails for a reason not the file's still removes the row's earlier clip
found: at the review of #1152, U988, 2026-12-01.
issue: no
---

**The mechanism.** When a row's file has changed size or modification time, `swipe.clips.cut_all` cuts it again, and on any `ClipFailed` it removes the earlier clip and cover so the old file's audio is never played for the new file. A full disk, a timeout or a nonzero exit raise the same `ClipFailed` as an undecodable file, so a tag write that only moved the modification time, followed by a failure of that kind, loses a clip of the same audio.

**Measured cost.** Driven by the round two review with a stand in encoder failing on "No space left on device" after the modification time moved: the row's clip and cover were removed and the run listed the row failed, saying so. The next successful run cuts it again; no source is touched. A real full disk was not driven.

**Closes when:** a failure that is not the file's keeps the earlier clip, for example by telling a decode failure from an encode or system failure. Ledger only.
