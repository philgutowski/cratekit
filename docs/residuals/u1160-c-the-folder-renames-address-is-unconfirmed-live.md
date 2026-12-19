---
title: The account folder rename's address, trn:folder and the identifier, is unconfirmed against the live service
found: at the review of #1632, U1160, 2026-12-19.
issue: no
---

**The mechanism.** `TidalAccount.rename_folder` builds the client's folder object empty, as `_folder` does, and gives it the address `trn:folder:<id>` for the client's rename. The installed client builds that form for a folder removal (`remove_folders_playlists(type="folder")`) but never for a rename, which reads it off a parsed folder, so the form is inferred, not observed.

**Measured cost.** Not driven against the service; no live call is made from the cloud. If the form is wrong, the root read back refuses the rename honestly and the folder's mirror step fails each run, its playlists unrenamed, until it is fixed.

**Closes when:** a sitting renames a mirrored root folder in rekordbox and the next mirror reads the account folder back renamed, or the read back refuses and the address is corrected. The card's own attended check, a throwaway WIP subfolder, renames playlists only, since WIP's root keeps its name. Closes at a sitting, so ledger only.
