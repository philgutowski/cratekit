---
title: Setup neither compares nor records the volume where the platform reports no identity
found: at the build of #1105, U975, 2026-11-30.
issue: no
---

**The mechanism.** `crate setup` compares the library's volume record with
the identity it resolved, and writes the record only on a volume whose
identity it proved (`_record_library_volume`). On a platform with no identity
adapter, or a volume whose identity cannot be read, `library.volume_id` is
whatever was typed, so setup refuses nothing it cannot prove and writes no
record; the record is then gained at the first gated session, which needs the
identity at destructive strength anyway.

**Measured cost.** Not driven on such a platform; macOS reads every volume's
identity, so Phillip's library and a fork on a Mac are not reached.

**Closes when:** a platform without an adapter is supported, and setup says
in a note that the copy check could not run.
