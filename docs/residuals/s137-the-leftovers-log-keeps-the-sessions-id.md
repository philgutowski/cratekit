---
title: a stream the provider refused is recorded with its full request address, the account's session identifier in it
found: at sitting 137, 2026-12-27, reading `crate sync leftovers`.
issue: yes
---

**The mechanism.** `_judge_stream` in `src/cratekit/acquire/vendored.py` builds the `StreamRefused` message with the HTTP error's own text, and that text ends in the request's full address, whose query carries `sessionId`. The message is kept as the track's reason, so the leftovers log (`.cratekit/local/sync_leftovers.json` on the library volume) holds the identifier, and `crate sync leftovers` prints it on every read, to a terminal, a JSON envelope or a session's transcript.

**Measured cost.** Ten entries of the live log carried it at this sitting, one distinct value. Whether the identifier alone still signs a request was not tried, and whether the files backup carries that folder was not read. `src/cratekit/tagging/discogs.py` already takes its own token out of every note it keeps, so this is the one catalogue path seen to keep a credential.

**Closes when:** a refused stream's reason names the track, the status and the endpoint with no query, wherever an HTTP error's text is kept or printed on the acquire path, a test holds it, and the next write of the leftovers log takes the identifier out of the entries already there. It earns an issue: a credential is written to disk and printed.
