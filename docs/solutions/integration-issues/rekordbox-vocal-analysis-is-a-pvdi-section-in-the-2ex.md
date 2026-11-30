---
title: rekordbox's Vocal analysis is a PVDI section in the row's .2EX, not in the .DAT
date: 2026-11-30
category: integration-issues
module: src/cratekit/intake/rekordbox_check.py
problem_type: integration_issue
component: rekordbox_analysis_files
severity: medium
root_cause: undocumented_format
resolution_type: code_fix
applies_when:
  - A unit reads what rekordbox's own Vocal analysis heard on a track
  - A reader is about to look for vocal data in a row's ANLZ0000.DAT
  - A later rekordbox version is suspected of changing the analysis files
symptoms:
  - The .DAT named by AnalysisDataPath carries no vocal data at all
  - Most .2EX files in a library carry no vocal section, only those analysed with Vocal on
related_components:
  - analysis_store
  - analyze_check
tags:
  - u971
  - rekordbox
  - anlz
  - 2ex
  - pvdi
  - vocal
  - analysis-files
---

# rekordbox's Vocal analysis is a PVDI section in the row's .2EX, not in the .DAT

## Context

Card U971 reads what rekordbox heard when Analyze Tracks runs with Vocal on.
The row's `AnalysisDataPath` names its `ANLZ0000.DAT`; the vocal data is not
there. It is in the `ANLZ0000.2EX` beside it, the same path with the suffix
changed (`rekordbox_check.extended_file`).

## The layout, measured on rekordbox 7.2.x, read only, 2026-11-30

The `.2EX` opens `PMAI` as the `.DAT` does, and its sections walk the same way
(`rekordbox_check.find_tag`): a four byte kind, a header length and a total
length, big endian. The vocal section, every number big endian:

| bytes | field | measured |
|---|---|---|
| 0 to 3 | kind | `PVDI` |
| 4 to 7 | header length | 24 on all 19 |
| 8 to 11 | total length | the header and the frames |
| 12 to 15 | frame size in samples | 1024 on all 19 |
| 16 to 17 | sample rate | 22050 on all 19 |
| 18 to 19 | unknown | 1 on all 19 |
| 20 to 23 | frame count | the bytes after the header |
| then | one byte a frame | 0 to 4, a vocal strength, 0 for none |

The frame count times 1024 over 22050 is the track's length in seconds. Of
11,267 `.2EX` files in one library only the 19 analysed with Vocal on carried
the section; six of those were all zero.

## What the reader does

`rekordbox_check.read_vocal` answers `read`, `absent` (a `.2EX` with no
section, every row analysed with Vocal off), `missing` (no `.2EX`) or
`unreadable`. **Every field whose value was measured is checked, never
assumed**: a header other than 24, a frame size other than 1024, a rate other than 22050, a count other
than the bytes after the header, a byte above 4, or a section of no frames is
`unreadable` and names why. Bytes 18 to 19, of unknown meaning, are not
held to their measured 1, since nothing read depends on them. The layout was read on one version; a later one
that changes a measured field shows as unreadable rows in `crate analyze
check`, never as a wrong share. A change to bytes 18 to 19 alone is not seen. The reading never reaches the check's verdict or exit status.
