---
title: The recursive mkdir lint knows two spellings and exempts any function by its name
found: at the review of #1133, R-2150, 2026-12-01.
issue: no
---

**The mechanism.** The battery test in `tests/test_config.py` finds `.mkdir(parents=...)` and `makedirs` by name. It does not see a positional `mkdir(0o755, True)`, a keyword splat, an aliased or `getattr` `makedirs`, a hand made loop of single level mkdirs, `os.renames`, `shutil.copytree`, `extractall` or a `mkdir -p` subprocess. It exempts any function named `mkdir_mounted` or `mkdir_private` in any module.

**Measured cost.** Thirteen probes came back unseen. One spelling was live, the hand made loop of `export collection`, which this unit guards and tests. The three `copytree` sites (rehearsal, snapshot, restore) were read, not driven.

**Closes when:** the lint finds the loop and `copytree` shapes, or each such site is listed with the guard that answers for it, and the exemption is confined to `core/config.py`. Ledger only.
