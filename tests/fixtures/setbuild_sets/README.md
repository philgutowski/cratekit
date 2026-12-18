# setbuild --from-sets fixtures (U1087, U1100)

The hand pages are written by hand in the cloud. The set79 ones follow the
layout recorded live on 2026-12-10 (the `live_` files below), as the reader in
`src/cratekit/setbuilder/set79.py` reads it (U1100); the MixesDB ones follow
its API as `mixesdb.py` reads it. Every artist, title and set in them is
invented.

- `set79_track.html`: the anchor's track page, `/track/Night%20Garden%20-%20Rowan%20Vale`, two set rows, the first dated; a footer link and a script's template strings that are not sets.
- `set79_set_a.html`: the anchor third of six rows, an `Unknown track` two after it.
- `set79_set_b.html`: the anchor first, so only the tracks after it exist.
- `mixesdb_search.json`, `mixesdb_page.json`: one mix, the anchor last, a `?` two before it.

## Recorded live, 2026-12-10 (A263, sitting 125)

The `live_` files are the pages as the sites served them on 2026-12-10 for the
anchor Tim Green, Body Stars, fetched through `default_fetch` and its pacer.
The set79 reader's tests read them (U1100). Each set79 page's form token and analytics
key are blanked; nothing else was changed.

- `live_set79_track.html`: the track page, `/track/Body%20Stars%20-%20Tim%20Green` (set79 names title first; the artist first address answers 404). Eight sets in `div.set-row` elements.
- `live_set79_set_a.html`: DJ Vince, Steady Progression Vol. 72, 25 `tr.track-row` rows, the anchor 2nd.
- `live_set79_set_b.html`: Nigel S., Organica July 2025, 18 rows, the anchor 17th.
- `live_mixesdb_search.json`: the search for the anchor, 8 hits, no continuation.
- `live_mixesdb_page.json`: Lee Burridge at Robot Heart, Burning Man, 2024-08-31, 34 rows, a `?` 19th, the anchor 30th.

set79's search is a POST with a form token and answers 405 to a GET, so no
live search page is recorded, and the reader asks for the track page by its
name instead (U1100).

## 1001tracklists, saved pages written by hand (U1147)

1001tracklists is never fetched; a person saves its pages from a signed in
browser and the verb reads the files. These are written by hand in the cloud
from the site's schema.org markup, not saved from the site, so an attended
sitting checks the reader against a real saved page. Every name is invented.

- `tl1001_set_c.html`: schema markup, `itemprop="tracks"` with `meta itemprop="name"`; the anchor's Dub Mix third of six, a featured artist row two after it, an `ID - ID` last, and a script whose template is no track.
- `tl1001_set_d.html`: no schema markup, read by `span.trackValue`; the anchor's Extended Mix second of three, no canonical link.
- `tl1001_stub.html`: the redirect stub the site gives a plain fetch, no tracklist.
