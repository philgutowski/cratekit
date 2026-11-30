---
title: A job blocked on the account binding never names the command that continues it
found: at the review of R-2138, #1129, 2026-11-30.
issue: no
---

**The mechanism.** The blocked envelope's only step is the binding's
`LOGIN_STEP`, sign in as the recorded account. The job id is in `detail`, and
neither it nor `crate job resume` is in the default output; `crate job show`
prints the job as blocked with no reason outside its JSON.

**Measured cost.** Driven at the review on the hearts sweep, the export and
both label keys: a person told only to sign in is not told to resume. The
download job's rendering was not driven. Not made by R-2138, which brought
three more job kinds to this rendering.

**Closes when:** a park on the binding names `crate job resume JOB_ID` after
the login step, as the provider gate's ceiling does. Ledger only.
