---
name: record-a-set
description: Turn a recorded DJ set or a whole recorded night into finished files to share. Use when someone asks to combine my recordings, master my set, split the night into sets, cut a recording into one track per DJ, or get it ready for SoundCloud. Drives crate master to join and level the recording, then crate master split to cut it into one faded, tagged file per set, asking for the cue times and the event name.
---

# Record a set

From the recorder's files to one finished file per set, named and tagged so a
SoundCloud upload of the folder becomes an album in play order.

Two verbs, in this order. Neither ever changes the recording itself: `master`
writes a new file beside it and keeps a verified copy of every part, and
`master split` writes new files from the master and never writes the master.

## 1. Master the recording

A recorder often splits a long night into several files. Name every part, in
the order it was recorded; they are joined in the order given and never
sorted, since a name ending in 10 sorts before one ending in 2.

```bash
crate master /path/to/REC001.wav /path/to/REC002.wav
crate job list
```

It queues the work and says how to drive it. Dead air at a part's start or end
is cut at the join, and a part that is silent throughout is left out; say
`--keep-silence` to keep every byte. The finished job names the master,
`<first part>_set_mastered.flac` for several parts, and what it cut.

It first evens out slow drift in the level across the night, then takes the
whole to -14 LUFS, or to `--lufs`, with one constant gain, never compressing it
to get louder. When the peaks leave no room for that level it uses the
loudest one that fits and says so (`loudness-lowered`): read that warning back
with both levels. It is not a failure, and running it again louder changes
nothing.

A single recording that only needs one file per set can skip straight to the
next step once it is mastered.

## 2. Ask for the cue times and the event

Before splitting, ask the person for:

- **who played when**: each set's start as `H:MM:SS` (fractional seconds are
  fine) and the DJ's name, in play order. A span to drop, such as a break or a
  sound check, is named `CUT`.
- **the event name**, which every title carries and which is the album artist.
- **a release number**, if they number their releases, which letters the sets
  (`016a`, `016b`, ...); without one the sets are numbered.
- **a cover image**, a JPEG or PNG, if they have one; it is cropped square.

Write the times into a cue file, two tab separated columns with a header row:

```
start	dj
0:00:00	First DJ
1:10:00	Second DJ
5:00:00	CUT
5:20:00	First DJ
```

## 3. Split the night into sets

```bash
crate master split /path/to/REC001_set_mastered.flac --cues /path/to/cues.tsv --event "Event, Town" --release 016 --artwork /path/to/cover.jpg
```

It refuses before writing anything when a start is past the end of the master,
the starts are out of order, a set is shorter than twice the fade (`--fade`, 1
second by default), the cue file is empty, or a file it would write already
exists (say `--overwrite` only when replacing them is meant). Read the refusal
back to the person and fix the cue file rather than guessing a time.

It writes a `FLAC` folder, the upload SoundCloud recommends, and an `MP3 320`
folder, about a third of the size, for a slow connection or for sharing;
`--formats flac` writes one. Each file fades in and out at its ends and is
otherwise the master's own samples.

## 4. Hand over the upload

Uploading stays the person's act, and the report ends with its steps. Read
them back, and read out every warning: a file over 4 GB uncompressed or 24
hours is one SoundCloud refuses, and the allowance line says whether the
account's plan covers the total length. Then:

- drag every file of the `FLAC` folder onto SoundCloud's upload page at once;
  it becomes an album, each title taken from its file name;
- drag the cover onto the artwork box;
- set the album link and a release date, without which SoundCloud will not
  save the album;
- allow about an hour for a 4 GB night.

The browser extension cannot place these files, so a session may fill only the
text fields of the upload form, never pick the files.
