---
name: crate-sync
description: One command from the streaming account's new music to filed and analysed in rekordbox. Runs the whole sync pass in an attended session, preflight, crate sync land, the rehearsed landing, the paired playlists kept the same list, the account's marks and filing and the tracks taken off a downloaded playlist, every step that needs no screen, and only then the rekordbox visit and its check, then the account mirror of INBOX and the tree, and ends on one report, deciding by the standing rules in CLAUDE.md and asking Phillip only what no rule answers, batched at the end. Use when Phillip says /crate-sync, sync, run a pass, or bring in the new music.
---

# One command sync

Phillip's definition of done, set on 2026-10-27: he runs one sync, and his
latest playlists and hearts are downloaded, tagged, named, analysed on his
standard settings and filed in rekordbox, in a logical folder on the volume
and logical playlists in rekordbox. Sitting 47 reached that state after 25
messages from him over about three hours for 116 tracks;
`docs/plans/2026-10-27-one-command-sync.md` traces every one of them. This
skill is that pass with the messages taken out.

**Attended only.** The pass ends in the rekordbox visit, and rekordbox is
opened by an attended session and by nothing else (CLAUDE.md, the standing
constraints). A cloud session, a job and a test never run this skill.

**Decide, do not ask.** Every stop below is answered by a rule in CLAUDE.md:
the backup rule, the rehearsal rule, the acknowledgment rule, the actor
`session` on every gate. A question goes to Phillip only when no rule answers
it, such as a new vocal cut or a genre for a word the taxonomy does not know,
and every such question waits for the closing report, so the pass never stops
mid run to ask. The one thing said to Phillip mid run asks no decision: step
6's presence ask, whether he is at the Mac, before the visit asks for the
screen.

**Every permission is named up front** (U1215), on Phillip's words, "Always
ask for all the permissions you need up front." Step 1 opens with the whole
list and asks for the app access in the first minutes, so he answers there
and can walk away. No step may wait behind an unanswered dialog (U1148), so a
request goes out only straight after a message of his, the app access beside
work already running and full screen control with no step of the pass running.

**Every step that needs no screen runs before the visit** (U1137). At sitting
131 the visit's desktop control request waited unanswered for about eleven of
the pass's twelve hours while the pairs, the review questions, the marks, the
filing, `sync removed` and both swipe steps, none of which opens rekordbox,
waited behind it. So the order is the landing (steps 2 and 3), the pairs
(step 4), the account's tail (step 5), and only then the visit (step 6),
which `crate analyze adopt`, `crate inbox analyzed`, `crate inbox rotate` and
any `crate route resort` follow, and last the account mirror, which the pass
leaves waiting at its gate (`crate organize --only mirror --if-writes`), so
the account's INBOX and tree match rekordbox's. The shipped `sync-and-publish` skill
(`src/cratekit/skills/assets/sync-and-publish/SKILL.md`) explains the queue,
the cursors and the gates the pass meets; read it there rather than here.

Run every `crate` line with `--output json` when the next step reads a field
from it; the field names below are the JSON's.

## 1. Preflight

**Open with one message that lists every permission the pass may need**
(U1215), each with why and when, before any check below:

- **App access for rekordbox**, for the visit. Its card comes in the next few
  minutes, item 5 below.
- **Full screen control**, for the visit's dialogs and menus. It takes the
  screen and is given back after use, so it is asked for once, at the visit
  (step 6), never now.
- **A keychain prompt**, possible when a `crate` command first reads the
  account's credentials, most likely in the first minutes. The answer is
  Always Allow.
- **The gates**, nothing to answer: CLAUDE.md already gives the session a
  standing yes to answer each as `session`, under its rules, and what those
  rules stop still stops.

The message asks him for no reply, and the checks go on under it. Items 1 to 4
hold, or the pass does not start; a refusal or no answer at item 5 never stops
the pass.

1. **The copy of Cratekit in use carries the verbs below.** `crate sync land
   --help` and `crate analyze check --help` both answer. If either refuses an
   unknown verb, run every `crate` line from a development checkout's own
   `.venv/bin/crate` until a release carries it, and say so in the report.
2. **Nothing else holds the library.** No Cratekit job is running and no other
   session is driving the library. This lists none:

       crate job list --state running

3. **The backups are fresh enough.** `crate doctor` shows `backup.age.files`
   and `backup.age.database`. At five days or more, or with either unknown,
   a backup is owed first, as CLAUDE.md's backup rule says: read item 4, start
   it as item 5 says, and read the ages again when it ends. Step 2 waits for
   that. Under five days, no backup. A backup over a library that barely
   changed is quick or skipped, and both reset the ages as a full one does;
   one that fails resets nothing, and the next is a full check. One refused
   `library-root-unproven` or `library-root-foreign` found no library at the
   root, most often the volume not mounted, and resets nothing: mount the
   library's volume and run it again. Never pass `--library-emptied` unless
   Phillip says he emptied the library on purpose.
4. **rekordbox is closed.** `crate doctor` reads `rekordbox.closed` as ok.
   It stays closed through the sync, the intake and the missing list. When the
   pass's `sync.land.rekordbox` row (a progress line before the download) says
   rekordbox may be opened, a pass over 30 tracks, tell Phillip he may open it
   for the download and the tail, and that it must be quit again, the agent
   gone, before the rehearsal (U1149). At 30 or fewer it stays closed.
5. **The app access goes out now, beside work already running** (U1215).
   First start in the background the next command that needs no screen: the
   backup when item 3 calls for one (`crate backup run` only queues, so drive
   the job it prints with `crate backup run --job ID` under `nohup`), or else
   what step 2 says to run once the night's record is read: the pass, the
   night's pass continued, or its landing where step 3 answers it, under
   every rule there. Where a rule stops all of these, send nothing and record
   that. Only once it runs, send `request_access` for rekordbox, and only
   while Phillip's last message is under ten minutes old, so he is there to
   see the card. Sitting 137 saw that grant last the session. It opens
   nothing: rekordbox stays closed as item 4 says.

   - **Already held**, as in an attended orchestrator's sitting that asked at
     readiness: send nothing, and record that this sitting holds it.
   - **Granted**: record that this sitting holds it, and go on.
   - **Refused, or nobody answered**: record it with the time and go on with
     the pass. It is **never sent again until he writes**; step 6 says what
     the visit does then.
   - **His last message is older**, in a pass resumed or left running: send
     nothing, record that, and leave the request to step 6.

## 2. The pass, to its landing gate

**First, from a waiting night pass (U293).** A night pass, `crate sync
night`, may already have taken the pass to its gate while nobody watched;
`crate schedule install` puts it on launchd to run once a day at any hour, `crate
schedule show` says whether it is installed and loaded, and `crate schedule
remove` takes it away (U295). Read its record, which runs nothing:

    crate --output json sync night --last

and branch on `data.summary.night.outcome`:

- **`waiting-at-gate`.** The night's pass is downloaded, tagged, analysed and
  named and its landing waits at `intake.land.native`. Skip the pass below
  and go to step 3 with `STAGING` from `data.summary.night.staging`, `PASS`
  from `data.summary.night.land_name` and `GATE_RUN` from
  `data.summary.night.gate_run`; for the report, `data.summary.night.pass_run`
  is the pass and `data.summary.night.download_refused` the tracks the
  download refused, which step 2's own reading would otherwise have given.
- **`waiting-at-acknowledgment`.** Mint the acknowledgment as below, then
  continue the night's pass with `crate --output json sync land --pass-run
  PASS_RUN`, the run in `data.summary.night.pass_run`, and read it as below.
- **`started` with `running` true.** The night's pass is running now; wait for
  it to end and read the record again.
- **`stopped` with `reason` `internal-error`, a `fault_file` or a
  `fault_unwritten`, or `started` with `running` false, and a `pass_run`**
  (U1226). A fault or a kill ended the night's pass and left what it staged:
  continue it with the command in
  `data.summary.night.next`, and read it as below. Put
  `data.summary.night.cause` and `step` in the report, never the traceback in
  `fault_file`, which stays on the Mac.
- **Anything else**, or no record: run the pass below. A night that stopped
  or was refused says why in `data.summary.night.line`; carry it into the
  report. `settled` means the night's pass has landed since, by its native
  landing's record.

    crate --output json sync land

**Only some playlists (U1167).** When Phillip asks to land just some new
account playlists, not a full pass, run the same pass with one `--only` per
playlist, each its URL, its id or its exact name on the account:

    crate --output json sync land --only "FIRST PLAYLIST" --only "SECOND PLAYLIST"

For one playlist, `crate intake playlist REF --as-pass` (U1184) is the same
pass, its envelope and its ways on `sync land`'s.

It is an ordinary pass over those playlists, so everything below holds as
written: their INBOX playlists (none for one that lives in a working folder,
U1239), twins, marks and filing are a full pass's,
and the next full pass does not take them again. Like every pass, it also
lists and lands the tracks earlier taken playlists still owe, into their own
INBOX playlists, and it leaves the downloads `crate organize` and `sync pair`
queued for the next full pass. Never build the route by
hand (`intake playlist` without `--as-pass`, `intake missing`, `acquire
download`, `intake land`),
which lands one batch with no INBOX playlist per account playlist, no twin
and no mark. A refusal `sync-only-refused` names each playlist it cannot take
and has queued nothing. Where an earlier pass holds a named playlist, a step
names that pass's `crate sync land --pass-run`, the way it lands, or its mark
when that pass already landed; where a job
queued by hand holds it, a step names how to cancel that job, after which
the same `--only` takes it as a pass. Every way on a stopped `--only` pass
prints keeps its `--only`; never run a pass without it in its place. Carry
the refusal into the report.
`data.summary.only.left` of the run that started the pass names the new
playlists left for the next pass, which the report lists; keep it, since a
pass continued with `--pass-run` alone, as any pass is, does not list the
account again and carries `only.taken` with no `left`.

One verb runs the whole pass: `sync all`, the intake jobs it queued, the
missing list, the download, then the tail of `tag folder`, `tag guess`,
`analyze run`, `analyze restamp` and `name apply` over the staging folder, the
landing rehearsed on a disposable copy of its own (U964) when the rehearsal
rule requires it (U1092), and the live landing
planned and stopped at its gate. `analyze run` measures no key and
writes no head (U343), so every title lands bare and the visit's `crate
analyze adopt` gives each a head built from rekordbox's key and tempo, naming
any it leaves. No step runs the vocal model (U974): the pass asks nothing about
the `vocals` extra, and every row lands with no vocal level and no `vox` My Tag
until the visit's adopt gives it rekordbox's. Read `data.summary.stopped_at` and the exit
status:

- **It stopped at `intake.land.native`.** The pass is downloaded, tagged,
  analysed and named, and the landing waits under the run in
  `data.summary.gate_run`. Go to step 3.
- **It stopped at `backup-acknowledgment-missing`.** Mint the acknowledgment
  as the session, as CLAUDE.md's backup acknowledgment rule says, in one
  command (U184). It reads both ages itself and refuses unless both are under
  five days, asks no gate, and reports a valid acknowledgment rather than
  minting a second while both ages stay under five days. Every write over it
  reads the ages again (U1177), so a step refused
  `backup-acknowledgment-backup-too-old` later in the pass takes `crate backup
  run` first, then this command and the step again:

      crate session ack --as session

  Then run the pass again, with `--pass-run` and the run in
  `data.summary.pass_run` when it names one, so the jobs already done are read
  and not queued again:

      crate --output json sync land --pass-run PASS_RUN

- **Several earlier passes hold open intake jobs.** It names each under
  `data.summary.open_passes`. Continue each with `crate sync land --pass-run`
  and the run it names, oldest first; this is a rule, not a question.
- **It ended with nothing to land.** Nothing new on the account. Skip to step 4,
  since a pair may still have tracks to carry and an earlier pass may still
  owe its marks; step 6 then makes no visit for this pass, as before, and
  rotates INBOX alone.
- **It refused beside another download.** The staging folder holds what is
  not this pass's own, and a landing would take it (R-1499):
  `cause.detail.waiting` names each download, `cause.detail.unnamed` the
  files no download names. An earlier pass named with tracks in the folder
  (`tracks` above 0) is landed first with the `crate sync land --pass-run`
  its step names, oldest first, through steps 2 and 3, the one visit at step 6 analysing every pass's rows; this is a rule, not a
  question. Then continue this pass with the `--pass-run` its last step
  names, the run in `cause.detail.sync_land.summary.pass_run`. A label go's download, files
  no download names, and a pass named only as one whose tail may have renamed
  them are not this skill's to land: stop, and report what the refusal named.
- **The folder changed while the tail ran.** The refusal carries
  `cause.detail.arrived`, `before` and `after`: a download finished, or a
  file was put there, during the tail, and its `name apply` may have renamed
  it with the pass's own. It is not this skill's to sort: answer no landing,
  stop, and report what it named.
- **It stopped at `rehearse`, `land` or `pair` refused `rekordbox-running`.**
  rekordbox or its agent was open when the tail ended (U1149); everything
  before is kept. Ask Phillip to quit rekordbox, confirm `rekordbox` and
  `rekordboxAgent` are both gone, then continue with the `--pass-run` command
  its last step names; it downloads nothing again. A `job-driver-held` or
  `database-backup-running` refusal there is a backup running: wait for it, then continue the same way.
- **It failed.** The refusal names the step and its remedy. Act on the remedy
  when a rule covers it, and continue the pass with the `--pass-run` command
  its steps name; otherwise stop, and report the step and its message.

Write down for the report: `data.summary.download_refused` (a lossy only track,
above all), `data.summary.land_name` (the pass's name, which step 5 marks by),
`data.summary.staging`, `data.summary.set_aside` when present (each second
copy of one recording the pass moved out of staging, where it went and the copy
kept, U1198), and `data.summary.refused` when present: the files
Discogs could not tag while every other catalogue refused this machine, which
land with no genre under needs genre, and the refusing catalogues with the date
each began refusing (U284). Name each of them in the report. A pass that
stopped at its tag step because every catalogue refused says who and since
when in its refusal, and with no Discogs token that `crate login
discogs-token` lets the next pass carry on; carry those words into the
report.

## 3. The landing, rehearsed where the rule requires, then answered as the session

The landing writes the database, so its gate is answered by CLAUDE.md's
rehearsal rule. `crate sync land` rehearsed the landing on a disposable copy
of its own, with the landing's own arguments, before it planned the live
landing (U964), when the rule requires a rehearsal (U1092: a change to what
the library holds, more than `gates.rehearsal_threshold` items, or a landing
unproven or changed since its last equal rehearsal), so nothing more is run
to rehearse it. The filing into BY GENRE + ENERGY after the landing is read
with it and filed on the same copy (U1096), so a held row its commit would
renumber is a change, and a `skipped` landing files under the adds only mark;
memberships that mark refuses end `landing-not-filed`, the landing standing,
and genre Favorites it refuses `landing-favorites-not-filed`, the rows filed. The gate's verdict on
that rehearsal is `data.summary.rehearsal.verdict`, beside
`data.summary.rehearsal.rehearsal_digest` and
`data.summary.rehearsal.plan_digest` (a night's pass keeps it as
`data.summary.night.rehearsal_verdict`). `GATE_RUN` is
`data.summary.gate_run` from step 2. A gate left overnight is answered the
same way the next morning: the pass's names carry the day it began (U1146),
so the plan the `--continue` makes equals the evening's rehearsal and no
second rehearsal is run, except across New Year's night for a pass that makes
a custom playlist twin, whose year is the calendar's: that plan reads
`decision-stale` and the pass is rehearsed again. A fresh plan of the gate's run, the read below,
says that day in its `names dated` line; the screen kept from the evening
does not.
Branch on the verdict:

- **`equal`, or `skipped`.** `skipped` is a plan that only adds, with
  nothing else requiring a rehearsal, its reason in
  `data.summary.rehearsal.reason`; record it as skipped in the report. Answer
  and apply in one command:

      crate run decide GATE_RUN intake.land.native apply --actor session --continue

- **`differs-in-paths`.** The plans differ only in a path the rehearsal's
  scratch area stands for, a field of the landing's named path set. Approve
  as above and record the fields in the report.
- **`differs-in-writes`, `none` or `failed`.** A difference in what is
  written (a row, a playlist, a file that is in one plan and not the other, or
  a `write code` line, a rehearsal kept by other code than the installed copy,
  which an apply meets as `rehearsal-required`: rehearse again with the pass),
  no rehearsal covering the plan (an intake tree on the xml bridge, as the
  `sync.land.rehearse` check says), or a
  rehearsal that failed (its cause in `data.summary.rehearsal.cause`) stops
  the pass: report the verdict, both digests and the differing lines, and
  answer nothing. The lines are on the gate's screen, planned again on its
  run, which answers nothing:

      crate --output json --run GATE_RUN intake land STAGING --pass PASS

  with `STAGING` the folder in `data.summary.staging` and `PASS` the name in
  `data.summary.land_name`; read `cause.detail.shown.rehearsal_verdict.lines`
  and `cause.detail.shown.rehearsal_verdict.fields`.

Read the applied envelope for the report: the rows added, the batch folder on
the volume, the playlists the batch joined, the rows that got the `vox` My
Tag (only a file scored by hand carries a level by then), the `vocal levels`
total saying the rest wait on the visit's adopt, and every warning.

**Account playlists taken by hand** (U1171), playlist jobs Phillip queued
outside a pass, land as a pass lands them, never as one catch all
`Downloads` batch: name the jobs, from `crate --output json job list`, with
`crate --output json intake land STAGING --jobs JOB [JOB ...]`, rehearsed and
answered as above. A batch they already landed as one is split with `crate
--output json inbox split BATCH --jobs JOB [JOB ...] --rehearse`, then the
same without `--rehearse` to answer `inbox.split.approve` as `session` over
the equal rehearsal; it adopts an INBOX playlist of a planned name Phillip
made by hand, and a landing with `--jobs` refuses one, saying to split. A job
that recorded no account name, an older one, has it read from the
account and shown on the gate, so the account must answer. A job
it refuses by name is named in the report and nothing moves.

## 4. The paired playlists, kept the same list (U1089)

After the landing and before the account's marks and the visit, the sync keeps every
paired custom playlist and its rekordbox twin the same list, so a track
Phillip added on the account to a playlist already downloaded reaches its
twin, and a change he made to a twin in rekordbox reaches the account. There
is no second verb to remember: this step is part of every pass.

**Why it may run before the analysis.** This step's rekordbox half and the
visit both write the database, but neither reads what the other writes. The
pair half writes playlists and their memberships alone: it adds, removes and
renumbers the paired twins' memberships, renames a twin whose account playlist
was renamed (U1238), and makes a plain playlist for an
account playlist made in a synced folder (U202). It writes no analysis file,
no title, no key, tempo or vocal level, matches titles with their heads
stripped, and never writes a playlist of Cratekit's own trees, so never
INBOX / Analyze, which the landing fills. The visit writes
rekordbox's analysis files, `crate analyze adopt` the titles, vocal levels and
`vox` My Tag of the rows it read, and `crate inbox analyzed` removes
memberships of INBOX / Analyze alone. A newly landed row a pair adds to its
twin is analysed by the visit as any other, so the visit's check and adopt
read the same rows whichever runs first. Every verb of both still
writes only with `rekordbox` and `rekordboxAgent` gone, under its own rehearsal
and gate.

    crate --output json sync pair

With no argument it plans every marked pair (and pairs the plain playlists
discovery finds). A sync with nothing to write, no marked pair or every pair
already the same list as its last sync recorded, ends `no_op` and asks no
gate; say so in the report. So does one whose only other pairs are pending, a
track taken off in rekordbox after a write that may have put it on the account
(R-3035): name each as pending, never as the same list. A pass once the
account lists the track settles it, or, where that add did not land, the first
pass six hours after that write.
Otherwise it stops at `sync.pair.rekordbox`, whose screen is the whole plan:
`cause.detail.shown` carries `pairs to sync` (each twin and account
playlist with its adds, removes, tracks that change place, queues and holds), `left out` (a pair the
account read stale, its paged read lagging a write or its tracks served from
before a recent change, short of the count or as long as it, is named there and left
for the next sync, never merged over, as is a pair synced in the last six hours whose
list differs from that sync's in its first track alone, an old read or a change made
on the account, R-2964; and a pair holding Sift's Liked or
Disliked, named and never written, U1132), `not paired` (each playlist
discovery left out, Sift's Liked and Disliked named with why, never offered
to the account) and `calls to continue`, and, when any,
`kept, relinked to a new release` and `kept, withdrawn by the service`: twin
rows kept though the Tidal playlist no longer lists their track, since Tidal
swapped or withdrew it rather than a person taking it off (U1112). Name them
in the report; they are not removals to chase.

A plan the call ceiling or the hour stopped part way (U1115) still stops at
the gate over the pairs it read whole: `plan stopped` says where, `left out`
names each pair not read, and `calls to continue` carries `left_out` and
`left_out_calls`. Answer the gates as below, and report the pairs left out:
the next pass's `crate sync pair` reads only them, the rest coming from the
reads held whole; `plan stopped` also says when new playlists to pair were
not all looked for. When the pairs planned have nothing to write the run
stops blocked on the ceiling or the hour, its message naming what was left;
take it as any provider stop, after the hour.

- **`sync.pair.rekordbox` by the rehearsal rule (U1095).** Rehearse the
  plan the gate showed, under its run:

      crate --output json --run RUN sync pair --rehearse --if-required

  `data.totals.rehearsal.verdict` reads `skipped` (adds only, nothing
  copied) or `rehearsed` (the rekordbox half written on a copy and read
  back); after `rehearsed`, run `crate --output json --run RUN sync pair`
  once so the gate shows `equal`. Then approve. A rehearsal that failed
  stops this step, reported, answering nothing.
- **`sync.pair.account` as the session**, once its plan is read.
- **Nothing is written until both gates are answered** (U1145). Approving
  `sync.pair.rekordbox` writes nothing on its own: the continue stops at
  `sync.pair.account` with a `sync-pair-unwritten` warning, and that gate's
  screen carries `rekordbox half`, saying it is not written yet. To hold
  the account half, answer `skip` on `sync.pair.account`, which writes the
  rekordbox half alone and leaves the account as it is (refused, writing
  nothing, if a list moved since the plan or the rehearsal rule now asks
  for a rehearsal; plan again), the next pass
  offering the account half again; never leave the gate open, since an open
  gate writes neither side. A rehearsal's figures are not a write's: report
  what the `sync-pair-written` warning of the command that wrote says,
  never `data.totals.rehearsal`.
- **The call ceiling is passed explicitly**, since a continued run keeps no
  root option: put `calls to continue`'s `--calls` (and its
  `--calls-per-hour` when it names one) before each answer, here a screen
  naming 600:

      crate --calls 600 run decide RUN sync.pair.rekordbox apply --actor session --continue
      crate --calls 600 run decide RUN sync.pair.account apply --actor session --continue

- **A write refused `decision-stale`** names each list that moved since the
  plan and the calls its command spent, and their held reads are let go
  (U1144); where it says they could not be, take the first of its
  `remediation.steps`, deleting the store it names. Then plan once more as a
  new run (`crate --output json sync pair`, never `--run` the refused run,
  which refuses again), rehearse and answer as above. When every
  list was only served stale or lagging, and none is said to have gained a
  track since the plan (R-3094), its step names `crate --run RUN sync
  pair` instead: run that a few minutes later, and plan a new run only if it
  then says a list moved (R-2926). Report each refusal with its calls; a second
  refusal in a pass stops this step, reported, so the hour is left for the
  steps after.
- **Holds stay held.** A twin's missing tracks held for Phillip's choice
  (U221) are never queued here, and this step never runs `crate sync
  release`. Name each twin with a hold and its count in the report.
- **Names.** Name each twin renamed in the report, and each a
  `sync-pair-name-kept` or `sync-pair-name-refused` warning names, with why
  (U1238). Never rename one in rekordbox to settle it.

A track the account lists that the library lacks is queued once, an `intake
playlist` job under no run. **The next pass takes it** (a pass `--only`
filters leaves it for the one after) to its landing, as it
takes the account mirror's downloads (U227), since this step runs after this
pass's download; the report says so, naming `data.summary.totals.queued_jobs`.
A pass whose own download step comes after the queue (one started once the
pairs were applied) names what it took in `data.summary.pair_downloads_taken`,
and the report says those landed with it.

A night's pass and the menu bar app's Sync plan this step too (`crate sync
land --pairs`) and stop at its gates answering neither: `data.summary.pairs`
(a night's record keeps `pairs_waiting`, `pair_run` and `pair_gate`) names
the run that waits. Plan this step afresh as above, then answer `skip` on
the gate that older run waits at (`pair_gate`: `crate run decide RUN GATE
skip --actor session`), which writes nothing and leaves it waiting no more;
skip this when Phillip already finished it in the app's approval window.
Answer `skip` the same way on each run `data.summary.pairs.settled_runs`
names (U1107), using its `clears` command with `--actor session`: a pair run
whose answers bind a plan that has since moved, which the pass already reads
as finished and plans past.

**Then the twins whose Tidal folder or name gives them another home** (U1204,
U1219), only while `outbound.twin_homes` or `outbound.twin_name_homes` in the
configuration maps something, and after the pairs are answered,
since a pair's write changes the rows a move's plan names:

    crate --output json sync twins --moves

It plans only the moves: a twin out of `Custom Playlists <year>` into the
folder its Tidal folder is mapped to or the top folder the first word of its
Tidal name is mapped to, or from either into another mapped folder
when its playlist moved on Tidal. With none owed it ends `no_op` and asks
nothing. Otherwise it stops at `sync.twins.approve`, whose screen names each
under `moves`, the folders it makes under `folders to make`, and each it
could not move under `not moved` with why. A move is a change, so rehearse it
under its run, `crate --run RUN sync twins --moves --rehearse`, show the gate
again with `crate --run RUN sync twins --moves`, and answer `approve --actor
session`. A night's pass and the app's Sync leave the same run waiting, named
under `data.summary.twin_moves`: use that run as RUN, planning it again first
with `crate --run RUN sync twins --moves`, since the pairs' write may have
moved the plan under it, then rehearse, show and answer it as above. A twin moved by hand
anywhere else in rekordbox is never planned. Report `not on the account`,
a mapped folder Tidal no longer holds, as a question for the closing report.

## 5. The account's tail: the pass's questions answered, every finished pass marked, then filed

Nothing in this step needs a screen, so all of it runs before the visit. A
row `sync removed` takes out of the collection that still waited in INBOX /
Analyze takes its membership there with it, so the visit's check and clear
never read it and its batch is one row smaller; `sync removed`'s own report
names it.

**First answer every review question the pass raised**, so a playlist does not
wait at the root on a version nobody chose (U1088). List them by the pass,
named as the `land_name` the pass's listing printed (U1141):

    crate --output json review list --queue version-match --pass LAND_NAME

Each row carries `created`, `handler` and `pass`, so the session reads the
queue from the rows and opens only the questions it answers. Then list the
rest once, `crate --output json review list --queue version-match`, and from
its rows alone: answer too every open `intake.playlist` or `intake.set`
question another pass raised (an earlier pass that stopped before this step
leaves its own, and a pass asking a question again never claims it) or no
pass raised (a hand run intake, or a question older than U1141), as below.
The `intake.missing` provider candidates stay Phillip's, and the closing
report names them once, by count and dates, as older questions, never opened
one by one. A pass nobody ran lists nothing, so an empty list under a
mistyped name reads as no questions: check the name against the listing's
`land_name`. `--since TIME` keeps the items created at or after an ISO date
or time, whatever pass raised them.

Read each question the session answers with `crate review show ITEM_ID`: the wanted track (artist,
title, version words, length) against the library's version, and that file's
own tags. Choose the library's version, `crate review resolve ITEM_ID
--verdict accepted --option OPTION_ID --actor session`, unless the wanted one is plainly a
different mix the playlist asked for (another remixer, an extended against a
radio edit, a dub); then `--verdict rejected --actor session`, and the next pass downloads it, even one with nothing new, even after its playlist is marked.
Write each answer and its reason into the closing report. Ask Phillip nothing
about them. A question left open does not hold its playlist: the mark settles
it as asked and names it in the leftovers log, as it does a track the download
refused for good.

The three steps below each stop at their own explicit gate, `organize.account.apply`,
answered as the session once its plan is read. None writes the database.
Archiving a set and filing move playlists on the account; marking changes nothing on it and
records each finished playlist as taken in Cratekit's own record, since the
`DOWNLOADED ` prefix is retired (U242).

**Mark every pass whose playlists landed and were never marked**, not only
this one. At sitting 48 a playlist from the 2026-10-14 pass sat at the account
root unmarked because only the latest pass was marked. Organize plans one
step per landed pass, each listing its playlists with whether it is marked
and why not:

    crate --output json organize --only marks

Read every step under `data.summary.areas.account.steps`. A playlist held back
with a track still outstanding is left; the report names it, and every later
pass, a quiet night included, lists and lands what it owes (U1113), so the
next marks take it. A playlist an intake run took outside any pass is marked
by its job, `crate sync mark --job JOB_ID`, once `crate intake missing --job
JOB_ID` lists nothing. Then answer:

    crate run decide RUN_ID organize.account.apply apply --actor session --continue

**Every playlist taken with every track already owned** (U1116) lands
nothing, so no landing made its twin. First look for a run a night's pass or the app's Sync left waiting for it, as the paragraph after this says, and answer that one rather than running the command again. The pass names each under
`data.summary.owned_whole`, with its `commands`: `crate sync mark --job
JOB_ID` while it is unmarked, answered the same way, and `crate sync twins
--job JOB_ID` while it has no twin, whose gate `sync.twins.approve` is a database write under
the rehearsal rule: mint the backup acknowledgment as for the landing, read
its plan, and answer `approve --actor session`; when it is refused
`rehearsal-required`, run `crate --run RUN_ID sync twins --job JOB_ID
--rehearse` first, then answer. When it refuses naming a track the job reads
as owned that no rekordbox row was found for (U1206), run nothing: report the
playlist and the track, and when it leaves the twin unmade, report why it
says. The closing report names each playlist whose twin was made as "every track already owned, twin made", with its folder and track count.

Which entries are acted on (U1139): every `owned_whole` entry, by its
`commands`, and every `owned_landing` entry by its mark command alone, since
the pass's own landing makes its twin once its gate is answered. A set
export, or any playlist the export ledger records, is in neither. `owned_left` names
one three passes in a row listed and left, with no command: name it once in
the closing report as left, run nothing for it, answer no run waiting for
its job, and ask nothing; it returns to `owned_whole` when something about
it changes.

A night's pass and the menu bar app's Sync (`crate sync land --pairs`) plan
both themselves and leave them waiting (R-2667): `crate status` lists a run
of `sync mark --job JOB_ID` at `sync.mark.confirm` and one of `sync twins
--job JOB_ID` at `sync.twins.approve`, and that pass's
`data.summary.owned_gates` names each `run`. Skip a playlist Phillip already
finished in the app's approval window, and one the pass names under
`owned_left`. Otherwise answer the waiting run
rather than planning another, after reading its screen with `crate run show
RUN_ID`, by the same rules: `crate run decide RUN_ID GATE OPTION --actor
session --continue`. A run named under `stale_runs` holds an answer over a
plan that has since moved: answer it `abort` with its `clears` command and
`--actor session`, which writes nothing. A waiting run whose playlist was
since marked or twinned another way needs no answer: the next `--pairs` pass
withdraws it (an entry `withdrawn`), and so does running its command again
under it, `crate --run RUN_ID sync mark --job JOB_ID` or `sync twins --job
JOB_ID`, which plans nothing and answers nothing (R-2669).

**Archive every set playlist whose download is proven** (U1202), beside the
marks and before the filing, which leaves a set at the root. A `--pairs` pass
that ends with no landing waiting leaves `crate organize --only sets
--if-writes` waiting at `organize.account.apply`, named with its `run` under
`data.summary.sets`: plan that run again in place, since a landing or an
answer may have moved it, and only when the entry's `run` is empty, run it
without `--run`:

    crate --output json --run RUN_ID organize --only sets --if-writes

A set is proven by an intake file or an INSPIRATION playlist of its name, or,
for a typed tracklist, by the library holding its tracks. Read its plan, then
answer it as the marks were, under its own run; it writes the account and
Cratekit's record of what is taken, never the database. A set still waiting
is left: its step names each track the library lacks and how many it holds.
Never build a set again or hand it an intake file to make it go; only when its
step names tracks never added, name them in the closing report with the
command the step gives. A step that says the
library could not be read plans nothing: check the volume is mounted, then run
it again.

**Then file what is marked**, another run, since filing reads the marks as
they stood when it was planned:

    crate --output json organize --only file

Read its plan, then answer it the same way under its own run. **Never `crate
organize --only root`** as part of a pass: at sitting 48 it would have moved
all 53 playlists out of `2026 Custom Playlists`, which Phillip arranges by
hand, and he declined it.

To mark one playlist of a pass and not the others, `crate sync mark --pass
PASS --playlist ID` plans only that playlist and refuses one the pass did not
complete. The pass itself always marks whole passes.

**Then the tracks Phillip took off a downloaded playlist**, once the marks
and the filing are answered:

    crate --output json sync removed

It reads every downloaded playlist on the account again and answers each
track taken off one as offered, kept or left. A run that offers nothing
writes nothing but Cratekit's own records of synced playlists the account
answered not found for and of those it read whole (R-1716); report its counts. Hearts listed short only by what
the provider withholds are read whole and named with both counts, and a
synced playlist the account no longer lists whose id answered not found is
retired by itself when it answers so again a day later (U320). Name each one
the run reports as seen unavailable or retired, with its id and dates; do not
answer `crate sync removed --retire`'s gate, `sync.removed.retire`, which is
Phillip's to answer when he wants one retired sooner. One that offers a track needs the backup
acknowledgment (mint it with `crate session ack --as session`, as CLAUDE.md's
rule says) and stops at its explicit gate, `sync.removed.confirm`, whose
screen lists each offered track by artist, title, the playlists it left and
its file, and counts the playlist memberships after them the removal
renumbers. `apply` takes them out of the rekordbox collection as rekordbox's
Remove from Collection does, so the verb rehearses it itself (U1178): rehearse
the plan that run's gate showed, which asks the account nothing and writes
nothing live and reports `rehearsed`, then answer the live gate as the
session, and the apply lands only when its plan's digest equals the
rehearsal's:

    crate --output json --run RUN_ID sync removed --rehearse
    crate run decide RUN_ID sync.removed.confirm apply --actor session --continue

A track a table rekordbox's removal was never measured on names (a sampler
slot, say) is answered kept with that table named; report it. A track the
service relinked under a new release or withdrew, or whose offer the
catalogue could not tell, is kept and named in the warnings
`sync-removed-relinked` and `sync-removed-withdrawn` (R-2650); report each
by name and do not chase it. One kept so on an earlier run is kept again
unasked and named as kept since that run (R-2653); report it the same way. A `vox` or
`dyn` track is offered like any other, its My Tag links leaving with it. A refusal of the rehearsal, or
an apply refused `rehearsal-required`, stops this step: report it and answer nothing. A run
that stops at the call ceiling or the hour's line holds each synced playlist it
read whole for six hours, so run `crate --output json sync removed` again,
once the hour's calls have left the window when the stop was the hour's, and
it reads only what is left. A run about to offer a track reads each synced
playlist once more to ask whether its list is an old one (R-3008), over twice the
calls in all, and a stop there says how many are still to ask; report the calls each
run spent. The files are not touched:
`crate delete review`, which only Phillip runs, offers them to the Trash.

**Then the disliked tracks the swipe app took out of the collection**, once
`sync removed` is answered:

    crate --output json swipe unlist

It takes each version `crate swipe apply` removed off the synced playlists
on the account that still list it (U1001). A run with nothing waiting reads
nothing and asks nothing; report that. Otherwise it stops at its explicit
gate, `swipe.unlist.confirm`, whose screen lists each track by the playlist
it leaves, each doubt left on a playlist, and each synced playlist left
because it could not be read whole. It writes the account and never the
database, so no rehearsal or backup acknowledgment applies: answer it as the
session once its plan is read,

    crate run decide RUN_ID swipe.unlist.confirm apply --actor session --continue

and report what it took off and what it left, by name, and the gate
screen's `reads` figures (held, read, calls). A playlist left keeps every
version waiting for the next pass, except one the account no longer lists,
which is named, holds nothing, and is not opened (U1038). A run the call ceiling or the hour parks
keeps every playlist it read whole and could hold (U1037), so run it again,
once the hour allows, and it reads only the rest, less a playlist changed in
the last half hour, which it reads again.

**Then the hearts of the disliked favourites**, once `swipe unlist` is
answered:

    crate --output json swipe unheart

It takes the heart off the account for each version `crate swipe apply`
removed that was a favourite when it left and that no favourite the library
keeps shares an artist and title with (U1002). A run with nothing waiting
reads nothing and asks nothing; report that. Otherwise it stops at its
explicit gate, `swipe.unheart.confirm`, whose screen lists each heart it takes
off, each doubt it leaves, and the hearts left when the account listed fewer
than it counts by more than the provider withholds (U1038). It writes the account and never the database, so answer it
as the session once its plan is read,

    crate run decide RUN_ID swipe.unheart.confirm apply --actor session --continue

and report each heart it took off and each it left, by name.

## 6. The rekordbox visit and its check, after every step that needs no screen

Start this step only once steps 4 and 5 are answered, or stopped and
reported. **Ask whether Phillip is at the Mac** as the visit's preflight
says, once its items 1 to 5 hold: before the request for full screen control,
unless his last message is under ten minutes old and came after the last
request that was refused or went unanswered, say in chat that every step
that needs no screen is done and the rekordbox visit is next, and ask him to
reply when he is at the Mac, so his reply is what sends the request and its
card is waiting for him when he looks. **This step asks for full screen
control alone, once** (U1215), since step 1 asked for the app access, and
never while any step of the pass still runs, a download among them (U1148).
Keep it until the visit's last need of it, a change in rekordbox Phillip
already asked for in this sitting among them, so it is not asked for twice.
Only where this sitting does not hold the app access does his reply send that
request first and full screen control after it.

**No answer never stops the pass.** Ten minutes after the presence ask with
no reply, kept by a background timer, or when the full screen request is
refused or closes unanswered, record it, send nothing more until he writes,
and go on:

- **With the app access held**, make the visit by its background route (the
  `rekordbox-visit` skill's When full screen control is refused or times out).
- **Without it**, make no visit: the rows wait in INBOX / Analyze, the report
  names them, and the steps below that need no visit still run.

If he writes before the report while rows still wait, finish the step that is
running, then ask for what is missing and make the visit.

Follow the project's `rekordbox-visit` skill step by step: its preflight, the
analysis of INBOX / Analyze on Phillip's standard settings, by its Auto
Analysis path when the launch dialog shows them or else by Analyze Tracks, the
wait counted in analysis files, the Dynamic run for rows marked `dyn` placed
so the visit's last run is Normal whenever a row lacks it, the quit, `crate analyze check`, `crate
analyze adopt` giving every title whose key or tempo differs rekordbox's,
every title with no head one built from them, and every row rekordbox read
with Vocal on its vocal level and, at rekordbox's cut, the `vox` My Tag
(U973), and the clear with `crate inbox
analyzed`, each rehearsed by its own `--rehearse` before its live gate
(U1138), with no copy built by hand. It is the one procedure for the visit,
and nothing it says is repeated here. Its verdict is this pass's: a check that
ends waiting or suspect stops the pass there, and the report says what it
named. A title that differs from rekordbox's never makes the check suspect;
the adopt corrects it. A background visit whose dialog was cancelled or never
showed, and which analysed nothing, is read as no visit: the rows wait, the
report names them, and the steps below still run.

**Then rotate INBOX** (U1119), after the visit's clear, or in place of the
visit when the pass made none, once the landing has landed: a `--pairs` pass that
ends with no landing waiting leaves `crate inbox rotate --if-writes` waiting
at `inbox.rotate.approve`, rehearsed, named under `data.summary.rotate`;
answer that run as step 5 answers a waiting run, after reading its screen,
rather than planning another. With no run waiting, after an attended pass, run it yourself: `crate
--output json inbox rotate --rehearse`, then `crate --output json inbox
rotate`, read its plan (moves into `Archive / <year>` past 30 days, playlists
filed into their years, archived playlists removed because another playlist
holds every track of them or 90 days have passed, each named with why and never
a track, and the rows repositioned so INBOX reads newest first), and answer
`approve --actor session`. A waiting run whose plan was since applied by
hand needs no answer: the next `--pairs` pass withdraws it (`withdrawn`), and
so does `crate --run RUN_ID inbox rotate --if-writes`, which then plans nothing.

**Then the swipe steps once more.** The menu bar app runs `crate swipe
apply` when it sees rekordbox quit with answers waiting (U1012), so the
visit's quit can remove rows step 5's `swipe unlist` and `swipe unheart` did
not see. Run both again as step 5 says, under the same gates and rules; a run
with nothing waiting reads nothing and asks nothing, and the report says so.

**The rows the adopt gives `vox` are filed by the adopt itself** (U1158), into
their genre folder's `with vox` in its own write, so no resort is owed for
them. `crate route resort` comes after the visit only when the adopt left a row
out of its `with vox` (`adopt-vox-to-file`, each row with why) for a reason a
resort settles: the `rekordbox-visit` skill's step 7 runs it right after the
clear, rehearsed, answered as the session and its job run under the answered
run, so the closing report names it done, never as a step left for Phillip. An answer from the closing report's questions that runs
it again runs it after the report.

**Last, the account mirror**, every pass, once every step above that writes
the database is answered or stopped and reported. A `--pairs` pass that ends
with no landing waiting leaves `crate organize --only mirror --if-writes`
waiting at `organize.account.apply` (U1159), planned after the rotation and
every other write the pass made, named under `data.summary.mirror` with each
folder's counts and the calls its plan spent. It copies INBOX, the genre tree,
the Favorites folder and WIP onto the account's folders of the same names,
one private playlist per rekordbox playlist, adds the batches this pass
landed, follows the names redate gave them, and removes the batches rotate
moved into `Archive` (CONCEPTS' Account mirror), but for one whose playlist
holds an edit no organize took, or could not be read whole or compared, which
it leaves and names on the INBOX step (R-2917): put each named one in the report. Before U1159 no step of the
pass ran it, so the account's INBOX stayed as an old run left it, and Phillip
asked why the two INBOX folders did not match.

**If the visit or any step after the pass wrote the database** (the adopt,
the clear, the rotation answered, a resort), plan the waiting run again in
place first, so it reads the tree those writes left
(`docs/solutions/integration-issues/an-account-step-that-reads-the-tree-lags-the-database-areas-writes-of-the-same-organize.md`):

    crate --output json --run RUN_ID organize --only mirror --if-writes

It shows its gate afresh, or ends with no question and withdraws the run when
there is nothing to write. Then read its plan and answer as the session:

    crate run decide RUN_ID organize.account.apply apply --actor session --continue

putting before `run` the `--calls` and `--calls-per-hour` the gate's `calls
to continue` fact names, since a continue under the default ceiling of 500
stops part way. The answer applies the plan its gate showed, rebuilt from the
plan frozen on the run (R-1031), so a write between plan and answer reaches
the account on the next pass's mirror rather than refusing. It writes the
account and never the database, so no rehearsal or backup acknowledgment
applies. A warn row says why and names any run still waiting: a folder
refused or INBOX unread beside a waiting gate, the hour's line (with when it
frees), the mirror's own call ceiling (`[provider] mirror_calls`, 1,000, or
`calls_per_command` where that is higher, beside the pass's; a plan it stopped
is not planned again at the same ceiling, the row saying so, until
`mirror_calls` or the pass's `--calls` is raised above the stop's ceiling,
which the row names, and a run by hand does not clear that), the night's
budget (under `sync night` the mirror runs under its own ceiling, held to the
night's hour of 1,000, and what is left of the night as the firing began; a
ceiling or remainder below the last whole plan's calls plans nothing,
`mirror-night-too-small`, which this pass plans), or another run of
`organize` waiting at the account gate, which is answered or cleared first
with the command the row gives. Plan again in place the run the row names;
only when the row names none (or the pass stopped at its landing), run it
yourself the same way without `--run`: `crate --output json
organize --only mirror --if-writes`. A plan is a full listing of the account
and a match for every row not yet linked, about 700 calls; run it under
`nohup` and wait on its pid. Report what it created,
renamed and removed per folder and each row it names unmatched; an INBOX
batch renamed in rekordbox ties by name, so it is one created and one removed.

## 7. One closing report

One message, in this order, and nothing before it except a stop:

1. **What landed.** The count, the batch folder on the volume, and the
   playlists in rekordbox it joined, from step 3.
2. **The visit.** `crate analyze check`'s verdict, its key agreement, the
   titles `crate analyze adopt` gave rekordbox's key and tempo and the rows it
   left with why, the vocal levels it wrote and the rows that gained `vox`,
   the `with vox` memberships it added for them and any row it left out of
   one with why (`adopt-vox-to-file`), the rows tagged `vox` it kept under the cut, and the
   rows with no vocal reading and their state, the rows cleared from
   INBOX / Analyze, and, after the visit's background route, each row it
   left owed a Dynamic run or a run on the standard's fields.
3. **The pairs.** From step 4: the pairs synced and what each side gained,
   lost and moved, where the earlier orders are kept when any moved, each twin with a hold and its count, each pair left for the
   next sync and why, and each track queued for download, saying it waits for
   the next pass, or that this pass took it (`pair_downloads_taken`).
   Then each twin moved to another folder (`sync twins --moves`), from where
   to where, and each left with why.
4. **The account.** The playlists marked, by pass, and where each was filed,
   the sets archived into `Downloaded Sets <year>` with each track one was
   filed without, each set still waiting with the tracks it lacks,
   and every track `sync removed` offered, kept or left, with those it took
   out of the collection and their files, waiting for `delete review`.
   Then the mirror: per folder, the playlists it created, renamed and
   removed on the account (an INBOX batch renamed is one created and one
   removed), and each row it named unmatched.
5. **What was refused or left.** Every download refused (`lossy-refused`
   above all), the genre guess (`data.summary.guess`: how many files carried a
   genre before and after it, and the ties it wrote, from the `tag-guess-split`
   warning), every track still with no genre (it waits unfiled in the genre
   tree for a hand tag: in INBOX's batch, or, a placed heart or a filed label
   row, in All Favorites or its label's year alone, U1121),
   every review question the session answered, its pass, the answer and its
   reason, the `intake.missing` provider candidates named once by count and
   dates as older questions (U1141),
   every track `crate sync leftovers` names as left behind and why, every
   playlist left unmarked with its reason, and every
   difference the rehearsal showed.
6. **What the pass proved.** Every record under `docs/restart/` that
   reached `main` since the last sitting in `docs/cutover.md` and carries
   a `Read at the next pass:` line (`git log --since=DATE --name-only
   --format= origin/main -- docs/restart/`, then grep each): one line per
   record, the line read against what this pass showed, met or not. A line
   not met is a card by the `file-card` skill, carrying what the pass
   showed. A line this pass could not show (no landing, no visit) waits for
   the next pass and is named as waiting.
7. **The questions no rule answers**, each as a multiple choice with a
   recommendation first, batched here: a vocal cut that reads wrong, each genre
   word the `tag-guess-off-taxonomy` warning names, offered two ways as Phillip
   asked on 2026-11-01 (save it as an alias of one of his genres and retag its
   tracks, or make it a genre folder of its own), anything else the pass could
   not decide. His answer to a word is one command, rehearsed on a copy and
   then approved at its explicit gate as the session, like any gate here:
   `crate taxonomy alias WORD GENRE` for an alias, then `crate tag rows` and
   `crate route resort` (`tag rows` rehearses itself, U1179: `crate --run RUN
   tag rows --rehearse` under the run its gate showed writes the rows on a
   copy and no music file, and its live gate refuses an apply no equal
   rehearsal covers; its `copy-to-file` items, the genre and hand mark of a
   row changed by hand in rekordbox, U1026, are counted there as `files not
   written there`); or `crate taxonomy folder WORD` for a folder of its
   own, then `crate route resort`. `crate route resort` rehearses itself:
   `crate route resort --rehearse` writes the adds on a copy of the database
   and the library state, records the digest and removes the area, queueing
   nothing (U1138), and its live gate refuses an apply no equal rehearsal
   covers, before anything is queued.
   **A question whose yes needs a permission names it** (U1215), with why, so
   his answer carries it: a playlist deleted in rekordbox, say, needs full
   screen control again, and the request goes out straight after his yes.
8. **State.** The installed copy against the latest release (`crate doctor`'s
   `install.release`), whether the checkout that ran it is clean and current,
   and the attended cards now ready on the board.

Record the pass in `docs/cutover.md` as a sitting: one row per step, in the
order run, with its run or job and its result, the time each permission was
asked for and its answer, the time the presence ask went out, the wall time
from the landing's apply to the visit's first click, and the number of
messages Phillip sent and the wall time from start to report, against sitting 47's 25 messages and about
three hours. **Each row carries its seconds** (U1127): after the last verb, run
`crate sync land --timings --output json` and copy each step's and each
verb's `seconds` from `data.summary.record.timings` into its row; a verb the
record does not hold (the rekordbox visit itself, a verb run from another
checkout before the pass) is timed by the clock and said so. Beside them,
from `crate doctor`'s `backup.age.files` line or the backup job's outcome
(`measures`), the backup the sitting waited on: its kind and why, the seconds
listing against sending, the bytes uploaded and the files new, changed and
renamed, and from `crate report tag-writes` the verbs that rewrote files
since the backup before it.
