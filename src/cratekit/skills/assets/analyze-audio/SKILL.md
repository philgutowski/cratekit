---
name: analyze-audio
description: Analyse audio for tempo, drift and energy, score vocals by hand, and run the calibration around it. Use when a folder of new tracks has not been analysed, when somebody says analyse, calibrate, validate, restamp, re-rate the energy, or fit the threshold, when an analysis job is sitting in the queue and nothing is moving, or when a recalibration has to be carried across the back catalogue.
---

# Analysing audio

Four verbs. One measures, one fits a threshold, one scores the measuring, and
one carries a new threshold across everything already in the library.

Nothing here is required. Every one of these runs from the command line without
a skill installed, and this exists so the order and the traps are not something
a person has to rediscover.

## What a pass produces, and what it refuses to produce

A pass reads one file and returns a measured tempo, how far it drifts and an
energy level, and writes the drift and the energy to the file's tags with a mark saying the pass measured it, and its stem as the
title tag of a file that has none, a lossy marker in the stem set before it. It measures no key and
writes no head and no name: the key and the tempo a DJ reads in the head come
from rekordbox's own analysis after the visit, given to the title by `crate
analyze adopt`. The tempo is measured for the drift, which marks a track whose
tempo moves so rekordbox analyses it as such, and is never written. Energy is
what the routing verbs read when they decide where a track belongs.

A pass runs no vocal model. A new track's vocal level comes from rekordbox:
when it analyses the track with Vocal on, `crate analyze adopt` writes
rekordbox's own reading, the percent of frames rekordbox heard a voice in, with
a `voxdetector` tag saying `rekordbox` scored it, and gives the track the `vox`
My Tag when that percent reaches `analysis.rekordbox_vocal_cut` (10 by
default), filing it in the same write into its genre folder's `with vox`, or
naming why it could not. `crate analyze vocals` still scores a folder with Cratekit's model, by
hand, for a file that will never be analysed in rekordbox; it needs the
`vocals` extra, and writes `voxdetector` as `panns-cnn14`. Every verb holds
rekordbox's level to rekordbox's cut and the model's levels to the model's, so
the two never meet one number.

```bash
crate analyze run /path/to/staging
```

**No beat grid is ever written.** Not a tempo element, not a tempo tag, not an
average tempo field, not an analysis sidecar, in any container, and there is no
flag that changes this. The reason is arithmetic rather than taste: the detector
octave folds, so a confident wrong tempo seeds a grid at half or double time,
and every cue point and every loop already set against that track moves with it.
A wrong grid is worse than no grid. Import gridless and rekordbox derives tempo
and grid from the audio itself, which costs nothing to redo and is right more
often. The pass writes no number into a filename at all.

## Analysis is a job, and the job is the thing you drive

The verb queues the work and returns. It does not analyse anything inline, and
this is deliberate rather than an omission, because the analysis dependencies
are heavy and the supervising process refuses to import them. Queue, then drive,
then watch.

```bash
crate analyze run /path/to/staging
crate job resume JOB_ID
crate job show JOB_ID
```

The driver is a detached child process, so closing the terminal does not kill
the pass. Re-invoking the verb with the job identifier reports that job rather
than queueing a second one over the same folder, which is the difference between
asking how it is going and starting again.

```bash
crate analyze run /path/to/staging --job JOB_ID
crate job list --state running
crate job list --state queued --state blocked
```

`--state` repeats. A filter naming a state that does not exist refuses instead
of matching nothing, because a silently empty result looks exactly like a queue
that lost your job.

## Resume is a mark on the file, not a sidecar

A file the pass measured carries the tag `analyzed`, written in the same write
as its measures, and is skipped on the next pass. A file whose name carries a
complete key and tempo head is skipped too, since that is what a pass before
the mark left. A kill leaves each file either marked and finished or unmarked
and owed, so a killed driver needs no cleanup and running the same folder twice
is cheap. The unfinished tail is exactly the set of files with neither.

## Calibrate fits a threshold to this library's own data

A calibration is a description of one library, the spread of its energy and the
cut between its instrumentals and its vocal tracks, so it has to be fitted over
the library and not over one shelf of it. Fitted over a single genre folder it
still loads and every later restamp still succeeds, and the whole library ends
up rated on that folder's scale with nothing on screen to say so. Give it the
library root and `--recursive`.

```bash
crate analyze calibrate /path/to/library --recursive
crate analyze calibrate /path/to/library --recursive --sample 1000
crate analyze calibrate
```

It writes two small state files under the library root, the energy calibration
and the vocal cut, and nothing else: no audio file, no rename, no database. The
energy half measures a sample, 500 tracks unless `--sample` says otherwise, taken
at an even stride over the sorted walk, so the same library gives the same sample
every time and a big library costs no more than a small one. The vocal half reads
a tag per file, which is cheap, so it reads every track under the walk.

Only the library root, or the music folder under it, walked recursively counts
as the library. Anything else fails the `calibrate.sample` check and nothing is
measured or written. So does a walk that had to leave a folder out, a genre
folder that is a symbolic link or one the account cannot read, because that is a
fit over a library missing a genre. `--accept-partial` fits over what was walked
anyway, and the answer then carries a warning saying whose scale the numbers are
on, and the file records it. Both files are ALWAYS written under the configured
library root, whatever folder was fitted over, so do not use the flag to
calibrate some other library: it would overwrite this one's calibration with
that one's numbers.

The report comes back as a list of checks, each with its own status and its own
detail, and a check that has not got what it needs says so in its own row
instead of failing the whole verb. Running it bare is a legitimate move for the
same reason, it tells you what it wants without guessing.

```bash
crate --output json analyze calibrate /path/to/library --recursive
```

Reach for the JSON form when something other than a person is going to read the
answer, because the human rendering is free to change and the payload is not.

## Setting the with vox cut by hand

A fitted vocal cut can be tighter than your ears, and a cut chosen after
listening to named tracks is a legitimate answer. Set it directly:

```bash
crate analyze calibrate --vocal-cut 5
```

The cut is a presence score from 0 to 100, and anything outside that range, or
not a number, is refused with nothing written. This one does write: it records
the cut as set by hand with the date, reports the cut it replaced, and leaves the
energy calibration alone. It takes no folder, because fitting and setting in one
call would leave you guessing which one won. A later calibrate over a folder
replaces the hand cut and says so in its report. This is the model's cut: a
level rekordbox scored is held to `analysis.rekordbox_vocal_cut` in the
settings, and a calibration fits only the model's levels.

## Validate asks a different question from calibrate

Calibrate proposes a threshold from labelled data. Validate scores what the
analysers actually produce against labelled ground truth, which is the question
of whether the fitting worked, not the question of what the fit is.

```bash
crate analyze validate /path/to/labelled
```

Run this before spending a restamp on a new threshold. Validate is minutes and
writes nothing. Restamp is hours and writes to the back catalogue, so the cheap
check belongs in front of the expensive one.

## Restamp is the expensive half, and it writes

Restamp re-applies analysed values across tracks that were already analysed
under the old threshold. It queues like a run does, and its preconditions are
stricter because it writes both files and database metadata.

```bash
crate doctor
crate analyze restamp /path/to/library --recursive
crate job resume JOB_ID
```

`--recursive` queues every folder under the one you name as ONE resumable job,
which is what a back catalogue pass wants: without it the command reads only the
tracks sitting directly in that folder, and a library filed by genre needs one
invocation per folder. `analyze vocals` takes the same flag. A folder that is a
symbolic link is not walked, and the answer names the ones it left alone.

Check the health report first rather than finding out from a driver's log file.
Two of its rows decide whether a restamp can write at all. The library volume
has to be mounted, and the rekordbox application version has to match the pin
that was recorded deliberately. An unset or mismatched pin freezes every
database write by design rather than by breakage, and the health report names
which of the two you are looking at along with the fix.

Stopping one is a first class outcome rather than a failure:

```bash
crate job cancel JOB_ID
crate job show JOB_ID
```

A cancelled job reports as cancelled. It does not masquerade as a job that
broke, so the queue stays readable afterwards.

## When a run stops at a gate

A write can stop and ask a question rather than proceeding. If the guard cannot
read the cloud sync state, the run stops and names the gate, which is
`write.cloudsync.unreadable`, and its two options are proceed and abort.

The answer is a separate, recorded act with a named actor. It is not a flag on
the same invocation that discovered the question, and that is a rule rather than
an oversight, because one blanket affirmative would answer every gate in the
product at once.

```bash
crate run show RUN_ID
crate run decide RUN_ID write.cloudsync.unreadable proceed --actor a-person
```

The decision lives on the run, so the run is what carries it afterwards. The
root `--run` flag is how a later invocation continues a run that already holds
an answer, and a fresh run holds none, which is why re-queueing the same work is
not a way past a gate. Check what is already queued before adding to it.

```bash
crate job list --state queued
```

## After a restamp, the placement is stale

Energy changed, so where a track belongs changed with it. The analysis verbs do
not move anything. Re placing is a separate verb: it shows every track it will
add at an explicit gate, answered by a separate recorded act, and then queues a
job of its own for the same reason.

```bash
crate route resort
crate run decide RUN_ID route.resort.apply apply --actor NAME
crate --run RUN_ID route resort
crate job resume JOB_ID
crate report library /path/to/collection.xml
```

The last one is the read only sanity check, the library's own statistics
including the tempo spread and the gaps, and it answers whether the restamp
moved what you expected it to move.

## Why a verb refuses before it does any work

Analysis is a feature module sitting behind an extras group, so there are two
different ways it can be missing and they look nothing alike.

If the active profile does not switch the analysis module on, the verbs are not
built at all and the shell reports an unknown command. If the module is on but
its dependencies are not installed, the verb is present and refuses with the
name of the extra it needs.

```bash
crate profile show
crate profile set full
crate doctor
```

Changing the profile changes nothing else. It moves no files, migrates nothing,
and does not rewrite the routing tree.
