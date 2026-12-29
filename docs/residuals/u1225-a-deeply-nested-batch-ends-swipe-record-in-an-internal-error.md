---
title: crate swipe record on a very deeply nested batch ends in an internal error, where the swipe service refuses it in words
found: at the review of #2007, U1225, 2026-12-29.
issue: no
---

**The mechanism.** The swipe service's answers route catches the `RecursionError` Python's JSON reader raises and answers with the batch's own refusal. The terminal's `crate swipe record` reads a batch through the same parser and does not catch it.

**Measured cost.** Driven with 100,000 open brackets: exit 1 and `internal-error` at the terminal, 400 and the batch refusal through the service, nothing recorded by either. No phone sends such a batch.

**Closes when:** the parser refuses the nesting itself, so both callers say it in words. Ledger only: no input a phone makes reaches it.
