---
title: The rule that takes a credential out of an error's text knows an address's query and no other spelling
found: at review round one of R-3149, #1975, 2026-12-27.
issue: no
---

**The mechanism.** `without_credentials` reads an address after `http://`, `https://` or `url: `, up to the next space, double quote, `<` or `>`. Left in are a value after one of those, a `;jsessionid=` in a path, a `user:password@` before a host, a `Bearer` header in prose, an address of any other scheme, and a bare path that does not follow `url: `, as in `Invalid URL 'v1/x?...'`. The narrower rule is on purpose: one that read any `?` or `#` cut a file's own name.

**Measured cost.** None driven. Sixteen real failures of the provider's client and twelve of aiohttp came out clean, but where the review made a server redirect to an address of a made up scheme. No real producer of the spellings above was found.

**Closes when:** a producer of one is found, or the rule learns them. Ledger only.
