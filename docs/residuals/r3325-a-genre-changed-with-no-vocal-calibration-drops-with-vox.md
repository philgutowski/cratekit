---
title: With no vocal calibration, a track given another genre on the account leaves its old folder's with vox playlist and joins none in the new one
found: at the build of #2073, R-3325, 2026-12-29.
issue: no
---

**The mechanism.** The account's genre edit files the track out of its old
genre folder, `with vox` with it, since the genre places nothing there. Which
`with vox` it joins is the vox My Tag's to say, read only on a calibrated
library, so with no calibration it joins none.

**Measured cost.** Driven on a fixture library: a track in Deep House / Low and
its `with vox`, moved on the account to Tech House Med, ends in Tech House / Med
alone. The gate lists both places it leaves, a restore puts them back, and its
vox My Tag is untouched, so on a library calibrated later `route resort` files a
tagged track again. An untagged one is named nowhere.

**Closes when:** it is decided that a place held in the old folder is carried to
the new one with no calibration, or the case is seen. Ledger only.
