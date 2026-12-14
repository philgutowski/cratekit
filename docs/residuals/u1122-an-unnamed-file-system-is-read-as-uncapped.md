---
title: crate master reads a file system the mount table does not name as having no file size cap
found: at the build of #1536, U1122, 2026-12-14.
issue: no
---

**The mechanism.** `mastering.filesystem_type` reads `/proc/self/mountinfo`
on Linux and the `mount` listing on macOS. When neither can be read, or the
path's mount is not listed, it returns an empty type, which
`FILE_SIZE_CAPS` treats as uncapped, so the 4 GiB check is skipped and only
the free space check runs.

**Measured cost.** Not driven: every reader driven (ext4, tmpfs, an msdos
volume named with a space and brackets in the macOS listing) named its type.
A FAT32 destination whose type could not be read would fail at the encode, as
before this unit.

**Closes when:** the type is also read from `statfs` itself (`f_fstypename`
on macOS), or an unreadable type is said in the report. Ledger only.
