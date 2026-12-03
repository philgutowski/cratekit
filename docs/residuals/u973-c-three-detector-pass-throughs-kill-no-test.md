---
title: Three places that hand a file's vocal detector to the one cut answer kill no test
found: at the reviews of #1102, U973, 2026-12-02.
issue: no
---

**The mechanism.** U973 threads `voxdetector` to `clears_vocal_cut` from every
reader. Three of those hand offs are covered by no test: the set builder's
command line wrapping `--vox-threshold` in rekordbox's cut
(`setbuilder/cli.py`, `_emit`), the band moves' two `rebuild.Truth`
constructions in `organize/mirror_edits.py`, and the vocals audit's call site
passing the detector to `classify` (`vocals/audit.py`). Each was reverted
alone by the reviews and every test still passed; the functions they call are
tested directly.

**Measured cost.** None driven: a revert would hold a level rekordbox scored to
the model's cut in a set ranking, a band move's vocal sub, or an audit line.
Read only paths, or a refile behind its own gate.

**Closes when:** a test drives `crate set build`, a band move and `crate vocals
audit` over a file rekordbox scored between the two cuts. Ledger only.
