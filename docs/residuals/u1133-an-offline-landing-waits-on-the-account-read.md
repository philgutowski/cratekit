---
title: An offline landing reads the account's folders before it plans its twins, through the provider's retries
found: at the build of #1557, U1133, 2026-12-17.
issue: no
---

**The mechanism.** `twins.read_places` resolves the account and lists its
root folders inside the landing's plan, whenever an unpaired account
playlist will get a twin. A refusal lands every twin in its year folder and
says so (`custom-playlist-twins-homes-unread`), but a provider not reached
is first retried on the adapter's own ladder.

**Measured cost.** Not measured: the container has no provider. A night pass
landing with no internet would wait through those retries before landing.

**Closes when:** the landing reads the folders once before it opens the
write handle and skips the read when the pass already knows the account is
not reached (beside #1565's retry window). Ledger only.
