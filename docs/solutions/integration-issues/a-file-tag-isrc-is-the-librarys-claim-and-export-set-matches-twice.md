---
title: A file's ISRC is the library's claim, not the provider's, and export set matched every row twice
date: 2026-10-03
category: integration-issues
module: src/cratekit/export/set_match.py
problem_type: integration_issue
component: tooling
severity: medium
root_cause: missing_validation
resolution_type: code_fix
applies_when:
  - "A code read from a library file's own tag is handed to the provider account's match_track"
  - "Per row work is added inside match_rows of export set, whose continue reads frozen rows"
---

# A file's ISRC is the library's claim, not the provider's, and export set matched every row twice

## Problem

R-879 matched a typed tracklist row through its library file's ISRC before any search. The
first shape handed that code straight to the account's `match_track` in
`modules/outbound/tidal_reads.py`. A second trap sat beside it, and neither is visible in
the code that triggers them.

## Cause

1. `match_track` lists a lone provider track under a code with no agreement check. That is
   safe for an ISRC the provider supplied. An ISRC read off a file's tag is the library's
   statement, and a file can carry another recording's code. Asked bare, it puts the wrong
   track on the playlist.
2. Until R-2634, `export set`'s two act gate ran `match_rows` once per act, so any per row
   cost added there, a volume walk or a provider call, was paid twice per export and the
   export set tests saw every search and account match doubled. Since R-2634 the first act freezes the matched rows on the run at its gate, and the act
   that carries the answer out reads them back with no search and no account match, so the
   cost is paid once per run and the tests count each call once. A new run, not a continue,
   matches afresh.

## What to do next time

- Call `match_track` with the `agree` option for any code that came from a file tag, so the
  provider's track must agree with the row before it is listed.
- Cache or hoist per row cost out of `match_rows` when it is expensive. A continued run reads
  the rows frozen at the gate (`src/cratekit/export/set_frozen.py`), so a row's new field must
  be frozen and thawed there too, or the continue applies a row without it.
- Related: R-879 in `docs/residual-findings.md`, notes in `docs/mutation/r879-notes.md`.
