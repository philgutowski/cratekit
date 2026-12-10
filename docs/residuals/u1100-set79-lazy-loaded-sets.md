---
title: setbuild --from-sets reads only the sets set79's track page renders, never the ones its script loads later
found: at the review of #1458, U1100, 2026-12-10.
issue: no
---

**The mechanism.** set79's track page carries its sets list as `#sets-list` with `data-ssr-count` and `data-total`, and its script loads the rows past the rendered ones from a track appearances address, fifty at a time. `set79.set_rows` reads the rendered `div.set-row` rows only and never compares their count with `data-total`, so a track with more sets than the page renders is read as holding only the rendered ones, with no failure and no warning.

**Measured cost.** Driven at the review on the recorded live page with `data-total` raised to 120: eight sets, nothing said. The recorded page renders all eight of its eight sets, so whether a live page ever renders fewer than it holds, and how many, is unmeasured; the appearances address's answer was never recorded, so a reader for it cannot be built from the cloud.

**Closes when:** an attended run records a track page whose `data-total` exceeds its rendered rows, and the appearances answer for it, and the reader follows it or names the shortfall in the report.
