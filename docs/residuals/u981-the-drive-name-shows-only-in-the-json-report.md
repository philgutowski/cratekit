---
title: The fork's drive name, answer and lasting root show only in its JSON report, and text mode prints the verb's status alone
found: at the review of #1117, U981, round one, 2026-11-30.
issue: no
---

**The mechanism.** `crate fork` returns a `plan/1` envelope whose totals carry
`drive_answer`, `drive_name_before`, `drive_name_after`, `drive_rename`,
`drive_renamed`, `library_root` and `db_path`. Text mode renders a `plan/1`
envelope as `fork: ok` and the run id, so a person at the terminal who was
asked the question sees none of it unless they run `crate --output json fork`.
Rendering it is `cli/render.py`, a shared module, so the guide and the help
say where the report is read instead.

**Measured cost.** Driven at review: text mode printed two lines. The person
reads the drive's name in Finder, and the guide names the JSON form.

**Closes when:** a renderer for the fork's totals lands in `cli/render.py`.
Ledger only.
