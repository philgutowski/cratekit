---
title: An account playlist in a folder nested inside an account root folder gets no home
found: at the build of #1557, U1133, 2026-12-17.
issue: no
---

**The mechanism.** `twins.places` lists only the playlists a root folder
holds directly (`folder_playlists` of each root folder), so a playlist in
`TOOLBOX / Sub` on the account has no account folder read and its twin goes
to `Custom Playlists <year>`, said nowhere.

**Measured cost.** Not driven: the brief names root folders only. The twin
lands where it did before U1133.

**Closes when:** a card decides whether a nested folder homes in the root
folder of its name or in a matching subfolder (`pair_discover.home_of`'s
descent), and reads `folder_folders`. Ledger only.
