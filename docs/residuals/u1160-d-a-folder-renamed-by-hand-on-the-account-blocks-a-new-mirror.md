---
title: A mirrored account folder renamed by hand onto a new rekordbox folder's name refuses that folder with a remedy that never comes true
found: at the review of #1632, U1160, round two, 2026-12-19.
issue: no
---

**The mechanism.** `mirror.plan` never adopts a root folder another ledger record holds (`_held_elsewhere`), and says the other mirror's rename in rekordbox has not landed. When the holding record carries no `account_name`, no rename is pending: a person renamed that mirror's account folder by hand on Tidal (its rekordbox folder deleted, its record left), then made a rekordbox folder of the same name.

**Measured cost.** Driven at the review: every run refuses the new folder with the false reason, and the remedy "run organize again once the other mirror's rename lands" never comes true, so the folder is not mirrored. On `main` the same input adopted the other record's folder, two records sharing one account folder, so this is a wrong outcome turned into a named refusal, not a new loss.

**Closes when:** the refusal says, where the holding record carries no account name, to rename or remove that folder on the account. Ledger only.
