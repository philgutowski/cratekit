---
title: The 1001tracklists saved page reader is written from the site's markup as known, never read against a real saved page
found: at the review of #1596, U1147, 2026-12-18.
issue: no
---

**The mechanism.** `setbuilder/tracklists1001.py` reads a saved page by its schema.org markup (`itemprop="tracks"` and its own `meta itemprop="name"`), else by `span.trackValue`. The fixtures are written by hand in the cloud, since nothing may fetch the site. Its depth count drifts on an unclosed tag (`<p>`, `<li>`) or a void tag outside its list (`<embed>`, `<col>`), after which a later `meta itemprop=name` may be read as a track; a `tracks` element without `itemscope` whose name sits in a nested scope is not read at all.

**Measured cost.** Not driven on a real page. Each drift was driven on hand written markup by the review; a page with no track read raises a layout change, named, never a clean report.

**Closes when:** an attended sitting saves one real tracklist page, runs `crate setbuild --from-sets --saved-pages` on it, and the sets and neighbours match a hand count; the page, its names replaced, then becomes a fixture. Ledger only, since it closes at an attended sitting.
