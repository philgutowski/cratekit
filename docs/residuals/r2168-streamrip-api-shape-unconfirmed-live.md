---
title: The streamrip 2 driver is proven on a stand in read from the 2.1.0 wheel, never on the installed package
found: at the build of #1143, R-2168, 2026-12-01.
issue: no
---

**The mechanism.** The card forbids installing a client that could sign in,
so the adapter's calls (`Config.defaults()`, `client.TidalClient(config)`, the
static `get_session`, `login`, `get_metadata`, `get_downloadable`, the
downloadable's `extension` and `download(path, callback)`) are checked against
a stand in transcribed from the 2.1.0 wheel's source, read unpacked. Two
shapes are inferred rather than read in use: that the module attribute
`client` is bound on `import streamrip` (it is, through `media`, as R-2168
records), and that the session `get_session` returns closes with
`await session.close()`, as aiohttp's does.

**Measured cost.** None known; a release that moves these names ends
`adapter-broken` with `switch-adapter` for the entry points, or
`auth-failed` for the rest.

**Closes when:** a run of the streamrip adapter on the installed package, at
an attended sitting that chooses it, downloads a track. Ledger only.
