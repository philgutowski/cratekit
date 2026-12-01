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

**Measured cost.** Driven at the review of #1143 on a stand in lacking
`get_session`: the run ends `auth-failed` with `reauthenticate-provider`,
the false remedy R-2168 was filed against, since only the two entry points
are checked by name and any other reshaping inside `authenticate` is read as
a refused session. The stand in also leaves out three things the wheel does,
each its own residual: the lyrics request in `get_metadata`, the refresh
post under streamrip's own client id, and status carrying aiohttp errors.
Driven at round two: on the refresh path a sessions answer with no usable
`countryCode` leaves the country empty for every track call, and a
downloadable with no `extension` would land as `x.`; 2.1.0 always answers
both, read from the wheel, never run.

**Closes when:** a run of the streamrip adapter on the installed package, at
an attended sitting that chooses it, downloads a track. Ledger only.
