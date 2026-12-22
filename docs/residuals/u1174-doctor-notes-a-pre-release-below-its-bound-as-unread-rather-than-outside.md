---
title: Doctor notes a pre release below its bound as unread rather than outside, and its version readers take any Unicode digit
found: at the review of #1689, U1174, 2026-12-22.
issue: no
---

**The mechanism.** `_release_of` in `src/cratekit/cli/doctor_library.py`
returns None for a pre or development release, so `install.dependency_versions`
reads SQLAlchemy `2.1.0b1` against `>=2.1.10,<2.2` as "in a shape this check
cannot read", a note with no `warn:` and no reinstall command, though PEP 440
puts it outside. Both `_release_of` and `doctor_model._parse_release` test
`str.isdigit`, so a fullwidth digit reads as a number and a superscript one
raises, which the report turns into a failed check.

**Measured cost.** Driven by the review: a real `2.1.0b1` installed to a
scratch target reads the unread note, never ok. The Unicode digits come only
from a hand edited dist-info, since pip refuses such versions; reachability
unmeasured. Of 35 valid version shapes driven, none reads ok while outside.

**Closes when:** a pre release is decided exactly (outside when its release
is at or below the lower bound or at or above the upper), and both readers
pair `isascii` with `isdigit`. Ledger only.
