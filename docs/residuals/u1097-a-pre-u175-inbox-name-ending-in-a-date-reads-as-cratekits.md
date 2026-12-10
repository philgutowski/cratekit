---
title: An INBOX playlist landed before U175 whose account name itself ends in an ISO date reads as Cratekit's dated form, and playlist redate rewrites the account's own date
found: at the review of #1452, U1097, 2026-12-10.
issue: no
---

**The mechanism.** Before U175 an account playlist's INBOX name was the
account's name exactly. `batch_name.old_inbox_form` reads `<name> YYYY-MM-DD`
by rebuilding the form, which cannot tell a date Cratekit appended from one the
account's own name ended in, so `Weekly 2026-10-27` landed before U175 would be
planned as `Weekly oct 26`. The landing record's date and the playlist's row do
not say which it was.

**Measured cost.** Not driven: no landing before U175 with such an account name
was produced. The rename is listed on the gate's screen, one line per playlist,
before anything is written, so a person sees it.

**Closes when:** the plan reads the landing record that named the playlist by
id and holds a name whose record predates U175, or an attended run (A266)
finds no such playlist on the library. Ledger only: the gate shows each rename.
