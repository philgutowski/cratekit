# setbuild --from-sets fixtures (U1087)

Written by hand in the cloud to each source's layout, as the readers in
`src/cratekit/setbuilder/set79.py` and `mixesdb.py` read it. They are NOT pages
recorded from the live sites: a cloud session fetches no live page. The
attended run U1087's record owes records the live pages, and a reader that
disagrees with them is corrected there. Every artist, title and set here is
invented.

- `set79_search.html`: a search for the anchor, linking its track page and one other track.
- `set79_track.html`: the anchor's track page, listing two sets.
- `set79_set_a.html`: the anchor third of six, an `ID - ID` two after it.
- `set79_set_b.html`: the anchor first, so only the tracks after it exist.
- `mixesdb_search.json`, `mixesdb_page.json`: one mix, the anchor last, a `?` two before it.

## Recorded live, 2026-12-10 (A263, sitting 125)

The `live_` files are the pages as the sites served them on 2026-12-10 for the
anchor Tim Green, Body Stars, fetched through `default_fetch` and its pacer.
No test reads them yet: the set79 reader does not read the live layout, and
its unit builds its tests on these. Each set79 page's form token and analytics
key are blanked; nothing else was changed.

- `live_set79_track.html`: the track page, `/track/Body%20Stars%20-%20Tim%20Green` (set79 names title first; the artist first address answers 404). Eight sets in `div.set-row` elements.
- `live_set79_set_a.html`: DJ Vince, Steady Progression Vol. 72, 25 `tr.track-row` rows, the anchor 2nd.
- `live_set79_set_b.html`: Nigel S., Organica July 2025, 18 rows, the anchor 17th.
- `live_mixesdb_search.json`: the search for the anchor, 8 hits, no continuation.
- `live_mixesdb_page.json`: Lee Burridge at Robot Heart, Burning Man, 2024-08-31, 34 rows, a `?` 19th, the anchor 30th.

set79's search is a POST with a form token and answers 405 to a GET, so no
live search page is recorded; `set79_search.html` stays the hand page.
