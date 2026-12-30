---
title: A band moved on the account by hand carries no hand mark, so nothing tells it from the model's band
found: at the build of #2075, R-3329, 2026-12-29.
issue: no
---

**The mechanism.** `organize`'s account edits write the level of the band a person moved a track to and no `CratekitEnergyHand` mark, where `crate tag energy` and a phone's answer write both. Every automatic writer of the level asks the mark, so a later `analyze restamp` may give the file the model's level again, and the next resort its band.

**Measured cost.** The missing mark is driven: a track moved from Low to High on the account is dealt High as "now", never "by hand". A restamp over such a file was read from the source and not driven.

**Closes when:** a band taken from an account edit writes the mark with the level, or it is decided that it should not. Ledger only until a restamp is shown to undo one.
