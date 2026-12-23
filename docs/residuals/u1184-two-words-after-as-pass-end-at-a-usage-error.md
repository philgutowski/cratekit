---
title: A playlist typed both before and twice after --as-pass, or after --job, ends at the parser's usage error
found: at the review of #1686, U1184, 2026-12-23.
issue: no
---

**The mechanism.** `crate intake playlist REF --as-pass SECOND` is refused by name, since the flag reads one word after it. `REF --as-pass SECOND THIRD` and `REF --job JOB SECOND` leave a word no argument takes once the first positional is read, so argparse ends at status 2 with `unrecognized arguments`.

**Measured cost.** Driven by the round two review: nothing is queued. The words say what was not read and not what to run instead.

**Closes when:** the verb parses its positionals after its options (`parse_intermixed_args`), for this verb alone or the whole tree. Ledger only.
