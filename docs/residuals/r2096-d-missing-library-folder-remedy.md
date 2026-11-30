---
title: A library folder missing from its mounted volume refuses as library-volume-unmounted with mounting the volume as its remedy, though the volume is mounted
found: at the review of #1097, R-2096, 2026-11-30.
issue: no
---

**The mechanism.** `library_path_missing` means the recorded volume matched
and the configured root is not a folder on it. The destructive gate
(`core.session_volumes._MOUNT_REASONS`) and, following it, the backup
acknowledgment (`core.session_ack._REFUSED_AS`) refuse it as
`library-volume-unmounted` with `mount-library-volume`. The acknowledgment's
sentence says "the library volume is mounted, and ROOT is not a folder on
it", so its slug and remedy say the opposite of its sentence.

**Measured cost.** Simulated at review round two in a Mac shaped run on a
loop mount; not driven on a Mac. The refusal is right and writes nothing;
the advice cannot be followed, since the volume is already mounted, and the
act is to restore or reconfigure the folder.

**Closes when:** the shared mapping gives this verdict its own slug and a
remedy naming the folder, in both gates. Ledger only: a wording fix.
