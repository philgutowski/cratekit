---
title: A library with no vocal calibration routes no vocal sub, even for a level rekordbox scored and its own cut
found: at the build of #1102, U973, 2026-12-02.
issue: no
---

**The mechanism.** Every routing reader takes the cut from
`metadata_cli.load_vocal_threshold`, which answers None with no calibration
file (R-276), and a None cut routes nothing. Since U973 a level rekordbox
scored has its own cut in the settings, `analysis.rekordbox_vocal_cut`, which
needs no calibration, yet it is carried only on a model cut that exists. The
tagger (`vocal_cut`) and `analyze adopt` use the default, so such a row is
tagged `vox` and the rebuild still leaves the vocal dimension uncompared.
`analyze run`, which writes the model's level on intake files, also leaves a
`voxdetector` it finds, where `analyze vocals` takes it off.

**Measured cost.** Not driven on a library: every library in use is
calibrated, and no intake file carries a `voxdetector`. Read from the source.

**Closes when:** a library with rekordbox levels and no model calibration
routes them by rekordbox's cut, and `analyze run`'s write takes a found
`voxdetector` off as `analyze vocals` does. Ledger only.
