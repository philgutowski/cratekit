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

## 1. Copy the parts off the card

A night often exists only on the recorder's card. Work from a copy on the
computer, in a new folder, never on the card: the safety copy `master` keeps goes beside each
part, so a run on the card would put it on that same card. Keep the file
times with `-p`, since a recording with no date of its own is dated by them,
then compare every copy with its original:

```bash
cp -p /path/to/card/REC001.wav /path/to/card/REC002.wav /path/to/night/
shasum -a 256 /path/to/card/REC001.wav /path/to/card/REC002.wav /path/to/night/REC001.wav /path/to/night/REC002.wav
```

Each part's two sums must be the same. Copy a part again if they differ, and
go on only when all match. The card and what is on it stay as they are: when
to clear it is the person's own decision.

## 2. Master the recording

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

Read the finished job's warnings to the person:

- **the day it was recorded**, which the split takes its year from. If it is
  wrong, or the job says it is not known, pass `--year` when splitting.
- **dead air at the end**, if it names any: a suggested `CUT` time. It was kept,
  and is dropped only by a `CUT` row the person agrees to after listening from
  that time.
- **what was cut from the start of the first part**, which is how far the
  master's clock runs behind the recorder's.

A single recording that only needs one file per set can skip straight to the
next step once it is mastered.

## 3. Ask for the cue times and the event

Hand over the master first, and say that every cue time is read from the
master's clock, not from the raw parts. Name the offset: when 13 minutes 20
seconds were cut from the start, a moment the first part shows at 1:13:20 is at
1:00:00 in the master. A later part's times also move by everything kept
before it, so have the person play the master rather than work those out.

Then ask the person for:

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

## 4. Split the night into sets

```bash
crate master split /path/to/REC001_set_mastered.flac --cues /path/to/cues.tsv --event "Event, Town" --release 016 --artwork /path/to/cover.jpg
```

It refuses before writing anything when a start is past the end of the master,
the starts are out of order, a set is shorter than twice the fade (`--fade`, 1
second by default), the cue file is empty, or a file it would write already
exists (say `--overwrite` only when replacing them is meant). Read the refusal
back to the person and fix the cue file rather than guessing a time.

It writes a `FLAC` folder, the upload SoundCloud recommends. Only when the
person also wants an `MP3 320` folder, about a third of the size, for a slow
connection or for sharing, say `--formats flac,mp3`; the MP3s take most of the
time. The report names the year in the tags and where it came from: check it
with the person when the night ran into a new year. Each file fades in and out at its ends and is
otherwise the master's own samples.

## 5. Hand over the upload

Uploading stays the person's act, and the report ends with its steps. Read
them back, and read out every warning: a file over 4 GB uncompressed or 24
hours is one SoundCloud refuses, and the allowance line says whether the
account's plan covers the total length. Then, in this order:

1. The person drags every file of the `FLAC` folder onto SoundCloud's upload
   page at once; it becomes an album, each title taken from its file name.
2. The person drags the cover onto the artwork box.
3. A session may fill the text fields and the album link, if the person asks.
4. The person presses the button that publishes.
5. On the album's own page, after publishing, the release date is set;
   SoundCloud will not save an album edit without one.

Allow about an hour for a 4 GB night. The browser extension cannot place these
files, so a session never picks the files, and never uploads or publishes on
its own.
