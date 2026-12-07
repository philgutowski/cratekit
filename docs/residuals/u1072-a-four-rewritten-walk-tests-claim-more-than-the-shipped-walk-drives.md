---
title: Four walk tests rewritten off the scraped walk claim more than the shipped walk drives
found: at the review of #1366, U1072, 2026-12-03.
issue: no
---

**The mechanism.** With Traxsource and Bandcamp gone, three tests in
`tests/test_tag_workers.py` and `tests/test_catalogue_searcher.py` that named a
blocked fallback were moved onto a Beatport first walk, `(BEATPORT, DISCOGS)`,
which no shipped caller passes:
`test_a_fallback_blocked_on_every_file_it_was_asked_about_is_named_by_the_warning`,
`test_a_sweep_beatport_matched_whole_names_no_fallback_as_blocked` and
`test_a_match_records_the_sources_it_never_reached_as_not_asked`. Their names
still read as claims about the shipped sweep. And
`test_the_count_is_per_catalogue_so_a_refusing_one_never_stops_an_answering_one`
in `tests/test_beatport_refusal.py` now has one counted catalogue, Beatport,
Discogs never being counted, so it cannot prove the keying its name claims; a
mutation counting refusals across every source is killed only by
`test_discogs_is_never_under_the_count`.

**Measured cost.** None to a person: every case passes on the base's source
and the branch's alike, and with one counted shop the per catalogue keying is
not reachable in shipped use. Maintainer facing, a name that overclaims.

**Closes when:** the four are renamed for what they drive, or a second counted
shop returns. Ledger only.
