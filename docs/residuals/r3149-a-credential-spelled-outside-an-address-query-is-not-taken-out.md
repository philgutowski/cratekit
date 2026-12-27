---
title: The rule that takes a credential out of an error's text knows an address's query and no other spelling
found: at review round one of R-3149, #1975, 2026-12-27.
issue: no
---

**The mechanism.** `without_credentials` reads an address after `http://`, `https://` or `url: `, up to the next space or double quote. A value after a raw space in a query, a `;jsessionid=` in a path, a `user:password@` before a host and a `Bearer` header in prose are left in.

**Measured cost.** None driven. Real errors of the provider's client, a 500 and a refused connection, and the two forms aiohttp writes, came out clean, and no producer of the spellings above was found.

**Closes when:** a producer of one is found, or the rule learns them. Ledger only.
