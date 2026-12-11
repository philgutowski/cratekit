---
title: setbuild --unowned writes the close playlist without its anchor, which the card expects first
found: at attended sitting 126, 2026-12-10, A263 (#1432).
issue: no
---

**The mechanism.** `crate setbuild --from-sets --unowned "Chris Lake - Turn Off The Lights"` read 20 sets that played the anchor and planned 269 items. Answered apply as the session, it made the private playlists "Turn Off The Lights" (30 tracks) and "Turn Off The Lights related" (29) in the account's Pairings folder. A263's brief reads "the anchor first on close", and the close playlist does not hold the anchor at all. The anchor was not owned and set79 lists no track page for it, so the plan may never have placed it; which of the two left it out was not read.

**Measured cost.** A person opening the close playlist to dig around a track does not find the track the playlist is named for. Nothing else in the run misread.

**Closes when:** the close playlist carries the anchor first whenever the account can find it, or the report names it as not found, with a fixture test. Ledger only: the rest of the playlist is right.
