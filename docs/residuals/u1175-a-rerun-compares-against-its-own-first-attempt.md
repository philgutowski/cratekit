---
title: A re-run of the nightly macOS run compares its failing ids against its own first attempt
found: at the review of #1690, U1175, 2026-12-22.
issue: no
---

**The mechanism.** `.github/workflows/macos-battery.yml` saves each run's failing ids under `macos-battery-ids-<run id>-<attempt>` and restores the newest entry under the prefix `macos-battery-ids-`. A second attempt of the same run would restore the first attempt's entry, so its line compares a commit against itself and reads "new since" the same sha.

**Measured cost.** Not driven: it rests on GitHub's newest entry rule for a prefix, and the producer is a person pressing Re-run. The line names the earlier sha, so a reader can see it is the same commit.

**Closes when:** the restore skips an entry of the same run id, or a re-run is shown to restore the run before. Ledger only.
