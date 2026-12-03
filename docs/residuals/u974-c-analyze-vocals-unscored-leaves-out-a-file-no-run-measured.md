---
title: analyze vocals --unscored leaves out a file analyze run never measured, the very file the hand verb is now for
found: at the review of #1103, U974, 2026-12-03.
issue: no
---

**The mechanism.** `vocals/cli.py` `_unscored` queues only files `analyze run` measured (its mark, or a head on the name) that carry no `voxlevel`. Since U974 the run scores no vocals, and the card keeps `analyze vocals` for a file that will never be analysed in rekordbox. Such a file may never have been through `analyze run` at all, and `--unscored` then leaves it out.

**Measured cost.** Review round one drove `--unscored` over two files no run had measured: `no_op`, `none-unscored`, both levels still None. The flag's help says "already measured" truthfully. The plain verb, with no flag, scores those files, so nothing is lost. The cost is a person reading `--unscored` as "every file with no level".

**Closes when:** Phillip decides whether `--unscored` should select every file with no `voxlevel`, measured or not. The recommended option is yes, since the run no longer scores any file. Ledger only: a selection question with a working alternative.
