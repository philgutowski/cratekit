---
name: rekordbox-visit
description: The one attended step Cratekit may not do itself. Open rekordbox and answer its Auto Analysis dialog when it shows every field of Phillip's standard and nothing else, or else analyse INBOX / Analyze with Analyze Tracks on those settings, wait for the analysis files, quit, check the result with crate analyze check, give the titles that differ, and those with no head, rekordbox's key and tempo with crate analyze adopt, and clear the analysed rows. Use in an attended session when a landing has left rows waiting for analysis, when Phillip asks for the rekordbox visit, or when a sync pass stops at the visit.
---

# The rekordbox visit

A native landing puts every row it adds into one playlist, INBOX / Analyze
(U166), and writes nothing about the audio: no tempo, no grid, no key. The
analysis is rekordbox's, and rekordbox is opened by an attended session and
by nothing else (CLAUDE.md, the standing constraints). This is that visit,
written so a session follows it without asking. At sitting 47 it took about
forty minutes and nine of Phillip's messages; every step below is one of
those messages.

**Attended only.** A cloud session, a job, a verb and a test never open
rekordbox or its background agent. If this session is not one Phillip is
present for, stop here. A sitting he started and granted the app access in
stays attended when he steps away, and then makes the visit by the background
route alone (step 1.6, U1215).

**Two paths, the short one first** (U319). With Auto Analysis on in
rekordbox's preferences, a launch brought to the front raises one dialog and
its OK analyses the waiting rows with no selection: the Auto Analysis path,
in step 2. With Auto Analysis off, or with that dialog not showing every
field of Phillip's standard, or showing any field set otherwise, the visit is
the Analyze Tracks path: select INBOX / Analyze and set every field by hand.
Both wait the same way, run rows marked `dyn` with Dynamic, end with the
shared Analysis Mode on Normal whenever a row lacks `dyn` (step 5), quit the
same way and end on the same check and clear. Where full screen control is
refused or times out, only the Auto Analysis path's dialog can run, with no
Dynamic run, and its `dyn` rows are left for the next visit (When full
screen control is refused or times out, near the end).

**The two dialogs share one Analysis Mode** (U954). Sitting 104 (A190)
measured it, while Vocal off was still the standard: the launch's Auto
Analysis dialog read Dynamic, every other field that standard, and the Analyze Tracks dialog then opened on the same
fields, because the last Analyze Tracks OK writes the mode both show.
Sitting 103 had ended on its Dynamic run, so it set up the next visit to
cancel. So **the visit's last OK is Normal** whenever the batch holds a row
without `dyn`: on the Analyze Tracks path the Dynamic run comes first and the
Normal run last, and on the Auto Analysis path a closing Normal run follows
the Dynamic run. A batch whose every row is `dyn`, or a visit that stops
between its Dynamic OK and its last Normal one, ends on Dynamic: record it,
and the next launch's dialog is cancelled by step 2's rule. `docs/solutions/workflow-issues/rekordboxs-auto-analysis-dialog-shows-the-mode-the-last-analyze-tracks-ok-wrote.md`
is the learning.

**Auto Analysis is on**, turned on at sitting 102 (A190) on Phillip's
answer to the question of 2026-11-21, so a launch brought to the front
raises the dialog and the Auto Analysis path is tried first. Whether it
stays on is his; the visit itself never turns it on or off.

The steps say what to do, not which tool does it. Desktop control is the
tool that drives rekordbox; the shell runs every `crate` verb and every
check.

## 1. Before rekordbox opens

Every one of these holds, or the visit does not start.

0. **The copy of Cratekit in use carries the verbs below.** `crate analyze
   check` landed after v0.4.0 (U167). If `crate analyze check --help` refuses
   an unknown verb, run every `crate` line here from a development checkout's
   own `.venv/bin/crate` until a release carries it, and say so in the record.

1. **No Cratekit job is running**, and no other session is driving the
   library. This lists none:

       crate job list --state running

2. **Both backup ages are under five days.** `crate doctor` shows them as
   `backup.age.files` and `backup.age.database`. At five days or more, or with
   either unknown, run `crate backup run` first, as CLAUDE.md's backup rule
   says, and read the ages again. A quick run or a skip resets the ages as a
   full one does, since each proves the remote holds the library; a failed
   run resets nothing. One refused `library-root-unproven` or
   `library-root-foreign` found no library at the root, most often the volume
   not mounted: mount it and run the backup again, and never reach for
   `--library-emptied`, which is for a library emptied on purpose.

3. **rekordbox and rekordboxAgent are both gone.** `crate doctor` reads
   `rekordbox.closed` as ok, and from the shell `pgrep -x rekordbox` and
   `pgrep -x rekordboxAgent` both print nothing.

4. **The desktop control lock is free.** If another session on the machine
   holds it, that session releases it by turning desktop control off for
   itself from `/mcp`. Never delete the lock file: the forced handover at
   sitting 46 left the server unable to take a screenshot.

5. **Something waits, and it waits in INBOX / Analyze.** Run the check before
   the visit and read its JSON:

       crate --output json analyze check

   Read `data.summary.scope` first. It must read `analyze`: any other scope
   means INBOX / Analyze is empty and the rows waiting are somewhere else, so
   stop and report what it named rather than analyse a playlist that holds
   none of them. Then the exit status:

   - It must exit 12 with `data.summary.not_analysed` above zero for the
     visit to go on, or 27 with a `data.summary.grids` count above zero under
     `variable`, `absent`, `missing` or `unreadable`, which is a run on the
     wrong settings that the visit's two runs analyse again, a `dyn` row in
     the Dynamic run and every other row in the Normal run. A title key
     or tempo that differs from rekordbox's never reads 27 (U327).
   - Exit 0 means nothing waits. With `data.summary.rows` above zero the rows
     are analysed, or gone from the collection (`data.summary.gone`), and
     were never cleared, so skip to the adopt and the clear in step 7; with none there is
     no visit to make.

   Write down three numbers from it: the batch the Analyze Tracks path's
   playlist count reads, which is `data.summary.analysed` plus
   `data.summary.not_analysed` (a row that left the collection is in
   `data.summary.rows` and in no count rekordbox shows);
   `data.summary.not_analysed`, which the Auto Analysis path's wait counts
   to, since Auto Analysis analyses only the rows rekordbox reads as not
   analysed; and the count of `data.summary.items` whose `dyn` is true, the
   rows the Dynamic run is for. The Analyze Tracks path's Normal run counts
   to the batch less that `dyn` count. A check that exited 27 has rows to
   analyse again, which Auto Analysis leaves alone, so that visit takes the Analyze
   Tracks path whatever the launch shows.

6. **Phillip is at the Mac** (U1137). Desktop control needs him to grant two
   things, the app access for rekordbox and then full screen control. So
   before the visit's first `request_access` for rekordbox, and before the
   request for full screen control when this sitting already holds that
   access, ask in chat whether he is at the Mac, unless his last message is
   under ten minutes old and came after the last request that was refused or
   went unanswered: say the visit is next and ask him to reply when he
   is there, so his reply is what sends the request and its card is waiting
   when he looks. A sync pass asked for the app access in its first minutes
   (U1215, the `crate-sync` skill's step 1), so there this ask is for full
   screen control alone, and comes only once every step that needs no screen
   is done (its step 6). Full screen control is asked for once and kept until
   the visit's last need of it.

   **With no reply in ten minutes**, or a request nobody answered, record it
   and send nothing more until he writes. With the app access held, take the
   background route (When full screen control is refused or times out, near
   the end); without it, there is no visit and the rows wait.

## 2. Open rekordbox: the Auto Analysis path first

**Auto Analysis is Phillip's standing setting, and the visit never changes
it.** It never turns Auto Analysis on or off and never opens rekordbox's
Analysis preference; it reads the fields only through the dialog below. The
fields a visit moves are those its runs set to the table in step 3: the
Analysis Mode, which each run's OK writes (the head of this skill), and
its last OK leaves it on Normal whenever the batch holds a row without
`dyn`; and Vocal, set on wherever a run's dialog opens on off.
Auto Analysis analyses every track rekordbox finds not analysed, by any
route, which is why it is his to choose.

**The dialog is equal only when it shows Vocal on**, the table's value in
step 3. Until rekordbox's own Analysis preference is changed, which the
trial card A243 (#1101) does once, the dialog is expected to show Vocal off:
that field differs, so step 2.4's rule cancels it and the Analyze Tracks path
sets the field. Whether a run's OK with Vocal on also moves the dialog's
Vocal, as it moves the mode, is not yet measured, so read the field at every
launch: Vocal on with every other field equal is equal.

Recorded before Phillip's decision of 2026-11-30, while Vocal off was his
standard, and kept as history. What sitting 101 measured (A33): with Auto Analysis on, a launch whose
window stayed in the background analysed nothing in two minutes; brought to
the front, it raised one dialog, "Analysis Setting ... Auto Analysis is
starting.", showing the analysis fields with OK and Cancel, and OK analysed
every row waiting, before anything was selected, on the preference's own
fields, its mode Normal among them. The preference itself was read back as
nine fields: high precision off, Normal, BPM range 78 to 155, BPM / Grid, KEY
and Phrase on, Vocal off, Cloud Analysis off, Radar Analysis on, with no CUE
field; sitting 102's read back showed CUE's "Set CUE during analysis" off.
Sitting 103 recorded the launch dialog's own fields: BPM / Grid
on (dimmed), High precision off, Analysis Mode Normal, BPM Range 78-155, KEY
on, Phrase on, Vocal off, CUE(Manual) off.

1. Write the marker the launch is measured from, before rekordbox opens:

       opened=$(mktemp -t rekordbox-visit.XXXXXX); echo "$opened"

2. Open rekordbox through desktop control, wait for its main window, bring
   it to the front, and take a screenshot. Wait a further thirty seconds with
   the window in front and take another.
3. **No dialog on either screenshot**: Auto Analysis is off, which it is
   only if Phillip turned it off since sitting 102. Take the Analyze
   Tracks path below.
4. **The dialog is showing**: read back every field of the table in step 3
   from the dialog's screenshot, one by one. A table field the dialog does
   not show is unread, and unread is not equal, CUE included: sitting 103's
   dialog showed CUE(Manual) and sitting 104 found its run set no cue, so a
   dialog that shows no CUE field is not the dialog measured and is
   cancelled. A field it shows that
   the table has no row for must read as the preference read back above
   (BPM range 78 to 155, Cloud Analysis off, Radar Analysis on); any other
   field it shows, or another value, is not equal.
   - **Every field equal, and the check in step 1.5 exited 12**: write the
     marker the wait counts from, as step 3 gives it, then press OK. Wait as
     step 4 says, with `expected` the `data.summary.not_analysed` count from
     step 1.5, not the batch. Then go to step 5.
   - **Any field differs or is unread**, or the check exited 27: press
     Cancel, never OK, and touch no field of the dialog. Then wait thirty
     seconds and count whether rekordbox wrote anyway:

         find "<the analysis store>" -name ANLZ0000.DAT -newer "<the path step 2.1 printed>" | wc -l

     Zero: Cancel held; take the Analyze Tracks path below. Above zero:
     Cancel did not stop it, and rekordbox is analysing on its own fields.
     Wait as step 4 says with `marker` the path step 2.1 printed and
     `expected` the `data.summary.not_analysed` count, so nothing is
     selected while it runs, then take the Analyze Tracks path below, whose
     two runs analyse every row of the batch again, the Normal run on the
     table's fields and the Dynamic run on them but its mode.
   - **A dialog reading Analysis Mode Dynamic** after a visit with `dyn`
     rows is this cause: that visit's last OK was its Dynamic run, which left
     the shared mode on Dynamic (U954, the note at the head of this skill).
     It is not equal: cancel it as above, and the Analyze Tracks path then
     sets every field, its last OK on Normal whenever a row lacks `dyn`.

   Record the dialog's fields as it showed them, its Analysis Mode among
   them, and which button was pressed, either way.
5. **A dialog that appears after the Analyze Tracks path has begun** is
   answered Cancel, never OK, and recorded.

### The Analyze Tracks path

1. In the tree, open Playlists, then the INBOX folder, then the playlist
   `Analyze` directly under it. Its track count matches the batch from step
   1.5; if it does not, stop and report both numbers.
2. **The Dynamic run first**, when step 1.5 counted rows whose `dyn` is
   true: make it now, steps 5.1 to 5.4, then come back here. With no `dyn`
   row there is none.
3. Select the rows without `dyn`: click one track in the list, then select
   all (Command A), then Command click each row carrying the My Tag `dyn` to
   take it out of the selection. The status line reads the batch less the
   `dyn` count; with no `dyn` row, the batch. The Normal run's selection is
   the rows whose `dyn` is false, so the two runs never overlap and no row
   is analysed twice. With every row marked `dyn` there is no Normal run, so
   go to step 6 and record that the visit ended on Dynamic.
4. Open Analyze Tracks on the selection (right click, Analyze Track).
   Click Analyze Track from a capture of the row menu, as step 3 says. Its
   OK, on the table's fields in step 3, is the visit's last, and leaves the
   shared Analysis Mode on Normal.

**No Reload Tags, for rows landed by v0.4.0 or later.** Since U163 a landed
row carries its artist, album, genre and year from the commit that made it,
so the visit is Analyze Tracks alone. Rows landed by an earlier copy carry
none of them until rekordbox reads the file: for those, run Reload Tags on
every row of the playlist first, before this path's step 2, as sitting 52
did.

## 3. Set and read back every field before OK

This table is the standard for both paths. The Auto Analysis dialog of step
2 is only read against it, never set. The Analyze Tracks dialog
opens on whatever the last run used, which at sitting 47 was
Dynamic, high precision on and KEY off, and that last run's mode is the one
the next launch's Auto Analysis dialog shows (sitting 104). Never trust it.
Set each field, then take a shell capture of the dialog, which shows to no
screenshot (Reading what a screenshot does not show, below), and read every
field back against this table before pressing OK. The Auto Analysis dialog
shows to a screenshot:

| Field | Set to |
|---|---|
| Analysis Mode | Normal |
| High precision | off |
| BPM / Grid | on |
| Phrase | on |
| KEY | on |
| Vocal | on |
| CUE | off |

These are Phillip's standard. **Vocal is on**, decided by him on 2026-11-30,
reversing his answer of 2026-11-01 (R-1124): rekordbox's own vocal reading
replaces the vocal model's (U971 to U974), so every row is analysed with it.
Every run of the visit takes these fields, the Dynamic run and the closing
Normal run included.

**The Analysis Mode list opens only while the mouse is held down on it.** A
click does nothing. Press and hold on the control, move to the item while
still holding, and release on it, each place read from a capture of the
dialog and scaled. Read the control back afterwards, since a
release in the wrong place leaves the old value showing.

**Analyze Track is clicked from a capture of the row menu, never reached by
keys** (U1148). The row menu opened on one selected row starts on `Load`,
enabled, so Down then Return does not reach Analyze Track; on several rows
`Load` is dimmed and it does, so a key press reaches a different item by the
count of rows selected. The row menu and the Analyze Tracks dialog show only
to a shell capture (see Reading what a screenshot does not show, below).
Right click the selection, capture the screen from the shell, read where
`Analyze Track` is in the capture, and click it there, scaled to the
screenshot's coordinates. Then capture again, and **never press and hold
until a capture shows the Analysis Setting dialog**, the Analyze Tracks
dialog's title: at sitting 133 Down and Return left a single row's menu
open, and the held press meant for the Analysis Mode control landed on the
menu. A held press that finds the menu still open is released over an empty
part of the window, so nothing is chosen; capture again and click Analyze
Track where the capture shows it.

Just before pressing OK, write the marker the wait counts from:

    marker=$(mktemp -t rekordbox-visit.XXXXXX); echo "$marker"

Then press OK. The path it printed is the marker the wait in step 4 needs.
On the Auto Analysis path the same line is run just before that dialog's OK.

**A run started on the wrong settings has no cancel that works.** Quit
rekordbox from its application menu (step 6), confirm both processes gone,
and start again from step 1.5, so the check is read again before step 2:
the rows the wrong run analysed are no longer waiting, which Auto Analysis
would leave alone, and a grid it made wrong reads 27, which takes the
Analyze Tracks path. Their second run overwrites what the first wrote.

## 4. Wait by counting analysis files, never by sleeping on a guess

Each track rekordbox finishes writes an `ANLZ0000.DAT` into the analysis
store, `share/PIONEER/USBANLZ` beside the configured database
(`library.db_path` in Cratekit's configuration). For a library on its own
volume that is `PIONEER/Master/share/PIONEER/USBANLZ` under the volume root.
Run this as a background job that notifies when it exits. A background job
is its own shell and does not see step 3's variable, so fill in all three:
`store` that directory, `expected` the count the run selected, and `marker`
the path step 3 printed. On the Analyze Tracks path's Normal run that is the
batch from step 1.5 less its `dyn` count; on the Auto Analysis path
`expected` is `data.summary.not_analysed`, as step 2 says; step 5 gives its
own runs':

    store="<the analysis store>"; expected=<the count the run selected>; marker="<the path step 3 printed>"
    last=-1; quiet=0
    while :; do
      n=$(find "$store" -name ANLZ0000.DAT -newer "$marker" | wc -l | tr -d ' ')
      if [ "$n" = "$last" ]; then quiet=$((quiet + 5)); else quiet=0; last=$n; fi
      if [ "$n" -ge "$expected" ] && [ "$quiet" -ge 20 ]; then echo "done: $n of $expected"; exit 0; fi
      if [ "$quiet" -ge 300 ]; then echo "stalled: $n of $expected"; exit 1; fi
      sleep 5
    done

It ends when the count reaches `expected` and the store has been quiet for
twenty seconds. It counts `ANLZ0000.DAT` files only. Whether rekordbox writes
its vocal section into the `.2EX` before or after the `.DAT` is not known,
so a row the wait counted may not carry its vocal reading yet; the trial card
A243 (#1101) measures it, and step 7 names any row without one. Auto Analysis also analyses any other row rekordbox finds not
analysed, so on that path the count can pass `expected`; the quiet still ends
the wait, and the check in step 7 reads the batch's own rows. Roughly five seconds a track. `-newer` reads the modification
time, so a file rewritten by the run counts as well as a new one. **A stall**,
five minutes with no file written short of `expected`, means look at the
screen: a dialog rekordbox raised, or a run that stopped. Report what it shows
and do not quit until the screen has been read.

## 5. The Dynamic run for rows marked dyn, and the mode left on Normal

Only when step 1.5 counted rows whose `dyn` is true. A row is marked by a My
Tag value named `dyn`, which a native landing writes for a track whose tempo
moves (U157).

Its place in the visit is set by the shared Analysis Mode (the note at the
head of this skill), so the visit's last OK is Normal whenever a row lacks
`dyn`:

- **On the Analyze Tracks path it comes first**, at that path's step 2,
  steps 5.1 to 5.4 only; the Normal run on the rows without `dyn` follows
  it, and after that run's wait the visit goes on to step 6.
- **On the Auto Analysis path it comes after the Auto Analysis OK**, which
  analysed every waiting row on Normal before anything was selected, and
  step 5.5, the closing Normal run, follows it.

1. In INBOX / Analyze, select the rows carrying the My Tag `dyn`: a click on
   one and Command clicks on each other, since the track list's filter
   offers no My Tag (sitting 104). On the Auto Analysis path nothing is open
   yet: open the playlist as the Analyze Tracks path's first step says. The
   count equals the `dyn` count from step 1.5, or stop and report both.
2. Analyze Tracks with every field as the table in step 3 says, Vocal on
   among them, except Analysis Mode, which is **Dynamic**, set with the same held press and read
   back. Open it from the row menu by a capture, clicking Analyze Track where
   the capture shows it, and press and hold only once a capture shows the
   Analysis Setting dialog, as step 3 says.
3. Write a new marker just before OK and wait as step 4 says, with `expected`
   the `dyn` count.
4. Click one row to end the selection, so the next run starts from none.
5. **The closing Normal run, on the Auto Analysis path only**, the step
   that leaves Normal set. Click one row of INBOX / Analyze without the My
   Tag `dyn`, and open Analyze Tracks on it with every
   field as the table in step 3 says, Vocal on among them, Analysis Mode **Normal**, set with the
   same held press and read back. Its row menu, on one row, opens on `Load`,
   so Down and Return never reach Analyze Track: capture the menu, click
   Analyze Track where the capture shows it, and press and hold only once a
   capture shows the Analysis Setting dialog, as step 3 says. Write a new marker just before OK and wait
   as step 4 says, with `expected` 1. That row is analysed again on the
   standard's fields, the ones the Auto Analysis dialog showed equal, and
   this OK, the visit's last, leaves
   the shared mode on Normal. With every row of the batch marked `dyn` there
   is no row for it: skip it, and record that the visit ended on Dynamic, so
   the next launch's dialog reads Dynamic and step 2 cancels it.

Record in the sitting record how each selection was made.

## 6. Quit and confirm both processes gone

Quit from the application menu (rekordbox, Quit rekordbox), never by killing
the process. Then wait until both of these print nothing, checking every few
seconds, since the agent can outlive the window:

    pgrep -x rekordbox
    pgrep -x rekordboxAgent

No verb runs until both are gone. If the agent is still running after two
minutes, report it rather than kill it.

## 7. Check the result, adopt rekordbox's answer, then clear the analysed rows

    crate --output json analyze check

`data.summary.scope` must still read `analyze`. Any other scope means the
playlist was emptied while rekordbox was open, by another session or a clear
nobody here ran, so its verdict is over other rows: stop and report it.
Otherwise the exit status is the verdict:

- **0, done.** Every row analysed and every grid one tempo (or moving on a row
  marked `dyn`). Titles whose key or tempo differs from rekordbox's are
  counted in `data.summary.differs` and never hold the visit; the adopt below
  gives them rekordbox's. Titles with no head in the title or the file name,
  which rekordbox keyed, are counted in `data.summary.headless`, every row a
  landing since U343 added, since `analyze run` writes no head; the adopt
  below plans each a head built from rekordbox's key and tempo, and names any
  it leaves. The check reports the Key column and does not judge it, so
  read it here: `data.summary.key_filled` must equal
  `data.summary.analysed`. A row with the Key column empty was analysed with
  KEY off, by an Auto Analysis on other fields or a run before this visit:
  stop and report the rows its message names, and clear nothing. Otherwise
  go on to the adopt below.
- **12, waiting.** Rows are still not analysed. Stop and report the rows it
  names. Nothing is cleared, and the playlist keeps them for the next visit.
- **27, suspect.** What rekordbox wrote looks wrong: a variable grid on a row
  not marked `dyn`, or a grid the check could not read. Stop and report its
  message and its steps, and clear nothing. Keys that differ never read 27:
  Phillip decided on 2026-11-22 that where a title's key or tempo differs
  from rekordbox's, rekordbox's wins, and the adopt below writes it. Reload
  Tags is never run on these rows, since it puts the file's key over
  rekordbox's.

**rekordbox's vocal reading, whatever the exit status** (U971).
`data.summary.rekordbox_vocal` counts the analysed rows by how their
reading reads: `read`, `absent`, `missing` or `unreadable`. Every analysed
row whose `rekordbox_vocal.state` in `data.summary.items` is `absent`,
`missing` or `unreadable` is named in the sitting record, by its title and
that state. It never stops the visit and never holds the adopt or the
clear; the adopt below takes every `read` row's reading (U973).

On done, give every title that differs rekordbox's key and tempo, and every
title with no head one built from them (`stamped`, U342), before the clear,
while the rows are still in INBOX / Analyze:

    crate --output json analyze adopt

It needs the backup acknowledgment, which the session mints with `crate
session ack --as session` as CLAUDE.md's backup acknowledgment rule says, the
clear below reading the same one, and stops at its own gate, `analyze.adopt.confirm`, listing every row before and after with
its key relation and tempo, and its vocal level before and after and whether
it gains `vox` (U973). It writes the row's title in the database and the
file's title tag and key tag; on a row rekordbox read with Vocal on, the
file's `voxlevel` and a `voxdetector` of `rekordbox`, and the `vox` My Tag
where the level reaches rekordbox's cut, 10 by default; never the Key or BPM
columns, a grid, a vocal gender or a file name. A sync pass scores no vocals
(U974), so this is where a newly landed row first gets a level and `vox`. That gate is a database write, so it is answered by CLAUDE.md's
rehearsal rule, and every row it writes rewrites what was there, so it is
rehearsed every time, by the verb itself (U1138), before the live gate is
answered, with the same scope and `--leave` rows:

    crate --output json analyze adopt --rehearse

It copies the database, the library state and each scope row's analysis
folder (`share/PIONEER/USBANLZ`) into a scratch area of its own run, plans on
the copy, records the plan's digest, removes the area and writes nothing; the
screen names what it copied and its size. **The rehearsal stops short of the
apply**, since the copy's rows name the real files and an apply on the copy
would write their tags. A copy short of an analysis folder the live library
holds is refused `rehearsal-copy-incomplete` rather than planned differently:
stop and report it. `data.totals.rehearsal` says whether the copy's plan
equals the live one. The live gate then shows `rehearsal_verdict`, `equal` or
`differs-in-writes` with the differing lines under `rehearsal differs`, and
an apply over anything but `equal` is refused `rehearsal-required` naming the
command to run; when the verdict is `equal`, answer the live gate as the
session:

    crate run decide --actor session --continue RUN_ID analyze.adopt.confirm apply

Read the answer: `data.totals.written` rows took rekordbox's, and every row
left is named with why in the warnings. A file it could not write keeps its
row's old title and is named; report it. With `data.summary.differs` at zero
and no title without a head the plan writes nothing, and the gate is still
answered, ending as a no op; `data.totals.outcomes.stamped` counts the titles
the plan gives a head, and the `adopt-heads-written` warning how many of them
took it. An
`adopt-scope-empty` warning means INBOX / Analyze is absent or holds no row, so
nothing was planned: after a check whose scope read `analyze` that is a stop,
so report it. The visit adopts over its landing only;
`crate analyze adopt --library` (U1018) is the same verb over every analysed
title in the collection, for a title audit of the whole library that Phillip asks for, never
a step of this visit; it also gives rekordbox's vocal level to each row whose
file, inside the library root, carries none, the `no-level` rows `crate audit
vocals` names `read` (U1031). Over INBOX / Analyze, an intake tree that cannot be read
refuses before the gate with its own reason: stop and report it. An exit with `analyze-adopt-unwritten`
means the named files did not take what was planned, each named with what its
row kept (its old title, or its old vocal level and no new `vox`), and the
rest landed, with every row left still named in the warnings:
report them and go on to the clear. The vocal half's warnings go in the
sitting record as they read: `adopt-vocal-unread` names the rows with no
reading and their state, `adopt-vox-under-cut` the rows tagged `vox` that
keep it under the cut, `adopt-vox-not-gained` the rows that clear it and why
none gained it, and `adopt-vox-to-file`, only when a row that gained `vox` was
left out of its genre folder's `with vox`, each such row with why, which the
sync pass's closing report names. **The clear is
rehearsed after the live adopt**, since the clear's digest covers each row's
title and a rehearsal before it rehearses the old titles. Then take the
analysed rows out of the playlist:

    crate inbox analyzed

A row marked `dyn` whose grid reads one tempo is named by the check's warning
`analysis-check-dyn-constant` and listed in `data.summary.dyn_constant`. If
this visit gave it its Dynamic run, it clears with the rest, since a Dynamic
run can find one tempo. If the visit could not make its Dynamic run, leave it
for the next visit with `--leave CONTENT_ID`, once per row, on the rehearsal
and on the run that applies alike (U1154), and record it.

It needs the backup acknowledgment, which the session mints with `crate
session ack --as session` as CLAUDE.md's backup acknowledgment rule says, and
it stops at its own gate,
`inbox.analyzed.approve`. That gate is a database write, so it is answered by
CLAUDE.md's rehearsal rule, and since every item it writes removes a
membership, it is rehearsed every time, by the verb itself (U1138):

    crate --output json inbox analyzed --rehearse

It writes the clear on a copy of the database and the library state in a
scratch area of its own run, reads it back, checks the copy, records the
digest and removes the area, on success and on failure, writing nothing live;
the screen names what it copied and its size. No copy is built by hand. The
live gate shows `rehearsal_verdict`, `equal` or the differing lines, and an
apply over anything but `equal` is refused `rehearsal-required`; when it is
`equal`, answer the live gate as the session:

    crate run decide --actor session --continue RUN_ID inbox.analyzed.approve apply

It reads INBOX / Analyze back, which then holds only the rows still waiting
and the rows left with `--leave`: none, after a visit that ended done and
left none. A row that left the collection stays,
named as removed, and the record says so.

**Then check that every row that gained `vox` was filed, every time** (decided
by Phillip on 2026-12-19, "make sure its automatic next time"). The adopt
files each row it gives `vox` into its genre folder's `with vox` in its own
write (U1158), the places derived as `crate route resort` derives them, so
there is no step to remember: its answer counts the memberships it added
(`data.totals.changes.with_vox`, and `adopt-heads-written` reads them back).
**With no `adopt-vox-to-file` in the adopt's answer, every row was placed**:
record the count and go on, with no resort. `adopt-vox-to-file` appears only
when a row was left, each named by its folder and with why: no `with vox`
playlist in its genre folder or no genre folder, which a resort makes; a
library with no vocal calibration or no genre tree, a file outside the music
folder, a file that is not the row's alone, or a `with vox` that is not an
ordinary playlist, which no resort settles, so record it, say it in the
sitting record and go on; a refusal of the derivation, named by its reason, or
a place the write could not reach (`not-placed`), which a resort may settle. When it names a row a resort
can file, run `crate route resort` before the visit ends, never leaving it to a
question or the next pass. It rehearses every write by itself (U1138):

    crate --output json route resort --rehearse
    crate --output json route resort

The second stops at `route.resort.apply`; when its `rehearsal_verdict` reads
`equal`, answer it as the session:

    crate run decide --actor session --continue RUN_ID route.resort.apply apply

That answer only queues the job. Run the job **under the answered run**, or
it plans again and stops at a fresh gate (`gate-sibling-run`):

    crate --output json --run RUN_ID route resort --job JOB_ID

Its `membership-left-behind` and `vocal-membership-untagged` warnings name
older memberships the verb never removes; record their counts, and act on
neither. With no row left by the adopt, skip it and say so.

## Reading what a screenshot does not show

Desktop control's full screen screenshot shows the Auto Analysis dialog and
the Import Track file panel, but not the row menu or the Analyze Tracks
dialog (sitting 133). Read those two from a shell capture, `screencapture -x
-C -t png <file>`, after each action that opens or changes them.

**The capture's scale is measured once, never assumed.** While the
screenshot works, clicks take its coordinates; when it fails, the next
section's mapping applies instead. A capture holds the
display's full pixels and the screenshot is smaller, so a point read in the
capture is multiplied by the screenshot's width over the capture's width
before it is clicked. Measure both widths at the first capture of the
session, and measure again on another display. As an example, on the Mac of
sitting 133 a capture 3024 pixels wide mapped to a screenshot 1372 wide, a
factor of about 0.4537; that figure belongs to that display alone.

## When desktop control cannot take a screenshot

The clicks still work, so do not stop with rekordbox open. Take the picture
from the shell after each action, `screencapture -x -C -t png <file>`, and
read that file. With no server screenshot, click coordinates are the
capture's own pixels, scaled by the factor the image reader states when it
downsamples. Check the mapping once per session before the first click: move
the mouse to a known point, capture with the cursor, and read where the tip
landed. `docs/solutions/workflow-issues/desktop-controls-screenshot-can-fail-while-its-clicks-work-so-the-shell-capture-is-the-eyes-and-its-pixels-are-the-coordinates.md`
is the learning and has the measured numbers.

## When full screen control is refused or times out

Desktop control's full screen access can be refused, its request can time out
unanswered, or step 1.6's ask can go ten minutes with no reply, which
sends no request (U1215). With the app access for rekordbox held, the visit
then has a background route through the app tools, which drive rekordbox's
windows without taking the screen. It is still the
attended visit: it changes no check in step 1, step 1.6 among them, whose last
paragraph is what sends an unanswered visit here, and a
cloud session, a job, a verb and a test still never open rekordbox. It also
changes nothing in the wait, the check, the adopt or the clear beyond what
this section says.

**What works on this route**, as one sitting measured it:

- `open_application` launches rekordbox.
- The Auto Analysis dialog shows as its own window, which `app_screenshot`
  reads, so step 2.4 reads back every field from that picture with the same
  rule: every field equal, or Cancel.
- `app_click` on the dialog's OK analyses the waiting rows, and the wait is
  step 4's, with `expected` the `data.summary.not_analysed` count.
- A click on a folder's triangle in the playlist tree folds or unfolds it, so
  folding the upper folders brings the lower ones into view (sitting 137).
- The track search takes its text by `app_type` and then a Return key, which
  is how a row is found to read it.
- Quit works through `app_menu`, rekordbox, Quit rekordbox, and step 6 then
  confirms both processes gone as it always does.

**What does not work**: Track, Analyze Track reads disabled while rekordbox
is in the background, so this route has no Analyze Tracks dialog. There is no
Dynamic run, no closing Normal run and no Analyze Tracks path. So:

- With no dialog, with a dialog that is not equal, or with a check in step
  1.5 that exited 27, each of which step 2.4 answers Cancel, nothing is
  analysed on this route: quit, and leave the rows for a visit with full
  screen control. If Cancel did not hold, wait as step 2.4 says before
  quitting, then run the check and record it, adopt and clear nothing, and
  record every row it analysed as owed a run on the table's fields, since
  those rows then read analysed and the next visit's step 1.5 would skip
  them to the clear.
- **The clear leaves every `dyn` row**: after the check and the adopt, run
  `crate inbox analyzed` with `--leave CONTENT_ID` once for every row of
  step 1.5's `data.summary.items` whose `dyn` is true, on the rehearsal and
  on the run that applies alike (U1154), so those rows stay in INBOX /
  Analyze for a visit that can make their Dynamic run.
- The record and the visit's report, the sync pass's closing report among
  them, name each row left this way, by its title, as owed a Dynamic run.
- The record notes the shared Analysis Mode the visit left: Normal after
  the dialog's OK, since no Analyze Tracks OK ran and that OK was pressed
  only on a dialog reading Normal; after a Cancel, the mode the dialog
  showed, Dynamic included.

**The playlist tree is read here, never changed** (sitting 137): a playlist
row cannot be selected and the tree does not scroll, so Delete Playlist, and
anything else that starts from a selected playlist, needs full screen
control. Where Phillip asked for one, leave it, name it in the record, and
name the permission in the question that offers it again.

A hand import is not measured on this route, so none is made on it; say so
if Phillip asked for one.

## A hand import Phillip asks for

Only when Phillip asks, in this sitting, for a file he names imported by
hand; the visit imports nothing on its own. It goes where the shared Analysis
Mode reads Normal and no run is waiting on it, so the visit's last OK stays
Normal, the closing Normal run or the Analyze Tracks path's Normal run: on
the Auto Analysis path after that path's wait and before the Dynamic run, or
before step 6 with no `dyn` row, on the Analyze Tracks path after the Normal run's
wait and before step 6. An Analyze Tracks visit with no Normal run, every
row marked `dyn`, leaves the mode on Dynamic, so it makes no hand import and
says why. Import through the menu bar, File, Import, Import
Track; in its file panel open Go to Folder (Command Shift G), type the file's
path and choose the file. Select Collection in the tree first and read its count in the
status line before and after: it rises by one. Whether rekordbox analysed the file on
import is read off its row, never assumed, since one sitting saw it analysed
and another did not. A dialog that appears is answered Cancel, never OK, and
recorded. The file is not one of the batch's rows: let its row settle,
analysed or not, before the next run's marker is written or rekordbox is
quit, so no wait counts a file of the import's and no analysis is cut off.

**It is recorded**: the file's name, where in the visit it went, the
collection's count before and after, any dialog, and whether its row reads
analysed.

## What to record

One row per step in the sitting record in `docs/cutover.md`: the pre check's
three numbers; the Analysis Mode the launch's Auto Analysis dialog showed, or
that no dialog showed; which path ran and why (no dialog, a dialog whose fields were
equal, or one cancelled, with the field that differed or went unread, and
whether rekordbox wrote after Cancel); the settings read back from the
dialog, field by field; the
wait's result and how long it took; the Dynamic run if there was one, whether
every row marked `dyn` had it, and each row left with `--leave` and why, the
runs in the order they ran and the Analysis Mode the last OK set; both
processes confirmed gone; on the background route, that it ran and why,
each `dyn` row left owed a Dynamic run, and the Analysis Mode it left;
`crate analyze check`'s verdict, grids, key
agreement and the titles that differ; the rows with no vocal reading, each
with its state; `crate analyze adopt`'s rehearsed and
live digests, the rows written, the vocal levels written and the rows that
gained `vox`, the `with vox` memberships it added and the rows it left out of one with why, and the rows left; any resort's rehearsed and live digests and the adds it made; the clear's rehearsed and
live digests and what it read back; a hand import Phillip asked for, as
its own section says. A
visit that stopped records where and what the screen or the verb said.
