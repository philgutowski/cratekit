---
title: An account record or held state document that is not UTF-8 escapes as a raw UnicodeDecodeError
found: at the review of #1106, U976, 2026-11-30.
issue: no
---

**The mechanism.** `account_binding.read` and `_holding` read their files as
UTF-8 and catch `OSError` and `ValueError` for JSON, but a decode error is
raised by `read_text` itself, as a `UnicodeDecodeError`, which `read` does not
translate into `provider-account-record-unreadable` and `_holding` does not
count as unreadable. `UnicodeDecodeError` is a `ValueError` only once it reaches
`json.loads`, which it never does.

**Measured cost.** Driven at round two with bytes written by hand: a raw
exception from the open, the rebind exiting `internal-error`, doctor saying the
check did not complete. The tool's own writes are atomic UTF-8; no producer was
driven.

**Closes when:** both readers treat a decode error as unreadable, with a test.
Ledger only.
