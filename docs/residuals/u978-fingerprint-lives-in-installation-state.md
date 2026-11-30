---
title: U978 keeps the baseline fingerprint in installation state rather than beside the pins, and probes a refused version again at every write open
found: at the build of #1110, U978, 2026-11-30.
issue: no
---

**The mechanism.** The brief says the fingerprint is recorded alongside the
pins. Recorded there, the pinned version's first write would have to rewrite
`config.toml`, which the brief also forbids for an accepted version and which
only a person edits. The conservative call put the baseline in the same
installation state file as the accepted versions, `rekordbox_versions.json`,
so no code path writes the configuration. The brief leaves open what a refused
version does at the next open; the conservative call probes it again each time
rather than remembering it refused forever, so a database put back as it was
is accepted with no one asked, at the cost of a copy per refused open.

**Measured cost.** None to a person: the GUIDE names where the record lives
(doctor names the file only when it cannot read it). A configuration copied to a second machine carries the pin and
not the fingerprint, so that machine records its own at its first write.

**Closes when:** Phillip says the fingerprint belongs in the configuration,
or that a refused version should stay refused until the accept verb runs.
Ledger only.
