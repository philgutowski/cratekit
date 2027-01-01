# Using Cratekit

How to run Cratekit day to day. When this file and `crate --help` (or
`crate VERB --help`) disagree, the help is right.

## Install and set up

The [README](../README.md) covers requirements, install, extras and upgrade.

```bash
crate setup
crate doctor
```

- `setup` records the library root, the rekordbox database, the volume's
  identity, download staging, the profile, the taxonomy and the backup
  destinations. It offers to record each credential the profile needs, and
  proposes a rekordbox version pin and any location prefix rule, which only a
  yes adopts. With the pin it records the database's schema fingerprint, read
  off a copy, which is what lets a rekordbox update through on its own
  ([When rekordbox updates itself](#when-rekordbox-updates-itself)). Every other answer is also a flag (`crate setup --help`). Re-running keeps earlier
  answers unless a flag changes one, and ends by running doctor. The one
  exception is a library root holding a finished fork made on the drive
  mounted there, whose identity setup records in place of the one kept.
- Setup records, in the library's state folder, which volume that state
  belongs to, once the volume's identity is read. It refuses state that
  records another volume, which is a copy of someone's library made without
  `crate fork`, and a fork that stopped part way
  (`library-copied-without-fork`, `library-fork-unfinished`), judged by the
  identity of the volume the library is on now, never by the one a
  configuration kept. Every gated
  session refuses the same two, and a library that records no volume gains
  the record at its next gated session.
- Doctor's `install.dependency_versions` row names the SQLAlchemy and
  rapidfuzz this copy runs against the ranges Cratekit declares, read from
  the installed package's own metadata (U1174). A version outside them, or a
  copy installed before the ranges were declared, is a note opening `warn:`
  with the reinstall command (`pipx reinstall cratekit`, or the checkout's
  `pip install -e '.[dev]'`), never a failure: every battery measures only
  those ranges. A pre or development release, which no battery runs, is a
  note saying its version could not be read against the range.
- Linking Discogs is a step of its own. Setup says what Discogs does for
  genre tagging, that it is free with a Discogs account, and where to make a
  personal access token (discogs.com/settings/developers, Generate new
  token), then asks `Link Discogs now?`. The token is typed or pasted unseen,
  checked with one call to Discogs, and stored in the keychain as
  `discogs-token` once Discogs accepts it. A token Discogs refuses is
  said so and never stored, and setup asks for one again, three tries in all. If Discogs cannot
  be reached, or refuses the computer rather than the token, the token is
  stored with a note that it was not checked. Saying no, or entering
  nothing, is a note saying what is lost and how to link later. A token
  already recorded is left as it is; `crate setup --relink-discogs` offers to
  replace it, and keeps the old one unless Discogs accepts the new. If your
  taxonomy copy predates the `[vocabulary.discogs]` table, setup points you
  to `crate taxonomy upgrade`.
- `doctor` writes nothing. Each line is `ok`, `FAIL` (blocks a verb, names the
  fix) or `note` (no action).
- `crate profile show` lists the modules the profile switches on; `crate
  profile set slim|full|custom` changes the preset and nothing else. A verb
  whose module is off does not exist. Adoption is on in every profile.

### Credentials

Credentials live in the OS keychain, never in the config file. Record one
from a file only you can read; a value on the command line is refused:

```bash
crate login NAME --from-file PATH
```

| NAME | What |
|---|---|
| `provider-session` | The streaming account session, used to list and download. Obtaining it is two commands at a browser: see [`adapters.md`](adapters.md). Delete the plaintext token file afterwards, and after a download run, which can write it back. |
| `bandcamp-session` | The browser's bandcamp.com cookie, for the Bandcamp verbs. |
| `identify-key`, `identify-signing-key` | The recognition service's key and signing value, for `intake set` and `intake identify`. |
| `discogs-token` | Optional. A personal access token from your Discogs account's developer settings. With it, `tag folder`, `tag retag`, `tag suggest --catalogue`, `tag backlog --catalogue` and `tag campaign --catalogue` ask Discogs first, and Beatport only when Discogs gives no genre; without it Discogs is recorded as not asked on every file that needs a genre and Beatport is asked as before, a file Beatport misses stays askable rather than `no-hit`, and the sweep's summary and a warning say how many files Discogs was not asked about. A token Discogs refuses does not stop Beatport being asked: a file Beatport settles is tagged as before, a file it cannot settle fails with the token's refusal while the sweep goes on, and the sweep warns how many files Discogs was not read for because it refused the token. Setup links it as its own step, checking the token with Discogs before storing it (above); doctor reports it and never fails on it. |

On macOS each keychain item keeps a list of the programs allowed to read it,
and every Python that runs Cratekit (an installed copy, a checkout, the night's
own) is a separate program. `crate keychain allow` records the Python it
was run from once every item reads. macOS leaves a changed item readable by
the Python that changed it alone, so while another recorded Python is on
disk an existing item is never changed by a refresh (a provider session's
new token, from any run) or by any save with nobody at a terminal: the item
keeps its value. A refreshed provider session that the shared item holds
back is kept instead in an item of the Python's own, read by that Python
alone and never asked about by `crate keychain allow` or doctor, and the
next run of the same Python signs in from it, warning nothing, for as long
as it is a refresh of what the shared item holds: a session recorded since
with `crate login` is read instead. An own copy that is stale or that the
keychain will not let it read is passed over for the shared item. One the
provider refuses at an account verb's sign in is passed over and replaced
by the session the shared item signs in with; a download signs in from the
own copy alone. An own copy the keychain will not let its Python read or
change is never replaced by Cratekit: delete it in Keychain Access, where
it is the `cratekit` item named `provider-session@` and a digest, which the
refusal and the warning name. A refresh of a session a `crate login`
replaced while the run was open is kept nowhere, so the login is read. Only a refresh kept nowhere is reported
`provider-session-not-stored`, once a run, naming why and what to do; a held
`crate login` or setup fails, and is recorded again at a terminal. A value you record at
a terminal (`crate login`, setup) is changed, its access left as it is, and
the run warns `keychain-access-not-kept` naming the item; a first save adds
the item naming every recorded Python, and warns the same way with the
Security status if the keychain refuses that list. The warning never carries
the value; run `crate keychain allow` again from each other Python. A run with no controlling
terminal (a job's worker, which runs in a session of its own, or the night
pass under launchd) never waits on a keychain prompt: a read that would ask
stops at once as `keychain-approval-needed`, naming the item and the Python,
and `crate sync night --last` and doctor carry it. A job that meets it blocks
with its items queued, so `crate job resume` runs them once the Python is
allowed. A command typed at a terminal may still ask, even under `nohup`. Doctor's
`keychain.approval` row reads every recorded item without a prompt and says
which need approval for the Python running it. To answer them all at once, at
the start of a sitting, run the `crate` beside the Python that needs them:

```bash
crate keychain allow
```

Answer Always Allow to each prompt it raises. It prints each recorded item's
name with readable, needs-approval (nobody at a terminal was asked), denied,
absent or unreadable, and never a value, and says whether it recorded the
Python as approved: only when every item read, none denied, unreadable or
still needing approval. The sitting's keychain touch records it the same way.

A provider that rejects the stored session is reported as rejected, with the
sign in step. A hearts sweep, an export or a label import job whose stored
session the provider rejects when it signs in, whose session the keychain
cannot read, or with no session stored, is blocked rather than failed, after
at most one sign in: its items stay queued, and `crate job resume` runs them
once the session is renewed with `crate login provider-session`, or the
keychain repaired where the job's remedy says so. A session the provider
rejects part way through, answering 401, blocks the job the same way: the
heart being written, or every track of an export's batch being added, goes
back to the queue with the rest, and the resume on the renewed session writes
them all. A track the provider refuses on its own, or answers 403 about, still
fails alone and the rest lands; a 403 on an export's batch add fails that
batch's tracks. Cratekit's app
credentials rejected, or a keychain that cannot be read, on a heart or an add
after the sign in, block the job the same way, resumed once they are fixed.
A provider that cannot be reached when such a job signs in blocks it the same
way after that one sign in, its items queued, and `crate job resume` runs them
once the provider answers.
A playlist the export created before its first add was rejected is filed on
the resume, as its gate showed. A resume that ends
with a failed item ends failed, saying how many items failed in all and how
many of them on an earlier run, so a job is never reported done over work it
did not do. A resume whose every
item fails is refused as having no evidence of success, retryable when any
run's failure was; when an earlier run landed an item it ends failed with the
job's own cause instead, naming `crate job resume` when a failure was
retryable.
A provider that fails or cannot be reached is reported as an
outage to wait out; the session is kept. A session the provider refreshed at
sign in that the keychain cannot take is not stored, and the verb goes on: it
says so in a `provider-session-not-stored` warning beside its own answer,
naming the failure and, when the macOS keychain refused it, its Security
status number and what to do, and the next run signs in again from the
stored session. On macOS a refresh the shared item holds back is first kept
in the Python's own item (above), so this warning means it could be kept
nowhere.

A library is bound to the streaming account its account state describes: its
paired playlists, the marks a pass wrote, the outbound ledger and the playlist
cursors. The binding is one record in the library's state, the provider and the
account's own id, nothing else about you. A library with no binding takes one
from the first account session that opens, and that run says so in a
`provider-account-bound` warning. After that, every verb that opens the account
(a list, a pair read, a mark, a mirror, a download) compares the signed in
account with the record before it calls the account, and a session signed in
as another account, or one that does not say which account it is, is refused
with `provider-account-mismatch`: sign in as the recorded account with
`crate login provider-session`. Catalogue lookups go under the same session,
so a catalogue lookup is refused under a mismatch too. A
download, a hearts sweep, an export or a label import job refused this way is
blocked rather than failed, after one sign in: its items stay queued, and
`crate job resume` runs them once the right account is signed in.
A library whose music folder is not there is never bound or released, since
its record cannot be read; the run refuses with `library-volume-unmounted`. A rehearsal reads the
same record, so it refuses as the live run would. `crate doctor` reports the binding as `account.binding`:
the recorded account, whether the stored session last signed in as it, and an
unbound library as a note.

To bind a library to another account, run `crate account rebind` from a
terminal and answer its gate. It refuses while the library holds any account
state, naming what holds it, since moving that state to another account is not
supported. The one exception is a binding taken over state the library already
held, which the binding's warning names: nothing proved that state was the
binding account's, so if the first sign in was the wrong login, rebind releases
it, showing what is held, and you then sign in as the right account. It also
refuses while the library has an open job that may open the account, a queued
favourites sweep, export, download or label import, naming each, binding
adopted or not, since that work was approved against the account bound now and
would run on whichever signs in next: finish it with `crate job resume` or stop
it with `crate job cancel`, then rebind. Its question lists each cancelled or
retryably failed job of those kinds, and answering it retires each such job it
finds when the answer runs, naming them in its report, under
`provider-account-mismatch`, a cause that is not retryable, so no later resume
runs them on the next account; queue that work again once the new account is
bound. It removes the binding and opens no account; the next account verb binds
the account the stored session signs in as.

## How it works

Cratekit reaches your rekordbox library three ways:

```
                         reads only
  rekordbox --(export)--> collection XML file --------> reports, audits,
     |                                                  favourites sync, playlist export
     |   you import by hand
     +<------------------- importable XML file <-------- intake land (xml bridge)
     |
     |   guarded write: rekordbox closed, backup acknowledged
     +<------------------- the live database <---------- landing (database native),
                                                         route, adopt, organize, restore ...
```

- **A collection export** (a Fresh Export) is a rekordbox XML of the whole
  collection. Verbs that take one never read the live database. A stale export
  answers wrongly and confidently, so take a fresh one when it matters.
- **An importable file** (the intake file, `*_inboxed.xml`) is what a landing
  writes while the intake tree is on the xml bridge. You import it into
  rekordbox.
- **The guarded write** is the only path to the live database. It refuses
  unless the recorded library volume is mounted, rekordbox and
  `rekordboxAgent` are both closed, the pinned versions match (or a rekordbox
  update was accepted by a probe of a copy,
  [When rekordbox updates itself](#when-rekordbox-updates-itself)) and a backup
  acknowledgment is on record. It snapshots first, reads the copy back, and
  flushes it to the library's drive before recording it as verified, so the
  restore point is on the disk before anything is written; a snapshot that
  cannot be flushed refuses the write. The read back checks a throwaway copy
  in the system's temporary directory, so the write also measures room for
  that copy there first, beside the room for the snapshot, and refuses as
  `snapshot-check-temp-full` naming the directory and the bytes it needs when
  there is not enough; free space there, or set `TMPDIR` to a directory on a
  volume with room.

Terms:

- **Tree.** A playlist tree the taxonomy governs: INBOX, BY GENRE + ENERGY,
  Record Labels and so on. Each tree is either on the **xml bridge** (written
  through an importable file) or **database native** (written straight to the
  database). `crate tree cutover TREE --export FILE` moves a tree to the
  database; `crate tree revert TREE` puts it back before its first native
  write.
- **Job.** Long work is queued and returns a job id. `crate job list`,
  `job show ID`, `job resume ID` (repeats no finished work) and `job cancel
  ID`. `tag folder`, `analyze run` and `analyze restamp` drive their own job to
  the end; Ctrl-C names the `--job` command that finishes it, and
  `--queue-only` queues and returns.
- **Run.** One invocation's decision state, kept on disk so a gate can be
  answered later from another terminal.
- **Gate.** A named question a verb stops at before it writes. There is no
  `--yes`. See [Answering a gate](#answering-a-gate).
- **Review item.** One decision only a person can make, such as whether a
  remix counts as the track. A verdict is remembered.

Root options go before the verb:

```bash
crate --output json doctor           # one JSON envelope
crate -d route.inbox.apply=apply route inbox   # answer a gate inline
crate --run RUN_ID route inbox       # continue a run stopped at a gate
crate --calls 1000 --run RUN_ID sync pair   # raise the provider call ceiling for one run
crate --calls-per-hour 3000 label sync --go # raise the hour's provider budget for one run
crate --output json --progress json sync land  # follow a long verb as JSON lines
```

`--progress json` is for a program following a long verb while it runs. It
writes one JSON object per line on standard error, each flushed as it
happens, while the result stays where `--output` puts it. Every event carries
`schema` (`progress/1`), `verb`, `run_id`, `at` and `kind`, and by kind:

- `step`: a chained verb's step, `index` of `of` in its order, its `name`,
  and the `command` it runs, or `detail` when what it says is not a command.
- `job`: a job a step drives, its `step`, `job_id`, `state` and `progress`
  counts as `crate job show` reports them, written whenever they change while
  the step waits on it, and once more when the drive returns.
- `line`: any other progress line, its `text` as human output says it.
- `end`: the last event, with the `exit_code`, written just before the
  envelope.

`tests/schemas/progress.v1.json` is the declaration. Anything after `end` on
standard error is the person's copy of a refusal, and a line that does not
parse is not an event. `crate --progress json run decide ... --continue`
continues its verb with events too, each carrying that verb's name and run.
`crate sync night` runs its pass as a child verb and writes only its own
`end` and a `line` for each phone clip it cuts, as its human output shows
none of the pass's steps; follow a pass with
`sync land`. A
reader that closes standard error never ends the run: what cannot be written
is dropped, and the exit code stays the run's. Without the flag nothing
changes: JSON output writes no progress of its own on standard error, human
output writes its English progress lines there, and a verb continued by `run
decide --continue` writes its English lines there in either mode, all as
before.

### The hour's provider budget

Every call to the streaming provider is counted in one gate per account,
shared by every command, every process and every copy run, whatever
`CRATEKIT_STATE_DIR` says. The one exception is the `streamrip` adapter, which
asks the gate before it opens anything and is parked while it cools, but whose
calls are not yet counted. The account session may make
`[provider] calls_per_hour` calls (1,500) in any sixty minutes. A command that only reads stops a quarter short of that
(`[provider] reserve_share`, 0.25), so 375 calls an hour are always kept for
the commands that write the account or download: a label go, `sync land`, an
export, an organize apply. `--report` runs and `label sync`'s asking read;
its `--go`, and the go a walk ends at, spend the reserve. A call past the line
is not sent: the command stops as `provider-budget`, names the minute the line
frees, and keeps what it did. The line holds whatever `--calls` says, so a
raised ceiling never spends the reserve, and a `--calls` above the whole hour
is refused before any call. A first `sync pair` plan of a few thousand calls
needs `--calls-per-hour` as well as `--calls`. `crate doctor`'s `provider.budget` line shows
where the account stands in the hour and any cooldown.

## Before every session

1. Quit rekordbox and its background agent. Every verb that writes the
   rekordbox database refuses while either runs.
2. Mount the library volume.
3. `crate doctor`; read the `FAIL` lines first.
4. `crate status`: one `attention` line first, then open runs, each source's
   sync state, and any tree whose membership no longer matches the database.
   Gates idle over a week are summarised in one line with the command that
   retires them. `crate status --owed` adds what is still
   owed, each with the command that clears it.

## Where it stands

`crate status` opens with one word, `attention`, for what needs a person
first: `fail` when something it reads could not be read (the line names what)
or a backup completion is recorded ahead of now, `gate` when a run
waits at a gate, `running` when a job is running, `backup-due` when either
backup portion is five days old or more or has no age on record,
`swipes-waiting` when a phone's answers wait because the last unattended apply
found rekordbox open or a backup stale, and otherwise `ok`. For an app or a script, `crate --output json status` carries
the same facts as one object, `data.summary.glance`: both backup ages, whether
rekordbox is `closed`, `open` or `unknown`, the running jobs, every run at a
gate (with whether it writes the database and whether `crate run retire`
would retire it), the last night pass as `crate sync night --last` reads
it, and `swipe`: each phone's answers waiting that a review can act on (U1230), the last apply (when, by whom,
and how many dislikes, favourites, genres, vocals answers and energy bands it applied) and why answers
wait, one of `none`, `rekordbox_open`, `backup_stale` or `needs_person`, as
the last unattended run recorded it, `over_limit`, null or `{remove, limit}` while
answers wait because that run would have removed more tracks than
`swipe.auto_apply_max_removals` (U1235), which `crate status` also says in a line of its own, and `blockers`, what holds them right now
(U1080): while answers wait, each of the apply gate's rekordbox, backup age
and volume checks that would refuse now, read live at each status by the
gate's own checks, each `{code, known}` in this order, `rekordbox_open`
(rekordbox or its agent running), `backup_stale` (a backup five days old or of
unknown age) and `volume_away` (the library volume not there, or not the one
recorded), `known` false where the check could not read its facts, which is
never read as clear, and the backup unknown while the volume is away, since
its record is there. What only a run finds, the rehearsal, the plan or a
Trash it cannot write, is not read, so an empty list clears those three
checks and no more. The same facts a paired phone reads
as its status line. A source it could not read is `{"unreadable": "..."}` in its own key,
never an empty list, `never-recorded` or `closed`; the backup ages read
unreadable while the library root is absent, or is not on the volume recorded
for it, since their record is on that volume. It only reads, and
`tests/schemas/status_glance.v1.json` is its shape.

**`crate status --owed`** adds what Cratekit still owes, each with its count
and the command that clears it (U1188), under an `Owed` heading, or `Nothing
is owed`, and for a script as `data.summary.owed`, a list of `{kind, count,
detail, command}`: `pairs-waiting`, one per `sync pair` run waiting at
`sync.pair.rekordbox` or `sync.pair.account` (`crate run show RUN`);
`approved-not-run`, one per job an approval queued and nobody has run (U1213),
with the run that approved it, the day it was queued and the command that runs
it, never an intake job, which waits for the next pass by design; `resort-due`, the trees the convergence record marks blocking (`crate route
resort`); `review-open`, open review items per queue (`crate review list
--queue QUEUE`, and `crate review list` for items in a queue this build does
not declare); `held-back`, the rows playlists held back by an earlier pass
still owe (`crate sync land`, whose listing joins them); and `label-held`,
releases the label genre gate holds (`crate label held`), only while the
labels module is on. A source it could not read is `{kind, unreadable}` and
fails the call as `status-owed-unreadable`, never a zero; every kind but
`pairs-waiting` and `approved-not-run` is read from the library volume, so
while the volume cannot be established each of those is unreadable. It only reads: a
queue never made is not created, and the job and review queues are opened
read only. Plain `crate status`, which the menu bar app polls, carries no
`owed` key, and `tests/schemas/status_owed.v1.json` is the list's shape.

### The menu bar app

The menu bar app under `app/` shows that glance, and nothing it does not say
(U966), and below it the swipe menu, read from the swipe verbs (U1011). It
runs on Phillip's Mac: built from `app/` with `scripts/bundle.sh` on a Mac with
a Swift toolchain, or taken from the zip the App workflow uploads
(`docs/DEVELOPING.md`), and signed ad hoc with no Apple account. It is not
offered as a download, and not yet offered to others; without it, `crate
status` is the same reading.

Its menu is short and in plain words (U1041). The first line is a verdict:
`All good`, or `Needs you:` and the counts of what waits on a person (problems,
swipes a person applies or that wait on rekordbox or a backup, approvals, a
backup due, a sync that stopped), with `Working: syncing, step 3 of 12` while
the app's own pass runs, `Working: a backup is running` while the glance names
a backup job, and `Working: a job is running` for any other. Under it are at
most three actions, most urgent first, each ending in `...` because it opens
a window: `Review 48 swipes...`, `Landing approval (started 2 h ago)...`.
The swipe action names every blocker the engine reads now in one title
(U1080), `Quit rekordbox and back up to apply 3 swipes...`, and offers the
review once none holds, even where the last run waited for rekordbox or a
backup. Every action ends at the step that settles it (U1081): a backup due
reads `Back up now (the last is 9 days old)...` and opens the window at
Library, where the button is (it opens, it never starts one), the swipe
action held by the backup alone opens Library too, and `Show the problem...`
or `Show N problems...` opens the list of every problem the verdict counted.
Gates are named by what they do, from the engine's table of a plain name per
gate (`cli/gate_names.py`, carried in the glance as each gate's `title`), and
two alike are told apart by what they would write, then by number. Then one
line each: `Library:` with the oldest backup's age and whether rekordbox is
closed, the Sync item, and `Phones:` with the service and how many are paired,
a submenu holding Copy phone address and the swipe menu, and `Night pass:`
with when the scheduled night pass next runs (`next run today at 13:30`) or
`off`, opening the window at Sync and night pass. A night pass that
stopped or was refused says so, with its cause when the cause reads as plain
words (one naming a command, a flag or a value is left to the window), and
Show what to do...,
and gates idle past the age `crate run retire` acts on (`old` in the glance,
`reports.open_gate_stale_days`) move to an `Older approvals (N)` submenu, oldest first,
each with Open... and, when it offers `abort`, Dismiss... . No verb, gate,
job, run or phone id, ISO time or flag appears in the menu's own lines, times
are relative (a phone's last sync too), and a title longer than about 360
points is cut at a word; a swipe service problem in the Phones submenu still
names the verb that could not be read. A backup is counted from its ages, so a
waiting gate or a running job never hides one that is due.
**Open Cratekit...** opens the Cratekit window, which says every detail the
menu used to list in the menu's own words (U1083): both backup ages in whole
days (or never recorded, or recorded ahead of now), whether rekordbox is
closed, open or unknown, how many jobs run, each approval waiting by its plain
name with how long it has waited and whether it changes the rekordbox library
(`Landing approval, waiting 2 hours, changes the rekordbox library`), how the
night pass last ended, the swipe service, the swipes waiting from each phone
by its name (`2 swipes waiting from iPhone`; a phone's id, said as such, only
while the phones list is not read), why they wait (`They wait for your
review`, `They wait until rekordbox is closed`, `They wait for a fresh
backup`, `They apply at the phone's next sync`), what is in the way now (`In
the way now: rekordbox is open; a backup is five days old or of unknown age`,
or `Rekordbox, the backups and the volume: clear now`, U1080) and the last
apply (`Last applied 2 days ago by the Mac app: 1 removed, 2 energy bands set`,
zeros left out),
under Needs you, Library, Sync and night pass, Phones and swipes, Jobs and
Older approvals, a problem in red. Every id, code and instant the window
showed before is still there, selectable, under a **Details** disclosure in
its section, closed by default: the glance's attention word and its sentence,
each approval's verb, gate and run id and the instant it began waiting, each
job's verb and id, the night record's line, the phone ids, the last
unattended apply's reason code, the last apply's record with its run, and the
time the reading was taken. A source the glance could not read shows its
message in its place. Every action in a section does something on
each click (U1078): one that shows a section scrolls the window there every
time, even to the section already chosen, and one that would only show the
section it sits in is plain text there, never a button that moves nothing.

Needs you lists every problem the verdict counts, the same number (U1081),
each as a plain sentence of what is wrong, its one next step and the engine's
message under Details, selectable: `Refresh` for a source that could not be read
(the backups, rekordbox, the jobs, the approvals, one run's record, the night
record, the phone's swipes, a key this app does not know), `Check the Mac's
date and time, then back up now` for a backup recorded ahead of now, and
`Update the app` for a word from a newer `crate`. A failed status call leads
the list with why status could not be read. Each line stays in its own
section too. Beside the list are Refresh, always there, and, while a problem is
listed, **Copy details**, which copies the
verdict, every problem with its step and message, and when status was read,
as text to hand to a session; one still there after a refresh is for that.

**If you cannot see the icon**, open the app again from Finder, Spotlight or
Launchpad: opening it while it runs opens the Cratekit window (U1245), which
does everything the menu does, Phones and swipes holding Copy phone address,
the swipe service, each phone's settings and Pair a phone, even while status
cannot be read, and Quit Cratekit at its foot. A Mac whose display has a camera notch gives the menu bar less room,
and when it is full macOS puts an icon under the notch, or off the display,
where it is neither drawn nor clickable, while the app runs as it should. The
window then says so in one line, as it does for an icon a menu bar manager
hides. To make room, quit an app whose menu bar icon you do not need, or show
Cratekit's in the manager if you use one.
The first launch that finds its icon hidden, for some seconds within its first
minute, opens the window by itself to say it, once and never at a later launch;
while the icon can be seen, or its place cannot be read, launching opens no
window. The app never moves its icon or another app's.

Library carries **Back up now** (U1081), with one sentence saying what it
does: it copies the library's files to the backup and takes a snapshot of the
rekordbox database, changes nothing in the library, and needs rekordbox
closed. A click runs the backup a person types, `crate --output json backup
run` with no flag, which queues the job, then the drive line that verb names,
`crate --output json backup run --job JOB`, one at a time, in a process group
of its own and with no timeout, so quitting the app leaves it running. It
never passes `--dry-run`, `--check`, `--full` or `--library-emptied` and never
runs a restore; the verb's own refusals (rekordbox or its agent running, the
library root, the destination) stay the authority. A backup already
running elsewhere is followed in the glance, not driven again, and one already
queued, which may carry `--check` or `--library-emptied`, is left to the
terminal with its `crate job resume` line. It is offered
only while the glance reads rekordbox closed and no job running; otherwise its
title says why (`Quit rekordbox to back up`, `Waiting for a job to finish`,
`Waiting for status`). While a backup runs, whoever started it, the button
reads `Backing up...` and the menu's `Library:` line says a backup is running,
read from the glance's jobs, so it survives a restart of the app. It, Sync, the
app's own apply and the swipe review hold each other, Sync and the review
saying `A backup is running`. When it ends status is read again and Library
says what it came to: `Backed up` with both new ages, or the refusal in plain
words with its step (rekordbox running, the library drive not connected, the
destination not reachable, read from the job's own reason and each item's
cause it wraps), any other refusal by its message, and no envelope as a
failure; a refused or failed backup is never said as done. Where more than
the backup holds a phone's answers, Phones and swipes offers `Back up now...`
beside the swipe action, and a backup acknowledgment refused for a backup too
old offers it in the approval window; each scrolls the window to Library.

**The app also backs up on its own** (U1102), so a sitting finds both ages
fresh without waiting on an upload. When it sees rekordbox and its agent quit,
through the same reading that starts the waiting swipe apply, it runs `crate
backup run --only database`, and `--only files` after it when the files'
last backup is two days old or more, so one quit starts one backup. Opening
the app with rekordbox closed starts a database backup only when the database
changed after its last good backup, or when either time cannot be read (U1243);
`crate status` says when it changed as `changed_at`. Once a day, from the
time **Back up the files at** in the Sync and night pass section keeps
(05:47 unless changed, after the night pass's 03:17), it runs `crate backup
run --only files`. Each
starts only while no job, sync, swipe review, swipe apply or open rekordbox
holds the library (the apply goes first when one quit owes both); once
started, every portion owed runs in turn, so the files still back up when
rekordbox opened during the database portion before them, and Library
says `Backing up the database` (or the files) while one runs and `A backup of
the database is owed: Waiting for ...` while one waits. If rekordbox opens
during a database backup, the verb stops the copy and refuses
`rekordbox-running`: no age is published, a snapshot stopped before its marker
is left unmarked, so a restore never pulls it unless named, and the next quit
backs up again.

**A backup that did not finish is tried again by itself** (U1243), Back up now
included: after 5 minutes, then 15, then every 60, and at once when it failed
because the library drive was away and the drive is back. It stays owed until a
backup of that portion succeeds, from the app or the terminal, and a retry waits
for rekordbox and any other run as every backup does. A refusal a retry cannot
settle (no library proven on the drive, another library's drive or destination,
a destination not set, rclone missing, a damaged backup record, a destination
with no room left for the database) and a job you cancelled are said and left
until something changes: the drive comes back, rekordbox quits (the database),
the next day's files time comes, or you use Back up now. Library says which
portion is owed, why the last one failed and when the next try is, such as `Next
try after 12:06`. A launch works out afresh what is owed, from the database's
last change and the files time.

Library's backup lines carry how long each portion's last run took and
what it sent.

The window's Sync and night pass section shows the schedule as `crate schedule
show` reads it: installed or off, the time, whether launchd holds it, the next
run and the `crate` it runs, and `Night retry pending:` with the retry's
number, hour, tries left and what it waits for when a night refused for no
internet or a drive that is away scheduled one
(U1186); nothing when none is pending, the verb's own words as a problem when
it could not read the retry, and `Night retry: not shown by this crate` when
`show` carries no retry at all. Pick a slot (03:17, 06:00, 12:00, 13:30, 18:00)
or type any HH:MM on the 24 hour clock, then Save: a time `--at` would refuse
(25:00, 7.30, nothing) is refused there and runs nothing; otherwise it runs
`crate schedule install --at HH:MM`, then reads `show` back and says what
launchd now holds, the time read back rather than the time asked. Off runs
`crate schedule remove` and reads back off; On installs at the last time
installed or chosen, or 03:17 when there is none. Both run the `crate` the
installed agent names, else the one the last agent the app read named (kept
across launches, so On after Off and a restart uses it), with the absolute
configuration, state and other directories that agent carries, so moving the
hour never changes which copy, which keychain interpreter and which
installation the night uses; when neither is an executable `crate`, they run
the app's own and say which. When `show` cannot be read,
Save, Off and On change nothing and say so. A refusal is said in
plain words with its remedy: a pass holding the staging lock (try again when
it ends), launchd not taking the change, the agent's file not written, an
agent that is not the night's, or a platform without launchd.

Dismiss reads the gate fresh with `crate run show RUN`, then asks once, naming
the approval, how long it has waited and that nothing it planned is written, and
only then runs `crate --output json run decide RUN GATE abort --actor app
--expect-digest DIGEST`, without `--continue`, so the verb never resumes and
only the run record changes. A gate that no longer waits there is not
answered.

Its icon is Cratekit's mark, a record with CK on its label, always shown,
and the verdict is a small badge in its corner: a check for all good, a
raised hand with the count beside the icon when something needs you,
circling arrows while a job runs, a crossed octagon for a problem, and three
dots before its first reading, each its own shape; a word the app does not
know, from a newer `crate`, is a problem. The tooltip and a screen reader say
the verdict in words. The same record, in colour, is the app's icon in Finder
and on its notifications.

It runs `crate --output json status` by the path in its settings, every
minute, when the menu opens and when the app is opened again, never two status
calls at once. A
call that fails (no `crate` at the path, a refusal, a non zero exit, output
that is not an envelope, or no answer within 30 seconds) turns the icon to
`fail` and leads the menu with what went wrong, the time it failed, and the
last good reading under the time it was read, never as the current one.
`crate status` keeps no run record of a call that answers, unlike other
verbs, so the minute refresh never grows the run records it reads, and it
reads each record once a call.

Its **Sync** item runs a sync pass, the one verb a person would type: `crate
--output json --progress json sync land`, with `--pass-run` and the pass to
continue when the night record waits at the backup acknowledgment, or else
when the app's own last pass stopped at the backup check or at an earlier
step's gate, or failed at a step whose steps say to continue it, so a pass
already begun is continued (U967). Its tooltip, and a sentence beside it in
the window, say what a sync does: it downloads what is new in the account,
tags and prepares it, and adds nothing to rekordbox until you approve the
landing. While the pass runs the Sync item reads `Sync: step 5 of 12,
downloading, 2 of 14`, a plain word for each of the twelve steps (U1082; a
step the app does not know reads `Sync: step 5 of 12`) and the counts of the
job the step drives, and the window's progress says the same; a line of
progress it cannot read is counted, never shown as a step. The pass ends on its envelope:
stopped at the landing gate with the run waiting there and the rehearsal's
verdict when the pass names one, stopped at the backup acknowledgment or at
another step's gate, each with the steps the pass names, nothing to land, several earlier passes open with each named, or refused or failed
with the cause's message and its steps; a `crate` that exits without an
envelope is a failure with its exit status and its last event, never a
success. Status is read again when it ends, so the glance shows what waits.
Once it ends, a line under the Sync item says how, with a relative time, until
the next pass starts, and opens the window at Sync and night pass: `Last sync:
nothing new, 5 min ago`, `Last sync: waiting for your approval`, `Last sync:
stopped, rekordbox is open`, `Last sync: failed`. A pass that ends with
nothing to land but a failing check row or a warning says `Last sync: nothing
landed, 2 warnings`, never nothing new (R-2380). A pass refused, failed or
stopped on several earlier passes left open counts under Needs you as `a
stopped sync`, with Show why the sync stopped... . In the window the ending
opens with a plain sentence and its one step: for rekordbox open, a backup
too old, the library drive away or another pass holding the staging lock,
words keyed on the cause's reason; a stop at the landing says to open the
Landing approval. The exit status, the ids and the engine's own steps are
under a Details disclosure in that section, closed until opened.
Once that landing is answered the ending says how (U1106): Approve in the
app's approval window reads `Last sync: landed 1 track` and "The landing was
approved and applied: 1 track landed.", with the applied run's exit status
under Details; Dismiss reads `Last sync: landing dismissed, nothing written`;
an answer the engine refuses names the refusal under the waiting ending, and
once the next status reading no longer lists the gate, since the answer was
recorded before it was refused, reads `Last sync: landing refused, nothing
landed`. A landing answered elsewhere, from a terminal or a session, is read
at the next status reading: its gate no longer listed, the ending reads
`Last sync: landing answered`. A reading taken while the app's own answer
runs, or one that cannot read the run's record, leaves the ending as it was.
The sentence about playlist pairs waiting is dropped the same way once no
pair gate waits, keeping under Details what the pairs hold for your choice.
Sync is greyed out, its item saying in words what it waits for, while the glance shows a
running job, a waiting gate, rekordbox open or unknown, a backup five days
old or more, or before status has been read. A waiting gate is named (U1081):
`Sync: waiting for Landing approval`, `Sync: waiting for 3 approvals`, or,
with only approvals under Older approvals, `Sync: held by 4 older
approvals`, that submenu's count; the window's Sync line says the same and that opening or dismissing
them frees Sync; `crate`'s own refusals stay the
authority. One pass runs at a time, in a process group of its own, so
quitting the app leaves it running, and the next start reads it off the
glance.

Its **approval window** answers a waiting gate and the backup check (U968),
titled with the approval's plain name (`Landing approval`), or `Cratekit
approval` when the glance gives none, and `Backup check` at the backup check
(U1083). It opens from an approval's action under the verdict, a landing a
Sync stopped at among them, from Open... on an older approval, and from
`Confirm the backups are recent...` when a Sync stopped at the backup
acknowledgment. Every gate is read fresh from `crate --output json run show
RUN`, the window saying `Reading the plan...` meanwhile. The landing's gate,
`intake.land.native`, and the swipe apply gate open on a few plain lines
(U1064): for a landing, how many tracks are added and into which playlist and
folder, each track by title and artist with the vocal or dyn tag it gets, and
the rehearsal's verdict in one sentence (equal, differs only in paths,
differs in what is written, no rehearsal, or only adds so none was required);
for a swipe apply, one sentence
per kind of change with a count above zero, then each track with its removal,
favourite, genre, vocals answer, or energy band and folder move in words.
Everything else the gate carries, the prompt, the digest, whether the gate is
explicit and writes the database, every fact in key order and the cut when the
run kept the screen short, sits under **Details**, closed by default. Before
it shows a gate that writes the database the window runs `crate --output json
session ack --as app` (U1177), and when that neither mints nor finds an
acknowledgment it offers no answer but Dismiss and says in its place what is
missing: `Approve waits for a backup` when a backup is five days old or of
unknown age, `Approve waits for the library drive` when the volume is away,
with the check's ages and the engine's message under Details. Any
other gate says it has no summary there, with its facts under Details too and
any option it cannot answer said in view. A gate with no screen to show says
so, its reason and the command that shows it again under Details, and offers
no answer. The buttons, **Dismiss** then **Approve**, stay below the scroll
however long the plan: `abort` is labelled Dismiss and `apply` Approve, the
phone's word, any other option its own word with a capital, and what is sent
stays the option itself. Approve is the default only when it can be answered,
and on a landing whose verdict is not equal or differs only in paths it is
not offered at all, the summary saying why, and the engine refuses the app's
answer there in any case (U964). The paired playlists' rekordbox gate reads
its rehearsal's verdict the same way (U1186): Approve is offered only when the
rehearsal is equal to the plan or the plan only adds and needed none, a
verdict the screen lost reading as unknown, never as equal, and the summary
saying why. A gate whose verb refuses any answer the app records, the false
match removal (`intake.unland.confirm`), offers Dismiss alone and says in view
that it is answered only by a person at the terminal, naming the command,
`crate run decide RUN intake.unland.confirm apply --continue`. Every option but the no answer (`abort`,
`stop` or `skip`), and every option of an explicit gate, asks one
confirmation that names the act (`Approve this landing?`, `Approve these
swipes?`, or the approval's plain name), says what happens in the summary's
first sentence, or the plain name when there is no summary, then `This
changes the rekordbox library.` when the gate writes the database, and
repeats the act on its button; no gate id, run id or digest is in it. A no
answer says `Nothing this approval plans is written. Anything you approved
before it still goes ahead.`, since a run of two approvals goes on to the
next. The
answer stays bound to the screen the confirm was asked on: `crate --output
json --progress json run decide RUN GATE OPTION --actor app --expect-digest
DIGEST --continue`, the window saying `Approving...` or `Dismissing...` with
its progress as Sync shows it. When it ends the window opens with `Done.`, or
`Stopped:` and the cause's message, or the swipe apply's plain result, and how
the verb ended, with every line of its envelope, under Details. When it is
refused because the plan moved since the screen was shown, the window says the
plan changed and nothing was approved, shows the run's current screen, keeps
the engine's message under Details, and sends nothing more; the app never
answers a gate it has not shown in that window. At the backup check the window
says in one sentence that Cratekit checks both backups are under five days
old before new music lands, and offers **Confirm and continue the sync**,
which runs `crate --output json session ack --as app`, then reads `Confirmed`
with both ages as the Library section words them, or why not and what to do,
the engine's message and remedy under Details, and when one is on record
continues the stopped pass with its `--pass-run`, as Sync would, when the
glance allows a pass. Retiring every old gate at once stays in the terminal; the menu's Dismiss answers one.
The paired playlists' gates, `sync.pair.rekordbox` and then
`sync.pair.account`, open on a few plain lines too (U1089): how many pairs
change on that side, the tracks added, taken off and, on the rekordbox side,
queued for download, the tracks held for your choice and the pairs left for
the next sync, then each twin and Tidal playlist with its tracks by title and
artist. Approve there is recorded as `app` bound to the digest shown, under
the gate's own rules (the backup acknowledgment, rekordbox closed, the plan
read again before anything is written, and on the rekordbox side a
rehearsal the rule requires, which the pass made before the gate waited,
U1095), with the `--calls` the screen's
`calls to continue` names put before `run decide`, so the continued sync does
not stop at the default ceiling. When the continued run stops at its next
gate, the window says the answer was recorded and opens on that gate, so the
pair sync is finished there; Skip on either side writes nothing on it.
Approving the rekordbox side writes nothing yet (U1145): `sync pair` writes
neither side until both gates are answered, so the account gate's screen
then carries a "rekordbox half" line saying it is not written, the stop
there a `sync-pair-unwritten` warning, and `crate status` the same on the
run's line while that approval still binds the plan. To hold the account
side, Skip it, which writes the rekordbox side alone unless it is refused, writing
nothing, because a list moved since the plan or the rehearsal rule now asks
for a rehearsal; a gate left open writes neither.
The swipe apply gate's sentences count the phone's five (U1012): remove,
favourite, genres, vocals and energy, each the length of the lists the gate
showed, and under Details as lines. A list the run cut short is counted with
what it left out, and a list the screen does not hold reads `not shown`, never
0. After an apply the window says what happened in a line or two, the clauses
that are only zeros left out, then every other warning in full, such as a file
that stayed where it was; the whole envelope is under Details.

A phone's swipes stuck on the Mac notify only when they need you (U1012). The
app posts one notification, `Cratekit: 3 swipes are waiting`, when swipes wait
and the glance's reason is
`rekordbox_open` or `backup_stale`, once per reason until that reason clears,
and removes it when it does. An apply that ran is never a notification; the
window's `Last applied` line says it. When rekordbox reads closed and the
answers wait on rekordbox alone, the app runs `crate --output json swipe serve
--apply-waiting` once, in a process group of its own and with no timeout. It
runs once at launch, and once each time rekordbox is seen open and then quits.
It holds back while a job runs, while the app's own pass runs, or while
rekordbox or the jobs cannot be read. The window says what that run came to, and
status is read again when it ends. Notifications need the bundled app; a `swift
run` posts none.

The app also notifies, once each, what is new between two readings (U1082):
a pass it started ends (`Cratekit: sync finished, nothing new`, `Cratekit:
the sync is waiting for your approval`, `Cratekit: sync finished, playlist
pairs wait for your approval` naming how many pairs wait, `Cratekit: sync
finished, playlist pairs are stuck` naming a pair run answered in part with
no gate open and the command that clears it (U1107), `Cratekit: the sync
stopped` with the plain cause; a landing's notice names the pairs waiting
beside it, and the pairs' approval the pass brought is not notified twice), an approval that was not in the last reading appears, such as
a landing the night pass left (`Cratekit: Landing approval is waiting`), and
the night pass newly reads stopped or refused (`Cratekit: the night pass
stopped`). Each is removed once it no longer holds: the next pass starting,
the approval or the pass's landing answered, the night pass no longer
stopped; a pass stopped at another step's gate keeps its notice until the
next pass starts. The first reading after
launch posts nothing, since the badge already says it, an approval the app's
own review opened is not news, and a source the glance could not read posts
and clears nothing.

Answers that wait on a person, the glance's `needs_person` (a genre, vocals or
energy answer, the setting off, or the last unattended run waiting on anything
but rekordbox or a backup's age, a plan over the removal limit (U1235) and a
backup copying the database (U1237) among them), are reviewed from the app (U1078). The
action `Review N swipes...` is in the menu, under Needs you and in the
window's Phones and swipes section, and it is offered only while the glance
reads rekordbox closed and both backups under five days, since `needs_person`
is the last run's reason and not a probe; otherwise it reads `Quit rekordbox
to apply N swipes...` or `Back up to apply N swipes...`, shows the window at
Phones and swipes (at Library when the backup alone holds them, U1081), and
starts no run. A click runs `crate --output json swipe
serve --review-waiting`, which brings `crate swipe apply`, every kind of
answer, to its gate as a phone's Approve does: the acknowledgment minted as
`app` by the ages rule, the plan read on a copy and rehearsed on another, and
the gate left unanswered. The approval window then opens on that run, and
Approve there, confirmed once since it writes the database, is recorded as
`app` bound to the digest shown; the click alone applies nothing. While it
runs the action reads `Preparing the review...`, the window says the review is
rehearsed on a copy and nothing is changed yet, and it starts nothing more,
and it, Sync, the app's own apply and Back up now hold each other. A review already
waiting at its gate for under twelve hours, the backup acknowledgment's
validity, is opened again rather than run twice; one left there over the
removal limit (U1235) holds dislikes and favourites alone, so genres, vocals
and energy wait for the Review after it. A
refusal (rekordbox opened meanwhile, a backup five days old, the volume away,
a rehearsal that fails or differs, nothing waiting) is said in an alert and
in the Phones and swipes section, and no gate window opens. N counts only the
answers a review can act on (U1230): one the last plan left, kept or found of no
effect is not in it, and a review that finds nothing to apply names each such
answer with why.

Under the Phones line, the swipe menu (U1011) shows the phone's side, read at
launch, when the menu opens, when the app is opened again and on the window's
Refresh, never on the minute, each fact from a verb under `--output json`. The swipe row reads `crate swipe serve --installed`: the
service answering on its port, installed and not answering, or no login item
installed, with any way the login item differs from what this build writes,
and the address Tailscale gives the Mac, or why there is none. It offers
Install the swipe service when no login item is there (`crate swipe serve
--install`) and Restart the swipe service when one is, which runs
`--uninstall` and then `--install` on the port the service was read on.
An uninstall that refuses installs nothing, unless the service is then read
not loaded, when the refusal was only launchd finishing the bootout late and
the install runs anyway (R-2297). A Restart that ends with the service not
loaded and answering opens the row with Swipe service is down and offers
Install, until a read finds it up. Phones lists each phone `crate swipe phones` lists that is not
revoked, with when it last synced and its swipes waiting, from the glance,
and the tracks it holds in a deal it has not swiped yet (U1058, `2 swipes
waiting, 3 tracks not yet swiped`);
a phone that has not synced in over a day leads the Phones line while the
service answers with nothing to reinstall (`Phones: 4 days since iPhone
synced`), and the Phones
submenu and the window's Phones and swipes section say it in full (U1079).
The app reads the Mac's Tailscale status as JSON, from the command line
inside the Tailscale app, for at most five seconds, and, when it shows a phone
offline, names it off Tailscale in those full sentences and says to open the
Tailscale app on the phone and tap Connect. A device is named by the first
part of its MagicDNS name (`iphone-15-plus` from
`iphone-15-plus.example.ts.net`), since an iPhone gives its host name as
`localhost`, then by its host name, and one Tailscale names by `localhost`
alone is said as a phone (U1084). The service
records no tailnet address for a phone, so the app does not guess which
paired phone a Tailscale device is: it names every iPhone or iPad Tailscale
shows offline. Tailscale not installed, not running, or not readable leaves
only the age;
each phone's submenu has Dislikes only mark, never delete, which sets its cap
to `mark` when on and `remove` when off (`crate swipe phones --cap`), and
Revoke, which asks once (U1083): that the phone can no longer reach the Mac,
that its swipes still waiting, counted from the glance, are never applied, and
that pairing it again makes it a new phone; only Revoke there runs `--revoke`,
and Cancel runs nothing.
Whose favourites a phone makes, Phil's or Lisa's (U1066), is set with
`crate swipe phones --person` for now; the menu shows a phone with no
person as before, and its favourites are general ones, which colour an
uncoloured row Pink.
Pair a phone asks for A phone that can delete tracks or A phone that only
marks dislikes, runs `crate swipe pair --cap` with that cap, and opens a
window with the code as a QR code and its eight digits, where on the phone it
goes (Sift's Pair this phone screen, under Code, then Pair), and until when it
works as a local clock time. The QR code carries the digits alone, since an
address would open the browser and not the Home Screen app, which pairs on
its own; read or copy them into the app's form. A verb that refuses shows its
reason, its message and its first step in the menu.

Which workflows have run on a real library, and with what result, is recorded
per workflow in [`cutover.md`](cutover.md). For a workflow not recorded there,
run a small batch first, with a current backup, and check `crate restore list`
afterwards.

## Recipes

### Take a collection export

```bash
crate export collection /path/to/collection-export.xml
```

With rekordbox closed, writes a collection export from a copy of the database;
the live file is never opened. It never replaces a file, refuses a name ending
`_inboxed.xml`, `_synced.xml` or `_favorites.xml`, leaves smart playlists out
(counted and named), and carries no tempo, grid or cue points, so it is not a
backup. Take a new one after anything writes the database.

### Run a sync pass

The everyday path from the streaming account to filed rows. It needs a
database native intake tree.

```bash
crate sync land
```

`sync land` takes the pass to its landing gate in one verb: preflight
(rekordbox closed, no backup running), `sync all`, its intake jobs, the
missing list, the download, then the tail in this order: `tag folder`, `tag
guess`, `analyze run`, `analyze restamp`, `name apply`. No step runs the
vocal model (U974): a new track's vocal level and its `vox` My Tag come from
rekordbox after the visit, through `analyze adopt`, so a pass needs no
`vocals` extra and asks nothing about one. It then rehearses the landing on a disposable copy of its own, with
the landing's own arguments, when the rehearsal rule requires one (U1092, `intake
land --rehearse --if-required`, below), plans `intake land` and stops at
`intake.land.native`, printing the two commands that answer and apply it and
the rekordbox visit after. rekordbox may be open for the download and the tail
alone (U1149): the sync, the intake jobs and the missing list read the library
and sit behind the preflight, and once the tail is done the pass checks again,
before its rehearsal, or its landing where none is rehearsed, and stops there
while rekordbox, rekordboxAgent or a backup runs (`rekordbox-running` or
`job-driver-held`), every step before kept, continued with `crate sync land
--pass-run RUN` once they are gone, without downloading again. Before the
download starts, its `sync.land.rekordbox` row, a progress line and
`data.summary.rekordbox` (`tracks`, `may_open`) say which kind of pass it is:
over 30 tracks rekordbox may be opened for the wait, at 30 or fewer it is kept
closed. A continued pass whose download already ended says nothing, since it
fetches nothing. With `--pairs`, a pass that ends before its landing (nothing
downloaded, or nothing to land) checks the same way before its pair step plans
anything, and stops at `pair`, its way on carrying `--pairs`. A track added to rekordbox by hand meanwhile is
in the rehearsal's own plan, which reads the library again. Its
`sync.land.closed_again` row says the second check passed. The gate's verdict on that rehearsal is
`data.summary.rehearsal`: `verdict` (`equal`, `differs-in-paths`,
`differs-in-writes`, `none`, or `skipped` when the plan only adds and no
rehearsal was required, with the rule's `reason`) with `rehearsal_run`,
`rehearsal_digest` and `plan_digest`, so nothing more is run or read by hand
to compare them. A skipped rehearsal copies nothing, and its
`sync.land.rehearse` check says why.
Each step is a line on standard error as it starts; `crate --output json
--progress json sync land` writes them, and each job a step drives, as JSON
events an app follows the pass by (see the root options above).

`--pairs` (U1089), which the night pass and the menu bar app's Sync give,
adds a step, `pair`, once the pass has reached its end (nothing to land,
or the landing gate), its last but the owned gates below: it plans `sync pair` for every marked pair under its own
run and stops at `sync.pair.rekordbox`, answering nothing, so the pairs wait
beside the landing. Before it leaves that gate waiting it runs `sync pair
--rehearse --if-required` under the same run (U1095), and, when that
rehearsed, shows the gate again, so its screen, which the app reads, says
`equal` or `skipped`. `data.summary.pairs` says what came of it: `state`
(`waiting`, `answered-in-part`, `same` or `not-planned`), `waiting` (the pairs
with something to write), `run`, `gate`, `on_hold` (each twin holding tracks
for your choice and its count), `left_out` (each pair left for the next
sync) and `rehearsal` (`verdict` `rehearsed`, `skipped`, or `failed` with its
`reason`, in which case an Approve of the rekordbox gate is refused until it
is rehearsed). An earlier pair run answered in part is left as it is, and
`openable` says whether it has a gate open, so the menu bar app's approval
window offers it; one with none open is said in the app as stuck, with
`clears`, the one command that clears it (`crate run decide RUN GATE skip`).
A pair run whose every gate it reached holds an answer, one of them binding a
plan that has since moved, is finished (U1107): its next resume would refuse
that answer as stale, so the pairs are planned afresh under a new run and the
old run is named in `settled_runs` with the command that clears it; the pass
never rewrites it. `crate doctor`'s note on runs at a gate also names a
pass's pair run that has waited at a pair gate for more than a week with no
gate open. It never changes how the pass ends, but one: a pass with nothing to
land whose pairs need the backup acknowledgment stops there, minting none, as
a landing does, so the menu bar app's Confirm continues it. Without `--pairs`
the pass plans no pairs, and the `crate-sync` skill runs `sync pair` before the
visit, with the account's marks, filing, `sync removed` and both swipe steps,
since none of them needs rekordbox's screen (U1137).

With `--pairs` the pass then plans each playlist it names under
`summary.owned_whole` (every track already owned, so nothing of it lands,
U1116) at its own gates (R-2667): `crate sync mark --job JOB_ID` while it is
unmarked, stopping at `sync.mark.confirm`, and `crate sync twins --job
JOB_ID` while it has no twin, stopping at `sync.twins.approve`, each under a
run of its own and answered by nobody. The twin is rehearsed under its run
with `--rehearse --if-required` and its gate shown again when that
rehearsed, as the pair step does. The menu bar app's approval window lists
both runs, and your Approve marks the playlist and makes its twin.
`data.summary.owned_gates` has one entry per playlist and verb: `verb`
(`mark` or `twins`), `job`, `state` (`waiting`, `same`, `withdrawn` or
`not-planned`),
`run`, `gate`, `rehearsal` for the twin, and `message`; the
`sync.land.owned_gates` row is info while they wait and a warning when one
could not be planned, which never changes how the pass ends. A run of the
same verb for the same job already waiting with no answer is planned again
in place; one holding an answer over a plan that has since moved is left and
named in `stale_runs` with the command that clears it (`crate run decide RUN
GATE abort`), and a fresh run is planned. A playlist finished another way,
its twin made by hand or its mark recorded by a later landing, is offered no
more (R-2669): each run of exactly `sync mark --job JOB_ID` or `sync twins
--job JOB_ID` still waiting with no answer that the pass did not plan is run
again in place, and the verb, planning nothing now, withdraws its offer, so
the entry reads `withdrawn` under that run and the approval window lists it
no longer; one that still plans something shows its gate afresh, and a
`sync twins --job` that now refuses withdraws its offer too (U1206). Either verb
run again under a run that showed its gate does the same by hand, and a run
already answered is never rewritten. Their progress lines are said under
the `pair` step. Without `--pairs` the pass only names the commands.

With `--pairs`, a pass that ends with no landing waiting at its gate (its
landing has landed, or there was nothing to land) also leaves `crate inbox
rotate --if-writes` waiting at `inbox.rotate.approve` under a run of its own,
rehearsed under that run with `--rehearse` and shown again (U1119), so a batch
moves into `Archive / <year>` at 30 days, and an archived playlist that another
one holds whole, or 90 days old, goes (U1232), with nobody typing the verb.
`data.summary.rotate` says what came of it, as an owned entry does, and the
`sync.land.rotate` row is info while it waits and a warning when it could
not be planned or its rehearsal failed. A rotation with nothing to write asks
nothing; one left waiting is planned again in place, and withdrawn when it
plans nothing; by hand, `crate --run RUN_ID inbox rotate --if-writes` withdraws it
the same way, which the verb without `--if-writes` does not. A pass whose landing waits at its gate or failed dispatches
none, so a landing answered later never moves INBOX under its plan. Answer it
in the approval window, or as the `crate-sync` skill says; it is never
answered on rekordbox quit.

While `outbound.twin_homes` or `outbound.twin_name_homes` maps something, the
same pass first leaves `crate sync twins --moves` waiting at
`sync.twins.approve` under a run of its own, rehearsed, when a twin's Tidal
folder or name gives it another home (U1204, U1219), and
`data.summary.twin_moves` and the `sync.land.twin_moves` row say what came of
it as the rotation's do. The state reads `held`, nothing planned, while the
twin of an owned whole playlist waits at the same gate; the next pass plans it.

After the rotation the same pass leaves the set archive waiting (U1202):
`crate organize --only sets --if-writes` under a run of its own at
`organize.account.apply`, so a set playlist whose download is proven leaves
the top of the account for `Downloaded Sets <year>` with no step to remember.
`data.summary.sets` names the sets to file and, under `left`, each still
waiting with how many of its tracks the library holds and which it lacks; a
library that could not be read is a warning and files nothing.

Last, the same pass leaves the account mirror waiting (U1159): `crate
organize --only mirror --if-writes` under a run of its own at
`organize.account.apply`, planned after the rotation and every write the pass
made, so the account's INBOX, genre tree, Favorites and WIP folders follow
rekordbox's with no step to remember. `data.summary.mirror` names each
folder's counts (playlists made, removed and renamed, tracks added and taken
off, rows unmatched) and the calls its plan spent. The plan runs under a call
ceiling of its own beside the pass's (R-2813), `[provider] mirror_calls`
(1,000, so a whole plan of about 700 to 800 calls fits), or `[provider]
calls_per_command` where that is configured higher, held to the hour's
budget, or a `--calls` the pass was run with (R-2817), counted from the
mirror's first call, so a download that spent most of the pass's ceiling
leaves the mirror its whole one; one command's ceiling, `[provider]
calls_per_command`, keeps its 500. The hour's line and the night's budget are
the pass's and still bound it. Under `sync night` the pass's own work is held
to one command's ceiling, but the mirror runs under its own ceiling and what
is left of the night's budget as the firing began, counted from every call the
firing made (R-2826). Its own ceiling is still held to the hour's budget,
which `sync night` lowers to `[provider] night_calls_per_hour`, 1,000, so a
whole plan fits (R-2828): a 700 call plan after a pass that spent little
reaches its gate under a night with room, while after a pass that spent 450
the hour's line stops it, the row naming when the hour frees. An installation
that sets that hour below a whole plan, 600 say, keeps its own: there no
firing can finish one, so until a whole plan is recorded each firing plans it
and the hour stops it, and once one is, the skip below spends nothing on it.
The
row and `data.summary.mirror` (`ceiling`, `ceiling_raised`, `ceiling_key`,
`ceiling_held_to_hour`) name that ceiling. The
`sync.land.mirror` row is info while it waits and a warning
when it could not be planned, a folder of it was refused, or another run of
`organize` than the pass's own set archive waits at the account gate, in
which case none is planned beside it, or two of the pass's own mirrors wait at
once. A plan the hour's line stops says
when the line frees; one the night's budget stops says so, and the next pass
plans it. The calls of the last plan that reached its gate or had nothing to
write, with no folder refused, are recorded (`mirror_whole`, in the
installation's state), and under a night line too small for them the mirror
is not planned and spends nothing, a warning (`mirror-night-too-small`): its
own ceiling under the night, held to the night's hour, below them, which no
firing can finish, the attended pass or the app's Sync planning it; or the
night's remainder below them, which the next firing with room plans; a
record or a gate total that cannot be read is a warning and the mirror is
planned, the night's line still bounding it. One its own ceiling stops says so and is recorded
(`mirror_stop`, in the installation's state), and the next pass at a ceiling
no higher plans nothing, a warning naming the stop (`mirror-stopped-at-ceiling`),
until its ceiling is above the stop's: `[provider] mirror_calls` raised above
it (and `calls_per_hour` where the hour's budget held it), or the pass run with
a `--calls` above it, and a pass's plan at that higher ceiling that reaches its gate or
has nothing to write clears it (a mirror run by hand does not); a stop record
that cannot be read is a warning and the mirror is planned;
INBOX the mirror could not read is a
warning, never read as nothing to write. A mirror with nothing to write asks nothing; one
left waiting is planned again in place, and withdrawn when it plans nothing.
It is never rehearsed, an account step alone. Answer it in the approval
window, whose `mirror counts` fact names each folder and whose `calls to
continue` fact names the ceiling its continue needs, which the window passes
on, or as the `crate-sync` skill says; the answer applies the plan its gate showed, and a write since
reaches the account on the next pass's mirror.

A fresh pass, but one `--only` filters (below), takes every download `sync pair` queued (an `intake playlist`
job from source `playlist-pair` under no run) into itself, as it takes
`crate organize`'s mirror downloads, so a track added on the account to a
paired playlist the library lacks lands with the next pass; the summary names
them under `pair_downloads_taken`.

- A tail step that fails ends the pass there; no landing is planned over
  files the tail did not run on. A rehearsal that fails ends it too, with
  `data.summary.rehearsal.verdict` `failed` and the cause beside it, so no
  gate opens over it; one that needs the backup acknowledgment stops there.
- No rehearsal runs when the intake tree is on the xml bridge; the
  `sync.land.rehearse` check says so, and `data.summary.rehearsal.verdict`
  reads `none`. A staging folder that holds nothing a landing takes is
  rehearsed too (U1093): the rehearsal places the pass's owned hearts alone
  on a copy, or finds nothing.
- The tail's `analyze restamp` is passed `--scored-by` with the pass's
  `analyze run` job, so it does not measure energy again on a file that run
  just scored: the run measures energy the way the restamp does, over the
  same two minutes of the same audio. It still restamps a file the run
  skipped (one it had measured already), could not measure or score, or
  scored under a calibration that is no longer the active one, a file whose
  energy tag changed since, and a file whose length moved when the run wrote
  its tags (an MP3 with no Xing header, whose length is read off its size,
  so the two minutes measured are not the same ones). Its `restamp` row says
  how many it left out, and when the run scored every staged file it queues
  nothing and says so.
- When every genre catalogue but Discogs refuses this machine (Beatport's 403,
  a bot wall), a pass with a `discogs-token` recorded carries on: a file
  Discogs searched and could not tag is left with no genre, never recorded
  `no-hit`, goes through `tag guess`, analysis, naming and the landing, and
  lands under needs genre unless the guess gave it one; `tag retag` and `tag
  suggest` ask the catalogues again later. The pass names each such file and
  the refusing catalogues, with the date each began refusing, in its
  `refused` row and its summary's `refused` (under `tail` for `label sync
  --go`). With no token, or with Discogs refusing too, the pass stops at its
  tag step as before and says which catalogues refused this machine and since
  when, and, with no token, that `crate login discogs-token` lets it carry on.
  A file no catalogue could be read for, by a timeout, a failed name lookup or
  a server error, still fails its item and stops the pass at its tag step; a
  file Discogs missed beside a Beatport that was down is settled askable and
  carries on, as it has since a token was first asked for, and is not named
  among the refused. `label sync --go` and `sync bandcamp` run the same tail
  and behave the same.
- A track the download refuses for good (lossy only, gone from the provider,
  or a stream the provider refuses the account) is named and skipped, except a
  hi res track whose CD quality stream is refused after its hi res one, which
  ends the pass. Anything a wait would mend ends the pass.
- The pass's summary carries `leftovers`, how many of its tracks the mark will
  settle without them: those its download refused under the policy for good
  (lossy only, not found, not streamable) and those an open review question
  waits on, and `leftovers_log`,
  the log that names each once the pass's playlists are marked (`crate sync
  leftovers`, under Mark the account); above zero a `sync-land-leftovers`
  warning says it, and the menu bar app's notice after a Sync names the count.
- A missing track already staged by an earlier unlanded download is not
  downloaded again, and not landed with this pass either: every download
  stages into the one folder and a landing takes the whole of it, so the pass
  refuses, before its download and again before its tail, while the folder
  holds anything that is not its own. It names each download and how it
  lands: an earlier pass's with its `crate sync land --pass-run RUN`, a label
  go's with `crate --run RUN label sync --go`, a plain `acquire download`'s or
  a fallback fetch's by moving it out and landing it on its own, and files no
  download names, which a tail's `name apply` renames or a person put there
  (with the landing under the pass, if they are its own tracks and it no
  longer knows them). The pass's
  own tracks its tail renamed are its own when it is continued, by what its
  tail left in the folder when it stopped (name, size and modification time),
  until its landing is proven. A folder or a library root that cannot be read
  refuses. A download that finishes, or a file put in the folder, while the
  pass's tail runs refuses the landing before it is planned, and the tail's
  record is not kept: move what arrived out, then land the pass with the
  `crate intake land` the refusal names. `label sync --go`'s tail refuses the
  same way.
- One recording downloaded from two releases is kept once (U1198). When files
  this pass downloaded would take one name, `crate sync land` decodes them:
  equal audio (samples, rate and channels) is one recording, so the copy with
  the earliest release date is kept, an undated one last, then the lower
  provider id, and the pass goes on. Each playlist that asked for either holds
  the kept one, and no later pass downloads the other. Nothing is deleted: the
  others move to a folder beside download staging, `<staging>-duplicates/<pass>/`,
  where you may delete them, and the report's `one-recording` row and
  `data.summary.set_aside` name each copy, where it went and which was kept,
  as `crate sync night --last` does for a pass run at night. A pass
  interrupted while it settles continues as usual and names the copies it had
  already moved.
- Any other two staged files of one name, or with one ISRC, stop at `name
  apply` as before; keep one, move the other out, and continue. The pass's
  `left-in-place` row says why it settled nothing: the audio differs, a file
  does not decode whole, one is not this pass's own download or is in the
  collection, the kept copy would not answer every row that asked, or a row
  would gain another file. `name apply` run by hand, `label sync --go`,
  `intake land-set` and `sync bandcamp` never settle one.
- `crate sync land` says where its time went (U1127): `data.summary.timings`
  holds one row a step in the order it ran, `step`, `started`, `ended` and
  `seconds`, kept when a step refuses. A continued pass appends its rows to
  the earlier invocation's, and each of the verbs run after it on their own,
  or continued by `crate run decide --continue`
  (`intake land`, `analyze check`, `analyze adopt`, `inbox analyzed`, `inbox
  rotate`, `sync pair`, `sync mark`, `sync twins`, `organize`, `route resort`,
  `sync removed`, `swipe unlist`, `swipe unheart`) adds a row, `verb`, its run, outcome and
  seconds. `crate sync land --timings` prints the latest pass's rows and runs
  nothing; the record is `pass_timings.json` in the installation's state
  folder and holds one pass.
- `crate sync land --pass-run RUN_ID` continues an earlier pass, by either run
  id it printed. Jobs already ended are read, not driven again. A pass whose
  download failed in part is continued over its own list: when the list read
  again is shorter than the copy its download was queued over, that copy is
  kept and the download is retried over it (U1114). A retry runs every failed
  item again and a fetched track lands with the pass, so the copy is kept only
  when each track that left the list is one the download skipped (declined or
  refused); a list that gained a track, changed one, or lost one the download
  fetched or would fetch is still refused over the copy.
- `crate sync land --only PLAYLIST` (U1167, repeatable) takes only the named
  new account playlists, each by its URL, its id or its exact name on the
  account, and leaves every other new one for the next pass. It is the same
  pass with one filter, handed to `sync all --only` before anything is
  queued: the named playlists are queued, downloaded, rehearsed and landed as
  a full pass takes them, so each gets its INBOX playlist in the month form
  (`<name> dec 26`), unless it lives in a working folder (U1239, below), its
  custom playlist twin and its mark, `organize --only
  marks` files them, and the next full pass does not offer them again. A
  playlist the account does not list, a name two of its playlists share, and
  one the pass would not take (already marked, taken by an earlier pass, held
  by an open intake job, empty, or a label, set, paired or mirrored playlist,
  or one whose pair was released)
  refuse `sync-only-refused` by name before any job is queued. One whose pair
  was released names both ways to take it (U1211, under `sync pair` below). One an
  earlier pass took or still holds names that pass's `crate sync land
  --pass-run RUN`, the way it lands, or, when that pass already landed, its
  mark, `crate sync mark` (R-2859), which leaves it alone while a track of it
  is still missing; one an intake job queued by hand holds
  says so and names `crate job cancel JOB`, after which `--only` takes it as
  a pass; one a hand job already took is said to be so, with no command. The
  last step names the rest to run again, or says none is left. Every way on
  a stopped `--only` pass prints keeps its `--only`, never a full pass. As every pass does, its listing also takes the tracks earlier
  taken playlists still owe (U1113), which land in those playlists' own INBOX
  playlists, or in none for one that lives in a working folder. `data.summary.only` names the playlists it took under `taken` and those it
  left under `left`, as its `sync.land.sync` row does. Such a pass plans no other source, and leaves
  the downloads `crate organize` or `sync pair` queued for the next full
  pass, saying so. `--pass-run` alone continues it from its own jobs, without
  listing the account again, so a continued pass `--only` filtered names what it took under
  `data.summary.only.taken` and carries no `left`, which the run that started
  it holds;
  `--only` beside `--pass-run` must name exactly that pass's playlists.
- A track the downloader saves under another suffix than it reports (a FLAC
  extracted from its stream, reported under the `.m4a` it guessed for a track
  whose catalogue entry carries no quality tags) lands as the file it saved,
  checked lossless like any other (U1114).
- One pass stages at a time: `sync land`, `label sync --go`, `intake
  land-set` and the night pass below each hold one staging lock for the whole
  of a run, and a second
  refuses `staging-held`, naming the holder's verb, process, run and start.
  `crate schedule install` and `remove` hold it too while they boot the night's
  agent out, so they wait for any pass, never ending a night in progress.

Then, in order:

1. Read the rehearsal's verdict, then answer and apply the landing with the
   two printed commands.
2. `crate sync mark --pass PASS` to record the finished account playlists as
   taken.
3. The rekordbox visit, below, last, since it is the one step that needs
   rekordbox's screen (U1137).

**The rekordbox visit.** Cratekit never analyses inside rekordbox and never
writes a grid. Open rekordbox, select `INBOX / Analyze` and run Analyze Tracks:
rows with the `dyn` My Tag first, with Analysis Mode Dynamic; then rows without
`dyn` last, with Analysis Mode Normal, high precision off, BPM/Grid, Phrase,
KEY and Vocal on, CUE off, the Dynamic run's other settings the same. Vocal is
on so that rekordbox's own vocal reading exists for every new row. The order matters: the last
Analyze Tracks run sets the mode the next launch's Auto Analysis dialog shows,
so a visit that ends on Dynamic leaves that dialog reading Dynamic.

With Auto Analysis on in rekordbox's preferences the visit is shorter. Open
rekordbox and bring its window to the front: it raises one dialog saying Auto
Analysis is starting, with the fields it will use. Press OK only when it shows
every one of the Normal settings above and no field set
otherwise, and it analyses every row waiting with no selection; otherwise,
Cancel it and select as above. Until rekordbox's own Analysis preference has
Vocal on, the dialog is expected to show Vocal off, and then it is cancelled
and Analyze Tracks sets it. Auto Analysis runs on its preference's own
mode, so rows with `dyn` still take Analyze Tracks with Dynamic, and after
them one row without `dyn` takes Analyze Tracks with Normal again, so the
visit ends on Normal; a batch whose every row has `dyn` ends on Dynamic, and
the next launch's dialog is cancelled. Cratekit never turns Auto Analysis on or off.
rekordbox's Auto Analysis analyses every track it finds unanalysed, however it
came in, so whether it is on is yours to choose.

Quit rekordbox and confirm `rekordbox` and `rekordboxAgent` are gone. Then:

```bash
crate analyze check        # exit 0 done, 12 rows still waiting, 27 suspect
crate analyze adopt --rehearse   # plan it on a copy beside the rows' analysis folders
crate analyze adopt        # titles take rekordbox's key and tempo, files its vocal level
crate inbox analyzed --rehearse  # the clear on a copy, read back and recorded
crate inbox analyzed       # take the analysed rows out of INBOX / Analyze
```

`analyze adopt`, `inbox analyzed` and `route resort` rewrite, remove or move
what the library holds in every item, so each is rehearsed before every apply
that writes, by its own `--rehearse` (U1138): it copies the database and the
library state into a scratch area of its own run, beside the session log for
the clear and the resort, writes the plan on the copy (the clear and the
resort) or plans on it (the adopt, which copies each scope row's analysis
folder beside the copy and stops short of the apply, since an apply would
write the real files' tags), records the plan's digest under its scope, and
removes the area on success and on failure, naming where it was left if the
removal fails; the screen names what it copied and its size, and nothing in
the library is written. Every rehearsal, of any verb, reads what the live
database holds before and after (U1209): another program that only opens or
closes the library beside it changes nothing, and one that writes it, even
where the write is still in the database's log, ends the rehearsal
`rehearsal-library-moved`, saying the live database moved while the rehearsal ran and
to plan again. A rehearsal that watches the music folders says the same of a
folder whose only change is what another command did to its files meanwhile and
noted. A `crate swipe apply` pass, run by the swipe service or at the terminal,
notes a disliked track's file gone to the Trash (R-2971), in the pass that took
its row out or a later one that finished it, and a file given a genre, an energy
band or a Peak mark chosen on the phone (R-2987). `crate tag set`, `tag rows`,
`tag suggest`, `tag peak`, `tag energy`, `analyze adopt`, the account's edits taken into
rekordbox by a sync pass, `intake unland` and `tag campaign`'s rows and suggest
steps note theirs too (R-3000), each in its own session record. A command that keeps no such record
notes its files in a journal of their own, `file_steps.jsonl` in the
installation's state folder, which `crate restore list` never shows and which
keeps a step two days at least (R-3013): `tag second`, `tag remap`, `tag retag`, `tag folder`,
`tag guess`, `taxonomy alias` and `tag campaign`'s words step, `analyze run`, `analyze restamp` and `analyze
vocals`. A file brought to a new name is noted there too, its old name and its
new one, by `name apply`, `repair paths` and `intake land`. Each note holds the
file as it was and as the command left it, so a watched folder that moved in any
other way is refused as a defect to report: a file written, moved or added by a
command that notes none, `crate delete review`, `adopt apply`, `intake shelve` or
a download into staging among them, one a person moved, or the same file written
by anything else too. A rehearsal that lists the library state reads the phones'
answers store the same way (R-2961): a phone's request that only reads changes
nothing, and one that writes it, an answer, a deal or a pairing, ends the
rehearsal with the same refusal, saying the phones' answers store moved, with
the backup acknowledgment when that moved too, since the swipe service mints
one before it applies answers. A backup acknowledgment minted by something else
while the rehearsal ran, the menu bar app, a phone's landing approval or a
session, ends it with the same refusal too (R-2973), saying the acknowledgment
moved, to plan again, and to report it if nothing else was minting one. So does
what a `crate swipe apply` pass or `crate tag set` wrote there while the database
stayed as it was, a genre marked by hand, or an energy level written, on a file alone
(R-3001): its session record, the snapshot it took, an old snapshot its close pruned,
and the state files it rewrote, each only where that record accounts for it. A
later pass that finishes a dislike stopped part way, trashing its file or finding it
gone or refused by the Trash, adds to the record of the removal and writes the
tombstone, and both are said the same way where that record accounts for every write
of it since the rehearsal began (R-3015).
Any other library state file that changed, one of those written by anything else
too, or an acknowledgment the rehearsal minted itself, is still refused as a
defect to report. An adopt whose copy is
short of an analysis folder the library holds is refused
`rehearsal-copy-incomplete` rather than planned differently. The live gate
shows `rehearsal_verdict`, `equal` or the lines that differ, and an apply over
anything but an equal rehearsal of today's write code is refused
`rehearsal-required` for every actor, naming the command that rehearses it.

A visit that analysed the batch but could not give its `dyn` rows their
Dynamic run leaves them with `--leave CONTENT_ID`, once per row (U1154):
`crate inbox analyzed --leave 1234 --rehearse`, then the same leaves on the
run that applies. Each row left stays in INBOX / Analyze for the next visit,
an analysed one named as left by `--leave` and a waiting one by why it
waits, and the rest clear; a row already cleared cannot be left. The rows left are in the
plan's digest, so a rehearsal with other leaves is refused at the apply, and
a leave naming a row INBOX / Analyze does not hold is refused
`analyzed-leave-unmatched` before anything is planned.

`analyze check` reads a copy and writes nothing: every row analysed, every
grid one tempo (or moving on a `dyn` row), Key filled, and how often the
title's key and tempo agree with rekordbox's. A title that differs never makes
the visit suspect; the check counts it and names `crate analyze adopt`. It
also counts the analysed titles with no head in the title or the file name to
which rekordbox gave both a key and a tempo (`headless`), every such row a
landing since U343 added, and names `crate analyze adopt` for them, which
plans each a head built from them; a row it cannot stamp is left and named
there. The key floor it once held the title keys to went with the run's own
key (U343). It also reads what rekordbox's own Vocal analysis heard on every
analysed row (U971), from the vocal section of the row's `.2EX` analysis file:
one line says how many rows carry that reading and how many do not, and each
row in the `--output json` items carries the share of frames at or above each
strength 1 to 4, beside the file's `voxlevel` and whether the row carries the
`vox` My Tag. A row analysed with Vocal off
carries none (`absent`), and a section off the layout measured on rekordbox
7.2.x, in any field whose value was measured, reads `unreadable`, never a guess. The reading never changes the verdict
or the exit status.
A row marked `dyn` whose grid reads one tempo is listed in the summary's
`dyn_constant` and named in a warning, `analysis-check-dyn-constant`, which
says a Dynamic run is owed for it unless the visit's record says one ran and
names `crate inbox analyzed --leave`; it never changes the verdict or the exit
status, since a Dynamic run can also find one tempo (U1154).
`--pass` or `--session` names one landing.

`analyze adopt` gives each analysed row whose title head names another key or
tempo rekordbox's answer, since rekordbox's is the more reliable, and gives a
title with no head one built from rekordbox's key and tempo (U342), shown as
`stamped` apart from the corrected rows: the head the naming engine writes,
the key padded Camelot, set before the whole title, so `[MP3] Alpha` becomes
`09A - 98 - [MP3] Alpha` and no other character changes. A title with no head
is stamped only with both halves: one rekordbox did not key, or whose tempo is
zero, is left as `no-head-unanswered` naming the half missing. The key is
the Key column's and wins on any difference, one Camelot step included; the
tempo is rekordbox's rounded, and wins only when the head is more than one
beat away. On a title with a head only those two parts of it change, and on
one without, only the new head is added, in the row's title in rekordbox, the
file's title tag and the file's key tag; the rest of the title, the lossy
marker included, keeps every character. It never writes the Key or
BPM columns, a grid or a tempo tag, and it never renames a file, so the file
name keeps its old head, or keeps having none; `name apply` and the library
index read the title tag's head first, so the old head is never written back. It reads the backup
acknowledgment first, shows every row before and after with its key relation
and tempo behind an explicit gate (`analyze.adopt.confirm`), and `--leave
CONTENT_ID` holds a row out, given again on the run that applies. A row is
left and named when it has left the collection, rekordbox has not analysed it,
its title has no head and rekordbox did not give both a key and a tempo, its
title has no head at the front but ends like one, so the stamp is refused
(`head-at-end`), or otherwise cannot be stamped, such as one holding nothing
after the lossy marker (`no-head`), its title
has no head this engine reads but begins, after any bracketed marker, with a
key and a tempo spaced as the engine writes them, its letter upper case, such
as `13A - 124 - Alpha`,
`06A - 124` or `[MP3] 8A - 125 - Alpha` (`head-unread`, rather than given a
second head; a head in another spacing or case, such as `8A - 125 Kilo` or
`13a - 124 - Romeo`, is not recognised and is still stamped), its head could not be read back
once built, rekordbox gave neither a key nor a
tempo, its file's path resolves to no file on this machine or the file is
missing or unreadable, its file lies outside the library root, through a
prefix rule or a path that climbs out of it (`outside-root`, by adoption's own
test), the file's title tag says another title (for a title
with no head, anything but that title or the stamped one), or `--leave` holds
it; on a title with a head a missing key never stops the tempo, nor a missing
tempo the key. The tempo compared is
rekordbox's rounded half up to a whole beat. A file that cannot take its new
title keeps its row's old title, and the run ends refused under
`analyze-adopt-unwritten` naming it, after the rest landed; run it again once
the file can be written, and every row left is named on that answer as on any
other. Over INBOX / Analyze, an intake tree that cannot be read, one still on
the XML bridge, refuses before the gate with its own reason; an INBOX / Analyze that is absent or empty
plans nothing and says why (`adopt-scope-empty`). The scope is
the check's: INBOX / Analyze by default, `--pass` or `--session` for a landing
already cleared from it, never the back catalogue unasked. `--library`
(U1018) asks for the back catalogue: every active row of the collection, for a
title audit of the whole library, so a track landed before heads were adopted,
or added by hand, takes rekordbox's key and tempo too. It plans, gates, writes
and records exactly as a pass does, any two of `--pass`, `--session` and
`--library` refuse together, and the gate shows what the plan would change
(`changes`: stamped, key changed, tempo changed, file only for a title already
correct whose file is not, and left by reason), so the size of the write is
read before it is approved; the answer carries the same counts in
`data.totals.changes`. It reads no intake tree. A row whose ID is stored as
bytes cannot be read and is said under `adopt-rows-unread` beside the rows
planned, or under `adopt-scope-empty` when no other row is active. Rows rekordbox has not
analysed are left `not-analysed`, never guessed; run it after rekordbox has
analysed the collection. The run's session record
keeps each file's old title and key tag beside the database capture; a restore
of that session puts the rows back and then each file's title tag and key tag,
read back, a key tag the file did not have before removed again. A file it
cannot put back is named, and the restore ends refused under
`restore-tags-unwritten` after the database and every other file landed.

`analyze adopt` also takes rekordbox's own Vocal reading (U973), in the same
gate and the same write. Each analysed row whose `.2EX` carries the vocal
section gets a `voxlevel` in its file, the percent of frames at or above the
strength floor (`analysis.rekordbox_vocal_strength`, 1 by default) rounded as
the model's level is, and a `voxdetector` tag saying `rekordbox` scored it. A
row whose level reaches rekordbox's cut (`analysis.rekordbox_vocal_cut`, 10
by default, A243's measurement) and that carries no `vox` My Tag is given it,
through the vocals verb's own writer, in adopt's own commit, and is filed in
that same commit into its genre folder's `with vox` (U1158), the place derived
as `crate route resort` derives it, shown and counted at the gate
(`changes.with_vox`) and read back after the commit. A row already there is not
added again, no folder or playlist is made, and a row that cannot be placed (no
genre folder, no `with vox` in it or one that is not an ordinary playlist, no
genre tree, a library with no vocal calibration, a file outside the music
folder or not the row's alone, or a derivation that refused) is left and named
by its folder and with why (`adopt-vox-to-file`),
never failing the titles; `crate route resort` files it once the reason is
settled. The places are in the plan's digest, so a rehearsal whose copy would
file otherwise does not make the live gate's verdict `equal`. It only adds: a row tagged `vox`
whose reading is under the cut keeps the tag and its place and is named
(`adopt-vox-under-cut`). A person's answer outranks the reading as it outranks
the model's: a standing No never gains `vox`, a `vox` taken off by hand in
rekordbox is never put back, and when those answers cannot be read no row gains
it (`adopt-vox-not-gained` names each with why). It writes no vocal gender and
leaves the file's own. A row analysed with Vocal off (`absent`), with no `.2EX`
(`missing`), with a section off the measured layout (`unreadable`), or whose
file cannot be read gets no vocal write, keeps what it has, and is named with
the state (`adopt-vocal-unread`); its key and tempo are adopted as ever, and a
row whose head already agrees still takes its vocal level. The gate shows each
row's level before and after and whether it gains `vox`; the digest covers the
floor, the cut and every reading; `--leave` holds the vocal half out too. The
session record keeps each file's old `voxlevel` and `voxdetector` (under
`head_adopt_vocal_before`) and whether the row carried `vox`, the capture keeps
the My Tags, and a restore puts both back. A file that refuses its vocal write
is named for what it kept, its old level and no new `vox`, and its row gains
none. `--library` never scores the back catalogue again: a file that already
carries a vocal level, the model's or rekordbox's, keeps it and its reading is
not read. A row whose file carries no level (an `audit vocals` `no-level` row
it names `read`) takes rekordbox's reading by the same rules and in the same
gate; a file outside the library root is left, as adopt leaves its title, so over the
whole library adopt writes titles and gives the unlevelled rows their levels
(U1031); the gate's `changes.vocal.level_carried` counts the files left with
their own.

**One answer to whether a file has vocals.** A file whose `voxdetector` says
`rekordbox` is held to rekordbox's cut, any other file to the model's
calibrated cut, by every reader: the vocal My Tags, the landing's `vox`, the
rebuild, `converge`, `route resort` and `route inbox`, the band moves, the
vocals audit, the swipe deck's scored answer and the set builder, whose
`--vox-threshold` is the model's cut, a level rekordbox scored held to its own. The model's
cut is calibrated on the model's levels only, and `analyze vocals`, scoring a
file again, writes `voxdetector` as `panns-cnn14`, naming the model, so its
level is the model's (a level the model scored before U974 carries no
`voxdetector` and reads the same); a later `analyze adopt` takes rekordbox's
back.

**A night pass.** `crate sync night` is the same pass with nobody watching,
for a schedule to run at any hour, overnight or in the day, so the time at the Mac is the landing's
gate and the rekordbox visit. It runs `sync land` and adds only what an
unattended run needs, each a refusal before any provider call:

- It answers nothing: a `-d`, `--calls` or `--calls-per-hour` given to it
  refuses, and every gate the pass meets waits for the session (the landing,
  the backup acknowledgment). It never mints the
  acknowledgment, never writes the database and never opens rekordbox. The
  tail's own `name apply` confirm is the one answer in its chain, as in any
  pass.
- It refuses first while the library root or the staging folder is on a
  drive that is not mounted, as `library-volume-not-mounted`, before any
  provider call. A Mac asleep on battery unmounts its external drives, so a
  firing in a dark wake meets the drive away; keep the Mac awake with the
  drive attached at the night's hour, or move the hour with `crate schedule
  install --at`. No grant of Full Disk Access helps here. Where another drive
  is mounted in the library's place, its identity read and not the one the
  library was set up on, it refuses as `library-volume-mismatch` and makes
  nothing on it.
- It then checks for an internet connection: a name lookup and a connect to
  port 443 of the provider's auth and API hosts (`auth.tidal.com`,
  `api.tidal.com`), never a request, so it costs no call.
  A Mac that has just woken can take a minute to rejoin its Wi-Fi, so it tries
  every five seconds for up to two minutes. If any host still does not answer
  it refuses with `night_refusal` `offline`, before the staging lock and
  before the night's budget is opened, and its line, `--last`, doctor and the
  menu bar app say `no internet at 03:17, no calls`. That is not a failed
  pass: the next firing runs as usual, and a pass waiting or still to
  continue is kept.
- A firing of the schedule refused for no internet (U1140), or because a drive
  is not mounted (U1199), tries again later in the same budget window, so
  plugging the drive or the power back in is enough while a try is left, about
  three hours after the refusal on a Mac that stays awake. On macOS, with the night's agent installed, it
  writes a second agent, `cratekit.sync-night-retry.plist`, that runs `crate
  sync night --retry` an hour later and then each hour, the last at least an
  hour before the window ends (`budget_window.until`, noon) and never more
  than six, with the night's own `crate`, log and environment, written under
  the staging lock; its line ends `retry 1 of 3 at 04:17`, or `no retry,
  since ...` when none could be written (no hour left in the window, not
  macOS, no night agent installed, launchd refusing it, another pass holding
  the staging lock, or a retry of the same night still pending or spent, so a
  firing by hand never adds tries). Each retry is a
  firing of its own with its own line (`night of ..., run at 04:17, retry 1
  of 3: ...`) through the same checks in the same order. One that finds the
  drive mounted and the internet runs the pass as any firing does; one that
  finds either still away takes one of the night's three tries, one count for
  both, and says how many are left and when the next is, making no call and
  nothing where the drive mounts; one
  refused for anything else (rekordbox, another pass, a live job, staging
  holding a pass, another drive in the library's place) is refused as the firing is and takes no try. After the
  pass has run, three tries are spent, or the window's last hour has passed,
  the agent's firings run nothing and write nothing. No other refusal
  schedules a retry. The next firing of the schedule boots the retry agent
  out, and `crate schedule remove` removes it too. A retry is not a wake: a
  Mac asleep at its hour runs it on waking, if that is still before the
  window's last hour. The retry is kept in `night_retry.json` in the installation's
  state.
- It refuses while rekordbox or `rekordboxAgent` is up, while any job has a
  live driver, and while another pass holds the staging lock.
- A new night pass refuses while the staging folder holds anything a landing
  would take, an earlier night's pass waiting at its gate above all, so it
  never queues a new pass behind one waiting.
- It holds a night's budget, `[provider] night_calls` (1,200) across every
  firing from noon to noon, counted in the one provider gate across every
  process and charged before its first call, and lowers the hour to
  `[provider] night_calls_per_hour` (1,000). One firing's line is the lower of
  what is left of the night and one command's ceiling, `[provider]
  calls_per_command` (500), so the pass's own work never spends past either.
  The account mirror the pass plans last runs under its own `[provider]
  mirror_calls`, held to the night's hour, and what is left of the night as
  the firing began, never past either (R-2826), and is not planned at all,
  spending nothing, when that ceiling or that remainder is below the calls of
  the last whole plan. At the shipped 1,000 for the hour a whole plan of about
  700 to 800 calls fits a firing whose pass spent little (R-2828); where an
  installation sets the hour below a whole plan, once the attended pass or the
  app's Sync has recorded one it is left to them, and before that a firing
  plans it and the hour stops it. A call past
  the line is not sent and the pass stops as `provider-night-budget`; the
  next firing continues it with `--pass-run`, as it does a pass the hour or a
  cooldown stopped.
- It plans the paired playlists after the pass, as `sync land --pairs`
  does (U1089), and stops at their gates answering neither: the line, the
  record (`pairs_waiting`, `pair_run`, `pair_gate`, `pair_state`) and
  `--last` name the pairs waiting and the run to answer. A run of every pair
  already waiting with no answer (never a person's own pairing of one
  playlist) is planned afresh under the same run, its old plan
  let go, so the next firing never stacks a second and its screen is the
  lists as they stand; planned with nothing to write, it waits no more. One
  answered in part is left as it is and named. One whose every gate it
  reached holds an answer, one of them over a plan that has since moved, is finished, so
  the pairs are planned afresh under a new run and the old one is named
  (U1107). The landing's gate is
  unchanged, and a sync with nothing to write asks no pair gate. Without the
  backup acknowledgment, which the night never mints, the pairs are not
  planned, and the line says so.
- It plans the mark and the twin of each playlist taken with every track
  already owned, after the pairs, as `sync land --pairs` does (R-2667), and
  stops at their gates answering neither; the pass's
  `data.summary.owned_gates` names each run that waits.
- While `outbound.twin_homes` or `outbound.twin_name_homes` maps something it
  leaves the twins' moves waiting
  as `sync land --pairs` does (U1204, U1219), answering nothing: the line and the
  record (`twin_moves_state`, `twin_moves_run`, `twin_moves_gate`) name the run.
- After the pass, its record written first, it cuts the phone's clips for
  live rows that have none, at most `swipe.night_clips` (500) a firing, by
  `swipe clips`'s own code, so new music reaches Sift with no hand run and a
  library never cut fills 500 a night (a library of 11,000 tracks in about
  three weeks; `crate swipe clips --all` fills it at once). A firing refused
  before its pass cuts nothing. With the swipe feature off, ffmpeg missing,
  the drive away or a hand `swipe clips` running it cuts nothing and says
  why; either way the firing's own outcome is unchanged. The line ends with
  how many clips were cut and how many remain, and any that would not cut or
  had no file found (`clips` in the record).
- Its record is written as the pass begins and again as it ends (U1226), so
  one killed on the way, by a restart or a flat battery, reads `started` and
  never ended, with the pass it was on; while the pass runs it reads running
  now.
- A fault, an error nothing expected, ends the pass as any stop does: the
  record names the pass, the step and the cause, and the command that
  continues it. Where in the code it was raised is kept in one private file,
  `faults/RUN.txt` in the installation's state, which only your account reads
  and which nothing sends anywhere: logins, session identifiers, signed
  addresses and anything shaped like a key are cut from it, and the newest 30
  are kept. The cause and `--last` name the file, and the line the app shows
  does not. The next night refuses beside what the pass left staged and keeps
  the record, as it does a pass waiting at its gate, until that pass has landed,
  which reads `settled` as a wait's does.
- `crate doctor`'s `sync.night` row opens `warn:` when the schedule is on and
  the last night never ended, or none has run for more than a day past its
  hour, counted from the day it was turned on when that is later. With the
  schedule off it warns of nothing.
- Whatever the ending it leaves one line: `crate doctor` shows it as
  `sync.night`, and `crate sync night --last` prints the line and, a row
  each, the outcome, the step and the cause of a stop or a refusal, the file its
  traceback is in, the gate's run, its rehearsal verdict, the pass run, the pass name, the
  staging folder, what to do next, any track the download refused and how
  many tracks the pass left behind (`leftovers`), the night's refusal that
  scheduled a retry and each retry with its outcome, and a retry still
  pending with what it waits for (`data.summary.retry`), and
  runs nothing; the record also keeps the pass's `timings` (U1127); where `pmset` answers, the record also says, as
  `on_battery`, whether the Mac drew from its battery when the firing
  started, and `--last`'s power at the start row says it for the latest
  firing, a refused one kept beside a pass still owed included (`--output json` carries them under `data.summary.night`). A
  firing that refuses keeps a pass still waiting or still to continue, and
  says it was refused in front of the line. A wait whose pass has since
  landed, by its native landing's record, reads as `settled`; an answered
  gate alone does not end it, since an apply refused or an abort leaves the
  tracks staged.

At the Mac, a pass that waits at the landing gate goes straight to the
landing with the run, pass and staging folder `--last` names, its rehearsal
already run and its verdict in the record (the `crate-sync` skill does this); one that waits on the backup
acknowledgment takes `crate session ack --as session` and then the `crate
sync land --pass-run RUN` its line names.

**The night pass on a schedule (macOS).** Three verbs put `crate sync night`
on launchd, so it runs once a day without being typed, at 03:17 unless you
choose another hour. The hour may be any, daytime included: a Mac shut down at
night skips that day's run, since launchd fires a missed run on wake from
sleep, never after a power off, so a Mac switched off overnight is better
scheduled for an hour it is on. A run at 13:30 is the same pass, refusals
included, and counts against the noon to noon budget it falls in (one at 13:30
spends from the budget that began at noon that day, one at 11:55 from the one
that began at noon the day before); its record names that window as
`budget_window`, and its line names the time it ran (`night of 2026-12-07, run
at 13:30: ...`). The menu bar app shows the schedule and changes it too (see
The menu bar app).

    crate schedule install            # each day at 03:17, local time
    crate schedule install --at 13:30 # another time, HH:MM on the 24 hour clock
    crate schedule show               # installed or not, the time, the crate, loaded, the next run, the last run
    crate schedule remove             # unload it and delete it
    crate schedule show --swipe-serve   # the swipe service's login item instead
    crate schedule remove --swipe-serve # (crate swipe serve --install)

- `install` writes one launchd agent, `cratekit.sync-night.plist`, in your own
  `Library/LaunchAgents` and loads it for your login with `launchctl
  bootstrap`. It runs the `crate` you ran the install with, by its absolute
  path, with `sync night` and nothing else: no `-d`, no `--calls`, no other
  verb, so every limit above is the night verb's own. Installing again
  replaces the agent, never adds a second one. Install again after moving or
  reinstalling Cratekit, so the agent names the `crate` that is there now.
- The agent carries a fixed `PATH`; the configuration, state and provider
  gate directories as the install found them (`CRATEKIT_CONFIG_DIR`,
  `CRATEKIT_STATE_DIR`, `CRATEKIT_PROVIDER_GATE_DIR`), absolute, so the night
  reads the same installation whether an override, an XDG variable or the
  platform's default found it; and the library, staging, ISRC cache and
  binary overrides (`CRATEKIT_BIN_<NAME>` for a binary Cratekit runs) set when
  you installed it, made absolute. Nothing else of your environment, never a
  credential and never a raised limit. Its output is appended to
  `schedule/sync-night.log` under the installation's state directory, the
  place to look when a night left no line of its own.
- The three verbs run as you and refuse as root. Install and remove refuse
  `staging-held` while any pass holds the staging lock, so a night pass in
  progress is never ended by its own bootout, as long as the shell reads the
  installation the agent carries (a shell pointed at another
  `CRATEKIT_STATE_DIR` holds another lock). The lock's file, `staging.lock`,
  is left in the installation's state.
- A launchctl that fails is refused in its own words (`schedule-launchctl-failed`)
  and the plist written for it is removed once launchd reads it gone, so
  nothing is left half installed; when a replace fails at the load, the
  refusal says the earlier schedule is gone too. If launchd may still hold it,
  the plist is kept and the refusal says so; `crate schedule remove` takes it
  away. A replace whose plist cannot be written (`schedule-agent-unwritten`)
  says the earlier schedule is booted out and its plist kept, so it is off
  until the next login or an install that succeeds.
- `show` says a retry is pending, its number, hour, tries left and what it
  waits for (`waiting for the drive to be mounted` or `waiting for the
  internet`), when a night refused for either scheduled one (`schedule.retry`, `retry` in
  `--output json`, `none pending` otherwise). `remove` boots out and deletes
  the retry agent too.
- `show` says which Cratekit the night will run (`schedule.night_version`,
  and `schedule.retry_version` for a retry agent, `night_version` and
  `retry_version` in `--output json`): it asks the agent's own
  `crate --version`, with nothing but a `PATH`, no network and no keychain,
  and gives up after ten seconds, then names that version beside the one you
  are running. It is `warn` when the night's copy is older, or when its
  `crate` is missing, not executable, prints nothing, fails, does not answer
  in time, or answers with a first line that is not a release number such as
  `0.23.0` (`0.23` reads the same), each with the reason; `info` when it is
  the same or newer, and no row with nothing installed. A warn says how to
  bring the night level: `crate schedule install` again from the copy the
  night should run, or upgrade the copy the agent names. It never fails
  `show`. `crate doctor` carries the same reading, both agents in one line,
  as `schedule.night_version` beside `sync.night`: a note whose words open
  `warn:` for older or unreadable, since doctor has no warn and an older
  night still runs, so `crate setup` is never refused over it; `ok` when
  level; a note with no agent installed.
- `show` writes nothing. It reads whether launchd has the agent loaded, says
  so when launchd cannot be read rather than calling it not loaded, and reads
  the last night's line from the state the agent carries. It says when the
  agent next runs, `today at 13:30` or `tomorrow at 03:17` (`next`, and
  `next_run` as an instant, in `--output json`), and `off` with nothing
  installed, `not loaded` when launchd does not hold it, `unknown` when launchd
  cannot be read and `not the night pass's agent` over one it fails on, none
  of which has a `next_run`. It fails
  (`schedule-agent-unusable`) on an agent it cannot read, one whose `crate` is
  gone, one launchd holds with no plist, and one that is anything but the
  agent install writes (another program or argument, a run at load, another
  calendar, an environment name Cratekit never carries, a carried directory
  missing or relative, a log outside the state it carries); `crate schedule
  install` replaces it. A value changed by hand to another absolute directory
  is not something it can tell from one install wrote.
- `remove` with nothing installed changes no schedule. launchd answers a
  bootout before the agent has gone, so the read after it is repeated up
  to twenty times a quarter second apart, about five seconds when launchd
  answers each read at once, while launchd still holds the agent (R-2297); a bootout launchd does not confirm by then keeps the plist, so
  `show` still reads what launchd holds.
- launchd fires a night the Mac slept through when it wakes. On any platform
  but macOS the three verbs refuse naming it (`schedule-platform-unsupported`);
  there, run `crate sync night` from your own scheduler or by hand.

`sync all` alone queues each enabled source's increment under one run and
returns at once; nothing has run until the jobs are resumed. It sweeps no
labels (`crate label sync` does). The favourites source needs `--export` and
asks `sync.all.favorites.confirm`. `--only PLAYLIST` (U1167, repeatable) queues
only the named account playlists and plans no other source, naming every
other new playlist under `data.summary.playlists.left`; `sync land --only`
below hands it on. A source's watermark moves only after a
pass in which every item finished. An open intake job holds its playlist out
of later passes; `crate job cancel --stale-days 30 --dry-run` lists old ones,
and without `--dry-run` cancels them.

### Bring music in

Pick the verb by what you hold:

```bash
crate intake playlist https://tidal.com/playlist/PLAYLIST_UUID
crate intake playlist https://tidal.com/playlist/PLAYLIST_UUID --as-pass   # one new account playlist, as a sync pass of one
crate intake playlist favorites          # every heart on the account
crate intake playlist --job JOB          # continue a queued playlist job from its own source
crate intake file /path/to/one-track.aiff
crate intake set /path/to/recording.wav  # or a mix URL
crate intake identify /path/to/recording.wav
crate match run /path/to/tracklist.txt
```

- Right after a playlist changes, Tidal can serve only the tracks from before
  the change. These ask again when a playlist lists short of its count, and
  take nothing from a stale read: `intake playlist`, `label harvest`, `label
  heard`, `label playlists`, `label prune`, `export prune`, `export set` and
  the set builder refuse, a
  collection export fails those tracks for its job's resume, and a sync's new
  playlists, `sync removed`, `sync twins`, `swipe unlist`, the inspiration
  playlists and the account mirror, its INBOX batches included, leave that
  playlist out, each naming the command to run again a few minutes later.
  Tracks Tidal truly withholds are said as before. The old list can also be as
  long as the count, after a change that added as many as it took off, or short of it
  only by a withheld track at the playlist's end. Each question below is asked of both,
  one request for each hundred tracks, but for a removal, which refuses any list short of
  its count: `label
  prune` and `export prune` ask once more before they call a track already off,
  and every verb taking tracks off a playlist asks once more before it takes
  any, refusing with nothing more taken off that playlist or recorded for it: what
  an earlier part of the same run took off stays off and recorded. `label heard`
  asks once more before it removes a dated playlist, and of the year where the year
  is what says a track is kept, and `organize` before it removes a `LIBRARY` debris
  playlist, when it plans and again as it removes, and, when it plans, of each
  downloaded playlist that says one of its tracks is filed. `export set` and the set builder
  ask once more before they say you took a track off, and the account mirror before
  it reads one as your edit, or removes a batch that left INBOX or says you took a
  track off it or put one in.
  `sync removed` asks once more where a track a pass downloaded from the playlist is
  missing, and of every synced playlist before it offers a row, and `organize` and
  `export archive` where a track `export set` added is missing, and before either files
  a set as taken because the library holds its tracks. A track you moved off
  another genre playlist, or off All Favorites, waits for the next run too.
  `organize` leaves out the whole label whose playlist it was, its other years
  and dated playlist with it. A `LIBRARY` debris playlist is not removed while
  it lists short of its count, and is left, said as served stale, when it was,
  or when a downloaded playlist of its label's folder was served stale.
- `intake playlist` queues a job that sorts each track into owned, offered
  (another version is held, or a recording whose title resembles it: a review
  item) or missing. The title is judged on its own as well as with the
  artist: a typo, a dropped or reordered word, or a title spelled `O.K.`
  for `OK` is still offered, but a short title like `Joy` beside the same
  artist's `Goodbye` reads missing and is listed for download. A short title
  one letter away, `Joy` beside `Boy`, is still offered; two letters away,
  `Joy` beside `Boys`, reads missing. A title spelled in slang or numerals
  from a short list, `Luv U` or `4 U`, is offered beside the artist's `Love
  You` or `For You`, and the reverse, however short the artist's name; a
  spelling the list lacks, `Wot` for `What`, reads as any other title. A
  title of emoji or marks alone is owned only by a file with the same
  symbols (width, spacing and an emoji's presentation aside), so the
  artist's `💧` beside a held `🔥` is offered for review rather than called
  owned, and an answer about one such title settles no other. It downloads
  nothing and writes nothing to the account. The job records the name your
  account gives the playlist, which `intake land --jobs` and `inbox split`
  file its tracks by; a playlist that is not your account's own records none,
  nor does `favorites`, and an account that would not list its playlists
  queues the job with the warning `intake-playlist-unnamed` (U1205).
- `intake playlist REF --as-pass` (U1184) takes one new account playlist as a
  sync pass of one. It is `crate sync land --only REF`, whole: the playlist
  lands with its INBOX playlist, unless it lives in a working folder (U1239),
  its twin and its mark, the run stops at the
  landing's gate, and no job is queued by hand. REF is the playlist's URL, its
  id or its exact name on the account. The run is `sync land`'s once the pass
  starts: its record, its envelope, a refusal's included, and the ways on it
  prints, so a stop is continued with `crate sync land --pass-run RUN`. Only
  the command a stop at the call ceiling prints is this one again. What `--only` refuses is refused with the same reason and steps
  (`sync-only-refused`), with the hand route, `crate intake playlist ID`,
  named where it can take the playlist and no job already holds it.
  `favorites`, `--job` and a second playlist are refused by name.
- Without `--as-pass` the job is queued by hand, as it always was. A new
  playlist on your account, one a pass would take but for this job, then says
  so in the warning `intake-playlist-by-hand`: the job holds the playlist from
  a pass of one, once it has run no pass takes it, and `crate job cancel JOB`
  before that lets it go. One already taken, paired, mirrored, released or held by
  another job says nothing of a pass, since none would take it.
- `intake playlist --job JOB` continues a job already queued from the
  source it froze, so the URL need not be typed again. Given with `--job`,
  a playlist other than the job's own is refused, naming both; the same
  playlist, by its URL, share link or identifier, or `favorites` in any case
  for a hearts job, still continues it. A job `intake set` queued is refused
  `job-unknown`, naming the command that continues it.
- `intake file` plans one file. On the xml bridge it writes only with
  `--export`; once the intake tree is native it takes no export, plans one
  collection row and one INBOX playlist for the file where it sits (it must be
  inside the library), and asks `intake.file.native`. A plan that only adds
  goes straight to that gate; one that moves what INBOX holds, or the verb's
  first since its write code changed, is refused `rehearsal-required` until
  `intake file FILE --rehearse` wrote it on a copy (`--if-required` copies only
  when the rule asks; U1194).
- `intake set` identifies a recording or a mix URL (fetched with `yt-dlp` to
  scratch, then removed) and resolves its tracks; `intake identify` names the
  tracks and stops. A mix whose page names the set stops at
  `intake.set.account.confirm` after its fetch, and keeps the recording for
  the run that answers it: `run decide ... --continue`, or the verb rerun
  with `--run`, says `fetched: reused` and downloads nothing, as long as the
  kept file, its page and its address are unchanged and it was downloaded
  under 24 hours ago; otherwise it fetches again. That run removes it when it
  ends, and any later fetch removes a kept mix past the 24 hours. Both call a paid recognition service and refuse before
  the first call without its keys. A recording over one recognition run's
  bound (about 2h45) is identified in up to three even parts, still one set.
- `match run` sorts `Artist - Title` lines into matched, needs review and
  missing.

Turn what is missing into a download list:

```bash
crate intake missing --job JOB_ID     # one finished intake job
crate intake missing --run RUN_ID     # a whole sync all pass, one list
crate intake missing --list PATH      # a text list, searched on the provider
crate intake missing --list PATH --set NAME   # its rows export set holds under NAME not offered
```

- Lists go to `lists/` under download staging, or `--out`. Owned, offered and
  deliberately deleted tracks are left out. A job not finished is refused;
  with `--run`, `--skip-failed` leaves out failed or cancelled jobs.
- A set track has no provider id, so it is listed only when exactly one
  provider track carries its ISRC. The rest go to `intake-JOB_ID.unlisted.json`
  with the reason.
- `--list` checks every line against the library first, then searches the
  provider. A line is listed only on one exact match in artist, title and
  version, or on the earliest of several releases proven one recording.
  Exact reads the credits as a set, so `A & B`, `B, A`, `A and B`, `A x B`,
  `A feat. B`, `A ft. B` and `A featuring B` (in the artist or the title) are
  one credit, though a name the split repeats stays one act; a remixer the
  version names may be billed as an artist on either side, `Original Mix` is
  no version and `Extended Version` is `Extended Mix`; an edit, a radio edit,
  a dub, another remixer and an extended mix stay apart, and it is never a
  score. Otherwise its candidates become review items (`review list --queue
  version-match --kind provider-candidate`). Accept one and run again. The list
  is written as `NAME-found-DIGEST.list.json`, so a run after a review answer
  writes a new list.
- `--list` over a tracklist `export set` has made a playlist from offers only
  the rows that set left out (U1166). A missing line is matched as the set's
  own rerun matches it, and passed over when the set recorded adding that
  track and its playlist still holds it, counted as `on_set`. A track taken
  off the playlist by hand, or one a line matched to nothing, is offered as
  before (or listed, when an earlier run closed its item with it). An open
  review item for a passed over line is closed as accepted
  with the set's track when it offers that track (`on_set_closed`), so the
  next `export set` reads the line as matched; one that does not offer it is
  left open and named (`on_set_left_open`). The set is looked up by the
  tracklist's own name, or by `--set NAME` for one made with `export set
  --name`; a `--set` naming no recorded set is refused. A tracklist with no
  recorded set asks the account nothing. Items are closed last, so a refused
  run has closed none.
- A missing track already sitting in download staging (same ISRC) is counted
  `staged` and not listed. `--staging FOLDER` reads that folder instead, such
  as a set's own under `intake land-set`, so a file in staging itself is not
  counted.
- With `--run`, a track a marked playlist was settled without, whose review
  question a person answered for the other version since (`crate sync
  leftovers`), is listed with the pass's own missing tracks once the library,
  asked again, still lacks it, counted as `leftovers` and `leftovers_listed`. A
  question answered keep or still open is never listed, and a leftovers log
  that cannot be read refuses the listing.
- With `--run`, every track a taken playlist of an earlier landed pass did not
  find, unmarked since because the library lacks it, is listed the same way
  (U1113), counted as `held_back` and `held_back_listed`; a job whose reports
  cannot be read is named on a failing `held-back-unread` row. A run that
  queued no intake job of its own is listed when anything is owed, and
  refused as before when nothing is.

For bootlegs, white labels and promos the provider lacks:

```bash
crate acquire fallback PATH        # searches SoundCloud, then YouTube; offers review items
crate review list --queue fallback-source --kind fallback-candidate
crate review resolve ITEM_ID --verdict accepted --option URL
crate acquire fallback-fetch PATH  # downloads the accepted ones, marked lossy
```

Download and audit:

```bash
crate acquire download LIST
crate acquire download LIST --into FOLDER   # into a folder of its own inside download staging
crate acquire download LIST --into set-NAME # a bare name is that folder inside download staging
crate acquire audit                # files that break the lossless policy
```

`acquire download` fetches into download staging through the configured
adapter, paced. `--into` names a folder of its own directly inside download
staging, which the job freezes, so a landing of that folder takes this
download alone. It is an absolute path, or a bare name with no separator,
read as that folder inside download staging wherever the command is typed; a
relative path with a separator, a dot name, a folder anywhere else, or
`--into` with `--job`, is refused. A track refused for good is skipped and named in an
`acquire-refused` warning. The provider answers a track the account may not
stream with the same 401 as a session it rejects, so the vendored adapter reads
a 401 on a track's stream, right after the lookup of that same track succeeded,
as that track's refusal when one more lookup of it succeeds too: it is skipped
as `unavailable-permanent` and the rest downloads, with no sign in asked for.
Each refusal asks its own lookup, so a track refused at hi res and again at CD
quality is skipped the same way while the session answers. A refused lookup,
any other 401, a refused stream with no lookup before it, and a confirming
lookup that is refused still block the job as a rejected session, with the
sign in step. The vendored adapter logs in to the provider once
for each run of a job, not once a track, and stores a session the provider
refreshed when the run ends. When the session cannot be stored, the next run
logs in again from the stored session; a run that finished says so
in a `provider-session-not-stored` warning, and a run that parked or failed
reports its own cause.

Under `acquisition.quality = "hi_res"`, the default, the vendored adapter asks
the provider at what rate each track's hi res master is, one request more a
track inside the same pacing, and downloads the master when it is at 44.1, 48
or 96 kHz, the rates rekordbox exports FLAC, ALAC, WAV and AIFF at, and CD
quality (16 bit, 44.1 kHz) when it is at any other rate (88.2, 176.4 or 192
kHz) or the provider's answer could not be read, a hi res stream the provider
refuses the account among them (`the hi res stream was refused`); when its CD
quality stream is refused too, the track is skipped as `unavailable-permanent`
and named, unless the lookup that confirms the session is refused, which
blocks the job as a rejected session. A stream answer that names no
rate reads as 44.1 kHz in the client library, so such a master is taken, and
converted at landing if it arrives at another rate. Each track's choice,
and the master's rate when it was passed over, is recorded beside the job, and
`acquire download` and the `sync land` download line sum it: `12 hi res, 3 at
CD quality because the master was 192 kHz`. `lossless` takes CD quality
always and downloads exactly as before. Under `hi_res` the vendored adapter
downloads one track at a time whatever `acquisition.concurrency` says, since
the stream it chooses is set on the session every download shares. The
`streamrip` adapter cannot read the master's rate first, so under `hi_res` it
takes CD quality.

Then the tail and the landing, in this order (`sync land`, `label sync --go`
and `sync bandcamp` run it for you):

```bash
crate tag folder /path/to/staging
crate tag guess /path/to/staging --pass PASS
crate analyze run /path/to/staging
crate analyze restamp /path/to/staging
crate name apply --root /path/to/staging
crate intake land --pass PASS
crate route pending --rehearse
crate route pending
```

- `tag folder` writes genre and album art to the files only. A file of a
  registered label with a genre takes that genre with no catalogue asked; any
  other file is asked of Discogs when a `discogs-token` is recorded, then of
  Beatport when Discogs gives no genre (it misses, refuses, is not asked for
  want of a token or for a token it refused, or names only styles no folder
  holds), then of the general
  catalogue by ISRC. Each catalogue is asked by the file's artist and its
  title read past the `KEY - BPM` head and the `[MP3]` marker the naming
  verb writes, and past the artist's own name when the title opens with it,
  so a library file is asked as a person would type it; a title with no head,
  a fresh download's, is asked exactly as written, and a title that is a head
  alone is asked as written too. A file with no tags is asked by its name: a
  headed name of two parts, `Artist - Title`, is asked as that artist and
  that title, and any other headed name with no artist, as before, and its
  name past the head. A file with no title tag, in `tag folder` and `tag
  retag` alike, is asked and matched by its name with the `_PN` an older
  naming wrote after the title left off, so `Sunshine Hotel_PN` is asked as
  `Sunshine Hotel`; a title tag ending in `_PN` is asked as written, and so
  is a name whose last part is `_PN` alone, as before. Each file's record names the artist and the title read
  past the head, and how they were read, under `asked`; Discogs is sent that
  title with the round bracketed group it ends with set aside, any brackets
  inside that group with it. When
  that finds nothing and the file credits several artists, or its title
  carries a featured artist, Discogs is asked once more by the first artist
  alone with the featured artist left out, so "Aurora Bloom, Tide" is asked
  again as "Aurora Bloom"; the answer must still match the file's own title
  and mix, and a release found that way must carry one of the file's artists
  by their whole name. One act whose own name holds an "&" or a comma, "Salt &
  Harbor", is read as several artists here, so after a miss it is asked again
  as "Salt". Each answer in the record says which question it
  answers under `question`, `first` or `second` for Discogs and empty for
  every other source, and the second's note says what was asked. The second
  question adds at most four requests to a file. A Discogs style no folder holds is written nowhere and is
  the file's unmapped word only if Beatport writes no genre either. A catalogue's row counts only when its title names the file's own
  recording word for word, once the version, a featured artist and the
  `KEY - BPM` head are set aside; a file's title is read from where it
  starts, after the head, the `[MP3]` marker the naming verb writes and a
  part crediting the file's artist (alone,
  with others joined by "&", "," or "x", or with "The" or an accent written
  otherwise, and a letter accent stripping leaves alone, "ø", "æ", "œ", "ß",
  "đ", "ł" or "þ", read as its plain spelling, "o", "ae", "oe", "ss", "d",
  "l" or "th", so "Trentemoller" credits "Trentemøller"; a title that merely holds the artist's name is a title), so the album
  or the artist written after it in a title tag or in the name of a file with
  no title tag is never read as its title, and neither is a version;
  "Artist - X" with X ending in a version, which only a list of version
  words could read as a title X or as the artist's self titled track, is
  ambiguous, and so is the same name with a featured artist after the
  version or with more than one of the artist's own credits before it: it
  matches only a row that writes the same title and version apart, "Sunrise
  Mood (Extended Mix)" or "Artist (Vocal Mix)", or the whole name as
  written, its last part's own trailing brackets aside, and is otherwise a
  miss, so
  no catalogue genre is written and the file is left for another source or
  for hand tagging; a title is never matched by words that sit
  only inside the other title's brackets, so "Intro" is never "Sunrise Mood
  (Intro)", and a number in a title is kept, save a remaster's year and the
  zero padded track number a file's name opens with, so "Session 2" is never
  "Session 1" and "Summer 1999" never "Summer 2000". On Discogs a file whose
  title names a mix by its maker, "Two Months Off (Tim Green Remix)" or
  "Two Months Off - Tim Green Remix", takes a release only when a track
  writes the same mix, or, for a single, the release's own title or a track
  that is the mix alone ("Tim Green Remix"); a release holding the recording
  in other mixes only is a miss, the file's record says "Discogs release N
  holds no track with this version", and the file goes on to Beatport. A mix
  that names no one, by the domain's version words and a list of a mix's
  descriptions ("Extended Mix", "Original Mix", "Radio Edit", "Vocal Mix",
  "Main Mix", "LP Version", "2009 Digital Remaster", "UK Radio Edit"), is
  matched as before, and so is a mix written into the title with no bracket
  or dash; a word in neither list is read as a maker's name, so "Juno Mix"
  misses a release of the plain title, and a maker named by the list's words
  alone, "DJ Deep" or "Digital", is read as no one and matched as before,
  another mix's release included. A maker's name is compared as a name
  is, accents, those plain spellings, "and" and a possessive aside, so
  "Trentemoller Remix" takes a release listing "Trentemøller Remix" and the
  reverse, while "Trentemoeller" stays another name, and "Rmx" is a remix; a row
  that writes the mix with no bracket is read by its last words, so "Dixon
  Remix" also takes "Sunrise Mood - Alan Dixon Remix". Discogs' first style that names a folder is written, through the
  taxonomy's `[vocabulary.discogs]` table and its aliases; a style naming no
  folder is a decline. A release with no style at all is filed by its genre only
  when that is Hip Hop or Jazz and the release lists no other genre;
  Electronic, Funk / Soul, Pop, Rock and the rest stay declines, and among
  the three releases read at most, one with styles is taken before one with a
  genre alone, and of several with no style the first counts. The record says
  which it was under `word_kind`, `style` or `genre` for Discogs and empty for
  every other source. A library set up before that table shipped gets it
  with `crate taxonomy upgrade`, which doctor names; until then nine of the
  common dance styles, Nu-Disco and Techno among them, are declined. A library
  that has the table gets the six R&B, soul, jazz and drum and bass styles added
  to it later (Contemporary R&B, Rhythm & Blues, RnB/Swing, Neo Soul, Soul-Jazz
  and Drum n Bass) the same way: each row is added unless a row, an alias or a
  tagging rule of your copy already answers for the word, or it lacks the folder, no row you hold is changed, and a later row you
  delete is offered again, so edit its tag instead. Tribal House, Broken Beat,
  Dub and Alt-Pop name no folder until you give them one. Traxsource and Bandcamp, which answer every search
  with a bot check, are no longer asked. A catalogue that refuses this
  machine, with a 403, a spent rate limit or Cloudflare's challenge page, is
  recorded `blocked` and never a miss, so the file stays untagged and is asked
  again by the next run; after three refusals in a row from Beatport a sweep
  stops sending it requests until the next sweep, and says so in each later file's record, while Discogs, once it
  refuses, is not asked again in the run. A sweep keeps the date each record
  shop began refusing this machine, cleared by its next match or miss, in
  `catalogue_refusals.json` in the installation state directory; losing the
  file loses only the date. A file every catalogue asked refused fails with a
  refusal naming them and since when, and, when Discogs went unasked for want
  of a token, how to record one; with `--output json` the summary lists such
  files under `refusal_stop`, and lists under `refused` the files Discogs
  searched and could not tag while every other catalogue refused. `tag suggest --catalogue`, `tag backlog --catalogue` and `tag campaign --catalogue` stop the
  same way within one run, and stop asking the catalogues altogether only
  after three rows in a row that no catalogue they were sent to could read,
  so a row Discogs answered beside a refusing Beatport keeps the walk going,
  as does a row Beatport answered while Discogs refused the recorded token;
  they also ask Deezer about a row Beatport refused once Discogs answered,
  which a sweep does not, and their warning names the catalogue that could
  not be read on each row another one answered, a row given a genre
  included. A row that ends with no genre and no catalogue's word is asked
  again on a later day; `tag retag` asks afresh for each file. The sweep's warning names such a catalogue as having
  refused this client, and a Cloudflare challenge as one, and keeps
  `unreachable` for a catalogue that is down. A file no catalogue knows keeps
  no genre. A file's label is its label
  tag, else `--label`, else the one registered label whose whole `--match`
  needle its copyright line carries, as whole words, so a folder of several
  labels is tagged in one call with every catalogue refusing, as long as each
  file's line names its label. Where one needle carries another, as a
  sublabel's carries its parent's, the longer wins; a line naming two labels
  otherwise settles neither, and the file is asked of the catalogues. A
  label tag is read as a label's name, and as an id only when no label is
  called that; a name two registered labels share, after a `registry rename`
  onto a taken name, settles neither too. `--label` takes an id or a name,
  and a name two labels share takes the first registered, so pass the id
  there; the label it names is then held by its id, so it is never given
  another label's genre under the same name.
  With
  `--output json` the summary lists each file by label, by catalogue or not
  at all, with the reason a failed one failed; a sweep that ends in a refusal
  carries the same list in the refusal's detail and counts it in its message.
  A file with no picture gets the cover the matching catalogue names.
  Discogs names none, so a file Discogs tagged that has no picture asks
  Beatport for its cover, and one that has a picture asks Beatport nothing. The
  files of one album name one cover, so while they sit together in the sweep
  it is asked for and resized once and every file of the album gets the same
  picture; a sweep remembers the last four covers, so a folder that
  interleaves more albums than that asks once per file, as before. A cover
  that could not be had is asked for again by the next file.
- `tag guess` gives each file with no genre one from its artist's other
  tracks and, with `--pass`, the account playlist that asked for it. A file
  that has a genre is never changed. `--report` writes nothing. Each genre
  word your taxonomy has no folder for is named, with the `taxonomy alias` or
  `taxonomy folder` command that answers it (see [Keep the library
  tidy](#keep-the-library-tidy)).
- `name apply` renames from your naming template behind
  `name.apply.confirm`. A relative `--root` is read against the library root.
- `route pending` places tracks whose routing was decided before the library
  held a row for them; on the xml bridge it has nothing to place. It asks no
  question, so a pass that would place a track is refused `rehearsal-required`
  before it writes until `route pending --rehearse`, with the same
  `--session`, placed the same tracks on a copy (U1194). One with nothing to
  place yet is never refused.

### Land a batch

`intake land` moves staged files into the library and adds them as one
batch: a folder named date first and an INBOX playlist named with the month
at the end, as the table below shows. Staging must be on the
library's volume. A file whose name is taken stays in staging and is named.
Two landings under one batch name never run at once.

rekordbox leaves a FLAC, ALAC, WAV or AIFF file at a rate other than 44.1, 48
or 96 kHz out of every USB export. A download avoids one by its choice of
stream (`acquisition.quality`, above), so conversion is the last resort, for a
file with no other copy: a Bandcamp purchase, a set, a file you dropped in, or
a download that arrived at a rate its stream did not report. Before it plans,
`intake land` converts each such staged FLAC, WAV or AIFF file in place, 24
bit, to the highest of those rates below its own (96 kHz from 176.4 or 192, 48
from 88.2) or to 44.1 kHz when it is below that, keeping its container, every
tag and picture (a WAV's RIFF INFO list and an AIFF's text chunks byte for
byte), and its length to a millisecond, and writing no tempo. The
original moves to `converted originals` in the staging folder, never into the
library, and the run's record (`landing_conversions` in the installation's
state folder) names both rates; the landing and the sync pass name each file
in an `intake-converted` warning, and a refusal that follows the conversion
names it too. A file that cannot be converted, an ALAC
`.m4a`, a file whose rate cannot be read, one carrying what a conversion could
not keep (a cue list, a broadcast extension, a FLAC's leading ID3 tag), a
failed conversion or no ffmpeg, is
left as it was with an `intake-not-converted` warning saying why, held in
staging with the remedy, and the rest of the batch lands; on the database
native medium it is in the plan the gate shows. A file at 44.1, 48 or 96 kHz,
an MP3 or an AAC `.m4a` is never touched. `intake file` converts nothing,
since its file already sits in the library, and refuses such a file on either
medium. `crate
doctor`'s `library.sample_rates` line names every collection row already
stored at such a rate, by title and path, read off a copy of the database (an
`.m4a` row is read as ALAC, since a row does not say its codec).

The batch folder's name, unless `--name` gives one, and its INBOX playlist's:

| Handed | Batch folder | INBOX playlist |
|---|---|---|
| `--manifest` naming one label | `2026-10-03 Some Label` | `Some Label oct 26` |
| `--manifest` naming several | `2026-10-03 Labels` | `Labels oct 26` |
| `--pass` of account playlists | `2026-10-03 Tidal playlists` | `Tidal playlists oct 26` |
| `--pass` of hearts | `2026-10-03 Favorites` | `Favorites oct 26` |
| `--pass` of a set | `2026-10-03 Set` | `Set oct 26` |
| `--pass` of several kinds | `2026-10-03 Tidal playlists and Favorites` | `Tidal playlists and Favorites oct 26` |
| a Bandcamp batch | `2026-10-03 Bandcamp Some Label`, or `2026-10-03 Bandcamp` | `Bandcamp Some Label oct 26`, or `Bandcamp oct 26` |
| none | `2026-10-03 Downloads` | `Downloads oct 26` |

A second batch folder of the same name the same day gets ` 2`, then ` 3`.
**The INBOX playlist reads the month at the end**, so INBOX reads one way in
rekordbox and on the account: on a database native intake tree, a folder name
that opens with a date, `--name` included, names its playlist with the date's
month and year at the end, and a
second batch of one source in one month, the same day or not, gets
`Downloads oct 26 2`, numbered past every name INBOX and its Archive hold, so
two batches never share a playlist; the folder keeps its date first name. Any
other `--name` names the playlist as given, and so does the xml bridge. A
batch landed into again with `--name` joins the playlist its first landing
recorded, by identifier, under whatever name it carries now, or, with no such
record, a playlist directly under INBOX named exactly as the folder, a batch
made before this form. **A sync
pass's landing is dated by the day the pass began**, not the day it is
answered: a pass that stops at its landing gate in the evening and is
approved the next morning with `crate run decide --continue` on the landing's
run lands as `Tidal playlists oct 26` in `10_03_26 Tidal playlists` on the
4th too, so the morning's plan equals the evening's rehearsal and applies on
it with no second rehearsal. A custom playlist twin is made in the calendar's
year, as `crate sync twins` makes it, so a pass that makes one across New
Year's night plans a new year's folder the next morning and is rehearsed and
asked again. `crate sync land --pass-run` names the same way
but rehearses and asks again. Whether the name is still free is asked again
at the write. A plan made on a later day says so in the gate screen's `names
dated` line. A landing of no pass, a label run's included, is dated today. A
pass that swept your own account playlists also gives each, but one that
lives in a working folder (U1239, below), its own INBOX
playlist, named as on the account with the landing's month and year at the
end, lower case: `Melodic and Deep dec 26`. One whose name INBOX or the
batch's own playlist already takes gets `Melodic and Deep dec 26 2`, an account
playlist named `Tidal playlists` among them, and so does the second of two
account playlists of one name. A later landing makes no second playlist, as
below. A playlist named before this form came
in, `Melodic and Deep 2026-12-09`, keeps its name until you rename it with
`crate playlist redate`, below.

**An account playlist keeps one INBOX playlist** (U1217). When a later pass,
or a landing of jobs named outright, brings more of an account playlist, its
tracks join the INBOX playlist an earlier landing made for it, in Tidal's
order, and that playlist rises to the top of INBOX, its age for `inbox
rotate` counting from this landing. The playlist is found by the identifiers
the landing records keep, never by its name, so a playlist you made by hand
with that name is not joined, and a landing record that cannot be read refuses
the landing. The joined playlist:

- never loses a track: one Tidal no longer lists stays, after the listed ones,
- does not take back a track you took off it in rekordbox: a track an earlier
  landing listed and the playlist no longer holds stays off, named in the
  landing's warnings. When what an earlier landing listed cannot be read, only
  the files this landing brings are added, and the gate says so,
- takes the new name when you rename the playlist on Tidal, keeping the month
  it first landed, unless you renamed it in rekordbox, whose name stays,
- comes back to INBOX from `Archive` when it gains a track.

One you moved out of INBOX yourself is left alone, and the landing makes a new
INBOX playlist of everything Tidal lists. **One you deleted stays deleted**: no
later landing makes an INBOX playlist for that account playlist, and its new
tracks go into no batch playlist either. They still join the collection, INBOX
/ Analyze, their genre and the permanent copy, and the gate and the sync's
report name the playlist and what it gained. One Cratekit removed itself, or
one gone because a landing was undone or an older library was put back, was not
deleted by you, and there the landing makes a new one. `crate intake playlist
REF --as-pass` on a playlist it can take still makes one, unless the playlist
lives in a working folder, below. Where an account playlist
already has two INBOX playlists from before this rule, the earliest landed is
joined and the gate names the others. The gate shows each joined playlist with
its tracks before, added and after, and any rename or return, all of them
changes on the rehearsal rule. The landing record names the playlist, the
tracks this landing added to it (`added`) and which of those the library
already held (`owned`). To undo such a landing, give `crate intake unland` the
tracks it brought, those in `added` and not in `owned`: they leave the
playlist and the collection, and its earlier tracks stay. An `owned` track is
not the landing's to remove, so take it off the playlist in rekordbox.
`inbox split`, below, still makes its own playlists, and an
intake tree on the xml bridge joins nothing: a second landing there still gets
` 2`.

**A playlist that lives in a working folder stays out of INBOX** (U1239). A
working folder is a top level rekordbox folder of your own, `TOOLBOX`, `GIG
READY` or `WIP` say, and any folder in it. When the playlist an account
playlist is paired with sits in one, or its permanent copy lands in one with
this landing, the landing makes no INBOX playlist for it and joins none it has
from before, which stays as it is and ages out. Its new tracks go into no batch
playlist. They still join the collection, INBOX / Analyze and their genre, and
reach the playlist itself: in the same landing when it makes the copy, else at
the next `crate sync pair`. The gate names each under `kept out of INBOX` with
where it lives and what it gained, and the sync's report says the same. It is
read from the pair, never from the title. `Custom Playlists <year>`, a folder
`outbound.twin_homes` or `outbound.twin_name_homes` names and a Cratekit tree
are no working folders, and a playlist at rekordbox's root is in none: those
keep their INBOX playlist. Where the paired playlist or its folder is gone from
rekordbox, or the pairs cannot be read, the INBOX playlist is made as before
and the landing says why (`intake-working-folder-not-found`). With the pairs
unread it makes no permanent copy either, since the playlist may have one;
`crate sync twins` makes it once they can be read. The xml bridge knows no
pairs, so a landing there still makes one.

**Land account playlists taken by hand as a pass lands them** (U1171). For a
new account playlist not taken yet, `crate intake playlist REF --as-pass`
(Bring music in) needs none of what follows. A
playlist job queued outside a pass, `crate intake playlist` run by hand,
carries no run, so a landing of its files is a landing of no pass: one
`2026-12-01 Downloads` batch and nothing else. Name its jobs and it lands as
a pass does: `crate intake land STAGING --jobs JOB [JOB ...]` gives each job
its own INBOX playlist in the same commit, named as above, every track the
library owns in the account playlist's order, the rows a job left named with
why, and each recorded with its job beside the account, so `inbox refill`,
`inbox rotate`, the account mirror and a rerun of the jobs read it as a pass's.
Each job must be a succeeded intake playlist job on this library, queued by
hand, as `crate job list` names it; any other, a hearts job, a pass's and
one `sync pair` or `organize` queued among them,
refuses by name and nothing moves. The playlist's name is the one the job
recorded when it was queued, never read again. A job that recorded none, one
queued before U1205 or with that warning, has its name read from the account by the playlist it
froze, and the gate shows it under `names read from the account`; when the
account does not answer, or no longer lists the playlist as its own, the job
is refused `intake-jobs-unusable`, saying which and what to do. `inbox split`
and `inbox refill --jobs` read a name the same way. Not with `--pass` or `--set`, and on database native intake
trees only. A planned name an INBOX playlist made by hand already carries
refuses the landing by name, since a landing only adds: land without
`--jobs` and split the batch.

**Split a batch landed by hand into its account playlists** (U1171). `crate
inbox split BATCH --jobs JOB [JOB ...]` gives a batch already landed the
playlists `--jobs` would have made: BATCH is its folder's name, `2026-12-01
Downloads`, or the name its INBOX playlist carries now, and its playlists are
named for the month the batch landed in, whenever it is split. Only a batch a
landing made is split, a batch older than its landing record found by its
date first name only while its folder is under the music folder: Analyze, a
playlist made by hand, and an account or a set playlist refuse by name, as does a job a pass queued, whose landing takes
`--pass`. Each track the jobs claim leaves the
batch's playlist, and a batch left holding nothing is removed, memberships
and that one playlist only, never a track or a file. An INBOX playlist of a
planned name that no landing recorded, one you made by hand, is adopted, not
doubled: its tracks are brought to the account's set and order, and it is
recorded as the job's; two such playlists of one name refuse. In the same
commit INBOX is left in the order a landing leaves it, the playlists made on
top, `Archive` and then `Analyze` last (U1248), and when any playlist already
there moves the gate's `order` line counts them. Every split
takes tracks out of a playlist, so it is always rehearsed: run it with
`--rehearse` first, then without to answer `inbox.split.approve`; an apply
with no equal rehearsal is refused `rehearsal-required`.

**Rename the playlists dated before the month word.** `crate playlist redate`
plans every playlist under INBOX whose name ends in the old date,
`Lisa_10_27_26 2026-10-27` to `Lisa_10_27_26 oct 26`, every batch playlist
named date first directly under INBOX or in a year of its Archive,
`2026-12-18 Sample Crate 2` to `Sample Crate dec 26` and its number, and every
set playlist under INBOX or directly in INSPIRATION ending in the old month,
`... 2-26` to `... feb 26`. A date the account's own name carries is never
touched, and neither is a batch's folder on the volume. Two old names that
become one, or a new name INBOX already holds, take ` 2` and on, the oldest
first; nothing is merged. A matching name anywhere else is listed `elsewhere`
and left, and a name something still finds the playlist by (an intake file's
landing, a batch directly under INBOX that no landing recorded by identifier,
which the rotation finds by its name and its batch folder) is listed
`referenced` and left. A date first playlist with no batch folder and no
landing record is a person's own and is not listed. The account mirror
carries a renamed batch to the account at its next run.
A set is renamed with the name frozen on its job, so every later verb finds
it; a set whose account playlist is recorded under its old name waits for
`--account`, which retitles that playlist on the account by identifier and
moves its record, behind a gate of its own (`playlist.redate.account`).
`--account` also reads the account's folders, so a set playlist Cratekit made
there that the ledger never recorded is renamed too: one in a set folder
(`Downloaded Sets <year>`, or one the ledger records for sets) whose title
ends in the old month takes its set's new name in rekordbox, number and all,
whether that set was renamed in this run or an earlier one, or with no set in
rekordbox the same rule's new name. It is recorded in the ledger under its old
title first and the record moves with the title, so a retitle the account
refuses is finished by the next run like any recorded set. A set's old name
in the account's Exports folder, where `export playlist` files what it makes,
is an export's copy of the set: it is renamed by identifier to its set's new
name when the export ledger records it from one of its set's playlists under
INBOX or in INSPIRATION, by its old name or its new one, or, with no record,
when its set in rekordbox (renamed in this run or an earlier one) carries the
name and no playlist outside those folders still carries the old one. Its
record moves to the library playlist's new name first, so a rerun finishes a
retitle the account refused. It is never recorded as the set and
moves no job, so a set with a copy in a set folder and one in Exports renames
both to the one name; one there that nothing shows Cratekit made is listed
`elsewhere` and left. One outside the set folders and Exports, one ending in a form Cratekit never wrote
(`05-26`), a second copy of a set the ledger records, one whose set in
rekordbox is itself left (`elsewhere` or `referenced`), or one whose set cannot
be told is listed with why and left, as is a folder the account would not
list; one the account shows under another title when it is about to be
renamed is left for the next run and named. A set's job frozen on the old name
moves with its account playlist when nothing in rekordbox carries the set. A
rename changes what the library holds, so it is always rehearsed first:

```bash
crate playlist redate --account --rehearse   # the renames on a copy, recorded
crate playlist redate --account              # playlist.redate.approve, then the account's gate
```

Both gates are answered before anything is written, and an abort at either
writes nothing. The account is written set by set, each set's title, record
and job together. If the account refuses part way, the message names what was
written, and running the same command again finishes it; a set whose new name
took a number (` 2`) and whose rename was cut short is listed `referenced`
instead, since a rerun cannot tell its playlist from the one holding the name
without the number. A second run finds nothing to rename and asks nothing.

**Put named tracks on a playlist you made by hand** (U1142). `crate playlist
add` takes the playlist by its row id or its path from the top of the tree,
each folder's name joined by ` / `, and the tracks by content row id, one
`ROW` or `--rows FILE` with one id per line in playing order:

```bash
crate playlist add "Sets / Warmup" --rows rows.txt          # after its last track, in this order
crate playlist add "Sets / Warmup" 1234                     # one track
crate playlist add "Sets / Warmup" --rows late.txt --order set.txt   # where the set plays them
crate playlist add --new "Warmup Plus" --beside "Sets / Warmup" --rows rows.txt
```

An append puts the tracks after the playlist's last track in the order given;
a track already on it is skipped and said, never moved or doubled. `--new
NAME --beside PLAYLIST` makes a playlist of that name in the same folder,
numbered after the folder's count and renumbering no sibling, holding exactly
the rows given in their order, so a copy with tracks worked in between is one
file; the playlist beside it is never changed, and a
name the folder already holds is refused.

**A set filled in over two passes reads in play order** with `--order FILE`
(U1152), a playing order file of content row ids, one per line, as `--rows`
reads one. Every track the file names takes, in the file's order, the places
those tracks hold once the new rows are put after the last track, so a row
that downloaded late goes in where the set plays it, and a track already there
moves when the file puts it elsewhere; every track the file does not name
keeps its place. A row the file names that is on neither the playlist nor the
rows is ignored, and the gate and the answer name it. Run again with every row
already there, it moves them into the file's order. The gate lists each track
added at its new place and, under `moved`, each track already there with its
new place and the one it had. The digest covers every place, so a playlist
changed before the write refuses as stale. A file naming a track the playlist
holds twice refuses, since which place is meant is not known, and so does
`--order` with `--new`, whose rows already give the order. Without `--order`
the tracks go after the last one, exactly as above. A path or id that reaches several
playlists lists each with its path and id and refuses; so does a folder, a
smart playlist, a removed playlist, a row of no recorded kind, a row named
twice, and a playlist inside anything Cratekit writes (the genre tree and the
other trees the taxonomy names, INBOX, a tree the registry records, a twin
folder, another app's folder, the favourites, the swipe app's Liked and Disliked
by the ids its answers store records), whose next pass would undo the
add. A row the library does not hold, or holds as removed, refuses the plan
before the gate, naming every one. A playlist paired with one on the account
is written, and the answer says the next `crate sync pair` pass carries the
tracks to the account. The gate, `playlist.add.approve`, shows the playlist's
path, each track in order with its place, key, tempo and length, as the
collection holds them and never written, and the playlist's length before and
after. **A small add is never rehearsed** (decided by Phillip on 2026-12-17):
a plan that only adds and holds no more items than `gates.rehearsal_threshold`
goes straight to its gate, read `skipped`, even before the verb's first
rehearsed apply and after its write code changes. A plan over the threshold,
one into a playlist with a gap in its numbering, whose commit would move a
track already there, or one whose order file moves a track already there, is
rehearsed first with `--rehearse`, the same playlist, rows and order file, and
its gate refuses without an equal rehearsal; `--if-required`
works as on `favorites add`. Everything else about a live write stays:
rekordbox and its agent closed, the backup acknowledgment, the session lock
and its snapshot, the write marked adds only when its plan is, the integrity
check, the numbers 1 to N after the write, and the order read back. The answer
names the session a restore takes.

**On the xml bridge** the landing needs `--export`, takes `intake.land.confirm`,
and writes an importable file beside the library: `PASS_inboxed.xml` with
`--pass`, `NAME_inboxed.xml` with only `--name`. Import it into rekordbox,
quit, take a new export, and prove the import:

```bash
crate intake land --export /path/to/collection-export.xml --pass PASS
crate intake imported --export /path/to/export-after-import.xml
```

`intake imported` renames the file to `*.imported` once every landed file is
in the export, and changes nothing while any is missing. The importable file
itself is refused as the export. Files stay under `Music/<batch>` until
`crate intake shelve BATCH` (or `--all`) files them under the processed
folder by year and date, behind `intake.shelve.native`; `--report` plans only.
Every shelve is rehearsed first (U1194): the same command with `--rehearse`
rewrites the rows' paths on a copy of the database and renames no folder, which
it says, and an apply with no equal rehearsal is refused `rehearsal-required`.

**Database native** (`crate tree cutover inbox --export FILE`), the landing
takes no export and refuses one. It writes each row itself, with artist,
album, album artist, genre and year from the file's tags, puts the batch
playlist under INBOX and every row in `INBOX / Analyze`, and asks the explicit
gate `intake.land.native`, answered only by `crate run decide`. Nothing about
the audio is written: no tempo, grid, key or waveform. Files go straight to
`Music/<processed folder>/<year>/<MM_DD_YY subject>` (`Processed_Tracks` by
default), so no shelve follows. A heart the landing places in All Favorites
and its month, and a label track it files under its year, go only there
(U1121): the batch playlist holds the rest, and a landing whose every row has
such a home, or an account playlist, makes no batch playlist at all. Every new
row still joins `INBOX / Analyze`. A heart whose placement is skipped (no
single live All Favorites) and a label track with no year stay in the batch,
and a batch that holds no heart drops `Favorites` from its name: a pass of
account playlists and placed hearts names its batch playlist `Tidal
playlists oct 26`, its folder keeping the landing's own name. A row whose tempo moves (drift from `analyze
run` at or over `analysis.drift_cut`, 1.5 by default) carries the `dyn` My
Tag. A row whose file carries a vocal level (one scored by hand with `analyze
vocals`) carries the `vox` My Tag when the level clears its detector's cut, on
a library with a vocal calibration and a My Tag category to copy; a
sync pass scores no vocals (U974), so most rows land with no level and no
`vox`, and the gate's `vox My Tag` line and the applied answer's `vocal levels`
total each say so in one line: vocal levels come from rekordbox through `crate
analyze adopt` after the visit. Neither is a warning.

- `--rehearse` copies the database, library state and the rekordbox version
  record (When rekordbox updates itself) to a scratch folder,
  applies the landing to the copy over clones of the staged files, reports the
  digest and removes the folder. Nothing in the library or the database
  changes. A set landing's plan in the scratch folder reads the set's earlier
  landings from the library's own session records, and the tracks the library
  already holds from its own music folder, as the live plan does, so a set's
  later part rehearses equal however INBOX stands (R-2689); what it writes
  stays in the scratch folder. A staged file rekordbox cannot export is converted in staging
  first, as every landing does, so the live landing plans the same file. The live landing's
  gate then carries `rehearsal_verdict` on the newest rehearsal of the same
  folder and batch: `equal` when the digests are; `differs-in-paths` when
  every differing line is a path the scratch area stands for (the staging
  folder, the batch folder or its stored folder path), the other side
  differing at the same place; `differs-in-writes` for any other difference;
  `none` when no rehearsal was kept, `skipped` when none was kept and the
  rehearsal rule requires none. A failed rehearsal keeps its folder and
  names it. `crate sync land` rehearses for you, when the rule requires it.
- **The rehearsal rule** (U1092, decided by Phillip on 2026-12-09): the gate
  shows `plan writes`, the plan's adds (a new row over a file placed where
  none was, a row already held joining a playlist, a new playlist or
  membership) and changes (Pink put on a row that existed, a month playlist
  made among the months already there, each row already held in a
  playlist the landing adds to that the commit moves as it closes that
  playlist's gaps, read from the database with the plan, each INBOX playlist
  an account playlist already has that the landing adds to, reorders, renames
  or brings back from Archive, U1217, and each playlist already in INBOX that the landing's new playlists push down, since a
  landing leaves INBOX newest first, then `Archive`, then `Analyze` last, U1119
  and U1248; so a landing that may make a playlist in an INBOX already holding
  one, `Analyze` alone included, is rehearsed, and its gate says up to how many
  move and the order after), and
  `rehearsal requirement`, why a
  rehearsal is required or `adds only, not rehearsed`. One is required when
  the plan holds a change, holds more items than `gates.rehearsal_threshold`
  (300), the landing has no live apply after an equal rehearsal, or its write
  code changed since; then an apply by any actor without an `equal` or
  `differs-in-paths` rehearsal of today's write code is refused
  `rehearsal-required` before anything moves. A rehearsal kept by other write
  code reads `differs-in-writes`, its `write code` line naming both
  fingerprints, so a pull of the code between the rehearsal and the apply
  rehearses again. An apply after an equal rehearsal records the landing as proven
  under the rehearsals folder, so the next landing that only adds goes
  straight to its gate. A plan that only adds is written on a handle marked
  adds only: a commit of it that would update, delete or soft delete a row
  the landing did not make, renumber one as it closes a playlist's gaps, or
  run a writing statement directly, is refused
  `adds-only-violated` and rolled back. A change to a column no operation
  may write, such as a track's comment, is refused `whitelist-violation`
  before that check, on every handle. `--rehearse --if-required` rehearses
  only when the rule requires it, and otherwise copies nothing and answers
  `totals.rehearsal.verdict` `skipped` with the reason and the counts. The
  pass's owned hearts alone, with nothing to land, are on the rule as their
  own verb (U1093): a membership in All Favorites or its month is an add, a
  colour put on a row that existed, a month made beside All Favorites, and
  each row already held whose place the commit's closing up of a gap moves
  (R-2585) are changes, `--rehearse` places them on a copy and records the digest, and
  their gate reads `equal`, `none`, `skipped` or `differs-in-writes` as the
  landing's does.
- An answer recorded as `app` (the menu bar app) applies only over `equal`,
  `differs-in-paths` or `skipped`; over any other verdict it is refused
  `rehearsal-verdict-refused` before anything moves, and a person at a
  terminal decides.
- When the genre tree is native too, the same answer files the new rows into
  BY GENRE + ENERGY; the gate shows each row's bucket. If the plan after the
  commit differs, nothing is filed and the run names `crate adopt apply`.
  `--land-only` lands without filing. The filing is on the rehearsal rule with
  the landing (U1096): each row already held in a playlist it adds to, its
  genre Favorites among them where a favourite joins (a filed row that is a
  favourite or that the pass hearts, or a row already held the pass hearts),
  that its commit moves as it closes that playlist's gaps is a change
  in `plan writes`, and a genre Favorites it could not plan before the
  landing's hearts fill their source is one too. A rehearsal files the landed
  rows on its copy and says so under `totals.rehearsal.filing`; a landing that
  only adds files on handles marked adds only. A filing whose memberships that
  mark refuses is rolled back and the landing stands with `landing-not-filed`;
  genre Favorites it refuses are rolled back with the rows filed, said as
  `landing-favorites-not-filed`.
- `--manifest` (from `label approved`) files label tracks under `Record Labels
  / <Label> / <Label> <year>`. `--label NAME` files every file under one label;
  `--label-from-tags` files each by its own label tag. Either uses the file's
  date tag for the year; a file without one is named and filed nowhere.
- `--set JOB` also writes the set's permanent playlist under INSPIRATION,
  named in the source system's form, the posted day, the DJ, the set's name and
  the set's month: `3_25_26 Public Service NYC Live at Signal feb 26`. A set
  named before this form came in, ending `2-26`, is still found by it until
  `crate playlist redate` renames it (Land a batch, above).
  `crate intake inspiration --job JOB` does the same for a set landed without
  it. The gate's `set tracks` is the count the playlist will hold: two heard
  versions resolving to one library row are held once, and a `set merged`
  line says how many were (`1 heard twice, held once`). `intake inspiration` is
  on the rehearsal rule (U1180): its gate shows `plan writes`, `rehearsal
  requirement` and `rehearsal_verdict`, each track it adds, the playlist and
  the folder where it makes them an add, and each track the playlist already
  holds that the write renumbers a change. A plan that only adds reads
  `skipped` and is answered at once; an apply the rule requires a rehearsal for
  is refused `rehearsal-required` until the same command with `--rehearse`
  wrote it on a copy (`--if-required` rehearses only when the rule asks).
- A row landed by an older version that will not load to a deck is mended by
  `crate repair rows`, rehearsed first (`crate repair rows --rehearse`, below).

#### Undo a false match

A landing that matched the wrong file adds a row you never wanted. `crate
intake unland --rows FILE` takes such rows out of the collection and moves
their files to the volume's Trash, with no rekordbox sitting. It is part of the
deletion module, so it is there when deletion is on.

The rows file names one rekordbox content id a line, written as rekordbox
writes it (no leading zero); a blank line and anything after `#` are ignored,
and any other line refuses the file:

    # false matches from the night's landing
    104233
    104237

Each row is answered on a copy of the database first:

- a row already removed has no effect, so running it again after the write
  plans nothing; an id the library holds no row for, and no removal or landing
  ever named, refuses, so a mistyped id is said rather than read as gone;
- a row no Cratekit landing added refuses: a landing's session record must name
  the row under the identity it holds now, so a row you imported by hand, or one
  a landing before landings recorded their rows made, is never taken;
- a row a playlist under one of the keep folders holds (`library.keep_folders`)
  refuses, naming the playlist, and a keep folder that cannot be named refuses
  the plan, as for `crate swipe apply`;
- every other row is offered, shown with its title, artist, file and the
  landing that added it.

**One refused row refuses them all**, each named with why, so a mistaken list
takes nothing out. Take a row you want gone off a playlist under a keep folder
first.

The removal is rehearsed on a scratch copy before the gate, and the gate,
`intake.unland.confirm`, is explicit: answer it with `crate run decide` as a
person. An answer the menu bar app or a phone records refuses, since only
`crate swipe apply` writes the database with no person at its gate, so the
app's approval window offers only Dismiss there and names that command (U1186). rekordbox
and its agent must be quit and both backups under five days old, as for every
live write. On `apply` the plan is made again; anything changed since refuses
`decision-stale` with nothing written. The rows leave the way `crate swipe
apply` takes a disliked row out, their links and My Tags with them, recorded in
one session a restore reads; each file then moves to the Trash and its version
is tombstoned, so no sync lands it again. A file the move refuses stays where it
is and is said, and `crate delete review` offers it as any removed row's file.
No account playlist is touched.

### Mark the account

```bash
crate sync mark --pass PASS                     # database native
crate sync mark --xml /path/to/PASS_inboxed.xml # xml bridge
crate sync mark --pass PASS --playlist ID       # only these playlists
crate sync mark --job JOB_ID                    # a playlist an intake run took alone, or owned whole
crate sync unmark --pass PASS
crate sync leftovers                            # the tracks marked playlists left behind
crate sync taken                                # record what is already taken
crate sync strip                                # take the old prefix off, once
```

`sync mark` records each account playlist of the pass whose every track is now
settled as **taken** in Cratekit's own record, behind
`sync.mark.confirm`. No title changes on the account: the `DOWNLOADED ` prefix
is retired. A taken playlist is never offered by `sync all` again. A track
counts as settled when it landed, the library owns it, a tombstone suppresses
it, the pass's download refused it for good (lossy only, not streamable, not
found, any refusal the policy made permanent), or a review question about it
is still open; a question answered keep counts as owned, and one answered for
the other version holds the playlist until a later pass downloads it. The plan
counts each playlist's tracks by those five kinds. A refusal that may pass
later (a sign in, a rate limit, a failure that waiting mends) holds the
playlist, and so does a track missing with no refusal and no question, which
is named; one renamed since the plan is skipped; none is taken twice.

Every track a mark settles as refused or asked rather than found goes in the
leftovers log, one entry per playlist and track: the pass, the playlist, the
track, the reason in a word and a sentence, and a question's review item.
`crate sync leftovers` lists it by playlist with counts (`--output json` for
the record); it opens no database and asks no gate. A question answered keep
since is not listed, and one answered for the other version is listed saying
so, and is downloaded by the next pass, even one with nothing new: its
`intake missing --run` listing joins every such entry to the pass's own
missing tracks, asked of the library again, so the pass's download and
landing bring it in (R-2577). An entry
leaves when a later mark that takes a playlist finds its track in the library
(a question answered keep included, or the other version landed), or when
`sync unmark` lets its playlist go. A log that cannot be read
refuses the mark, never read as empty. A track the provider refused is said
with the track, the status and the address it asked, never the account's session
identifier: the listing leaves out one an older version logged, and the next
`sync mark` or `sync unmark` that writes the log takes it out of the file, as
`crate repair records --apply` does out of every such record. A
partial failure names what was taken,
and a rerun does the rest. `sync unmark` lets go what the pass took, and puts
back any title a pass's mark wrote before the prefix was retired, only where
the title is still exactly what the mark wrote. Unmarking does not make the
next `sync all` offer the playlist again, and a playlist `sync taken` found
prefixed is no pass's, so no unmark lets it go. `crate organize --only marks` marks
every landed pass.

**A playlist held back is owed by the next pass** (U1113). A playlist a
landed pass took and could not mark, since a track it did not find is still
not in the library, waits at the account root unmarked, and every later
pass's listing joins what it owes beside the leftovers: each track its job
did not find, asked of the library again, an offered one only once answered,
and none a download refused for good. The listing says how many under
`held-back`. A pass whose `sync all` queued nothing new still lists, downloads
and lands them under that run, so a quiet night takes them, and `crate sync
land --pass-run` continues such a pass by its run. While the staging folder
holds any file a landing would take, what is owed alone starts no pass, which
ends as it did before saying why; a pass after that landing lists them. Once they land,
`organize --only marks` finds the playlist whole and marks it. A track the
joined download refuses for good settles it as the pass's own refusal does,
read off that list's manifest, which names the playlist it was listed for.
A pass not yet landed keeps its own tracks; nothing is listed twice.

**A playlist an intake run took outside any pass** (`crate intake playlist`
by hand without `--as-pass`) is marked by its job: `crate sync mark --job JOB_ID`, behind the
same gate, once every track the job asked for is settled. Nothing lands for
it, so the job is the proof. It is taken under `intake-JOB_ID`, so `organize
--only file` files it into its year folder and `crate sync unmark --pass
intake-JOB_ID` lets it go. A track the download of the job's own list
(`crate intake missing --job`) refused for good settles as a pass's does. A
job a sync pass queued is refused, naming its pass, unless every track it
asked for was already owned, and so is one `sync pair` or the account mirror
queued, which asked for part of its playlist only; a playlist with a track
still outstanding is refused by name, with the commands that land it
(`crate intake missing --job`, `crate acquire download`, `crate intake land
FOLDER`). The job's tracks are read against the library as it stands, so one
landed since the job ran is owned (U1168). A pass's run id given in place of a job
is refused naming the playlist jobs that run queued.

**A playlist whose every track is already owned** lands nothing, so no
landing writes its twin, and only a pass that landed something else marks it
(U1116). `crate sync land` names each one, of this pass or an earlier one,
in its `owned` row and `summary.owned_whole`, until it is both marked and
twinned, with the commands that finish it: `crate sync mark --job JOB_ID`
while it is unmarked, and `crate sync twins --job JOB_ID` while it has no
twin. Each stops at its own gate. One the account no longer lists, or a
label, a set or the mirror keeps, is not named, nor one `crate export playlist` made
or the set archive filed (U1139), and `sync twins` makes no twin of those.
While the pass's own landing waits at its gate, a playlist of that pass
whose twin the landing plans is named under `summary.owned_landing` with its
mark alone, since the landing writes its twin once answered. One that three
passes in a row named unchanged and left is named on every later pass under
`owned_left` and `summary.owned_left` with no command, and no new run is
planned for it, until its job, its mark, its twin or its track count
changes; a run an earlier pass left waiting for it stays waiting. The record
is `owned_left.json` in the installation's state folder. A night pass and the menu
bar app's Sync (`sync land --pairs`) run both commands for you and leave
their gates waiting for your Approve in the app's approval window (R-2667).
A playlist one track short is not one of them: the pass downloads and lands
what it lacks, and the landing writes its twin.

**Retiring the prefix.** `sync taken` records every playlist the account
already carries with the `DOWNLOADED ` prefix, and every mark Cratekit made,
as taken; it changes nothing on the account and a second run records nothing.
`sync strip` then takes the prefix off every account playlist, behind
`sync.strip.confirm`, whose screen lists every rename. It records each one as
taken first, refuses by name any whose plain title another playlist already
carries, and stops at the provider's call ceiling; run it again to carry on.
`crate sync unmark --pass prefix-strip` puts the old titles back.

### Tracks you took off a downloaded playlist

```bash
crate sync removed
```

`sync removed` reads every account playlist a pass downloaded and landed
again, and lists each track its pass recorded that the account no longer
lists, with what it would do about the track's row in the collection. The
database is read on a copy, so rekordbox must be closed. A run that offers
nothing ends there, and writes nothing but Cratekit's own records of synced
playlists the account answered not found for and of those it read whole
(both below).

When a track is offered, the run reads your backup acknowledgment and stops
at the explicit gate `sync.removed.confirm`, which lists every offered track
by artist, title, the playlists you took it off and its file, with the kept
and left ones beside them and how many playlist memberships the removal
renumbers, and the rehearsal rule's `plan writes`, `rehearsal requirement`
and `rehearsal_verdict`. Every removal is rehearsed first (U1178): `crate
--run RUN_ID sync removed --rehearse` takes the tracks that run's gate showed
out of a copy of the database the way `apply` does, reads it back and checks
it, asking the account nothing and writing nothing in the library or in
Cratekit's records of it. An `apply` with no equal rehearsal of today's code
is refused `rehearsal-required`, whoever answered, with nothing written.
Answer it with `crate run decide RUN_ID
sync.removed.confirm apply --actor NAME`, then run `crate --run RUN_ID sync
removed` again. `apply` takes each offered track out of the rekordbox
collection the way rekordbox's own Remove from Collection does: the
collection row and every membership, cue, history entry, analysis file row
and mixer row naming it are deleted, and the playlists and history lists
stay, emptier. In each playlist the track leaves, the tracks after it move
up one place for each removed track before them, as rekordbox numbers them,
and each one that moves is stamped as rekordbox stamps it, with the removal's
update count and its time, and nothing else on their rows changes. Nothing else in the database moves, which the verb reads back
from the database after its commit, and it refuses with nothing written when
the collection or the playlists moved since the gate. A track's live My Tag
links (the landing's own `vox` and `dyn` included) leave with it, deleted
outright as rekordbox deletes them, the tag values left as they are; a link
already marked removed stays where it is, and the record names each link that
went. A track a sampler slot, related tracks or any other table rekordbox was
never measured on names is kept, with that table named, and never offered. It touches no file: run `crate delete review` next, which offers
each removed track's file to the Trash behind its own proofs and its own
gate. `crate restore list` names the tracks a removal took out, and a restore
of its session puts them back. `abort` writes nothing.

Unlike rekordbox, the removal leaves the track's analysis files in the
analysis folder and any artist or album row it was the last to name (rekordbox
sweeps those at its next removal), and it does not renumber the plays after
it in a history list that keeps others, since what rekordbox does there has
not been measured.

- **Offered**: the pass downloaded it, its file is where the pass's landing
  filed it, no other synced playlist on the account and none of your hearts
  still holds it, no playlist under a keep folder holds it in rekordbox
  (below), and the catalogue still offers it, so a person took it off
  (R-2650, below).
- **Kept**: a track the library held before the pass, one whose file the pass
  did not bring, one still on another synced playlist (by its id, its ISRC,
  or its artist and title), one in a playlist under a keep folder, and one a
  table rekordbox's removal was
  never measured on names (a sampler slot, say; a My Tag no longer keeps it).
  Each is shown with what keeps it. **The service's edits are kept**
  (R-2650), asked last and only of a track every other rule would offer, as
  `sync pair` reads them: a track whose row's ISRC (the database's, else its
  file's) a playlist it was taken off lists again under a new release is
  kept as relinked, naming that playlist, and the run asks nothing; any
  other asks the catalogue once for each release it was listed as, and one
  the catalogue no longer offers is kept as withdrawn, naming the release,
  as is one it cannot say about. A failed read, or an account that will not
  open, keeps every such track and asks nothing more. **A release kept as
  withdrawn or untold is remembered** (R-2653), in the library's
  `sync_removed_withdrawn.json`, and kept on every later run without asking
  the catalogue again, named as kept since that run, so a withdrawal the
  catalogue later lifts while the playlist still lacks the track is never
  offered. Only the catalogue's own answer is remembered: a release a failed
  read kept is asked again next time, and one listed with no id is never
  asked and stays kept. Once a playlist it was taken
  off, read whole, lists the release again, the entry is let go, and a later
  removal of it is asked as any other. A record that cannot be read refuses
  the run before the account is asked, so nothing is offered. The warnings
  `sync-removed-relinked` and `sync-removed-withdrawn` name each, and the
  gate's screen lists them under `kept, the service's edit`. A
  synced playlist is one a pass swept, queued or took, one still titled
  with the old `DOWNLOADED ` prefix, a pair, or one a landing downloaded.
- **Left**: a track no single row holds now: none does, two claim its file,
  its match waits on a question you have not answered, it was deleted on
  purpose, or the pass never brought a file for it.
- **The keep folders** (U1059). A playlist keeps a track only when it sits
  in one of the folders `library.keep_folders` names, or anywhere beneath
  one: WIP, GIG READY, ARCHIVE and Bandcamp Purchases as shipped, each found
  by its name, case and inner spaces as written, at the root of the playlist
  tree; spaces before or after the name do not count, so a folder rekordbox
  holds as `WIP ` is WIP (U1075).
  Every other playlist keeps nothing: INBOX, BY GENRE + ENERGY with its
  genre Favorites, INSPIRATION, Record Labels and its year playlists, MOODS,
  TOOLBOX, Genre Trivia!, the custom playlist twins, All Favorites and its
  dated playlists, Liked and Disliked, and a playlist at the root outside
  every folder. `crate swipe plan` reads the same rule. A keep folder that is
  not at the root, or is there twice, refuses the whole plan
  (`keep-folder-unresolved`, naming the folder, the root name that comes
  closest when it is missing, such as `wip`, and each name found when it is
  there twice) with nothing offered; `crate doctor`'s
  `library.keep_folders_found` line names every keep folder that would
  refuse before a plan does. A
  membership whose playlist row is missing keeps the track, named by the
  playlist's id, as does a playlist whose parents do not reach the root (a
  parent row missing, or marked removed). The plan's digest covers the folders, so changing the
  setting moves it.
- A synced playlist or the hearts not read whole (unreadable, served stale,
  short of the count declared, or empty with nothing saying they hold none) stop every
  offer, and are named, save the hearts short only by what the provider
  withholds and a retired playlist, both below. A synced playlist neither the account's list nor its
  id finds is named as gone: it offers none of its own tracks, and is read as
  still holding what its finished jobs recorded; one nothing readable records
  stops every offer.
- **Hearts the provider withholds.** The streaming service counts hearts it
  will not serve, so the hearts often list short of the count the account
  declares ("349 declared, 340 listed, 9 withheld by the provider"). Short
  only by that, with hearts served, they are read whole for this question,
  since a heart the service will not serve is not one you see either, and the
  plan names them with both counts. With no heart served at all, or short by
  more than a tenth of their count or by more than 49 hearts, which a page of
  a hundred the service dropped looks like, they still stop every offer. The service publishes no count of what
  it withholds, so a shortfall inside that tenth is read as withheld.
- **A playlist gone for good.** A synced playlist the account no longer lists
  whose id answers not found is recorded, with the date, in the library's
  `sync_unavailable.json`. When it answers not found again at least a day
  after it first did, it is **retired**: from then on it holds nothing and
  stops nothing, and the plan names it with its id and both dates. Seen once,
  or twice the same day, it is read as before: gone, still holding what its
  finished jobs recorded, or stopping every offer when nothing readable
  records it. A playlist whose id failed any other way (an outage, a refused
  session) records nothing and is never retired; a retired one whose id
  fails that way is read for that run as before it was retired (gone, or
  stopping every offer), and stays retired. A retired
  playlist that opens again, or that the account lists again, is dropped from
  the record and read as any other. Nothing is written on the account.
- **Retiring them sooner.** The run names each playlist seen unavailable and
  the one command that retires them now:

  ```bash
  crate --calls N --calls-per-hour M sync removed --retire
  ```

  It reads every synced playlist the held reads (below) do not hold, two
  calls or more each, so a first one on an account with hundreds of them stops at
  the call ceiling as a run that finds a removal does, and is continued the
  same way. It stops at the explicit gate
  `sync.removed.retire`, which lists each one the account no longer lists
  whose id answered not found on this read, with its id and the dates. Answer
  it with `crate run decide RUN_ID sync.removed.retire retire --actor NAME`,
  then run `crate --run RUN_ID sync removed --retire` again; then run `crate
  sync removed` to plan without them. `abort` writes nothing but the held
  reads. A synced playlist it could not read, or whose id failed other than not found, is
  named and never offered for retirement.
- **A run stopped part way continues where it stopped.** A run that finds a
  removal reads every synced playlist, two calls or more each, so on an
  account with hundreds of them it stops at the call ceiling (500 calls by
  default) or at the hour's read line with nothing offered. Each synced
  playlist it read whole is held, in the library's `sync_removed_reads.json`,
  with the track count and the last updated stamp the account listed just
  before the read, so running `crate sync removed` again, with or without a
  higher ceiling, reads only what is left, and the stop says how many are
  held. **A run about to offer a row reads each synced playlist once more** and asks
  Tidal whether that list is from before a change (R-3008), since an old one can lack a
  track you put on it since: on an account of 717 synced playlists about 5,250 calls in
  all, five hours at the default line, where a run that offers nothing makes about 2,270.
  That is held as well, so a stop there goes on with the playlists still to ask, and the
  stop says how many. A held read is used for six hours after it was made, and only while
  the account still lists the playlist with that count and stamp, so a
  playlist you or Cratekit wrote since is read again. `crate sync pair` keeps
  its own reads in the same file (U1115), and a read either makes keeps the
  other's while the count and stamp are unchanged. A read is held only
  when it holds as many tracks as the account counts and the stamp is at
  least half an hour old, since the service serves a playlist's old tracks for
  minutes after a change; a playlist changed lately is read on every run until
  then, twice where a row would be offered. A playlist the account lists with no stamp, one it does not list,
  one that holds a track twice (its count then differs from the tracks
  read), the hearts, and a playlist gone, unreadable, short or empty are read
  on every run. Runs that need more than the hour's line of 1,125 calls go on in the
  next hour, and the ones after, with no held read made again but to ask about it, as long as the whole
  read and your answer at the gate come within the six hours. The plan, and
  the gate when it asks, say how many playlists were taken from held reads.
  `crate swipe unlist` reads and holds the same reads, each held with its
  tracks, and uses one for a week while the account lists the playlist with
  the same count and stamp (U1037); the file keeps a read that long.
  Deleting the file is safe; it only costs calls.

### Follow record labels

```bash
crate label registry                                 # list who you follow
crate label registry add "Some Label" --match "Some Label Records"
crate label registry set "Some Label" --genre Rominimal --bandcamp somelabel
crate label registry rename "Some Label" --to "New Name"
crate label harvest https://tidal.com/playlist/PLAYLIST_UUID
crate label registry adopt
crate label sync
crate label sync --genre "Deep House"
crate label sync --go
```

- `--match` is the string the catalogue credits, matched as whole words after
  case and punctuation are folded: `Rawax` confirms `RAWAX` and `Rawax
  Records`, never `RAWAXXX`. A copyright line is read with its `(P)`, `(C)`,
  `℗` or `©` mark and its year stripped, and nothing else.
- A label's id is made once, at `add`; what has been pulled hangs off it.
  Rename with `registry rename`; removing and re-adding makes the whole
  catalogue new again.
- `registry set` fields: `--match`, `--seed`, `--track-limit`, `--offer`
  (releases kept in review per sweep, `labels.offer_per_sweep` by default),
  `--kind` (for the genre gate), `--genre` (given by `tag folder` to the
  label's files with no genre, found by label tag, `--label` or copyright
  line, so no catalogue is asked; one routing only to the fallback folder
  needs `--accept-fallback`) and `--bandcamp` (the seller account). `default`
  clears `--kind`, `--genre` or `--bandcamp`.
- `harvest` offers the labels behind a playlist as review items; `registry
  adopt` adds each accepted one not already held.

`label sync` walks your labels one at a time and asks only about releases new
since that label was last asked, with release and track counts and a size,
and how many more of the label's own releases lie past the window, which
`registry set --offer` raises. A release past the window with no copyright
line to read is counted as "up to N more, not yet checked", never as the
label's.
Answers: `all`, `pick` (by number), `not-now`, `stop` (unfollow). Each answer is
saved as given; `quit` and the next run resumes at the first unanswered label.
A release answered once is never asked again. The genre gate runs first, so
a release it holds is never asked about. Without a terminal:

```bash
crate label sync --next [--label "Some Label"]
crate label sync --answer pick --label "Some Label" --release RELEASE_ID
```

`--genre GENRE` asks only the labels whose registry genre is GENRE (set with
`registry set --genre`), in registry order, at the terminal or with `--next`,
matched whatever its case; the run after a `quit` is told to name it again,
so it resumes inside the group. `crate label registry list --genre GENRE`
lists that group. A genre no followed label carries refuses, `label-unknown`,
naming the genres they do carry. `--go` takes no genre: it stays the one gate
over every answer saved, and a genre walk ends at that same gate, so it shows
an answer saved earlier for a label outside the group too.

A label whose listing fails is a `[FAIL]` line, never "nothing new"; a run
where no label could be read ends refused, `label-sync-unlisted`. When a
listing turns down every release it asked about, one release already asked
about is verified again, and a `reverified` line names it, the answer, and
whether it was read again from the provider or judged from its own copyright
line. If every release turned down was credited to another label, it is one
whose copyright line names the label where one does, judged from that line,
which shows the needle still matches. If any came back with no label credit,
the provider is read again for it whatever line it carries, one call, since
only the provider's answer shows it is answering: one with no line first,
then one whose line names the label, then another act's. One the provider no
longer has is passed over, one more call, for the next whose line is the
label's or absent. Confirmed, the label has nothing new; `unconfirmed` (no label
credit), `mismatch` (credited to another name) or `gone` (the provider no
longer has it, and no other held release could be read in its place), its
line fails as a listing that confirmed nothing. A label's
listing is kept seven days, so a second ask makes no listing calls; deleting
the file its `listing` line names lists it afresh.

`label sync --go` shows one summary of every answer since the last go at the
explicit gate `label.sync.confirm`. Answer it with `crate run decide RUN
label.sync.confirm apply`, then `crate --run RUN label sync --go` downloads,
paced, and runs the same tail as `sync land`, rehearses the landing with
`intake land --rehearse --if-required` when the rehearsal rule requires it
(U1093), then plans `intake land --manifest ... --pass ...` and stops at its
gate. A go stopped part way, at
the provider call ceiling or a park, is taken on by `crate --run RUN label
sync --go` again under the same run, with no new decision: it finishes the
download if it is unfinished, whatever finished it (`job resume` included),
and runs the tail to the landing's gate. The ceiling's refusal names that
command with `--calls` raised (a go reached at the end of the walk is named as
the walk, `label sync` without `--go`, which asks any new label first). Asked
again after its tail reached the landing, by this run or by a fresh go that
resumed its download, the run names that landing and runs nothing; a
cancelled download is asked about again. A fresh `label sync --go` resumes an unfinished download
too, after asking. Every go stages into the same folder, and a landing takes
the whole folder, so land each before the next. A fresh `--go` refuses before
its gate while the folder holds anything that is not its own: another
download's tracks, a go's (named with the `crate --run RUN label sync --go`
that takes it to its landing, names the landing its tail reached, or refuses
naming the tail by hand while the folder holds anything else), a sync
pass's (named with the `crate sync land --pass-run RUN` that takes it to its
landing), a plain `acquire download`'s or a fallback fetch's (move them out and
land them on their own), or files no download names, which a tail's `name
apply` renames or a person put there (named, to move out and land on their
own). A go or a sync pass whose pass's intake file, or on a
database native intake tree its landing's record, exists is not named for
those. A run's own `--go` refuses its tail, naming the commands, beside any of
these or a later go's download. Files no download names are read as its own
only when they are the files its own tail left in the folder when it stopped,
by name, size and modification time, and its pass has no landing proof. A
library root that cannot be read refuses.

Other label verbs:

| Verb | Does |
|---|---|
| `label approved` | Writes a download list and a `.manifest.json` from accepted label releases, leaving out what you own. Each run supersedes the last unfetched list. |
| `label import NAME` | Brings one label's catalogue in, as a job. |
| `label held [return RELEASE_ID ...]` | Lists releases the genre gate holds back, or returns some to review. |
| `label judge [--label NAME]` | Judges releases waiting in review by the label's kind and holds what the gate would not file. |
| `label artists` | Puts the artist's name on open releases whose artist reads as a provider address. |
| `label playlists LABEL [--releases]` | Keeps the label's account folder of private `<Label> <year>` playlists; adds, never removes, and never adds a track removed from the library on purpose (a tombstone `delete review`, a phone dislike's `swipe apply` or `intake unland` wrote). `--releases` reads only what the last go took. A full build over 500 calls stops at `label.playlists.crawl` first. |
| `label mark LABEL --pass PASS` (or `--xml FILE`) | Records the year playlists a landed batch filed as taken; no title changes. |
| `label prune LABEL` | Takes held or no longer confirmed tracks, and tracks removed from the library on purpose (tombstoned by `delete review`, `swipe apply` or `intake unland`), off the year playlists it made; a playlist left empty is said and kept. |
| `label heard LABEL YEAR DATE [--release ID]` | Moves a dated `<Label> <year> new <date>` playlist's tracks into the year playlist and removes the dated one. One holding tracks Tidal counts and does not list is kept, and the gate and the report say how many. |

### Bandcamp

```bash
crate acquire bandcamp [--seller NAME]          # purchases, newest first, with what you own
crate acquire bandcamp-fetch [--seller NAME]    # stage what you do not own
crate sync bandcamp [--seller NAME] [--batch NAME]
```

`bandcamp-fetch` stages into `Bandcamp <today's date>` under download staging
and writes the label's name into the label tag of every file from an account
a registered label names. `sync bandcamp` does the whole run: plans the
purchases (an expired session stops here with the login step), fetches, runs
the tail through `name apply`, rehearses the landing when the rehearsal rule
requires it (U1092), and plans it, with
`--label-from-tags` when any staged file carries a label tag, stopping at its
gate. Rerun with the same `--batch` to
continue; nothing fetched is fetched again. It needs a native intake tree.

### Sets

```bash
crate intake set https://example.com/mix --dj NAME --set-name NAME
crate intake land-set JOB [JOB ...]         # each identified set to its landing gate, in a folder of its own
crate export set TRACKLIST [--name NAME]    # a set or typed tracklist as a private account playlist
crate export set TRACKLIST --prune          # rerun on a corrected list, taking off what it no longer names
crate export archive [NAME]                 # file a downloaded set's playlist in Downloaded Sets <year>, recorded as taken
```

`intake set` names the set from its page when `--dj` and `--set-name` are
not given: the uploader, and the title less the uploader in front of it, each
with its pictographs, emoji, box drawing and other symbols (a degree sign
among them) read as a space, joiners dropped and the spaces closed (U1128).
Letters in any script, punctuation, math and currency signs stay. A word you
type is used exactly as typed, and a title of symbols alone asks for
`--set-name`.

`intake land-set` takes each finished set job, in the order given, from its
missing tracks to its landing gate, as `sync land` does for a pass: `intake
missing --job JOB --staging FOLDER --out LISTS`, `acquire download LIST
--into FOLDER`,
then the tail (`tag folder`, `tag guess`, `analyze run`, `analyze restamp`,
`name apply`), the rehearsal when the rule requires one, and `intake land
FOLDER --set JOB`, which stops at `intake.land.native`. Each set has a folder
of its own, `set-JOB` inside download staging, so a set lands as its own batch
with its own INSPIRATION playlist and a file another download left in
staging is never moved or landed by it. A set whose every track is owned
plans `intake inspiration --job JOB` to its gate instead, rehearsed on a copy
first when the rule requires one (U1180), so the gate waits reading `equal` or
`skipped`; a rehearsal it could not make is a warning naming the command that
makes it. A refusal (two
files `name apply` would give one name, a rehearsal that fails) ends that set
alone, the files named and left in its folder, and the next set goes on; a
track refused for good at the download is named and the set still lands. The
run ends at the first set waiting at its gate, naming the sets after it: once
that landing is answered and applied, run the same command again, so the next
set's missing list and plan are read after it. Every run reads each set's
missing list again: a set whose playlist a landing recorded, with nothing
left to download and nothing in its folder, reads `landed`; one asking for a
track again (a review question answered since) is taken on. Each landing of a
set has a missing list and a download of its own, under
`lists/set-JOB-N` in download staging, N counting the set's recorded
landings, so a run again over a set still waiting reuses its download, and
the next part after a landing asks afresh, a track refused for good asked
once more and the set then read `landed`. Each set's
summary names its folder, batch, playlist and member count, the tracks left
out and the files left without a genre. It refuses while rekordbox or a
backup is running, and answers only `name apply`'s confirm inline, as `sync
land` does, never a landing's gate.

`export set` lists a row by its provider id, its ISRC, an accepted review
candidate, or one exact catalogue match, never a score, exact as `intake missing
--list` reads it (credits as a set, a billed remixer, the version spellings it
names); the rest are named on the gate. Several exact matches that are releases
of one recording (one ISRC, or the same artists, title and version and lengths
within 2 seconds) take the earliest release, or the one the set already added,
and a search that reaches its page bound with one exact match takes it only
when the provider's ISRC lookup of it names no other; the gate says how each
such row was chosen. With no tracklist it backfills INSPIRATION playlists that have no
account playlist, and fills a recorded one still empty on the account with
nothing asked for, as an apply broken on its first add leaves it, never making
it twice (one the account cannot read is named for a later sitting); `--rename
JOB` renames one to its INSPIRATION name.
Run again on a corrected tracklist (a false hit struck, a duplicate version
dropped), `export set` adds what newly matches and leaves the rest; its screen
says how many tracks it added before that no line now matches. With `--prune`
it also takes those tracks off, on the same gate, its adds and take offs shown
apart by artist and title and both under its digest, and the ledger forgets
each one taken off, so a line naming it again adds it again (one whose removal
the account's read back could not confirm stays recorded, and is said as left in
the record on the next run). Only a track this
verb recorded as added, and still on the playlist, leaves: one put on the
playlist by hand, one on it twice, and one a line that matched nothing this run
may still name stay and are named, and a list with no line matched takes
nothing off. A recorded track already off the playlist stays recorded, so a
person's removal is never put back. `--prune` needs a tracklist and a set the
ledger records under the name; anything else refuses before any line is
searched. Reordering is not done.
A continued run (`run decide ... apply --continue`) applies the rows its gate
showed: it searches nothing again, so a search that answers otherwise a minute
later cannot make the gate stale. It stops only when what is written changed
(a track put on the playlist by hand, a playlist another run made, a tracklist
edited since, which is matched afresh, a track to take off moved), and its
screen's `changed since it was shown` line names each playlist and track that
moved since the answer; a run started by a build before this one has no frozen
rows and names nothing.
`export archive` with no name archives every recorded set whose download is
proven, as `crate organize --only sets` does, by the same three proofs asked
in this order: an intake file named for the set at the library root, a
playlist of its name in the INSPIRATION folder, or, for a list you typed and
landed from a folder, the library holding every track on its playlist (U1202).
A set short of a track stays where it is, and its line names each track the
library lacks and how many it holds. Four kinds of track are not waited for,
each named on the plan: one you deleted on purpose, one you took off the
playlist, one the service answers it no longer offers, and one it would not
add when the set was made. A set `export set` stopped part way through waits
until that command is run again on its tracklist, corrected or not. A set you
put in a folder of your own, nested or not, is left there by this proof. A library that cannot be read archives nothing by that
proof and says so. Once a typed list is archived, `crate organize`'s
`inspiration` step reads it as a downloaded set too, so it plans an
INSPIRATION playlist for it behind its own gate. A list made before
this version names a track that has since left the playlist by its number.

### Keep custom playlists in rekordbox

```bash
crate sync twins
crate sync twins --job JOB_ID    # a playlist taken owned whole, or by hand once what it lacked landed
crate sync twins --moves         # only the twins whose Tidal folder or name gives them another home
crate sync pair
crate sync release ACCOUNT_ID    # or --all
crate sync pair ACCOUNT_ID --rekordbox PLAYLIST_ID
crate --run RUN sync pair --rehearse    # or --if-required: the rekordbox half on a copy
```

- A custom account playlist lands as an INBOX playlist, which rotates into INBOX / Archive,
  unless it lives in a working folder (U1239, above).
  Its **twin** is the permanent copy in `Custom Playlists <year>`. A landing
  writes the twin itself; `sync twins` makes one for every downloaded (taken)
  playlist already in a year folder on the account. `sync twins --job`
  (repeatable) makes the twin of the playlist one intake job took, by hand or
  in a pass, when every track it asked for was already owned, filed or not,
  into its home (below), else the year filing reads (its mark's in local time, else this year); a pass's job one track
  short is refused, and a playlist already paired is counted, never planned.
  A job by hand is read against the library as it stands (U1168): once the
  tracks it lacked have landed (`crate intake land FOLDER`, with no pass) it
  gets its twin, each track owned now or settled for good. A track refused
  for good by the download of its list, a version question still open, or one
  you answered rejected is left off the twin and named under its missing
  tracks; a track still missing refuses, naming it and the commands that
  land it, then `sync twins --job` again.
- `sync twins` finds a track's row by the mirror's link, the ISRC in
  rekordbox, or a landing's record, and else by the music files, as the job's
  own check reads them (U1206): a landing leaves a row's ISRC empty in
  rekordbox and only its file carries it. A track two rows carry is named and
  neither is chosen. With `--job`, a track the account has retitled since is
  still found by the words the job read, unless the account now names another
  version or another ISRC. A track the job reads as owned that no row
  is found for (its row removed from rekordbox, say) refuses, naming it, and
  plans nothing. A twin that would hold no track is left, named with its
  first missing tracks and why, and never reaches the gate. Looking in the files needs the library
  volume mounted, and refuses without it; a plan rekordbox answers whole
  opens no file.
- **A twin lands in the rekordbox folder its Tidal folder names (U1133).** A
  Tidal playlist directly in a Tidal root folder named as one rekordbox top
  level folder, matched as `library.keep_folders` are (case and inner spaces
  count), has its twin there: `custom playlist twins` reads
  `TOOLBOX / Warm Up Grooves`. A Cratekit tree, a twins' folder, another
  app's folder, a keep folder, a name rekordbox's root holds twice and a root
  playlist are never a twin's home, nor a home already holding the twin's
  name: the twin goes to `Custom Playlists <year>` and the screen says why. A landing reads Tidal's folders once; when it
  cannot (no session, offline), every twin goes to its year folder and the
  landing says so; `sync twins --job` makes the twin in its home too, or in
  its year folder, saying why, when Tidal cannot be read. `sync twins` (not with
  `--job`) moves each twin already in `Custom Playlists <year>` whose Tidal
  folder now has a home: its gate shows `moves`, and the move keeps the
  twin's row, its pair, its tracks and their order. A home that holds the
  twin's name already, or two of its name, keeps the twin where it is, named
  under `not moved`. The twin keeps its name. A twin whose Tidal playlist you
  delete is unpaired and released, wherever it sits, so `sync pair` never
  puts it back on Tidal; pair it by hand to sync it again.
- **A Tidal folder may have its twins under a rekordbox folder of another
  name (U1204).** `outbound.twin_homes` names a Tidal root folder and the
  rekordbox top level folder its twins sit under, one entry per folder:

  ```toml
  [outbound.twin_homes]
  "Guest Inbox" = "GUEST"
  "Guest Drafts" = "GUEST"
  ```

  A twin of a playlist directly in `Guest Inbox` then lives in
  `GUEST / Guest Inbox`, and the mapping wins over the same name rule above. Both
  folders are made once, in the same write as the first twin that needs
  them; the gate names them under `folders to make`. A landing and
  `sync twins --job` write a new twin straight there. `sync twins` moves a twin there out of
  `Custom Playlists <year>`, and from one mapped folder to another when you
  move its playlist between them on Tidal, keeping its row, its pair, its
  tracks and their order; a twin you moved by hand to any other rekordbox
  folder stays where you put it, and so does one whose playlist goes to a
  Tidal folder no entry names. A top folder that is a Cratekit tree, a
  twins' year folder, another app's folder, a keep folder or the one holding
  the favourites is never a home, made yet or not; nor is a top or inner folder's name
  rekordbox holds twice, or a home already holding the twin's name: each is said, both rows
  named, and the twin stays in, or goes to, `Custom Playlists <year>`. A
  Tidal folder an entry names that Tidal no longer holds is named under
  `not on the account`, and its twins stay. `sync pair` keeps such a twin
  one list both ways as any other, and never offers the account an unpaired playlist
  under the mapped top folder: it is listed under `not paired`. Nor does it
  make a new Tidal playlist of a mapped folder as an ordinary pair: it comes
  as a twin, once downloaded or once its tracks are owned. Empty, the
  default, the setting changes nothing.
- **A playlist's name may give its twin a folder (U1219).**
  `outbound.twin_name_homes` maps the first word of a Tidal playlist's name to
  a rekordbox top level folder:

  ```toml
  [outbound.twin_name_homes]
  "guest" = "GUEST"
  ```

  The twin of every playlist whose name starts with the word then sits directly
  in that folder, `GUEST / guest_12`, whichever Tidal folder holds the playlist.
  Case is ignored and the next character is not a letter, so `Guest_10_27_26`,
  `guest warm up` and `guest_12/7/26` match and `Guesthouse nights` does not;
  the name read is the one Tidal lists now, and of two words that both match
  the longer wins. A Tidal folder `outbound.twin_homes` names wins over the
  word, and the word wins over the same name rule and the year folder. A
  landing, `sync twins` and `sync twins --job` write a new twin straight there,
  the folder made once when absent, and `sync twins` moves a twin there out of
  any `Custom Playlists <year>`, and on from there into a mapped folder when
  its playlist goes into one, keeping its row, its pair, its tracks and their
  order. A twin anywhere else stays, one already in a mapped folder and one you
  moved by hand alike. Every refusal of a mapped top folder above holds here,
  and a twin named as a folder `outbound.twin_homes` keeps in the same top
  folder is refused too, each said, the twin staying in, or going to, its year
  folder. A playlist of the same name that no pair holds, in that folder or in
  any year folder, may be its twin already, so no second is made: it is left and said, and
  you pair that one by hand or rename it. A matching playlist in a year folder that no pair
  holds, or only a pair made by hand, is not moved and is named under
  `not moved`; move it in rekordbox yourself and its pair keeps it.
  When Tidal's playlists cannot be listed, a landing puts the twin in its year
  folder and says so, and a later move takes it home. `sync pair` keeps such a
  twin one list both ways, lists what no pair holds under the top folder under
  `not paired`, and makes no ordinary pair of a Tidal playlist the word matches: it comes as a
  twin. Nothing on Tidal is moved or renamed. Empty, the default, it changes
  nothing.
- **A sync plans those moves itself (U1204).** `sync twins --moves` plans
  only the moves, makes no twin and opens no gate when none is owed. The
  `crate-sync` skill runs it after the pairs while either setting maps something. So do a night
  pass and the app's Sync, once no landing and no owned playlist's twin waits
  at its gate, since either may make the same folders: they leave it
  waiting at `sync.twins.approve`, rehearsed, and answer nothing; the
  pass's `twin_moves` row and the night's line say so.
- `sync twins` is on the rehearsal rule (U1093): every item it makes is an
  add (a year folder, a mapped home or a word's folder, a twin, each of its tracks), so a plan of those reads
  `skipped` and applies with no copy, unless the plan holds more items
  than `gates.rehearsal_threshold` or the backfill is unproven or its write
  code changed since its last equal rehearsal; a move is a change (U1133), so
  a plan holding one is always rehearsed first. Until then an apply is refused
  `rehearsal-required` until `crate sync twins --rehearse` writes the plan on
  a copy and records it (`--if-required` rehearses only then). Its gate shows
  `plan writes`, `rehearsal requirement` and `rehearsal_verdict`. A write
  that would change a row already there is refused and rolled back with
  nothing written, by the first of three checks to see it: the twins' own
  check, read from the database before the commit against a reading taken
  before anything is written, refuses `whitelist-violation` and names the
  track rows changed (U1104); then the guarded commit's whitelist refuses a
  column no operation may write, such as a track's comment,
  `whitelist-violation`; then, since the write is marked adds only, any
  other change to a row already there reads `adds-only-violated`.
- `sync pair` keeps each pair one list both ways: additions and removals on
  either side land on both, and a track the library lacks is queued once,
  however many pairs list it: a pair listing a track another pair's job
  holds names it awaiting. A track a landing brought in through any account playlist is the library's
  and is added, never queued again. A track a pair's own job queued joins
  the pair at the next `sync pair` once any crate landing since brings it
  in, found by its file's ISRC, so a job driven by hand with `intake land
  --manifest` and no `--pass` is enough; leave the job open until then. A track whose landing a
  restore undid is named with the command that lands its file again, and never queued beside it (R-3304). When one side added and the other removed between syncs, the later change
  wins; with either time unknown the track stays and is named. After an older database is put back
  nothing is taken off either side for a track it lacks (U1220, under Restore). A track both sides held at the last whole
  sync, taken off both and put back in rekordbox, is put on Tidal by the next one, and where that sync skipped rekordbox
  or stopped, its add is no change of yours: taken off in rekordbox since, the track stays off both
  sides (R-3046). Take it off both instead and put it back on Tidal yourself, and it is kept where Tidal dates that more than
  a minute after the sync's own add, by the date Tidal's answer gave it (R-3059). Where Tidal refused the track, or the
  sync's first request put nothing there, any later date is yours. Where the answer was lost or gave no later date, only one more than ten
  minutes after the sync asked is; sooner, or where Tidal had given it no date by the last whole sync, the track is taken off
  there, unless that sync had read the playlist back before it stopped (R-3045), and added once more after that, it stays.
  A track the last whole sync put on Tidal itself, taken off both sides since and put back on Tidal by you, stays on both sides
  where Tidal dates it more than a minute after that sync finished, by the date Tidal's answer to the add gave it (R-3355).
  Taken out of rekordbox after that, it goes where rekordbox kept when; where it deleted the row and kept no time, the track
  stays and is named, and taken out once more after that sync, it goes. The first tracks a sync puts on an empty playlist are dated so
  too, where Tidal says the playlist changed since it was seen empty (R-3379). Where the answer gave no date, or one that may be from
  before the add, it is taken off Tidal again, and added once more after that, it stays. A track new
  since the last whole sync, put on Tidal by a sync that skipped rekordbox and taken off in rekordbox since, stays off both
  sides too (R-3057), where Tidal dates it no later than its answer to that sync. With a later date, or none, you may have
  put it there since, so it is kept, and taking it off once more after that holds. Where the sync that takes it off Tidal
  stops, and you put it back there, continuing that run is refused with nothing written, and a new sync keeps it.
  So is continuing a run that stopped after taking any other track off Tidal, where you put that track back there since and
  Tidal dates it later than that run's plan read it (R-3065). A new sync then keeps it where Tidal had dated it by the last whole sync; with no
  date recorded then, it may take the track off once more. The refusal holds with no stop too, for one put back between the gates
  and the write. With no date on either side the run takes it off again, as its gates showed.
  A track you take off Tidal, and put back there after a sync that skipped Tidal, or stopped, took its row out of rekordbox,
  stays on both sides where Tidal dates it later than that sync read the playlist, whether or not Tidal had dated it by the
  last whole sync (R-3281). With no date, or an earlier one, it is taken off Tidal again. Where its row was in rekordbox
  again since, put there by you or by a sync, and you took it out again, the later of the two changes wins; where a sync that
  skipped rekordbox came between, the track may come back, and taken out once more it stays out.
  A row you put in rekordbox after its track was taken off Tidal stays, and the track goes back on Tidal, whichever file of
  that recording it is (R-3354). Tidal gives no time of a removal, so a file you put in for another counts so too where no
  sync ran between that and the track coming off Tidal, nor does one that found Tidal's list short and had nothing to write
  say otherwise; once any other sync has had both, it leaves with its track, unless you took it out and put it in again since. One
  a sync that skipped a side or stopped had seen, then taken out and put in again, stays too (R-3386), and so does
  another file added beside the first after the track came off Tidal, whether or not such a sync came between (R-3387). Nor does a sync between that wrote
  something change that where it found Tidal's list short, or skipped a side and got no answer on whether Tidal still offers the
  track (R-3395), nor where the file had been put in for the first and seen by a sync before the track came off, and was then taken
  out and put in again (R-3406), unless a sync read it as another release of the recording too that was on either side at the last sync of both, or that a sync since kept as put back (R-3411). A file put in, or put in again, just before the
  track came off counts as put in after where the only syncs since were such, and so it does where the short list only left the track out, or Tidal lists
  it again, and you take it off with no sync between that listed it: the track then comes back once, and taken off again it stays off. One added beside the first may leave where Tidal's list has another release of the recording. One put in again
  beside the first stays though two such syncs saw it, one before the track came off and one after (R-3397), but for what the copy below is excepted for. A second copy of the same file, put in while the
  first still stands there, stays the same way, and the track with every copy (R-3383): a copy no sync has read, beside
  one that a sync has, is an addition of yours. One of two copies taken out is none, and a copy a sync has read beside its
  track, even one that skipped a side or stopped, leaves with it. A copy such a sync first read after the track came off
  Tidal is an addition too, of either file where two of the recording stand there (R-3393), unless a sync of a version from
  before 2026-12-31 read it, that sync got no answer on whether Tidal still offers the track, or wrote something and found
  Tidal's list short, or Tidal's list has another release of the recording. So is one put in just before the track
  came off, with no sync between, though a sync of one side came after, and one put in while it was off where you put the
  track back and took it off again with no sync between: the track then comes back once, and beside a second copy at every
  sync that skips rekordbox too, until one of both sides has run.
  It may come back once too where the only syncs
  since skipped both sides, stopped at another playlist before this one, found Tidal's list short with nothing to write, or
  put the track or its row back themselves with a side skipped; taken off after a whole sync of both sides, it stays off, and so
  it does where the file it stands by went in once the track had already left both sides (R-3409), unless a version from before
  2026-12-31 put the track back for it: there it comes back until that file is taken out of rekordbox once, which brings the first
  one back in its place, and either taken off after that stays off.
  A playlist last synced by a version from before 2026-12-29, or, for a second copy and for a file such a sync saw put in
  again after, one from before 2026-12-30, reads this way only once one sync of both sides has read it, whether or not it had
  anything to write (R-3382),
  and found Tidal's list whole; one that stopped, or skipped a side, does not count. Until then another file, a second
  copy, or that file put in after its track came off Tidal is taken out.
  Where the playlist has, or has had, two releases of one recording on Tidal, a file of it can stand for either. Take a release
  off Tidal after a whole sync, with the file it was first matched to out of the playlist already, and it stays off, while
  every other file of the recording stays in rekordbox, the gate naming the one left without its track (R-3398). Put that
  release on Tidal again, or put the file in again, and both sides have it. Change one release for the other on Tidal
  with no sync between and the file is that one's from then; with one between, the other brings its own first file in where
  the collection still has it. Where the file left is the one its release was first matched to, and Tidal lists the other, the release comes
  back once more (R-3400), as it may where Tidal's list came short.
  Where two files of one recording stood in the playlist at the last whole sync and you take the track off Tidal, one file
  is taken out and the other stays, in rekordbox only, and the track stays off Tidal (R-3384). The gate names that file each
  time among those with no match on Tidal, saying its track was taken off. Put the track on Tidal again, or take that file
  out and put it in again, and both sides have it. A file you put in beside the first since that sync is an addition of
  yours, so the track goes back on Tidal for it. Where two files stood, a sync that skips Tidal or stops, coming first after you take the track
  off, still has both taken out by the next one, while a second copy of either put in after that stays with the track
  (R-3393); and a second copy of either that a sync skipping rekordbox saw before that may bring the track back once. Where the file the track was first matched to is out of the
  playlist already and two or more others stood there at that sync, they all stay and the track stays off, a sync that
  skips Tidal or stops coming first or not; take one of two out as well before the next sync, and the track comes back
  once for the other. A playlist last synced by a version from before 2026-12-29 may bring the track back there each
  time, until one of those files is taken out.
  A track new since the last whole sync, put on Tidal by a sync that skipped rekordbox and taken off on Tidal since, comes
  out of the rekordbox playlist too (R-3067), so long as its row there is the one that sync put on Tidal: taken out and added again since, it is an addition of yours and goes back on Tidal. Tidal can
  serve an old list for hours, so where the list may be from before that add, the row stays and the track is put on
  Tidal again: when it stood first or second in the Tidal playlist, when one track or none is left there, when that list
  shows a track the last sync did not leave there and Tidal does not date since, or while a stopped order is still to be
  finished. Past six hours after the pair's last sync only the stopped order and one track or none left count.
  Anywhere else it waits out the six hours after the sync that put it there (R-3093): a list without it reads the same where
  you moved it first there and took the first track off, so the pair is left out for up to six hours, with nothing written or lost and a warning that
  says so, whatever else that list shows. After them it leaves rekordbox, with no second
  removal. Put back
  on Tidal while that sync's gate waits, the sync is refused with nothing written, but where you put it first there and
  took the first one off, which no list served tells from one before you did.
- **A track Tidal swaps or withdraws stays in its twin (U1112).** A track
  gone from the Tidal playlist since the last sync leaves its twin only when
  Tidal still offers it, so a person took it off. When Tidal puts another
  release of the same recording (the same ISRC) in its place, the row stays
  and is relinked to the new release. When Tidal no longer offers the track,
  or cannot say, the row stays and the track is never put back on Tidal; a
  later sync asks about it no more, and lets it go only when it is back on
  the playlist or you take the row out of rekordbox. The gate names each row
  kept, under `kept, relinked to a new release` and `kept, withdrawn by the
  service`. This holds after a write that stopped part way too (R-2648).
  When Tidal folds two twin rows of one recording into one release, both
  rows stay, each under `kept, relinked to a new release`; the release is
  linked to the first, and the second is kept as a withdrawn track is, so
  taking that release off Tidal later takes out the first row alone.
- **A twin follows its Tidal playlist's name (U1238).** Rename a playlist on
  Tidal and the next `sync pair` renames its twin in rekordbox, on the gate as
  `renamed in rekordbox from X to Y`. Only the name changes: the twin keeps its
  row, its folder, its pair, its tracks and their order. A name you gave the
  twin in rekordbox always stands, even one Tidal has taken too since. It is
  said once (`sync-pair-name-kept`), and again only when Tidal's name changes
  once more. So does any name Cratekit cannot say who gave: a pair recorded
  with none, and a twin whose Tidal playlist was renamed before a sync that ran
  before this landed. **An older database put back** gives a twin the name it had
  then, and the next `sync pair` renames it as on Tidal again (R-3336). It does
  so only where the twin's row is as it was when Cratekit gave it that name, by
  the number and the time rekordbox stamps on it. A name typed since stands, one
  Cratekit gave the twin before too, with one exception: the name the last sync
  before the restore left it with, typed before `sync pair` next plans, has it
  follow again. Tidal's own name typed after that plan and before the rename is
  yours and stands. So does the name of a twin moved in the playlist tree between
  the backup and the rename, of a twin you had named yourself since the backup,
  and of one last renamed before Cratekit kept this. To have a twin a sync said
  keeps its name follow again, give it its Tidal name in rekordbox. A name the
  twin's folder already holds, or that two playlists of it would take, is refused by name at
  each sync until it is free (`sync-pair-name-refused`), and the rest of the
  pair still syncs. A sync that skips rekordbox leaves the rename for the next
  one. Playlists you made in rekordbox, and pairs you made by hand, keep the
  name you gave them.
- **A sync keeps the pairs (U1089).** The `crate-sync` skill runs `sync pair` on every
  pass, after the landing and before the rekordbox visit (U1137), so a track you add on Tidal to a playlist already
  downloaded reaches its twin with no second verb: added at once when the
  library holds it, otherwise queued once and downloaded and landed by the
  next pass, which takes the downloads `sync pair` queued as it takes the
  account mirror's. A change you make to a twin in rekordbox reaches Tidal in
  the same step. A night pass and the menu bar app's Sync plan it too
  (`crate sync land --pairs`) and stop at its gates answering neither; the
  app's approval window shows each twin and Tidal playlist with the tracks it
  adds, takes off, moves to another place (counted, U1224) and queues, and on the rekordbox side the rows it keeps,
  counted under `kept, relinked to a new release` and `kept, withdrawn by the
  service` and listed under their playlist (U1186), and each twin it renames with its
  new name (U1238), and finishes it on your
  Approve, once the pass has rehearsed its rekordbox half where the rule
  requires it; until the rehearsal reads equal, or none was required, the
  window offers no Approve and says why. A sync with
  nothing to write asks no gate: no marked pair, or every pair already the
  same list as its last sync recorded, or pending for a track taken off in rekordbox
  that its own earlier add may have put on Tidal (R-3035), which it names. A pair whose two sides changed alike
  since (a track added on both) still asks, since its record must take the
  change or a later removal would read as an addition.
- **A playlist whose every track you already own (R-2667)** gets its mark
  and its twin from a night pass or the app's Sync too: both wait in the
  approval window, and your Approve takes the playlist and makes its twin.
- A twin's missing tracks are held, not downloaded, until `sync release`
  names that twin; a sync never releases them, and its report names each
  twin with a hold and its count.
- While a session log record cannot be read (torn, or written by a later
  build), or the log cannot be listed, any landing it holds may have
  brought a track in, so a missing track that carries an ISRC is held and
  named, not downloaded, until the record reads. The warning names each
  record; a track with no ISRC is queued as before.
- With no argument, `sync pair` also pairs every plain playlist you made in
  rekordbox: a top folder becomes a root folder on the account, each playlist
  one private playlist titled folder first (`GIG READY Opener`); a root
  playlist goes in `Playlists`. A playlist you make in such an account folder
  comes into rekordbox at the next sync.
- **A released pair's Tidal playlist is never new music (U1211).** When you
  delete a rekordbox playlist `sync pair` had paired by itself, or move it
  where no pair is kept, the next `sync pair` unpairs it, says so, and leaves
  its Tidal playlist as it was. No sync takes that playlist from then on: a
  pass, a night and `sync all` leave it out with the reason `pair-released`,
  and `sync land --only` refuses it by name. To take it, pair it again by hand
  (`crate sync pair ACCOUNT_ID --rekordbox PLAYLIST_ID`), after which it reads
  as paired, or bring its tracks in with `crate intake playlist ACCOUNT_ID`.
  Delete it on Tidal if you no longer want it; Cratekit never does.
- Never found by a bare `sync pair`: Cratekit's own trees, Favorites, twins
  (a twin is paired with its account playlist when it is made), smart
  playlists, another app's folder, folders `outbound.pair_skip_folders`
  names (`["ARCHIVE"]` by default), a top folder `outbound.twin_homes` (U1204) or
  `outbound.twin_name_homes` (U1219) maps to, and a playlist under `WIP` that
  `crate organize`'s account mirror already copies, so the account never
  holds it twice. A WIP playlist a pair already keeps stays paired, and the
  mirror leaves it out.
- Sift's Liked and Disliked playlists, which `crate swipe apply` keeps of
  the phones' answers, are never offered to the account, wherever they sit
  (U1132): each is listed under `not paired` by name with why, and a pair
  already holding one is named under `left out` and neither side written.
  They are known by the rows the answers store records for them, as `crate
  swipe apply` finds them, never by name, so a playlist of your own named
  Liked or Disliked still pairs; when the answers store cannot be read,
  every playlist named as one of them is listed with that reason instead.
- The label catalogue tree (`Record Labels`, the taxonomy's `[catalog]`) is
  never offered to the account, whatever you rename it to in rekordbox
  (U1118): its playlists are listed under `not paired`, since `crate label
  playlists` keeps the label playlists on the account. It is known by its
  declared name, by the root a native landing records when it files label
  tracks under it, and by the year playlists earlier landings' records name
  where they still sit as filed: under the top folder holding one (never a
  keep folder), each folder named for a label those records name or a label
  you follow is a label folder and is listed, while anything else there of
  your own is still paired. A pair you marked on a playlist under any of
  these is left and named, never synced or unpaired. A `LABELS`
  entry added to `outbound.pair_skip_folders` as a stopgap may be taken out
  once a `crate sync pair` plan lists the LABELS playlists under `not
  paired` with the label playlists reason.
- `sync pair`'s rekordbox half is on the rehearsal rule (U1095). A track
  added to a twin, and a playlist a sync makes in rekordbox, are adds; a
  track taken off a twin, and each track already there the write moves to
  another place (the merged order, a closing up of a gap, a removed row
  parked at 0), are changes, and so is a twin renamed (U1238). The Tidal half is no database write and is not
  counted. A plan that only adds, of a verb proven, reads `skipped` and
  applies with no copy. One that changes is refused `rehearsal-required` on
  `apply` of `sync.pair.rekordbox`, for every actor, the app's Approve
  included, until `crate --run RUN sync pair --rehearse` (with the run's own
  arguments) writes the rekordbox half alone on a copy, on the plan the gate
  showed, recording no pair and writing nothing on Tidal (only a plan that
  can no longer be read is made again, which reads the account); `--if-required`
  rehearses only when the rule requires it. A run stopped part way and
  continued asks no rehearsal of a pair whose rekordbox half already landed,
  and its rehearsal writes only the pairs left. The gate shows `plan writes`,
  `rehearsal requirement` and `rehearsal_verdict`, and each rekordbox write
  of a plan that only adds is marked so, so a commit that would change a row
  already there is refused `adds-only-violated` and rolled back.
- A sync that changes an order says how many tracks change place on each side
  (U1224), as the fewest that have to move, so one track taken to the front of
  forty counts as one. A track added or taken off is not one of them. Both gates
  show it under `tracks that change place`, on each playlist's row of `pairs to
  sync` (`rekordbox_moves`, `account_moves`) and as `moved` on its `order` item,
  and the closing message says it of each side it wrote, never of a side you
  skipped, nor of a Tidal order Tidal does not show yet. A paired phone is never
  shown these gates, so it says none of it.
- The order each side had before is kept for 30 days (U1224), before anything is
  written, for every pair whose tracks the sync moves, or whose order it sends to
  Tidal where Tidal already holds two or more of its tracks, since even placing
  an added track takes others to the front one by one. It is one file per pair in
  `pair_orders` in the installation's state directory, readable by your account
  alone, named by the run that moved them and holding both sides' tracks in
  order by id, artist and title. The closing message names the folder and the
  run. A kept order is never written over: a stopped sync you continue leaves the
  file from before it first ran, and puts the orders it finds in a second one
  when it has to plan again and they differ, `kept` saying when. One that
  finishes a stopped sync names that run under `finishes`, whose own file holds
  the order before the stop. The first `crate sync pair` after the 30
  days removes a file. If the order cannot be kept, the sync stops with nothing
  written. No verb puts an earlier order back yet.
- It plans once; the rekordbox gate `sync.pair.rekordbox` then the account
  gate `sync.pair.account` (each `apply` or `skip`) reuse the plan. A playlist
  changed before the write refuses as stale, naming each list that moved and
  the calls the command spent (plan, check and write). The held read of each
  Tidal playlist it found moved is let go (U1144), so `crate sync pair` run
  again as a new run, without `--run`, reads those from Tidal and shows a plan
  the write accepts when nothing else moves; a continue of the refused run
  refuses again. When the lists were only served stale or lagging, nothing says
  they moved: the refusal then names the `crate --run RUN sync pair` to run a
  few minutes later, which asks for a new run if one did move. The exception is
  a list served stale that already holds a track Tidal dates after the plan: the
  refusal says how many it gained and names the new run at once (R-3094). Where
  such a refusal says the pair was synced lately, past six hours it says how many
  hours ago its last sync on record was, which a sync that skipped a side and
  changed nothing on Tidal is not. A write stopped by the call
  ceiling names the `crate --calls N --run RUN sync pair` that finishes it, with
  `--calls-per-hour` beside it when N is above the hour's budget.
- The gate's screen names, under `calls to continue`, the `--calls` (and
  `--calls-per-hour`) the writing command needs, read against the configured
  ceiling: put it before `run decide ... --continue`, since a continued run
  keeps no root option. The app's approval window passes it for you.
- Each paired Tidal playlist read whole is kept (U1115), in the
  `sync_removed_reads.json` that `sync removed` keeps, and a later sync plans
  that pair from it, reading nothing, while Tidal lists the playlist with the
  same track count and last updated time, for up to a week from the last
  read of it under that count and time, by this verb or by `sync removed`. A
  playlist changed on Tidal, changed in the last half hour, synced in the last
  half hour, or with an order pending or stopped on it, is read again, and so
  is one `sync removed` or `swipe unlist` last read under another count or
  time, and one whose kept read is from before a sync in the last six hours and
  is not the list that sync left (R-2942). Tidal keeps the count and the time when it relinks a track to a new
  release, so such a swap is found only by the check before the write, which
  refuses and lets that playlist's read go, as above, saying so where only the
  first track differs and the pair was synced lately.
- With no argument, a plan the call ceiling or the hour's budget stops part
  way plans and gates the pairs it read whole, names the rest under `left
  out`, says where it stopped under `plan stopped`, and adds `left_out` and
  `left_out_calls` (what reading them is expected to take) to `calls to
  continue`; a pair stopped mid read keeps no read and no plan. The next `crate sync pair`
  reads only those left out. A stop while looking for new playlists to pair
  gates the pairs planned the same way and says new playlists were not all
  looked for. If the pairs it planned have nothing to write, the run stops on
  the ceiling or the hour as before, saying what was left. A stop before any
  pair is read whole stops as before.
- After a removal on Tidal it cannot read back, it names the playlist: look
  at it in the Tidal app before running anything again.
- Tidal's order is kept in rekordbox's order only for pairs under GIG READY;
  set `outbound.pair_order_every_pair = true` to keep every pair's. Other
  pairs still sync their tracks both ways and keep rekordbox's order: the
  first sync leaves the rekordbox playlist in the order it stands in, each
  track only Tidal holds going in after the track it follows on Tidal, and a
  reorder you make in rekordbox later stays there until you reorder that
  playlist on Tidal. A Tidal reorder after the first sync is taken into
  rekordbox, and it brings Tidal's whole order, not only the tracks you
  moved. A rekordbox playlist paired while empty takes Tidal's order.
- The order you made last leads, on whichever side, also after a sync you answered `skip` on one
  side of: each side is held against the order that sync left it in, not the one from before it.
  Where neither side was reordered since, the order still owed to the skipped side is written there,
  and where both were, Tidal's leads. The same holds after a sync that stopped, whether or not it
  wrote rekordbox or had an order to send (R-3038, R-3044). Where that sync wrote rekordbox, Tidal
  put by hand in the order it still owed Tidal is no reorder of yours. It does not hold after a sync
  stopped among the moves it sent to Tidal, whose own rules are below, until a later one that skipped
  a side finished them (R-3041). Tidal puts an added track last, so one that sync was adding, found
  there before a track the playlist already held, was moved by you and Tidal's order leads, where
  that sync sent no move, though it never heard whether the add landed (R-3076). The order owed is
  sent instead where you moved it only past tracks a sync has added since the last one that wrote
  both sides, where Tidal dates the add more than ten minutes before that sync stopped or no later
  than the last one that wrote both sides, where the playlist is known to have stood in that order
  before, which Tidal can serve again, where you have taken the track out of rekordbox since, or on
  a pair no sync has finished yet.
  A sync that skipped rekordbox and only added a track to Tidal may have been answered with an older
  list, so for six hours after it the order Tidal stood in before, that track last, is not read as
  yours: an order made in rekordbox stands (R-3126), and is sent to Tidal once two readings at least
  5 minutes apart agree on Tidal's, the pair left out until they do. Past those hours, or once a
  sync has read Tidal with that track in any other order, it is yours and leads if you put it back.
- A track Tidal did not name or list at the sync you answered `skip` on, or at one that stopped,
  does not change which order leads until Tidal names it again, and a track you moved it past. If
  you had moved it on Tidal by then and have not put it back, Tidal's order leads then, over one
  made in rekordbox since too, as where both sides were reordered. A track you only moved others
  past is not read as moved. Where more than one move could explain where it stands, the fewest are
  assumed, so a move beside another can be read as that other alone, a track not listed most of all,
  whose place was never seen (R-3042). The same holds where a sync stopped with its order still
  owed, whether or not one you answered `skip` on came before it: that order is finished, the track
  you moved kept behind the one it follows on Tidal, and rekordbox takes it. Once that stopped sync
  had sent moves to Tidal, a track you move again there no longer leads, since the order it finishes
  would not put it where you did (R-3049). Where no later sync finished with a side skipped, the
  order made last in rekordbox still leads where you put rekordbox in the order Tidal stands in,
  or stood in before that sync wrote there, or where you have since taken out of rekordbox the
  track you moved, or every one it passed, that it held at the last sync that wrote both sides
  (R-3104). The same holds where you answered `skip` on a later sync that was finishing that order
  (R-3148), except where you have moved or added a track on Tidal since the stopped one: only the
  order Tidal stands in now counts then, in every track both sides hold. With no sync you answered
  `skip` on before the stopped ones, all this holds however
  many stopped in a row, rekordbox put in the order any of them found Tidal in or left it in among
  it, and the order the last of them owed is the one finished; but a track you move, or move again,
  after one of them had sent moves to Tidal does not lead (R-3102), nor one that a sync you
  answered `skip` on came next for before Tidal named it, where the stopped one's moves had put it
  back among the others as it was. Nor is a track read as moved
  that a stopped sync's own moves carried while Tidal did not name it, where it stands as those
  moves leave it (R-3060), also where you moved other tracks on Tidal since and never it (R-3074);
  anywhere else it is judged as said here. Where the tracks Tidal names do stand as those moves
  left them and it does not, you moved it, and Tidal's order leads though it stands where the
  older order could have it, as long as the sync you answered `skip` on had no order to send
  Tidal, Tidal still lists it there at the next, and the last sync that wrote both sides is over
  six hours old. Sooner, Tidal may be serving an order from before that sync, which looks the
  same, so nothing is read from it. An order you made on Tidal and undid since that sync, which
  Tidal still serves, can be taken as yours (R-3096).
  Once the sync that finishes the stopped order has sent the rest of it and seen it land, the order you
  make in rekordbox since leads when Tidal names the track, over a move of it on Tidal that order put
  back or was made around (R-3137). Where that sync did not see every move land, stopped or left
  pending, and the next finds them landed, the stopped order can still lead.
- An order is sent in one go, then read once, about 30 seconds later or
  after the other pairs are written. Not served yet, the pair is pending: the
  run ends ok and names it, every track is on Tidal and rekordbox is
  untouched. The next `sync pair` finishes it when Tidal shows the new order,
  and otherwise leaves the pair out until two readings at least 5 minutes
  apart agree. Where a stopped sync's moves are not all known to have landed and Tidal
  stood in that new order before them, under six hours before for one from before the last
  whole sync, a list showing it may be an old one, so for six hours after the last move it waits
  for those two readings as well (R-3085). It waits too for a list that lacks a track put on Tidal since Tidal
  stood in the rest of that order without it, which may be from before that track was added (R-3143). So
  taking such a track off Tidal yourself after the stop is read one sync later than it would be. An order you make on Tidal after a sync read that new
  order there still leads, at the third sync that reads it, but for one the stopped moves passed through,
  which holds the pair until you move the playlist off it or release the pair, for a move of a track
  Tidal gives no title, and for one of a track a second stopped sync added, either of which the finish may
  undo (R-3143). Nothing is moved again meanwhile, and a continue of a stopped
  run only reads the order. A stopped order records how many moves Tidal
  accepted before it stopped; once two readings agree on an order at or past
  those moves, the rest is sent from that reading, and only while Tidal
  still serves that order when the rest is sent, also when the same sync
  adds or takes off tracks; served older, nothing is moved, the pair is left
  pending and the next sync tries again. A reading from before
  them, or at a move whose landing is not known, leaves the pair out however
  long it agrees, until Tidal shows the moves, you move the playlist by hand
  in the Tidal app, or you release the pair. A run whose plan cannot be kept
  sends no order.
- An order stopped before any move was sent, refused by Tidal, parked on a
  cooldown or stopped by a rejected session, is finished by
  `crate --run RUN sync pair` only while the Tidal playlist still stands in
  the order the plan read, with that sync's own additions after it. A
  reorder you made on Tidal since stops the continue as moved, nothing
  written; a fresh `sync pair` then takes your order.
- A fresh `sync pair` after a write that stopped part way through putting a
  Tidal playlist in order finishes that order, from the side that led it,
  rather than reading its half done order as your edit. The gate names the
  run it finishes. A Tidal order that no part of those moves leaves is read
  as Tidal's half done state rather than your edit too: rekordbox's order
  stands and, under GIG READY, the rest of the order is sent to Tidal from
  that reading; the gate says so, and the first sync you approve puts the
  Tidal playlist in rekordbox's order. Where the stopped write is known to
  have sent none of its moves (a write by this version that stopped before
  its first move), any order but the one it began from is yours and leads
  at once, even one its first moves would have left. Once a later sync, stopped too or one side of it skipped, has
  taken another order than the stopped one's, the stopped one's is over, and each side is held
  against what that later sync left. So is one whose moves were sent, once a later sync that skipped
  a side finished them and read Tidal in that order: another order there is then yours, once two
  readings at least 5 minutes apart agree on it, the pair left out until they do. One Tidal
  is known to have stood in since the last whole sync, or on the way between two of those, waits
  longer, since Tidal can serve that again: for six hours after the sync that finished the moves it
  is not read as yours, and the order that sync left stands, or the one you put rekordbox in since.
  Nor, where the sync that finished the moves or one after it added a track to Tidal, is the
  order Tidal stood in before, that track last (R-3086), or, where that sync moved tracks too, as those
  moves leave that order (R-3123), since the list Tidal answered with may have been an
  older one: the order you made in rekordbox stands, however long since. Nor, after a second stop, is the half
  done order its moves left Tidal in, that track last, where the sync that added it skipped rekordbox,
  however many that skipped Tidal were served an older list before it (R-3124). It is yours if one of
  those kept an order it read six hours or more after that stop's last move, or the order its moves end
  in where Tidal is not known to have stood in it before. Once a sync that skipped no side, or
  rekordbox alone, has read Tidal with that track in any other order, that order before is yours too
  if you put it back. So it is once one more than six hours after a sync last moved a track on Tidal
  has read Tidal in any other order, that track taken off again or not.
  Past six hours it is yours too, once two readings from after them agree (R-3061). The six hours
  start again at a later sync that moves tracks on Tidal or takes another order from it. Where every
  move of the stop had landed, so the sync that finished them moved nothing on Tidal itself, or where
  one since found Tidal in another order, they count from the first sync, a side of it skipped or itself stopped, that
  reads Tidal in the order kept six hours or more after the last move any sync sent (R-3084), and
  before such a sync it is not yours. It
  is not yours however long you wait where Tidal reads as from before the moves the stop sent, the
  pair left out as above, or where Tidal serves the playlist short of a track. Until such a sync, a move you make on Tidal leads only
  when syncs that wrote nothing to the pair (its Tidal side skipped, or the
  pair left out pending) have read the stopped playlist off those moves'
  path in one order at least 5 minutes apart: a later sync that reads
  another order leaves the pair out, nothing written, until a reading 5
  minutes later agrees, and then takes your order. For a pending order each
  of those readings first waits for two readings to agree as well, so it
  takes longer. A sync in between that reads the earlier order again
  finishes the stopped order and puts the move back, and so does any move
  made before those readings, since it cannot be told from the half done
  order or from Tidal still serving an older one. A reorder in rekordbox
  since leads. It remembers that stop however long you wait
  before the next sync, until a sync finishes the pair, and also when the
  pair's rekordbox playlist was deleted and you pair the Tidal playlist again
  with `crate sync pair ACCOUNT_ID --rekordbox PLAYLIST_ID`: that first
  sync finishes the stopped order rather than putting its half done order
  into the new rekordbox playlist.
- A track Tidal lists with no title or no artist cannot be read, and the pair
  still syncs: the track is never added to rekordbox nor read as taken off,
  and the gate names it. Where Tidal's order leads, a pair's first
  sync among them, the row of it goes in rekordbox where Tidal lists it, so once
  it reads the place you gave it on Tidal stands. Its row is the one a past sync
  linked to it, or the one carrying the ISRC Tidal lists it with. On a pair's
  first sync, for a row no past sync linked, and for a release Tidal swapped in
  for the row's own, it is placed only where no other row of the playlist and no
  other track Tidal lists carries that ISRC. A sync that finishes the order of a
  stop that skipped rekordbox puts it where that order has it, if a past sync linked
  the row and Tidal's order led that stop too. A sync that finishes the order of a stop that
  had written rekordbox leaves each row where that stop put it, except that one a past
  sync linked, whose track was surely moved on Tidal since, goes where you moved it,
  whichever order led that stop (R-3121). One that only changed sides with one other
  track that reads is not surely moved, since either may be the one you moved, and a
  track that stop itself added there does not count. Nor is it followed after a sync
  since that finished the stop by an order you made in rekordbox, or that skipped
  rekordbox where rekordbox's order led the stop. At the finish of any other stop, or
  of a pair's first sync, it is not placed. Where you moved a track that reads on Tidal
  since a stop that skipped rekordbox with Tidal's order leading, nothing of the
  stopped order is finished, and a row past syncs linked goes where Tidal lists it
  now (R-3082). A place rekordbox gave it that Tidal still lacked at the
  stop is kept, unless the stop was itself taking Tidal's place for it, or you moved
  it on Tidal since past more than another one's move explains. After a stop that had sent moves, only one you so moved since the syncs
  that read the playlist settled goes there, since a half done move may be what put
  any other where it stands. Nor is it placed where Tidal
  served the playlist short, where, of
  several releases of the row, the one Tidal listed first has gone since the last
  sync or that stop, where a track Tidal had withdrawn, or a new release of it, is back at the
  end of the playlist and nothing else moved there, which cannot be told from one you
  put there (a track you added beside it is no move), where no past sync linked the row and one
  the last sync held is gone from the rekordbox playlist, or for a pair whose Tidal
  order `sync pair` never writes:
  there the row keeps rekordbox's place, by the rule below. A withdrawn track back
  last keeps its row's place once it reads too, and
  Tidal takes that place, as long as you have moved nothing on either side since and no
  sync stopped part way (R-3099), but for a row a sync that skipped
  rekordbox added and put before another such track: the returned one's goes behind it.
  After a sync that skipped a side it does so where that
  sync was the first to miss the track (R-3151), or saw it back with no title. There the
  row goes where Tidal lists the track, unless rekordbox's order leads, where anything
  moved on either side since the last sync that wrote both, whichever sync took the move
  across; where a track beside it, off Tidal then too, is back since and you may have
  taken it off; or where Tidal could not say then whether it still offers one that was gone.
  Where a sync stopped part way
  after one that skipped a side, the row keeps its place too. Once you have since moved a
  track on Tidal, or one was off the playlist at a sync since and is back, by you or by
  Tidal, the row may go where Tidal lists it instead (R-3150).
  Where rekordbox's
  order leads, rekordbox keeps its own place for it and Tidal takes that once it
  reads, unless a sync before then finds only such tracks moved on Tidal: Tidal's
  order then leads. Moving one on Tidal counts as reordering the Tidal playlist, so
  where you reordered rekordbox since the last sync too, Tidal's order leads, as it
  does for any track. Not one whose row a past sync has not linked or that is no
  longer in the rekordbox playlist, and not in the cases above where the row keeps
  rekordbox's place. So it does after a sync that skipped a side, or stopped
  with none of its moves sent, with rekordbox's order still to send, if you moved the
  track since that sync. Not where it stands as Tidal is known to have had it since
  the last whole sync, since that list may be an old one served again; nor, for six
  hours after that sync, where a track it asked Tidal for before it stopped is not
  listed with a date from about then, or one that had gone from Tidal by then, or that
  it had still to take off when it stopped, is listed. An old list from before the
  last whole sync, or one no sync read, is not always known for one, nor after a stop
  that followed a sync that skipped a side, so look at the order the gate shows
  (R-3110). After a sync that
  skipped a side where such a move had Tidal's order lead, an order you make on
  either side leads as it does for any track, once the moved one reads too, but for
  one put back or moved on Tidal after a sync that stopped, where a sync since skipped a
  side, and one put back on Tidal while rekordbox's order was still to send: the other
  order may then lead. After a sync that
  skipped a side, rekordbox's place is kept where rekordbox's order led that sync
  or an earlier one Tidal has not caught up with, unless a sync since saw the
  track moved on Tidal or read it where Tidal's order led, and Tidal's stands
  where Tidal's order led it (R-3053). Rekordbox's place is
  kept so though you have put rekordbox back in the order it had at the last sync
  of both sides. Not where the sync that skipped a side skipped Tidal and so moved
  nothing there, nor where the row is new since that last sync of both, nor where
  it stood apart only from a track new since then, moved on Tidal, or withdrawn
  there and listed again, nor at a sync that takes a later order than a stopped
  sync's (R-3115). A row you put just before it in rekordbox, which the sync that
  skipped a side added to Tidal behind it, last there or moved up
  the list (R-3130), goes before it on Tidal too at the next sync Tidal's order
  leads, whether the track reads by then or not (R-3133), unless you moved it on
  Tidal since, or moved the track there past a row you had put in rekordbox since
  the last whole sync, or, once the track reads, put the row behind that track in
  rekordbox or Tidal served a sync since the list without that row: it then goes
  where Tidal has it. Of two that changed places on Tidal either may be the one you
  moved, so both stay there. Where a sync since was served the playlist short,
  or a sync that skipped a side found such a track moved on Tidal, only a row
  still last there goes before it, whatever was moved. A row you put
  beside that one, added by a sync that stopped before its first move on Tidal,
  goes before it the same way (R-3132). A sync that skips no side
  puts such a row before it on Tidal as it adds it, whichever side's order
  leads, so moving the row on Tidal later moves that row alone (R-3131), except
  on a pair whose Tidal order is never written, and for a row added by a sync
  that finishes a stopped order, which goes last there. A place rekordbox
  still had for it at the last sync of both sides stands too where the track
  reads at a sync after one that skipped a side, and Tidal takes it, as long as
  you have moved nothing on Tidal since that sync of both that a sync has read,
  put back or not, and no sync of the pair stopped since (R-3114). A sync that
  takes a later order than a stopped sync's, where the stop came before its
  first move on Tidal, counts the same: after a stop rekordbox's order led it
  places the row itself (R-3118), and where it skips a side the next sync does
  (R-3079). So does one that finishes the stopped order with a side skipped, or
  stops again before a move while finishing it (R-3117). At each of those, where
  the stop was itself taking Tidal's place for the track to rekordbox, Tidal's
  stands (R-3120). A sync counts the same too that skips a
  side after a stop that had sent moves, with nothing left to finish, where none of
  them can be why such a track stands where Tidal lists it, and the next sync places
  the row: each track they took it past is back on its old side of it, or the fewest
  moves that explain the order since have it moved itself (R-3116). A sync by a
  version before these, one that finishes the order of a stop that had sent moves
  where none since that stop has said it, one
  after a stop whose moves may have put any such track where it stands or that Tidal
  served without a track those moves knew, and any after either until a whole sync,
  and a whole sync straight after a stop
  that had sent moves, or that Tidal's order led and that does not place the row
  itself, do not say which led, so there
  rekordbox's place is kept wherever the two sides differ. A place rekordbox still had
  for it at the last sync of both sides stands though you replace the row with
  another of the same recording before the track reads, whether the old one is
  still in your collection or not, unless the row had several releases or
  another row of the playlist or track Tidal lists carries its ISRC. Under the same limits,
  and where Tidal lists its track with an ISRC, a row put in for one still in your
  collection stays where you then move it in rekordbox, whether its track reads or not
  (R-3113). Not at a sync after one that wrote rekordbox and could not record both sides,
  as one that stopped, was served a short list or skipped Tidal in a pair whose Tidal order
  is never written, nor after one that left a track it could not read in another place on
  each side, nor at the first sync of a pair by this version: there Tidal's order stands
  as before, and the next move of the row is kept. Taken out of rekordbox, such a row takes
  its track off Tidal too, and with the track taken off Tidal the row leaves the rekordbox playlist, as
  for a row never replaced: the one you replaced does not come back (R-3195). So it is for a file put in once
  its track had left both playlists, which that sync puts back on Tidal: take either off again and both stay off,
  each time (R-3409). Nothing comes off
  the other side where which row was the track's is not certain, and mostly what you took off comes
  back there: the row was put in before the pair's first sync by this version, or before the rekordbox
  database was replaced by an older one, another row of
  the recording was in the playlist beside it at the last sync of both sides or a later one, whatever
  its file says now, the track has several releases, the row you replaced is in the playlist again, another
  row there now or at the last sync of both sides carries its ISRC, or had no track of its own at
  that sync and has an ISRC that cannot be read, its file missing, the row no longer in your collection
  or, for one put in since, no ISRC in it,
  Tidal lists the track with no ISRC or another than the row's, Tidal's list was served short, a
  stopped sync is still to be finished, or a sync since the last one of both sides found the track off
  Tidal and could not say that you took it off: Tidal served a short list or no longer offered the
  track, or did not say, or the row could not be matched. Nor, with the track taken off Tidal, where
  the row you replaced has no ISRC or another, or the catalogue names several releases for the row put
  in or no longer this one. Under the limits on its order above, a row put in for one that was itself put in
  stays where you put it in rekordbox, and so does the first where you
  put it back (R-3196). The last sync that recorded both sides had to have the one it replaces, which
  carries its track's ISRC still while it is in your collection, and one by this version had to see the
  first in the playlist. Where either of the two has left your collection, that last sync had to be by
  this version, and to have been certain which track the one replaced was (R-3320). With that one gone, a
  row standing behind every row of that sync, but for a track you or a sync took off and added back since, goes where Tidal lists its track instead, since rekordbox
  puts a file imported again there. Not in a
  pair whose Tidal order is never written while any track of it cannot be read, nor the first put back
  there, or a row put in with the first gone, where a sync that skipped a side saw it before, nor in any pair where such a sync saw a third
  row of the recording. Where Tidal's order
  leads and such a track keeps rekordbox's place, it goes in Tidal's order where every other track
  stands on the side of it rekordbox has it on, whether or not another such track
  follows Tidal. A track you added on Tidal ahead of it stays ahead of it, unless
  that would put it on another side of a track both sides hold. Where you added that track
  in rekordbox too, behind it and since the last sync, skipped or stopped ones included,
  Tidal's side is taken, and so it is for every track on a pair's first sync, but not for
  a pair whose Tidal order is never written. Where
  Tidal's order has no such place, two tracks it stood between having changed sides,
  it stays behind the nearest one before it in rekordbox that stays, and unless
  that is where Tidal lists it, the gate and the sync's warning name it, since once
  it reads Tidal may take that place too (R-3080, R-3106). Where Tidal served the
  playlist short, each track it did not list keeps rekordbox's side of such a track, and is
  not named. While a stopped order is
  being finished the same holds in that order, by rekordbox's side of every track, but only
  beside another such track that the stopped order places (R-3107). With none, it stays behind
  that nearest one, and nothing names it. Moving one on Tidal while a plan
  that places it, or leaves it because it was back last, waits at its gate stops the
  write as moved. So does moving one while a plan that rekordbox's order leads waits
  there, where Tidal's order would lead a plan made after the move: nothing more is written,
  and `crate sync pair` run again as a new run shows the plan that takes it. While
  Tidal is still owed rekordbox's order, as once that run has written rekordbox, only a
  move the next sync would take over that order stops it (R-3110), so not one back to
  where Tidal is known to have had the track. Nor does Tidal found serving an older order,
  asked for six hours after the pair's last sync. Otherwise an older order Tidal serves in
  every read cannot be told from a move, so it stops the write too (R-3111). An order written on
  Tidal keeps it behind the track it follows there, except that a sync finishing a stopped order puts it
  where that order was taking it, not where the stopped move left it, that it goes behind
  a row this sync or an earlier one added after it, as above, and that where the row just before it is
  one a sync added and you have since moved it in rekordbox, it stays behind the one ahead of
  them both (R-3131). A row that always stood there takes it along. Moving
  only such tracks on Tidal after a stop is not read as reordering the
  playlist: the sync still finishes the stopped order, so rekordbox keeps
  your order, and each track you moved stays where you put it on Tidal, its row
  in rekordbox following if the stop skipped rekordbox and Tidal's order led
  and rekordbox had not given another such track a place Tidal still lacks, or
  if the stop had written rekordbox and the track was surely moved, as said above for
  a track with no title, while one you did not move goes there where the stopped order was taking it.
- Tidal can serve a playlist's old order or tracks to a paged read for
  minutes after a change, while the plain read is current. Where it plans an
  order or checks a write, `sync pair` reads both and takes the plain read
  when it holds every track. If the two disagree and it does not, the pair is
  left out of the run, or the write stops as moved if that starts after the
  plan; sync again a few minutes later. A playlist longer than the plain
  read's first page is read on past it, and is left out the same way when
  that longer read cannot be taken whole while the paged read holds every
  track. The answer's
  `read_backs` say how many readings each write took and how long it waited.
- Tidal can also add a track without naming it in its answer, and then serve
  the playlist from before the add, so whether the track went on is not known.
  `sync pair` counts only the tracks Tidal named, sends no new order, leaves the
  pair pending with nothing recorded as synced for it, and names it
  (`sync-pair-add-unconfirmed`). Run `crate sync pair` again a few minutes
  later: it adds only what is not there and sends the order still owed. If Tidal
  then serves the list from before that write, that new sync leaves the pair out
  rather than write it again. Where the playlist cannot be read back at all, the connection
  lost or the call ceiling met, the pair keeps the same and the whole run stops
  there, saying what failed and how many tracks are not known. Where one
  request of a write fails after an earlier one landed, a removal or part of a long
  add, the run stops the same way, saying that request's failure, and the pair keeps
  what landed (R-2996). Where its first add request fails with nothing known to have
  landed, nothing is said to have, and an order you made in rekordbox with it is kept: once
  Tidal serves the playlist as it stands, the next sync sends that order, whether or not
  the add landed (R-3011). Where Tidal did not answer that request with a refusal, its tracks may be
  on the playlist though a later sync asks for one again and Tidal neither names nor lists it,
  so for six hours after the last such failure the pair is left pending as above, its order
  still owed (R-3021). So is one Tidal answered without naming, where the list read back after
  it was from before the add or could not be read, or the request failed once and was answered when
  sent again (R-3029), for six hours after the first such add since the pair last synced, which a
  later one does not start again; but a list that shows another track the latest such request asked for,
  or one a later sync has just added, is from after it and settles the track at once. A track Tidal really will not add is read as refused by the first sync
  after that. The order is kept too where that sync was itself finishing an
  earlier stopped one, stopped among its moves or with rekordbox written where this one
  skipped it: a row put among the others between the two keeps its place, unless you moved
  it past one of them on Tidal since, and a track the first brought into rekordbox, taken off since, stays
  off (R-3020). So does that track where this sync, rekordbox skipped, landed part of its write or came to
  its order before it stopped, and a track this one took off Tidal that you put back there is kept
  (R-3025). A track a stopped sync read on Tidal and left on both sides, taken off both since and put back on
  Tidal, is kept as well, since Tidal dates it later than that sync read it (R-3037). So is one that sync
  added to Tidal itself, where it had read the playlist back after adding it, as it does before it puts
  the playlist in order (R-3045). So is one it stopped too soon to
  read back, or one a later sync asked Tidal for, where Tidal had dated it by the last whole sync and dates it now more
  than a minute after that add, by the date Tidal's answer gave it (R-3059). With no such date to go by, or where Tidal gives
  no later one, it is taken off there, as one taken off in rekordbox alone is; added once more after that, it stays. A track whose own add is the one not known to have landed, taken off in
  rekordbox before the next sync, stays off: that sync takes it off Tidal where the add
  did land (R-3026). It goes only where Tidal dates it no later than that write. With a
  later date, or none, you may have added it there since, so it is kept on both sides, unless
  an earlier stopped sync had left it on both, or the last whole sync had and Tidal gives it no date, gave it
  none then, or dates it within ten minutes of that write asking (R-3046), and
  taking it off once more after that sync holds. Where Tidal does not list it, the list may
  be from before that write, so for six hours after it the pair is left pending with nothing
  recorded as synced, and named as above. That holds only while the pair is otherwise as its
  last sync left it: with any other change to write or to record, on either side, the pair is
  synced as usual and keeps beside what it recorded that the track may still be on Tidal (R-3040).
  Either way the sync after takes the track off Tidal once it is listed, or, where the first sync past
  those six hours still does not list it, takes it as not there (R-3035). One you add on Tidal
  yourself since is not moved to where that write wanted it. It is kept too where the pair had never
  synced whole, since a first sync only adds. Taken off on Tidal instead, it comes
  back, since nothing tells that from an add that did not land. Continuing that run,
  or one the call ceiling stopped among its order's moves, holds the list Tidal
  serves to what the stopped write left there, or a later sync if one finished the
  pair, for six hours after it (R-2995): one from before that write is asked about once more, and the
  continue stops with nothing more written and names itself to run again a few
  minutes later. Where only the first track differs, no second read tells an old
  list from a change of your own, so it stops too and names a new `crate sync pair`,
  which waits as below.
- Tidal can also keep declaring an old, lower track count for an hour or more
  after a sync takes tracks off a playlist and puts others on. `sync pair`
  asks for the count again on up to four readings. If it stays low, the order
  is still sent when all four readings show the same order and hold exactly
  the tracks this run's own writes left there; otherwise only that pair stops,
  saying the track count is stale, and the `crate --run RUN sync pair` it
  names tries the order again a few minutes later without repeating what
  already landed. Nothing is ever taken off a playlist while its count is
  stale.
- The reverse happens too: the count is right and Tidal serves only the tracks
  from before a recent change. When a playlist lists short of its count,
  `sync pair` asks Tidal again from where the listing ended, and past 100 tracks
  from inside each full page. Tracks it had not listed, or listed in another
  place, mean the read is stale: that pair is left out with nothing written or
  recorded, every other pair still syncs, and the message names the command
  that tries it again a few minutes later (`crate sync pair PLAYLIST_ID` for a
  pair already kept). A list from before a change that added as many tracks as it
  took off is as long as the count, so for six hours after a pair's sync a list
  that is not the one its last write left is asked about once more, and one that turns
  out old is left out the same way, saying the pair `was synced lately and served`
  other tracks (R-2942). A pair that lacks a track a sync put on Tidal is asked about
  so however long ago that was, and past six hours the message says how many hours ago
  its last sync on record was instead (R-3140), which a sync that skipped a side and
  changed nothing on Tidal is not. One short of its count is asked about the same way, and is
  left out saying how many it declares and served (R-3007). A change of your own on Tidal still syncs, though it can
  wait while Tidal serves the list two ways. Where only the first track differs
  from what that sync left, no second read tells an old list from a change made on
  Tidal, so the pair waits either way (R-2964): the message says it `served
  another first track`, and names the command that tries it again. An old list
  passes once Tidal serves the new one, minutes later or as long as two hours; if
  you swapped the first track on Tidal yourself, or Tidal
  relinked it to a new release, it syncs once six hours have passed since the
  pair's last sync. An order still owed stays owed until then. If the read
  turns stale after the plan, the write stops with nothing more written. Nothing new served by any of these means Tidal
  withholds the missing tracks, which `sync pair` says, removing and reordering
  nothing on that playlist. One new track put at the very front can still read
  as withheld: if you just added it, answer `skip` and run it again later.

### Publish a playlist

```bash
crate export playlist PLAYLIST_KEY --export /path/to/collection-export.xml
crate export prune PLAYLIST_KEY --export /path/to/collection-export.xml
```

Give the playlist's stable id, never its title. `export playlist` is add only,
behind `export.playlist.confirm`, and updates the playlist it made before
(`--new-playlist` forces a new one); read the unmatched tracks it reports.
It adds the tracks a hundred to a request, each still settled as its own
item, and a run stopped part way is resumed without adding a track twice.
A stop asked for while a hundred is being matched writes none of it; one
asked for during its add lets the add finish, and either way that hundred
is settled again when the job is resumed.
Every verb that adds to an account playlist says a track was refused only when
nothing shows that the playlist read back after the add is from before it. Where
something does, the tracks Tidal's answer named still count as added, and the rest are said as
not known (`unconfirmed`), recorded as neither added nor refused: an export
fails those items and names `crate job resume`, and any other verb settles them
when it is run again. Where the playlist could not be read back at all, the
tracks named are recorded the same, and the verb stops on what failed, saying how
many are not known; running it again adds only what is not there.
`export prune` takes off the remote playlist what the library playlist no
longer holds.

### Favourites

```bash
crate sync favorites --export /path/to/collection-export.xml
crate favorites backfill [--rehearse] [--if-required]
crate favorites add ROW_ID [--date YYYY-MM-DD] [--rehearse] [--if-required]
crate favorites add --rows FILE [--date YYYY-MM-DD] [--rehearse] [--if-required]
crate favorites refresh [--rehearse] [--if-required]
crate favorites split [--rehearse]
crate favorites order [--rehearse]
```

| Verb | Does |
|---|---|
| `sync favorites` | Hearts the library's favourites on the account. Add only; writes nothing locally. |
| `intake playlist favorites` | Queues hearts the library does not own for acquisition. |
| `favorites backfill` | Puts every owned heart into All Favorites and its month playlist, coloured Pink when uncoloured. Removes nothing. On the rehearsal rule (U1193), below the table. |
| `favorites add` | Makes the row named by id, or the rows listed one per line in `--rows FILE`, favourites as a landed heart is: All Favorites, the month of `--date` (today in UTC when absent), Pink when uncoloured, and the genre folder's Favorites. Removes nothing. A row already in all of them, coloured, plans nothing and opens no gate; an id naming no live track refuses before the gate, and so does a routing tree not cut over, or not converged when the genre half would run. The genre half also adds what other favourites are owed, counted on the gate. On the rehearsal rule (U1094), below the table. |
| `favorites refresh` | Makes each genre folder's Favorites playlist mirror All Favorites, adding what it lacks and taking out what is no favourite. On the rehearsal rule (U1193), below the table. |
| `favorites split` | Splits quarter playlists into month playlists and retires the emptied quarters. Always rehearsed first. |
| `favorites order` | Orders the folder: All Favorites, months newest first, `Undated`, then the rest as they were. Positions only. Always rehearsed first. |

`favorites add` is on the rehearsal rule (U1094). Each membership in All
Favorites, its month or a genre Favorites, and a genre Favorites playlist
made, is an add; Pink put on a row that existed, a favourite colour moved by
whose favourite it is, a month made beside All Favorites and the months there,
each held membership a commit moves as it closes a playlist's gaps, and a
genre half that cannot be planned before the placement fills an empty All
Favorites, are changes. So adding rows that already carry a favourite colour
into a month already made goes straight to the gate, read `skipped`, while a
plan that colours a row Pink or makes a month is refused `rehearsal-required`
until `crate favorites add` with the same rows, date and `--rehearse` writes
both halves on a copy and records the plan's digest, with the gaps its commits
would close (`--if-required` rehearses only when the rule requires it). The
gate shows `plan writes`, `rehearsal requirement` and `rehearsal_verdict`; the
placement and the genre half are each written on a handle marked adds only
when the plan is, so a commit that would change a row already there is refused
`adds-only-violated` and rolled back (the genre half's refusal is said as
`favorites-add-genre-skipped`, the placement standing). An apply over an equal
rehearsal, read back whole, records the verb proven.

`favorites refresh`, `backfill`, `split` and `order` are on the same rule
(U1193): each gate shows `plan writes`, `rehearsal requirement` and
`rehearsal_verdict`, and an apply the rule wants rehearsed is refused
`rehearsal-required`, whoever answers, until the verb's own `--rehearse` wrote
the plan on a copy, nothing in your library written. For `refresh`, each
membership taken out is a change, as is each held one moved when a playlist it
adds to is closed up; each one added, and a Favorites playlist made, is an add.
So a refresh that takes anything out is always rehearsed, and one that only
adds goes straight to its gate, read `skipped`, once the verb is proven.
`backfill` counts what a landing counts of the hearts you own: a membership is
an add, and a colour put on a row, a colour moved, a month made among the
months, and a held membership moved are changes. For both, `--if-required`
rehearses only when the rule asks. `split` and `order` change playlists that
exist in every item, so they are always rehearsed. A rehearsal counts only for
the plan it wrote: move a playlist or a track in one of the playlists the plan
writes to, or let an apply stop half way, and the gate reads `none` until you
rehearse again. A plan with nothing to write rehearses nothing.

A landing that places a heart colours it Pink in the same write. A favourite
says whose it is by its colour (U1066): Pink is a general favourite (from the
account, made before people were, or favourited by both Phil and Lisa), Blue is
Phil's and Purple is Lisa's. A row you paint Blue or Purple by hand is that
person's favourite: `crate sync favorites` reads all three colours as a
favourite, and the next pass places it like any other. Only `crate swipe
apply` moves a colour, and only among the three, by whose phone favourited it
(below). Any other colour you set by hand is never overwritten. Nothing un-colours, and nothing un-hearts
but `crate swipe unheart`, for a favourite a dislike took out of the
collection (below).

### Answers from a phone

The swipe app (idea #1148) is being built. Its first piece is where the
answers land: with the `swipe` module on, a batch of answers a phone gave is
recorded, and listed by where each stands, and a phone is dealt its next
tracks. Recording an answer changes nothing in rekordbox; only `crate swipe
apply`, behind its gate, acts on a dislike, a favorite, a genre or an energy
band chosen, or a like when `swipe.like` says `playlist`. The module is on in the `full`
profile, or set `modules.swipe = true` in the configuration.

```bash
crate swipe record batch.json
crate swipe verdicts --state waiting
crate swipe plan
crate swipe apply
crate swipe unlist
crate swipe unheart
```

- **What a batch holds.** A JSON file, `{"version": 1, "answers": [...]}`,
  each answer naming its `phone`, an `id` the phone made, the row it was shown
  (`content_id`, `artist`, `title`, `location`), its `kind` and the
  `phone_time` with its offset. Kinds are `like`, `dislike`, `skip`,
  `favorite`, `undo`, `vocals` with a `value` of `yes` or `no`, `genre`
  with `verified` or a genre the active taxonomy declares, and `energy` with
  `low`, `medium` or `high`.
- **Whole or not at all.** One malformed answer, an unknown kind, an unknown
  genre or an answer with no phone refuses the whole batch and records
  nothing. An unknown genre is refused with the reason `tag set` gives for
  it. A batch sent twice is recorded once.
- **Which answer stands.** For the four swipes, the latest by the phone's own
  time wins on a row across every phone, a tie going to the one that arrived
  later: a Keep on one phone after another phone's Delete keeps the track, and
  a Delete after a Keep removes it, while a removal already applied is never
  undone by a later Keep. Vocals, genre and energy each keep their own latest.
  Every answer stays in the history. `swipe verdicts` names each answer's
  phone by its paired name (`label`), says beside each waiting one why it waits
  (`waits`), and beside a row's standing swipe the
  swipe it replaced when another phone gave that one (`reverses`), so a cross
  phone reversal shows (U1058).
- **Undo.** Retracts that phone's last swipe on the row made at or before it, while
  it waits, never another phone's; one already applied is not undone, and the reply says so. A batch
  is taken in the phones' time order, and a swipe that arrives after the undo
  its phone made later is recorded as undone.
- **States.** `waiting`, `applied`, `kept` with its reason, or `no effect` with
  its reason. The answers live in `.cratekit/local/swipe/`, a restore
  leaves them as they are, and a fork starts without them.
- **Still the track the phone was shown** (U1230). For every kind of answer a row
  is the track shown when its artist and file location are the ones dealt and
  its title is too, one leading key and tempo head apart: `crate analyze adopt`
  gives a title its head after the phone was dealt it, so a head added, changed
  or taken off since is the same track. Any other difference is not: a word of
  the title, its case, a key or a tempo alone, a head at the end, a lossy
  marker, another artist, a moved file. A dislike of such a row removes nothing.
- **Which answers are counted as waiting** (U1230). Sift's status and Stats,
  `crate status` and the menu bar app read one count, of the answers a pass
  would write something for. Left out are an answer a later one replaced, a
  genre only confirmed, and one the last plan that read it left, kept or found
  of no effect, such as one on a row that is no longer the track shown. Each
  stays `waiting`, and `crate swipe verdicts` and the phone's History say why.
  What a plan said holds only while what its reason rests on does, and an
  answer is counted again, until a plan reads it, once that changes: a dislike
  kept by a playlist of yours rests on the rekordbox database, the keep folders
  and what a dislike may do, a genre or an energy answer left for its file on
  that file, one the taxonomy cannot place on the taxonomy too, and a Vocals
  answer over a `vox` taken off by hand on the database (R-3366). One that is
  finished, or whose row is no longer the track shown, rests on none of them
  and stays out until a new answer or an undo reaches its row or a plan of its
  kind finds otherwise: a phone's sync plans the swipes, and a review, an
  Approve or Sift's Stats every kind. A plan made with the library volume away changes no
  count.
- **What a dislike would do.** `crate swipe plan` answers each row's
  standing dislike, the one the latest rule picks, against a read only copy
  of the database and writes nothing to it: `no effect` when the row is
  already gone, `left` when the row is no longer the track the phone was
  shown, two rows claim its file, or its file resolves to no row of its own
  (a file outside the library, say), `kept` when a playlist of yours holds it
  (each named) or a table rekordbox's removal was never measured on names it
  (a live My Tag does not: it leaves with the track),
  and otherwise `offered` for removal. A playlist of yours is one under a
  keep folder, by `sync removed`'s rule (U1059): every other playlist,
  Cratekit's own and yours alike, keeps nothing, so a track only in
  INSPIRATION, a genre playlist or Disliked is offered, and a keep folder
  missing from the root, or there twice, refuses the plan
  (`keep-folder-unresolved`) with nothing offered. The plan carries a
  digest and the count of memberships a removal would renumber; it refuses,
  `swipe-plan-incomplete`, when the walk of the playlist memberships cannot be
  shown whole. No service is called, and like the other two verbs it makes
  the answers store when there is none.
- **Applying the dislikes.** `crate swipe apply` (U991) takes what `swipe
  plan` offers and, behind the explicit gate `swipe.apply.confirm`, takes each
  offered row out of the collection exactly as `sync removed` does, moves its
  file into its own volume's Trash under every check `delete review` makes,
  and tombstones that version so no sync acquires it again. Nothing is ever
  deleted. Before the gate it asks for the volume and a valid backup
  acknowledgment, refuses while rekordbox or its agent runs, and REHEARSES:
  the removal is applied first to a copy of the database with the library
  state redirected, and unless the plan made there is the live plan, and the
  copy reads back sound, it stops with nothing written. The screen lists every
  offered, kept and left row with its reason; the menu bar app answers only
  over the digest it was shown. When a row leaves or a stopped one finishes,
  it also refuses, before the gate and again before the row leaves, what
  would first stop `delete review`'s own plan:
  an active row whose path cannot be resolved, a volume away, or an
  unreadable store of declines or tombstones.
  On `apply` the plan is made again on the database opened to write, over the
  phones' answers read again, and refuses `decision-stale` if anything moved.
  Then each applied answer reads `applied`, beside a record that its version
  is to come off the account's playlists (read by `crate swipe unlist`, a
  later step of the sync pass), marked a favourite when the row was Pink,
  Blue or Purple or in All Favorites and no favourite the library keeps carries its artist and
  title (a row a stopped pass removed is marked as that pass read it), so
  `crate swipe unheart` takes its heart off too, and each kept or `no effect` answer reads its reason; a `left` one
  stays waiting. A Trash this process cannot write, for any file on disk of
  a row leaving or a row a stopped pass left to finish (even one the deletion
  pass would then leave in place), refuses the whole run, before the gate and
  again before the write, with nothing removed and the fix named
  (`trash-unavailable`, U1036). A file the Trash refuses at the move
  itself stays where it is, is named in the
  report, and `crate delete review` offers it later. A file the deletion pass
  will not call the row's (its size differs, another row points at it, its
  version is ambiguous) also stays, and the report names it and says that
  `delete review` does not offer it while that holds. A pass stopped after its
  removal says so, and the next run shows those rows as `finish` and completes
  them, whatever answer another phone has given the row since, unless the
  dislike itself was undone on the phone: then the run, and every run after,
  names the row and the session whose restore brings it back, and does
  nothing more to it. An undo that lands while a pass runs is told the same
  way. With nothing offered, nothing to finish, no favorite or vocals answer
  to apply, no genre chosen to write, no dislike to mark and nothing for
  Liked or Disliked, it writes nothing, the answers included.
- **What a like and a dislike do** (U1003). Each answer is decided when the
  pass plans, from `swipe.like`, `swipe.dislike` and the cap of the phone that
  sent it, the weaker of the setting and the cap deciding a dislike: with the
  shipped `keep` and `remove` and a phone capped `remove`, nothing differs
  from the above. A dislike that only marks is shown `marked`, removes
  nothing, puts the track in Disliked and reads `kept` with the marked reason;
  with `swipe.like` at `playlist`, a like puts the track in Liked. Each
  playlist mirrors the standing answers: when a row's latest swipe changes,
  it leaves, so a like after a marked dislike moves it from Disliked to
  Liked, and a later skip takes it out of Liked. Cratekit makes each at the
  playlist root the first time it has a track for it and finds it by its row
  ever after, never by name, so either may be renamed; one recorded and gone
  (deleted in rekordbox, or taken back by `crate restore run`), with tracks
  to hold, refuses the pass by name (`swipe-playlist-missing`), and `crate
  swipe apply --remake-missing` makes it again with the tracks the answers
  now give it; two live ones recorded for one role refuse it
  (`swipe-playlist-doubled`). The
  memberships are planned in the same plan and digest, rehearsed, behind the
  same gate, the additions in one commit and the departures in a second.
  Neither playlist protects a track: one in Liked and in no playlist of yours
  is still offered when a later dislike removes.
- **Applying the favorites.** In the same pass, in the same plan and digest
  and behind the same gate (U992), each row's standing favorite is made a
  favourite exactly as `crate favorites add` makes one: All Favorites, the
  playlist of the month the phone swiped it (in UTC, not the day of the
  apply), coloured by whose favourite it is, and, once the pass is done, its
  genre folder's Favorites; so the next `crate sync favorites` offers its
  heart. Its colour (U1066): a phone assigned to Phil makes it Blue, one
  assigned to Lisa Purple; one assigned to nobody makes a general favourite,
  which on its own fills an uncoloured row Pink and moves no colour. A row favourited
  by both, on one pass or two, is Pink again, and stays Pink when either
  favourites it again, since the answers store keeps whose favourite each row
  is (every phone's favourite of the row still waiting is settled with the one
  placed, its person recorded); a Blue or Purple row painted by hand counts as that person's. A row with
  any other colour keeps it and is still placed. It only adds. A favorite whose row is already gone is `no effect`,
  and one whose row is no longer the track the phone was shown is `left` and
  waits. A row's latest swipe decides: a favorite then a later dislike
  removes it and favourites nothing, a dislike then a later favorite
  favourites it and removes nothing. If All Favorites is missing or there
  are two, the whole pass refuses by name before the gate, the removals
  included, so one gate never half applies. The favourites are placed
  before any row is removed, after the vocal tags, and the rehearsal does
  each on its copy; a
  pass stopped between the two finds the favourites already placed on its
  next run and applies their answers. A row already placed still has its
  answer applied. The genre Favorites are added as `favorites add` adds
  them: a skip is said, the placement stands, and `crate favorites refresh`
  adds what is owed. A favorite undone on the phone while the pass runs is
  named, with the session whose restore takes its placement back out.
- **Applying a vocals answer.** A person's Vocals or No vocals outranks the
  model (U999). `crate swipe apply` plans each row's latest waiting vocals
  answer into the same plan, digest and gate: Vocals adds the `vox` My Tag,
  with the gender the model's file tag names, whatever the score; No vocals
  adds none, and takes `vox`, `male vox` and `female vox` off a row that
  already carries them (R-2277), the gate saying `takes off` and naming each.
  The tags are added or taken off first, before the favourites, the genres
  and the removals, through the same guarded commit
  `metadata mytags-vocals` uses, rehearsed on the copy and read back, and the
  answer reads `applied`. A tag taken off is marked removed and its row kept
  (whether rekordbox marks one it takes off the same way is read at the
  first real phone sync), and the guard admits that in the My Tag link
  table alone and for this write alone; a later Vocals answer adds it back.
  The model's score in the file is never written. An
  answer on a row that is gone, leaves on this pass, or is no longer the track
  the phone was shown reads `no effect`, and so does an earlier waiting answer
  a later one replaced. A Vocals answer on a track whose `vox` you took off by
  hand in rekordbox adds nothing and reads `no effect` too, never `applied`
  (R-3366): `crate swipe verdicts` and the phone's History say the tag was taken
  off by hand, and that adding `vox` to the track in rekordbox puts it back. On
  its own such an answer opens no gate, and waits with that reason beside it
  until a pass a person approves writes something and settles it; an unattended
  pass leaves it. From then on `metadata mytags-vocals` reads the hand
  answer before the score, so it never adds `vox` back over a No, and its
  plan marks each decided row with `decided`. Where the row files follows the
  tag through the verbs that already read it, `route resort` among them.
- **Applying the genres chosen.** In the same pass, plan, digest and gate
  (U1000), each row's latest genre answer that chose a genre is written as
  `crate tag set` writes one, the rows grouped by the genre chosen: the
  file's genre tag with its hand mark, so no automatic pass changes it
  afterwards, then the row's genre once the file reads back, and the
  genre folder the row leaves recorded so `crate adopt move` takes it out
  and `crate adopt apply` files it under the new one. A refusal `tag set`
  makes before it writes stands, and stops the pass before any disliked row
  leaves. A file that does not take the write, which `tag set` itself
  refuses over once the rest has landed, leaves its answer waiting here and
  is named, and the pass goes on. A `verified` answer is a record only: it
  writes nothing, never starts a pass of its own, and reads `no effect` once
  a pass runs, and so does an earlier genre answer a later one replaced, the
  later one waiting or applied already (U1230). A genre the active taxonomy no longer declares is `kept` with
  that reason, and so is a file holding several genres. A row the pass takes
  out of the collection gets the removal alone, its genre answer `no
  effect`; a dislike kept by a playlist of yours, or left, does not hold the
  genre back. A file that cannot be read leaves the genre `left` and waiting
  while the rest of the pass goes on; with the library volume itself away,
  every write of the pass still refuses at its session gate. The genres are
  written after the favourites and the vocal tags and before the removals;
  the rehearsal compares them on its copy but writes none there, since the
  first write is the file itself.
- **Applying the energy bands chosen.** In the same pass, plan, digest and
  gate (U1024), each row's latest energy answer moves the track to that band
  as a move made on the account does through `organize`'s mirror edits: the
  file's energy level set to the level nearest its own inside the band, by
  the active taxonomy, with a hand mark beside it (`CratekitEnergyHand`, the
  day it was set), then the row's memberships in its genre folder moved by
  the rule `route resort` files by, so it leaves its old band playlist and
  joins the new one. On a track you marked Peak, Low, Med or High takes the
  mark off in the same save (U1126), so the track leaves its Peak playlist
  for the band chosen; where that band's playlist is not in the tree the
  answer waits and the track stays Peak. A Peak answer (U1126) gives the file
  the Peak mark, as `crate tag peak` does, and files the track in its genre's
  Peak playlist, made if the folder has none, leaving the band it was in; the
  energy level is not changed. It is kept, named, where the file has no
  genre, the genre's folder has no energy split or the taxonomy has no Peak
  band (`crate taxonomy upgrade` adds it), is no effect on a track already
  marked, but for one dragged out of Peak (below), and waits where the Peak
  playlist cannot be reached. The gate names
  a Peak answer apart, "marked Peak by hand", and counts it with the energy
  bands; `crate restore run` of the session puts the memberships and each
  Peak mark back, the energy level and its hand mark staying as written. Nothing
  else is written: not the file's genre, not the
  row's genre, and never a tempo, BPM or grid. A row already in that band
  and marked reads `no effect`; one in the band with no mark is given the mark
  alone. **A track you dragged to another band in rekordbox** goes back to the
  band you answer (R-2415), Peak included, though its file already says that
  band: it leaves and joins what any band answer would, all of it on the gate.
  One already marked by hand that you put anywhere it would leave after you
  answered stays where it is, `no effect`, as does one in no band playlist of
  its genre's folder, one whose band is not in the tree (a Peak playlist is
  made), and any where the tree, or for Low, Med and High the vocal
  calibration, cannot be read; a track with no mark goes to the band you
  answered whenever it was dragged. A genre folder with no energy split, or a
  file with no genre, is
  `kept` with that reason; a file that cannot be read, a row whose genre is
  chosen on the same pass (its band waits for the next), or a routing tree or
  vocal calibration that cannot be read leaves the answer `left` and waiting.
  A later answer replaces an earlier one, which reads `no effect`. A file
  that does not read back its level and mark keeps its memberships, and its
  answer waits and is named. The bands are written after the genres and
  before the removals; the rehearsal compares them on its copy and writes
  none there. **A band you chose stays**: a landing's `analyze run` writes
  every value it measured but a marked file's level, and `analyze restamp`
  leaves a marked file unmeasured, its report saying `set-by-hand`; routing
  files by the file's level, so a resort, an adopt and an organize keep it in
  your band. A file whose tags cannot be read is never restamped; its item
  fails `analysis-write-failed`. An unfile carried in from the account clears
  the mark with the level.
- **Taking a disliked track off the account.** `crate swipe unlist` (U1001)
  reads the versions `swipe apply` recorded as taken out of the collection
  and takes each one off the account's playlists the library syncs (the
  downloaded, swept, taken and paired ones), behind the explicit gate
  `swipe.unlist.confirm`. With nothing recorded and waiting it reads nothing
  and asks nothing. Each playlist is read whole through `sync removed`'s own
  reader, or left and named: one the account no longer lists, cannot be
  read, is short of the count it declares, or reads empty while the account
  says it holds tracks. A playlist `sync removed` or an earlier run read
  whole is not read again while the account lists it with the count and
  last updated stamp it listed then, for up to a week (U1037); one written
  since is read again. The playlists a waiting version was downloaded from
  are read first, and a run the call ceiling or the account's hour stops
  keeps every playlist it read whole and could hold, so running it again
  reads only the rest; as for `sync removed`, a playlist changed in the last
  half hour, or listed with a count its read does not match, is read again. The gate's screen and the plan's totals say, under `reads`, how many
  playlists came from held reads, how many were read, and the calls the
  command spent. A version takes the identity its download gave it: the
  report naming its file, else the provider id the landing's own record gave
  its row, since the landing files it away from where the report names it,
  else its artist and its title with the `KEY - BPM` head read off (U1038).
  It is found on a playlist by its provider id,
  then by an ISRC exactly one listed track carries, then by its artist and
  full title, the version included, exactly one listed track carries; two
  candidates are a doubt, and the track stays. The hearts are never read or
  touched. Each removal is reserved in the outbound ledger just before the
  account is asked and settled once it lands, and a track taken off a
  playlist once is never taken off it again, since one there later was put
  back by a person. A version is settled, and never planned again, once a
  pass read whole every synced playlist the account still lists and its
  removals landed; one it no longer lists, a retired one among them, is
  named but holds nothing and stops no settle (U1038). Unlike `sync removed`,
  which opens such an id and reads it, unlist does not open it, so a playlist
  the listing leaves out while it still holds the version is settled past. It writes
  the account, so a cloud session never runs it; it is a step of the
  attended sync pass.
- **Taking a disliked favourite's heart off the account.** `crate swipe
  unheart` (U1002) reads the versions `swipe apply` recorded as favourites
  when they left the collection and takes each one's heart off the account,
  behind the explicit gate `swipe.unheart.confirm`. With nothing recorded and
  waiting it reads nothing and asks nothing. The account's hearts are read
  whole, or left and named when the provider will not list them or lists
  fewer than it counts by more than it withholds, and then nothing settles;
  short only by what the provider withholds reads whole, by `sync removed`'s
  own rule (U1038). A heart is found as
  `swipe unlist` finds a track; two candidates are a doubt, and the heart
  stays. Each removal is reserved in the outbound ledger just before the
  account is asked, the one record the client takes it on. At most one heart
  is ever taken off for a version, and two versions matching one heart take
  it off once; once a version's heart is off it is not matched again, since a
  heart there later was put back by a person. A favourite the library keeps
  under the same artist and title, one this pass makes a favourite included,
  keeps the heart (`swipe apply` records the removed version as no
  favourite), and a heart taken off
  leaves the ledger's recorded hearts, so should another favourite still
  match it, the next `crate sync favorites` hearts it again. A file the
  hearts job downloaded carries no provider id or ISRC in its report, so it
  is matched by artist and title alone. Nothing else ever removes a heart:
  `sync favorites` stays add only. It writes the account, so a cloud session
  never runs it; it is a step of the attended sync pass, after `swipe unlist`.

```bash
crate swipe playlists
crate swipe deal phone-a --count 20 --playlist 1234
```

- **Playlists.** The library's playlist tree as JSON, each node with its id,
  name, kind (`playlist`, `folder`, `smart`, or `unknown` for a node that
  records none) and, for a playlist, how many
  live tracks it holds. Read from a copy of the database, with rekordbox
  closed.
- **Dealing.** A phone's next tracks, from the whole library, one playlist
  by its id, or New downloads (below), each with its row id, artist, title, genre, file location, the
  vocals answer and the energy band it is filed under now (R-3329) and
  whether its genre folder splits by energy at all, any answer a person
  set, whether it is a favourite now (Pink, Blue or Purple, or in All Favorites, U1063), and the day it was added to the library
  (rekordbox's Date Added, or null).
  Tracks this phone never swiped come first, shuffled; then those whose wait
  has lapsed, the longest lapsed first. Each phone has its own deck and waits.
  `--seed` repeats a shuffle. `--order newest` or `--order oldest` deals each
  of those two groups by the day added instead, a day's tracks in row id
  order and a track with no day last. `--source new` deals New downloads
  (U1068): only tracks added on or after the Mac's date less
  `swipe.new_days` (30 as shipped, so a track added 30 days ago is new and
  one added 31 is not, and one with no day never), newest first unless
  `--order` names another; it takes no `--playlist`.
- **Waits.** After a skip 7 days, a like 180, a favourite 365, a dislike that
  was kept or marked 365, counted from the phone's own time of the swipe; a vocals,
  genre or energy answer alone starts none. A track whose latest swipe from any phone is
  a dislike still waiting, or applied, is never dealt, nor is one removed from
  the collection. A track dealt to a phone and not swiped there is held back
  for 14 days, then dealt again, unless the phone let it go, to make room for
  another source or from a deal a switch stopped, which deals it again at once. Each wait is a setting under `[swipe]`.

```bash
crate swipe clips --playlist 1234
crate swipe clips --all
crate swipe clips status
crate swipe clips --all --prune
crate swipe clips --all --recut
```

- **Clips.** `swipe clips` cuts a 45 second clip and a cover for each row
  of one playlist, named by its identifier, or of the whole library, so the
  swipe app plays tracks without the DJ volume. The clip starts about fifteen
  seconds before the drop that ends the first breakdown (else the loudest
  45 seconds of the middle), fades in and out, and is AAC in an `.m4a` a
  phone's browser plays; the cover is the file's embedded picture as a 600
  pixel JPEG, and a track with none is listed. Clips live in the
  installation's state folder, never on the DJ volume or in the library's
  `.cratekit/`, and carry no tags, no tempo and no BPM. The source files are
  only read. A row already cut is skipped unless its file changed size or
  date, so a stopped run picks up where it left off and a second run cuts
  nothing. A file that will not decode is listed and passed over. The DJ
  volume away refuses before anything is made, and ffmpeg missing refuses with
  doctor's remedy. `status` counts the clips and covers and their sizes, and
  reads only the cache. `--prune` removes the clips of rows no longer in the
  library; otherwise a clip goes only when its file changed and then would not
  cut, since it is the old file's. Clips were thirty seconds before U1049;
  those already cut are kept and served, and the phone plays a thirty and a
  45 second clip side by side, so nothing on a phone changes. `--recut` cuts
  them again at 45 seconds (`status` counts them as `short`), about 630 KB a
  track with its cover where a thirty second one was about 450 KB, so a pack
  of 1,000 takes about 630 MB.

```bash
crate swipe serve
crate swipe serve --install
crate swipe serve --installed
crate swipe serve --uninstall
crate swipe serve --apply-waiting
crate swipe serve --review-waiting
crate swipe pair --cap mark
crate swipe pair --cap mark --person phil
crate swipe phones
crate swipe phones --cap phone-1a2b3c4d5e6f remove
crate swipe phones --person phone-1a2b3c4d5e6f lisa
crate swipe phones --landing-on phone-1a2b3c4d5e6f
crate swipe phones --revoke phone-1a2b3c4d5e6f
```

- **Serving the phone.** `swipe serve` runs until stopped (Ctrl-C) and serves
  the phone app, which ships inside the package, and the routes it calls. It
  listens on the loopback address, port 8473 unless `--port` names another, and
  on nothing else: there is no option to listen anywhere else. It reads the
  database only through a copy, reads the clip cache, and writes only the
  answers store, unless `swipe.auto_apply` is on (below); it opens rekordbox
  for nothing and calls no outside service.
  A phone is dealt only tracks that have a clip. A native landing cuts the
  clips of the rows it added, and each `crate sync night` cuts up to
  `swipe.night_clips` more of the library's, so run `swipe clips` by hand
  only to fill a library at once; a landing whose cut was skipped or left a
  file uncut says so as `landing-clips`. One cut holds the clip cache at a
  time: a hand run says it waits and waits for a landing's or a night's cut
  to finish, and a landing or a night beside a hand run cuts nothing and
  says so, the landing as `landing-clips`, its rows left for the next run
  or `crate swipe clips --all`.
  While rekordbox or its background agent runs, a deal and the playlist tree
  are refused and the phone shows why; quit rekordbox and the next deal
  answers. Answers, clips and the history are served either way.
  Two deals are made at a time (U1229): one more waits a few seconds for a
  place, then the phone shows `the Mac is busy dealing tracks; try again in a
  moment` and asks again on its own. A clip whose file has gone missing is
  passed over as it is reached, and the next track dealt in its place.
- **Keeping it running.** On macOS, `swipe serve --install` writes a launchd
  login item of your own, `cratekit.swipe-serve` in your LaunchAgents, that
  runs `crate swipe serve` on the port `--port` names (8473 unless it names
  another, never 0) at every login and starts it again whenever it exits, so
  the phone finds the Mac after a restart or a crash with no terminal open.
  Installing it again on the same port from the same environment changes
  nothing; another port, or a location override set or cleared since, replaces
  it and restarts the service. Its output goes to `schedule/swipe-serve.log` in the state
  folder. `--installed` says, writing nothing, whether it is installed,
  whether launchd has it loaded (or that launchd could not be read),
  whether the port answers, and the Mac's address on the tailnet, read from
  `tailscale status`, or why there is none, and whether the service's runs
  were refused by the library volume's Trash (U1036), read off the runs it
  kept rather than tried from your terminal, since macOS judges a Trash folder
  by the process asking: never refused, refused with the fix (a warning that
  stands until a run applies after it), or refused and applied since. On a Mac, a process launchd starts reaches a volume's Trash only
  once the Python that runs Cratekit has Full Disk Access (System Settings,
  Privacy and Security, Full Disk Access; the refusal names that Python's
  path); grant it and restart the service with `--uninstall` then
  `--install` on the same `--port`, or apply from Terminal with `crate swipe
  apply`. Until then a removal refuses before any row leaves the collection,
  rather than taking a track out with its file left in place; a Trash that
  passes this check and still refuses the move leaves the file, as below. The
  row's warning stands until a run of the service applies, since an apply
  from Terminal is not kept as one. `--uninstall` unloads it and deletes it,
  reading launchd again for about five seconds for the bootout to settle as
  `schedule remove` does, and with
  nothing installed does nothing. All three refuse on a platform without
  launchd and as root. `crate schedule show --swipe-serve` and `crate schedule
  remove --swipe-serve` do what `--installed` and `--uninstall` do and work with
  the swipe module switched off, so uninstall it before switching the module off,
  or remove it this way after. Stop it with `--uninstall`, not Ctrl-C or a kill,
  which launchd answers by starting it again. The menu bar app's swipe menu
  shows this login item and installs and restarts it with these flags.
- **Pairing.** `swipe pair --cap remove` or `--cap mark` shows a code of
  eight digits that lives five minutes, and the phone it pairs gets that cap
  (U1003). The cap is required and has no default, so no phone may remove a
  track without someone saying so: a phone capped `mark` never removes, its
  dislikes only marking, whatever `swipe.dislike` says, and one capped
  `remove` removes only when `swipe.dislike` says `remove` too. A phone paired
  before caps existed reads as `mark`. `--person phil` or `--person lisa`
  says whose favourites the phone makes, Blue or Purple (U1066); with none,
  or `general`, they are general favourites, which colour an uncoloured row
  Pink and move no colour, as are a phone paired before people's. The deal tells the phone what its like
  and dislike do now, and no route of the service changes a cap or a
  setting. The phone sends it once, with a label of its own, and gets its id
  and a token; the code is spent, a newer code ends an older one, and five
  wrong codes spend a live one. Ten wrong codes in ten minutes and the service
  refuses every pairing until the ten minutes pass. Only a digest of each
  token is kept, beside the answers, so a restore leaves the paired phones as
  they are and a fork pairs its own. `swipe phones` lists every phone paired
  by its id, its label, its cap, when it was paired or revoked, when it
  last synced, its latest answer recorded or card dealt, and `held`, the
  tracks dealt to it that it has not answered (U1058), its `person`, and
  `landing`, whether it may approve a waiting landing (U1187, below), never a token; `--person PHONE phil|lisa|general`
  assigns it: every favourite of it applied after, those still waiting
  included, counts as that person's, and one applied before stays recorded as
  whose it was then; `--cap PHONE remove|mark` changes a cap, which governs every answer
  applied after, those still waiting included; `--revoke` refuses that phone
  on every route from then on, and pairing again gives it a new id. Every
  answer of that phone still waiting is kept at the revoke, its reason naming
  the revoke, and one `swipe record` brings in naming it later is kept the
  same way, so `swipe apply` applies none of them; an answer applied before
  the revoke stays applied. Every route but pairing and the app's own files
  needs the token. A batch naming any phone but the one sending it is refused whole and
  nothing in it is recorded; the phone then sends each answer alone, so an
  answer held under an old pairing stays in its History with the Mac's reason.
- **Applying on its own.** With `swipe.auto_apply = true` under `[swipe]`
  (off as shipped, read when `swipe serve` starts and again before each run), each batch a phone sends
  asks for one `crate swipe apply --unattended` run once it is recorded, with
  nobody at the gate. The run starts when no new answer has come from any phone
  for a minute, and at most five minutes after the first one that asked, so
  steady swiping is applied every few minutes and not after every swipe (U1229);
  an Approve never waits for it. It applies the dislikes and the favourites only, since a vocals
  answer, a genre chosen and an energy band chosen wait for a person to run
  `crate swipe apply`. A
  dislike that only marks (U1003) is settled `kept` there, but Liked and
  Disliked are written only by a run with a person at the gate, which gives
  them their rows. The
  service mints the backup acknowledgment as `app` by the ages rule and
  answers the gate as `app`, bound to the digest the run showed, so every
  check the verb makes at a terminal still runs, the rehearsal included. One
  run at a time; a batch that arrives during one is applied by the run after
  it, under the same minute. Stopped with Ctrl-C, the service runs what was
  asked for before it ends; killed or restarted during the minute, it runs
  nothing when it starts again, and the answers, kept in the store, are applied
  at the next sync. It waits, writing nothing, while rekordbox or its agent runs, while
  either backup is five days old or its age is unknown, while a backup is
  copying the database, while the library's volume is away, when the rehearsal fails or differs, when a disliked
  track's file has no Trash the service can move it into (U1036), or when the plan
  refuses; the phone's History names the reason beside each waiting
  dislike and favourite, and the next batch tries again. A run a backup held
  off is also tried again on its own a minute later, up to thirty times
  (U1237). Should one of those
  other than the Trash happen in the seconds after rows have left, the run is kept as partly
  applied, History says so, and the next run finishes the rest, or waits for a
  person where that rest is over the limit below; a Trash that
  refuses at the move itself leaves that file in place, named in the run's
  report, as at a terminal. It never starts or quits rekordbox. **At most
  `swipe.auto_apply_max_removals` tracks (50) leave with nobody at the gate**
  (U1235): a plan that would remove more, or whose removals cannot be counted,
  writes nothing, its favourites included, and its run stays at the gate until
  a person approves it, by a tap on Approve on a phone or by Review swipes in
  the menu bar app, neither of which has a limit. 50 removals go through and
  51 wait; 0 makes every removal wait; a favourite, a kept dislike and a genre
  are no removals. The phone, the Cratekit window and `crate status` say how
  many it would remove and the limit. The next batch plans that same run again,
  so one run waits however many batches arrive, and it applies on its own once
  an undo or a raised limit brings the plan within the limit; a large removal
  is never split into smaller runs. Each
  applied answer records its run, who answered (`app`) and when: History
  says so, and `crate swipe verdicts --state applied` gives it as
  `applied_by`, beside `waits` on each waiting answer. `swipe serve
  --apply-waiting` runs that same run once and exits, writing what it found
  where a phone's sync writes it, so the phone's status line and `crate
  status` read it. With the setting off it runs nothing and is kept as off.
  The menu bar app runs it when rekordbox quits (U1012). `swipe serve
  --review-waiting` brings the full `swipe apply`, every kind, to its gate
  the same way and stops there, answering nothing and keeping no run, for
  the menu bar app's Review swipes action (U1078); a person answers that gate
  in the app's gate window. It shares no lock
  with a service's run in another process. The database's write lock and the
  replan at the gate keep two runs from writing the same plan.
- **The Mac's status on the phone.** The phone reads one line about the Mac
  at start, after each sync and when the connection comes back, and shows it
  in the Stats sheet's The Mac card, never on the swipe screen, where a dot on
  the Stats button is the one sign that the Mac waits on something (U1048,
  U1053). The line reads `Applied 2h ago: 9 deleted, 1 favourited, 2 energy bands` after an apply, or how
  many of this phone's answers wait and on what, naming every blocker the Mac
  reads now together (U1080: `3 answers waiting until rekordbox is closed and a
  fresh backup`, `3 answers waiting until rekordbox is closed`, `3 answers
  waiting for a fresh backup`, `until the library volume is back`, and `until
  the Mac can read its backup ages` for a check it could not read, and `3
  answers waiting on the Mac` for one this phone does not know); with none of
  them holding now, a last run that waited for rekordbox or a backup reads
  `No longer held: 3 answers to apply at the next sync`, or `No longer held: 3
  answers waiting for your OK` while an Approve waits for a tap, and any other
  wait keeps its own line below, since the list does not read what only a run
  finds; a Mac from before U1080 sends no blockers, and the line is
  the last run's reason as before (`3 answers waiting on the Mac` when a person
  is needed, and `3 answers waiting for your OK` only while an Approve waits
  for a tap), each said only while this phone has answers of its own waiting;
  `Nothing applied yet` before
  any apply, with `. 3 answers to apply at the next sync` after the line when
  this phone's answers wait on nothing but the next sync, or `Applying your answers on the
  Mac` while a run is under way, or about to start once the swiping stops, with this phone's answers waiting, read again every five
  seconds until it ends. While a run is only about to start and something holds the answers, or held the last run, it says that instead, and the line is read again when that run starts; the Approve is offered meanwhile where the last run waited and the Mac can read the plan. Offline it shows the last line it read and how long
  ago (`, as of 3h ago`). It
  only reads, from the same facts `crate status` carries as `swipe`, and a
  revoked phone is refused it as every route. The one exception is this
  phone's own Approve refused by the Mac's rules (below): its reason is shown,
  whether or not answers of this phone's own wait, until the next read.
- **When the phone cannot reach the Mac** (U1079). Whenever a request to the
  Mac gets no answer at all, Sift shows a banner over the start and swipe screens:
  `This phone cannot reach the Mac.`, how many answers wait on the phone to
  send (`12 answers wait on this phone to send.`, left out when none do), and
  the step: `Open the Tailscale app on this phone and tap Connect, then come
  back to Sift.` Swiping goes on offline meanwhile. While it shows, Sift asks
  the Mac again every fifteen seconds and each time it comes back to the
  screen, and the banner goes at the next answer from the Mac, and the waiting answers then send as they always do. A
  Mac that answers with a refusal (a phone no longer paired, the service
  failing) is not this banner: its own words show where they always did.
- **Approving from the phone** (U1010, U1053). While answers wait for a person (the
  setting off, a vocals answer, a genre or an energy band chosen waiting, or
  the last run waiting), any paired phone shows, in the Approvals card of its
  Stats sheet and never on the swipe screen, the counts of what
  `crate swipe apply` would do now, `Ready to apply: 2 to delete, 1
  favourite, 3 genres, 1 vocal tag, 2 energy bands`, wrapping rather than cut, and one Approve,
  and nothing else of the plan. **Approve automatically**, a switch in that
  card kept on the phone across a close and reopen, is off until the person
  holding the phone turns it on; on, the phone sends that same Approve with no
  tap at each status read that offers counts, once per digest, a refused digest
  again only from a later status read (one whose reply it never read, the app
  closed while the Mac ran it, at the first read after a reopen, where the
  Mac's lock and digest refuse a plan already applied), and never from the read an Approve itself
  asked for, so it never loops; it shows the last Approve's outcome or refusal,
  in the Mac's words, under the switch. Off, the counts and Approve wait for a
  tap. A plan that removes more tracks than `swipe.auto_apply_max_removals` (50)
  is never applied by the switch (U1235): the Mac refuses the automatic Approve
  with nothing written, the line reads `3 answers waiting for your OK: 73 to
  delete, over the Mac's limit of 50`, and the card offers one Approve to tap,
  the switch still on; the tap has no limit. Approve
  sends the digest those counts were read from, and the Mac applies that plan
  as the phone, by the same rules as ever and with no override: it mints the
  backup acknowledgment by the ages rule with the phone's id as the actor,
  refusing unless both backups are under five days old (never the terminal
  rule, even at a terminal), runs `crate swipe apply` with its rehearsal on a
  copy, and answers its gate as the phone, bound to that digest. A plan changed
  since (new answers, another phone's Approve, a run of its own) is refused and
  the phone shows the new counts; rekordbox or its agent running, a stale
  backup, a backup copying the database, the volume away, a failed rehearsal or a Trash the service cannot
  write refuse and write nothing (one
  that stops the run after rows have left is kept as partly applied, as for a
  sync, and the next apply finishes the rest, or waits for a tap where it is over
  the removal limit), and
  the status line in Stats, with the dot on the Stats button, says what the answers wait on (`3 answers waiting until
  rekordbox is closed`, `Waiting until rekordbox is closed on the Mac` with
  none of its own, or for the volume away or a failed rehearsal `3 answers
  waiting on the Mac`) until the phone
  next reads the Mac's status, after a sync, at Start or when the connection
  comes back, since nothing on the Mac lifts that wait on its own while
  `swipe.auto_apply` is off. A phone paired as never removes (`--cap mark`)
  approves only a plan that removes nothing: the counts read tells it so
  (`may_remove`), and for a plan that deletes it offers no Approve and sends
  none automatically, saying why in the Approvals card; a revoked phone approves nothing.
  One apply runs at a time, a sync's or an Approve's, so two phones approving
  the same counts apply them once, and the other phone is told which phone,
  by its paired name, already applied them, as an outcome, never as Not
  approved (U1058). The gate, the acknowledgment and History
  name the phone's id (`applied by phone-...`), so an audit tells a phone's
  Approve, tapped or automatic, from a session or the app.
- **Approving a landing from the phone** (U1187), decided by Phillip on
  2026-12-22, "Yes with app rules". A landing waiting at its gate,
  `intake.land.native`, can be approved from a paired phone once landing
  approval is turned on for that phone at the Mac, `crate swipe phones
  --landing-on PHONE` (`--landing-off PHONE` turns it off again); it is off
  for every phone, paired before or after, until then, and no route of the
  service changes it. With it on, the phone's Approvals card shows the
  waiting landing's counts, `Landing waits: 12 tracks to land, 1 set aside, 2
  already in the library; into 2026-12-01_fixture under INBOX (row 7)`, the
  playlists in the gate's own words, and one Approve landing, never sent
  automatically, and nothing else of the plan. A phone with it off is shown nothing of a landing.
  Only the landing's own gate is ever shown: a pass waiting at a pair gate or
  the vocals gate shows nothing, since those stay at the Mac, and with two
  landings waiting at once, or a run record the Mac cannot read, the phone
  is shown neither, said so, and they are answered at the Mac (or the one
  given up retired with `crate run retire`). Approve landing sends the run and the digest those
  counts were read from, and the Mac, holding the one apply lock: refuses a
  phone revoked or turned off since; refuses a run that no longer waits at
  the landing's gate or no longer offers that digest; refuses, recording
  nothing, while rekordbox or its agent runs, a backup is five days old or of
  unknown age, or the volume is away; mints the backup acknowledgment by the
  ages rule as the phone; refuses, with no answer recorded, while a backup
  copies the database (U1237); and answers with `crate run decide RUN
  intake.land.native apply --actor PHONE --expect-digest DIGEST --continue`,
  the menu bar app's own command. The landing then plans again, refusing a
  plan that moved, and takes the app's verdict rule: it lands only over a
  rehearsal whose verdict is `equal`, `differs-in-paths` or `skipped`, and
  otherwise refuses with nothing moved or written, saying a person decides at
  the Mac. Every such refusal comes back in the Approvals card in the Mac's
  words. A landing adds rows and removes none, so a phone paired as never
  removes may approve one. A second phone approving the same landing is told
  which phone already approved it. The pass goes on as it does after the
  app's Approve, and the rekordbox visit still waits for a sitting.
- **Several phones on one library** (U1058). Each person sorting the
  library pairs a phone of their own, and a partner's phone may be paired as
  never removes (`swipe pair --cap mark`), so their Deletes only mark. The
  phones sort at once, online or from packs filled offline, without doing
  the same tracks twice: a deal gives a phone first the tracks no other
  phone holds or answered, then a track whose standing swipe another phone
  gave inside that swipe's wait, and last the tracks dealt to another phone
  that it has not answered, from the deal until `swipe.unanswered_days`
  (fourteen) have passed, so a phone is never starved.
  Each phone keeps its own waits. Two phones deleting one track is one
  removal, both answers settling in the same apply. A revoked phone holds
  nothing. With one phone, every deal, plan and reply is as before; a phone
  paired again gets a new id, and until the old id is revoked
  (`swipe phones --revoke`) its answers and deals still count as another
  phone's.
- **Reaching it from a phone.** Install Tailscale on the Mac and on each phone
  and sign both into the same tailnet. Turn on MagicDNS and HTTPS certificates
  in the tailnet's admin settings, then put Tailscale's HTTPS front before the
  service, which keeps it inside the tailnet:

  ```bash
  tailscale serve --bg 8473
  tailscale serve status
  ```

  With Tailscale's Mac app rather than its command line install, the
  `tailscale` command is the one inside the app,
  `/Applications/Tailscale.app/Contents/MacOS/Tailscale`. `--installed` runs
  it with `TAILSCALE_BE_CLI=1`, Tailscale's documented setting for using that
  binary as its command line tool, so a run from the menu bar app, which has
  no terminal, reads the address without raising Tailscale's window.

  `status` prints the Mac's private HTTPS address. Open it in the phone's
  browser and add it to the Home Screen (Share, Add to Home Screen) first,
  then open the app from the Home Screen, type the code `swipe pair` shows,
  and the phone is paired. On an iPhone the Home Screen app keeps its own
  storage, apart from Safari's, so a pairing made in Safari does not carry
  over and the app asks for a code of its own; `swipe phones --revoke` then
  takes away the Safari pairing nobody uses. Never use
  `tailscale funnel`, which would put the service on the public internet.
  `tailscale serve reset` takes the front down.

  **Keep the phone on Tailscale.** The phone reaches the Mac only while the
  Tailscale app on it is connected, and an iPhone drops the connection after a
  restart, an update, or another VPN. Tailscale's own documentation (its VPN
  On Demand page, checked 2026-12-08) says the iOS app, from version 1.48,
  keeps a broad VPN On Demand policy while Tailscale is on, so it comes back
  after a restart, an update or a crash, and offers rules of your own: in the
  Tailscale app tap your profile picture, then VPN On Demand. Leave it on with
  no rule set to Never, since a Never rule disconnects Tailscale on that
  network, and only one VPN app on the phone can use On Demand at a time. If
  Sift shows `This phone cannot reach the Mac`, or the menu bar app says a
  phone is off Tailscale, open the Tailscale app on the phone and tap Connect,
  then open Sift: the answers waiting send by themselves.

The phone's screen ships inside the package, in `cratekit/swipe/web/`, and
`crate swipe serve` hands it to a paired phone. What it does:

- **The card.** One track at a time, the cover in the middle with the artist,
  title and genre, its clip playing on a loop. The first screen asks for one
  tap, which iOS needs before any audio. Drag right to keep, left to delete,
  down to skip, up to favourite; the card names the answer before you let go,
  and a short drag springs back and answers nothing. Four buttons give the
  same answers: a cross for Delete, an arrow for Skip, a heart for Favourite
  and a check for Keep. Keep and Delete are the phone's words for a like and a
  dislike, which the Mac stores, lists and acts on as before (U1021). The heart
  shows filled in, ringed in pink, on a track that is a favourite already
  (Pink, Blue or Purple, or in All Favorites), and at once when you press it (U1063); pressing
  it on a favourite still sends a favourite, which places nothing for a track
  already in All Favorites, its month and its genre's Favorites and fills in
  whichever of those it lacks, and never takes the favourite off.
- **Undo a Delete at once.** After a Delete, an Undo shows for five seconds;
  a tap puts the same track back on top and the Mac never sees the Delete.
  The next swipe, the five seconds ending, or opening History, Stats, the
  source or the genres dismisses it; History's Undo still takes the Delete back
  while it waits.
- **Stats** (U1048). The chart button at the top left opens Stats, which
  reads offline: the Deletes waiting to be removed, those still on the phone
  and those at the Mac's apply gate (the last count read is kept and shown
  with its age; a count the Mac could not give is said as unknown, never as
  nothing); the Mac's status line and the last sync; Approvals, the switch
  Approve automatically, the counts waiting and Approve by hand, and the last
  Approve's outcome (U1053, below); a ring of Keep, Delete,
  Skip and Favourite and the swipes on each of the last 14 days; the energy,
  vocals and genre answers given; and the storage Sift holds, its clips and
  the tracks ready offline against what the browser allows it. The counts are
  kept on the phone as answers are given and taken back, so a phone whose
  storage was cleared starts them again. Once all phones' counts differ from
  this phone's own, The Mac card adds the Mac's count for all phones, answers
  waiting and applied and tracks held, beside this phone's (U1058); a track
  two phones hold counts once, so a second phone holding only tracks this
  phone holds too adds no line. With the status line and the
  approval in Stats, the swipe screen carries only the music: the card is as
  wide as the screen allows where the height lets it (the whole width at 390
  by 844), and on a shorter screen the gaps and the waveform give way to
  their floors before the cover does (U1053).
- **Pause.** The button beside History pauses the clip and holds the pause
  across tracks until it is tapped again; the lock screen's controls do the
  same, and the lock screen's play plays even while the app is put away.
  Putting the app away pauses the clip, and coming back plays it again
  unless it was paused by hand.
- **Vocals and genre.** Two large buttons, Vocals and No vocals. The answer the
  track is filed under now reads "now" in a dashed outline: its `vox` My Tag where
  the library has one, else the score its file carries (R-3329). A `vox` you put on or took
  off in rekordbox since Cratekit last wrote or saw the row reads "by hand". An answer you give reads "you", and one set by hand before reads "by
  hand" (U1247); either way "now" goes, and where you gave the other answer the dashed
  outline stays on the one the track had. A hand answer outranks the one it had from
  the moment the Mac records it, and `crate swipe apply` sets the tag, unless you took
  `vox` off by hand (R-3366). The genre button verifies the genre with
  a tap; the button beside it opens every genre folder to choose another,
  the non electronic ones included (U1065): each genre bucket in the
  taxonomy's order, then NonElectronic's folders (Classical, Rock, Pop and
  the rest) and a genre sub such as Rominimal, alphabetical, each with the
  folder holding it beside its name. Choosing one writes the genre that files
  the track there on the next `crate swipe apply`, through `tag set`, as any
  genre chosen does;
  NonElectronic's Pop is written as `NonElectronic / Pop`, since `Pop` files
  into Dance / Pop. The catch all, Electronica / Other, is not offered: its
  name is too coarse to write, and the words that reach it, such as Electro,
  are genres of their own nobody chose by choosing the folder. Nor is
  a folder that only another genre's word reaches, since choosing it would
  write that other genre. Neither button moves the card on.
- **Energy.** Four buttons, Low, Med, High and Peak, sit under Vocals: the band
  playlist of its genre folder that holds the track reads "now" in a
  dashed outline until a band is set by hand (R-3329). A track in none of them,
  or in two, goes by its file's energy level. A band set with `crate tag energy`
  or applied from a phone reads "by hand" while the track is still in it; one you
  dragged the track to in rekordbox, or moved it to on Tidal, reads "now", since
  neither leaves a mark, unless its file already carries yours for that band. Until
  the genre tree is cut over to the database every track goes by its file. A tap records your band, marked "you", held offline and undoable like a
  vocals answer, without moving the card on. Peak (U1126) never
  reads "now", since no level files a track there; a track in the Peak playlist, or in no band
  playlist with the Peak mark on its file, shows it chosen "by hand", the band of its energy level
  outlined beside it. A genre folder with no energy
  split, one that files by source genre instead, or a taxonomy whose energy is
  not three bands, shows all four greyed, marked "no split". When the Mac could
  not read its taxonomy, or the track was carried from before this button
  existed, they stay live with no band reading "now". The Mac keeps the answer, the
  latest standing per track, and `crate swipe verdicts` lists it waiting for a
  person: `crate swipe apply`, or a phone's Approve, moves the track to that
  band (U1024), or for Peak marks it Peak, and the unattended run leaves it
  waiting.
- **The waveform.** Under the card the clip playing is drawn as a row of
  bars, its peaks, with the part played in the accent colour, a playhead
  that moves as it plays, the time gone on the left and the time left on the
  right. Tap the strip to jump there, or drag along it and let go; with a
  keyboard, the arrow keys then step five seconds. The peaks are read on the
  phone from the clip it already holds, so the strip draws offline too; a
  clip the phone cannot read, or a silent one, gets flat bars and still
  seeks. It shows the clip only, never a beat
  grid or the whole track.
- **Always a track ready.** At least three tracks wait with their clips and
  covers already loaded, so the next card is there the moment you swipe. When
  the network is slow you keep swiping through those; when they run out the
  screen says it is loading, and an empty source says so with its own screen.
- **A pack, offline.** Airplane mode leaves Wi-Fi on when it was on before,
  so to swipe offline turn Wi-Fi off as well. Added to the Home Screen (Share, Add to Home Screen),
  the app opens with no connection: its own files are kept by a service
  worker, and the phone carries a pack of tracks with their clips and covers
  in the browser's own storage, 100 unless History's Tracks to carry offline
  says 300, 600, 1000 (about 450 MB of thirty second clips, about 630 MB of
  45 second ones, several hours of swiping), 2000, 5000
  or As many as fit, topped up in deals of six whenever it reaches the Mac.
  Whatever the size, the pack stops while the browser's own estimate leaves
  less than the greater of 500 MB and a tenth of what it offers, so answers
  always have room; As many as fit fills to that point, or holds 1000 in
  all where the browser gives no estimate. Answers given offline wait on the phone, each undoable,
  and are sent when it is back online. A track's clip and cover leave the
  phone only when the Mac's reply names its answer as recorded, never at the
  send, so a reply lost on the way keeps the clip and the answer is sent
  again, recorded once. History shows how much the phone holds and whether
  the browser keeps it; when the browser clears that storage the pack is
  filled again with other tracks, since the Mac holds back what it dealt for
  fourteen days, and the answers, kept apart, are not lost with it. When the browser refuses more
  space the pack holds what it has. One pack serves every source: a playlist
  shows the tracks on the phone it holds, so a pack filled from Whole library
  sorts by genre playlist on a plane. Choosing another source lets nothing go,
  online or offline; only a deal for a full pack, or for a source holding
  fewer than the size (100 for As many as fit) once the pack has reached the room it leaves answers
  (or 1000 in all for As many as fit with no estimate), makes room, letting go the oldest tracks outside the chosen source. The source sheet says how many
  tracks the phone holds (`On this phone: 1000 tracks ready offline, 85 of
  them in Deep House`) and marks each playlist with how many of its tracks are
  on the phone. Offline it shows the playlists the Mac gave last time, and a
  playlist with none on the phone cannot be chosen. Each phone has its own pack.
- **Answers are never lost silently.** Each answer is saved twice on the
  phone, in its local storage and in its own database, before the next card
  shows, and a start reads both, so either one cleared or failing loses
  nothing the other holds. When neither can save an answer (a full phone, a
  private tab) the deck stops dealing and says `Answers cannot be saved on
  this phone: 1 answer unsaved.`, with Try again, rather than carry on with
  answers held only in memory. It stops the same way when neither can save an
  undo, a Remove or a replaced answer, and says that leaving Sift before it
  saves sends the answer you took back. History always shows how many answers are not
  yet on the Mac and whether the browser keeps Sift's storage, so look there
  before deleting the app, clearing Safari's website data or resetting
  anything. Run Sift from the Home Screen: in a Safari tab Safari clears a
  site's storage after seven days of no use, so a tab start, and Fill now in
  a tab, say that the browser may clear answers not yet on the Mac and how to
  add Sift to the Home Screen.
- **Packing for a trip.** Before a flight, on a network that reaches the Mac
  and with rekordbox quit, choose the size in History and press Fill now: it
  deals in fifties and shows `Packing 240 of 1000`, then ends on `Ready
  offline: 1000 tracks, 450.0 MB, kept by the browser. 1.2 GB used of 60.4 GB
  the browser offers.`, the size counted from the clips and covers stored and
  the last sentence the browser's own estimate (As many as fit shows `Packing
  2410, as many as fit`). Stop, shown while it runs, ends the fill and keeps
  what is packed, saying `Stopped.`. When it stopped short it says why: first
  that the Mac has no more tracks for the source, could not be reached, or
  refused (such as rekordbox running, in the Mac's own words), that the pack
  stops there to leave room for your answers, or last that the browser
  refused more space. Keep the app open until Packing gives way
  to Ready offline. The source sheet's Order row picks Shuffle, Newest
  added or Oldest added; the phone keeps the choice and deals the tracks it
  already holds in that order at once, offline too. Pressing Fill now again asks the Mac again, so after `crate
  swipe clips` cuts more, Fill now takes them. Fill
  now also keeps the genre list and the playlists with their tracks, so the
  genre sheet and every playlist work on the plane, from what the Mac last
  gave (U1045); the Mac still checks each genre when the answer
  arrives. A phone is dealt only tracks with a clip; landings and night
  passes cut them, and `crate swipe clips --all` fills the rest at once. After landing, open the app once
  where it reaches the Mac and leave it open until History shows nothing
  waiting; the answers go in sends of 200, one after another. The clips are
  kept apart from the tracks' facts in the browser's storage, so a pack of a
  thousand is never read whole into memory.
- **HTTPS with a trusted certificate.** A browser keeps an app's files for
  offline use, and installs it, only from a secure address: a plain `http`
  address on the home network opens the app but never offline. Tailscale's
  HTTPS front (`tailscale serve`) gives the Mac a private `https://` name on
  the tailnet with a certificate the iPhone already trusts, which is how the
  phone reaches `crate swipe serve`. A self signed certificate would have to
  be installed and trusted on every phone first.
- **Source, history, undo.** The bar at the top picks New downloads, the
  whole library or one playlist. New downloads (U1068), above Whole library,
  holds every track added in the last `swipe.new_days` days and says how many
  have no answer yet (`12 new in the last 30 days, 8 on this phone`); choosing
  it sets the order to Newest added, which can be changed after. It empties as
  you swipe and refills when a sync lands new tracks; empty, it says `Nothing
  new in the last 30 days`. Offline, a track on the phone belongs to it when
  its day added falls in the window the Mac last gave. A Mac from before it
  does not offer it. Switching keeps every track on the phone (U1045); a track let go
  to make room for another source may be dealt again at once, under any
  source; a track answered keeps its wait. History lists recent answers with where each stands. An answer
  waits on the phone for ten seconds before it is sent, and until then Undo
  takes it back; once sent it is the Mac's. An answer the Mac refuses stays
  in History with the Mac's reason and a Remove button, and the others are
  sent without it.
- **Pairing.** The phone asks once for the pairing code the Mac shows. A wrong
  or expired code is refused on the screen.

The routes it calls are written down in `cratekit/swipe/web/CONTRACT.md`.

### Organize

```bash
crate organize --report
crate organize --rehearse         # the rekordbox side on a copy, recorded
crate organize
crate organize --only file
crate organize --only mirror --folder "Deep House"   # one mirrored folder, repeat it for more
```

One plan per side, one explicit gate each: `organize.rekordbox.approve`, then
`organize.account.apply`. Approve one and abort the other and only the
approved side is written. `--report` asks nothing, and opens the rekordbox
database once, every step reading through that one read handle. `--only KIND`,
repeatable, plans just those steps; a side with no kind named is not asked.
`--if-writes` asks nothing when neither side has anything to write, as a sync
pass runs the mirror (U1159): a run that showed its gate and now plans
nothing waits no more, its offer withdrawn, unless a step was refused (the
hour's line stopping the account's read, say) or INBOX could not be read,
which withdraws nothing. The account gate's `mirror counts` names each
mirrored folder's playlists made, removed and renamed, tracks added and taken
off, and rows unmatched, and its `calls to continue` the `--calls` the apply needs:
what the plan spent and a call a write, half again.

`--only mirror --folder NAME`, repeatable, mirrors only the folders you name: a
genre folder, `Favorites`, `INBOX` or `WIP` (U1246). With any other step it is
refused, and so is a name that is not mirrored, which lists those that are. The
gate says which folders its plan covers, and an answer continued over other folders
is refused. The folders left out are not read on Tidal, written or recorded, and the
next full mirror plans them as if this run had not been. Some things wait for it,
each because a folder left out has a say in it:

- A track that moved in rekordbox from a named folder to one left out stays on its
  old playlist on Tidal, said by name on that folder's step, and an INBOX batch's
  playlist holding one is not removed. So does a track you took out of a named genre
  that no genre folder you named holds, while a genre folder is left out. A track that
  moved the other way is added, and the playlist left out that still lists it is named.
- With any genre folder left out, an edit you made on Tidal to a named genre playlist
  is held as you made it, since where else you put the track is not read. Taken in by
  `mirror-edits` or a full organize, it lands as ever. An edit you had made on a genre
  playlist left out, of a track that same run moved, is neither taken nor undone: the
  next full organize names it and leaves both sides, on every run, until you move it in
  rekordbox to where you want it or, if it is there already, undo it on Tidal. One you
  make after that run and before the full one can be held the same way.
- A release Tidal replaced that a folder left out holds too is followed by the next
  full mirror. But where the track moved to a named folder and Tidal still took the old
  release there, both releases stay, named by each full organize with nothing downloaded,
  until you settle it on Tidal: take the new one off the playlist the track left, then
  put it in place of the old one. In the other order the track moves back in rekordbox.
- A track Tidal refused is not checked again while a folder left out was refused it
  too, or holds it.

The rekordbox side is always rehearsed (U1194): its gate shows the verdict on
the rehearsals kept, and once both gates are answered an approved plan with no
equal rehearsal is refused `rehearsal-required` before either side is written.
`crate organize --rehearse`, with the same `--only` and `--as-of`, plans that
side once and writes it step by step on a copy of the database and the library
state. It never writes the account, queues no download and touches no file, so
a queued download and any account edit but a peak move or an INBOX batch joined
or left are named under `not written by a rehearsal`, there and on the gate. A
step that another step of the same plan moves the ground from under is refused
alone on the copy, as it is live. A run of account kinds alone needs no rehearsal.

An edit on Tidal to an INBOX batch the same run files into Archive is taken
first (R-2917): `mirror-edits` then runs just before `rotate`, there and in the
rehearsal, and if their write fails, or the step that takes them is refused before
it, the batch stays in INBOX for the next run. An edit Tidal could not be read for
does not hold the batch: it is filed, and its playlist kept and named after.

| Side | Kind | Does |
|---|---|---|
| rekordbox | `adopt` | Files unfiled tracks into BY GENRE + ENERGY and its `with vox` subs, as `adopt apply`. |
| rekordbox | `rotate` | Rotates INBOX, as `inbox rotate`. |
| rekordbox | `record-labels` | Listed only; a landing files label batches itself. |
| rekordbox | `inspiration` | Gives each downloaded (taken) set in `Downloaded Sets <year>` its INSPIRATION playlist of owned tracks in set order. |
| rekordbox | `mirror-edits` | Carries your edits to mirrored playlists on the account back into the library (genre, energy, favourites, INBOX batches); an edit to a WIP playlist stays on the account. |
| rekordbox | `mirror-downloads` | Queues once each track you added to a mirrored playlist, other than a WIP one, that the library lacks; the next new `sync land` pass takes the download. |
| account | `labels` | Builds missing label folders and year playlists, and plans each label's dated `<Label> <year> new <date>` playlist of releases a go took that day. |
| account | `sets` | Archives every set whose download is proven into `Downloaded Sets <year>`, and names what each other set still lacks. |
| account | `marks` | Marks every landed sync pass. |
| account | `file` | Files each playlist a sync marked at the root into its `<year>` folder. |
| account | `root` | Removes label debris whose tracks are all downloaded and empty root playlists, and empties legacy `<year> Custom Playlists` folders, each named on the gate. |
| account | `mirror` | Mirrors each BY GENRE + ENERGY genre folder, Favorites, INBOX's live batches and every playlist under the top level `WIP` folder to a root folder of private playlists. |
| both | `yours` | Lists playlists you made, with a suggested home; never moves or renames them. |

- An edit on Tidal to a mirrored genre playlist retags the track: moving it
  from `Deep House Low` to `Tech House Med` gives it that genre and an energy
  that files into Med; removing it from every genre playlist clears the
  file's genre and energy tags, and any hand mark on them, so `route
  unplaced` lists it, while
  rekordbox's Genre column keeps the old word until rekordbox reads the file
  again. The first organize after the
  mirror exists reads every difference as rekordbox's.
- **A track Tidal moves to a new release is not one you took off** (U1242).
  When the old release leaves a mirrored playlist and a track added there
  carries the same ISRC, the two are one swap: nothing of the track changes,
  nothing is taken off, added back or downloaded, and the mirror follows the
  new release from then on. The gate counts these on a line of their own,
  `mirror releases replaced by the service`, each named, and never among the
  edits. If you also moved the new release to another band, genre or month,
  that move is taken as usual.
- **A track gone from Tidal that you may not have taken off keeps its genre and
  energy**, its heart and its INBOX batch, and is named by `mirror-edits`: one
  whose playlist lists its ISRC under another release, one beside a track you
  do not hold whose title is like it (which is then not downloaded either),
  and one Tidal no longer offers, cannot say it offers, or could not be asked
  about. It stays kept on each playlist it left until that playlist lists it
  again, whatever Tidal says of it later; only a track Tidal could not be asked
  about is asked about again. If you did take it off, take it off in rekordbox
  too. Any other removal is yours, and is taken.
- **A run that would unfile more than `swipe.auto_apply_max_removals` tracks (50)
  waits for you**: the gate says the count first, a yes recorded by a session
  with no terminal is not taken (`organize-over-removal-limit`), and neither
  side is written until you approve it in the menu bar app or at a terminal.
- A genre folder's Peak playlist is mirrored like its bands, and an edit on
  Tidal never marks a track or moves a marked one: a track moved into
  `Deep House Peak`, and any edit of a track you marked Peak (moved to a
  band, to another genre's playlist, or taken off every genre playlist), is
  named on the gate as not taken and nothing is written, since no energy
  level files a track into Peak and only you set or clear the mark, with
  `crate tag peak`, `crate tag energy` or an answer in Sift. A track with no mark that you dragged into a Peak playlist in
  rekordbox does move out by an edit that puts it in a band.
- A track with a second genre (`tag second`) sits in two genre folders, and
  an edit in one leaves the other: a band move inside either changes the
  energy, which moves it in both, and a move out of one folder into a third
  genre replaces the genre whose folder it left. An edit that takes it out of
  one of its two folders and leaves it in the other, or adds it to a third
  without taking it out of exactly one, is listed and not taken, since the
  account does not say which genre changed; `tag second` sets or clears it.
  So is a move whose genres would then file it somewhere the account does not
  show it: into `Electronica / Other`, which files by no genre beside a
  second, or out of its folder when a second genre naming that same folder
  would then name it too.
- Every plain playlist under the top level `WIP` folder is mirrored into an
  account root folder `WIP`: one directly under it as `WIP <playlist>`, one in
  a subfolder as `<subfolder> <playlist>`, so `WIP / Phil / deep and soulful`
  becomes `Phil deep and soulful`. A playlist `sync pair` keeps (a custom
  playlist twin is one), a smart playlist, a folder two levels down and a row
  rekordbox records no kind for (neither playlist nor folder) are named on the
  step and not mirrored, and with no `WIP` folder a fact says so.
  An edit you make on Tidal to a WIP playlist stays as you made it and is not
  taken into rekordbox; a WIP playlist you delete or move out of `WIP` keeps
  its account playlist.
- A genre folder, the Favorites folder, a WIP subfolder or a playlist in any
  of them that you rename in rekordbox renames its mirror on Tidal at the next
  organize, its tracks kept: the root folder and every `<Folder> <Playlist>`
  title under it, each counted under `rename` and read back. The mirror knows
  each by the node rekordbox keeps through a rename, recorded from the first
  organize after this landed, so a rename made before that one leaves the old
  folder as it was. A folder you delete keeps its account folder, named on the
  gate, and nothing is removed. A folder or playlist renamed onto the name of
  one you deleted takes over that one's account mirror, as before, and its own
  is left, named. Two folders swapping names are refused and named until one
  takes a name of its own, and a new folder given the old name of a folder
  whose rename has not reached Tidal yet waits for it. INBOX's batches are not
  renamed: a batch `playlist redate` renames is retired and made again as
  before, but for the old name's playlist when it may hold an edit no organize
  took, which is left and named as below.
- A track downloaded for your edit is filed where you put it, though its
  landing first filed it by its tags ("landed for the account's edit"), even
  when the mirror has no snapshot of the playlist you put it in yet; a
  change you make in rekordbox after the landing still wins.
- A track you add to `All Favorites` on Tidal is favourited in rekordbox in
  the month of its added time, and the account's month takes it at the next
  organize. Taking it off `All Favorites` again, even before that organize,
  unfavourites it; a month you add it to in rekordbox yourself still keeps it.
- A batch that leaves INBOX has its Tidal playlist removed, unless that
  playlist could not be read or holds an edit no organize took (R-2917): the batch was filed away by
  `inbox rotate` or `--only rotate` first, or the edit could not be taken, a track
  the library lacks, say. It is then left and named, with the tracks put in it, on
  the INBOX mirror step and by `mirror-edits`, as is one Tidal does not list whole
  or that the mirror holds no snapshot of. No organize writes a batch in Archive,
  so make the change to the batch in rekordbox if you want it, then delete the
  playlist on Tidal.
- An answer given on a later run applies the plan you were shown; a change
  on Tidal since refuses as stale. A change in rekordbox since the plan began does
  not: the account gate says so when it is shown, `crate run show` says so when the
  gate is read again, and the answer's result warns `organize-library-changed`,
  each naming the folders that differ and the command that plans it again (U1246).
  A library that could not be read again is said to be unread, never unchanged.
- `--rematch` asks the provider again about rows the mirror remembers as
  unmatched.
- A track the mirror added whose landing Tidal did not confirm, or whose folder
  stopped on an error before the mirror finished it (R-2992), is still the
  mirror's own (R-2986). While rekordbox still files it there, the next organize
  agrees it when the playlist lists it and asks for it again when it does not, so a
  track you take off in between is put back once; once rekordbox does not, it is
  taken off, and one you put back after that is your edit. Until then it is never
  read as one you added, so nothing is filed or retagged for it, unless Tidal dates it more than an hour after the mirror asked: then you put it
  there, and it is taken as your edit. One you put there yourself within that hour,
  where the mirror's own add never landed, or where you had moved that add away and
  put it back, cannot be told from the mirror's.
- A track the mirror took off a playlist is its own removal too, though a later write of
  the same folder failed or the removal's own call raised after it landed (R-3004): a row
  you file back is mirrored there again, and one you unfile is not filed back. Where the
  removal raised and had not landed, a track you take off there yourself before the next
  organize cannot be told from the mirror's, so if rekordbox files it there it is put back
  once. If the removal's own call raised after it landed, a track you put back on Tidal before
  the next organize is taken off again unless rekordbox files it there. And if Tidal still
  serves the list from before the removal to the next organize, the one after can read the
  removal as yours, so read its `mirror-edits` lines.
- A track Tidal refused to add to a mirrored playlist is checked once each
  organize, one read per track on the plan's request line. When Tidal no
  longer has it or will not play it, its row is matched again by its ISRC:
  a current release Tidal plays, checked with one more read, is added,
  counted under `withdrawn, matched again`, and
  a row with none is named under `unmatched` and counted under `withdrawn,
  unmatched`, not asked again until the row changes or `--rematch`. A track
  Tidal still serves stays under `refused before`.
- A dated label playlist older than `labels.new_playlist_age_days` (30) is
  listed; `label heard` merges it, and removes it unless Tidal counts tracks on
  it that it does not list: those have no name to merge by, so the playlist
  stays, as it does while Tidal gives no count or one below what it lists, and
  running it again adds nothing twice.

### Keep the library tidy

```bash
crate route inbox --rehearse      # the filing on a copy, recorded
crate route inbox                 # file the intake folder into the taxonomy
crate route unplaced              # tracks no tree places
crate route resort --rehearse     # the adds on a copy, recorded, no job queued
crate route resort                # after a genre or energy change, additive
crate converge                    # does each tree match the database
crate rebuild --tree TREE_ID --actor YOUR_NAME
crate audit coverage EXPORT
crate audit duplicates EXPORT
crate audit titles [--limit N]   # every title missing or disagreeing in its head
crate audit vocals [--limit N]   # every track not vocal tagged right
crate report library EXPORT
crate report intake-aging EXPORT
crate report genres
crate repair paths
crate repair numbers [--playlist NAME] [--rehearse]
crate repair rows [--rehearse]
crate repair records [--apply]    # an old account credential, out of Cratekit's own records
crate inbox rotate
```

- `route inbox` and `route unplaced` take `--export` for a tree still on the
  bridge and write `<name>_routed.xml` or `<name>_placed.xml` beside it.
  Without it `route inbox` is always rehearsed (U1194): `--rehearse` files the
  same plan on a copy, and an apply with no equal rehearsal is refused
  `rehearsal-required`.
- `route resort` shows every addition at `route.resort.apply` and files only
  the routing tree; the old membership stays and is named, and so does every
  playlist its check could not compare. It is rehearsed before every apply:
  `--rehearse` writes the adds on a copy through the job's own engine, inline,
  and an approved plan no equal rehearsal covers is refused before anything is
  queued (U1138, with the visit's verbs above). A track whose file is under
  the tools folder, `library.tools_dir`, or whose genre is punctuation alone,
  as a separator's row of hyphens is, is filed into no tree by `route resort`,
  `route inbox` or `rebuild` (U1169), and the resort's gate names each under
  `left alone`; a track with no genre still lands in Electronica / Other, and
  one filed before U1169 stays where it is and is counted left behind.
  `crate adopt move`
  moves a track from the sub it holds to the one its file names, adding
  before removing. After `tag set`, `tag rows` or `tag suggest` (and so `tag
  campaign`) it also takes each row that run gave a new genre out of the genre
  folder the tree filed it in under its old genre, Electronica / Other for a
  row that had no genre or one too coarse to be a genre, and
  into the new genre folder's energy band when `adopt apply` has not filed it
  there yet. It leaves the old folder's `with vox`, genre sub (Rominimal and
  the like) and Favorites with the band; a playlist you made there (Candy
  among them) is never touched, and a track one still holds keeps that
  folder's Favorites, which mirrors every playlist of its folder. A `with
  vox`, genre sub or Favorites there that the move would leave, renamed in
  rekordbox, lists the row as held under another name and moves nothing for
  it until the name is put back. Only
  that folder is asked, and only for rows those verbs changed or `adopt
  backfill` offered, so a track you put in another genre folder by hand is
  otherwise left where it is. Every move is rehearsed first (U1178): `crate
  adopt move --rehearse` makes the moves on a copy of the database, reads
  every track back and checks the copy, and the gate shows `plan writes`,
  `rehearsal requirement` and `rehearsal_verdict`; an approval with no equal
  rehearsal of today's code is refused `rehearsal-required` before anything
  is queued, and the queued job is held to the same rule.
- `converge` only reports. `rebuild` is the one repair for an unconverged
  tree, except a tree whose differences are `untagged` (below), which no
  rebuild repairs; naming INBOX asks `rebuild.accept`. The code asks no rehearsal
  of a rebuild, because it is recovery (U1196). A driven rebuild names what it
  left behind and every playlist it could not compare, as `route resort` does.
- The `vox` My Tag files a track into its genre folder's `with vox` on a
  calibrated library, the same for `adopt apply`, `rebuild`, `route resort`,
  `route inbox`, `converge`, the account's mirror edits and `analyze adopt`,
  which files a row it gives `vox` in the same write (U1158); the file's vocal
  score does not. A track in `with vox`
  whose file clears the vocal cut and whose row carries no `vox` tag reads
  `untagged:BUCKET/with_vox:ROW` in `converge`, after a line counting them,
  a difference but not a leftover: `route resort`'s gate counts it under
  `vocal untagged`, apart from `left behind`, and a driven `rebuild` or
  `route resort` warns `vocal-membership-untagged`, naming each. Settle one by
  tagging it, `crate metadata mytags-vocals --apply`, which since R-2277 also
  tags a row whose tag was taken off and so reads marked removed, unless a hand
  No stands for it (a tag taken off by hand in rekordbox after a vocal run read
  the row is one, U1026), or in rekordbox, or by
  taking it out of the playlist; then `converge` again. A track moved on the
  account keeps or joins its new folder's `with vox` by its tag and leaves
  the old one, so the next `route resort` adds nothing back; an `untagged`
  one moved within its folder keeps that folder's `with vox`, listed under
  `keeps untagged` on the gate, until it is tagged or taken out. With no vocal
  calibration neither the score nor the tag is read, so a band changed on the
  account, by an answer in Sift or by `tag energy` keeps the folder's `with vox`
  the track holds and joins none (R-3325), a No vocals answer beside it taking
  off the `vox` tag alone; a track moved to another genre still leaves the old
  folder's. `route inbox`
  reads the tag before its gate and warns `inbox-vocal-untagged`, naming each
  intake file that clears the cut and whose row carries no `vox` tag; it goes
  in without `with vox` until `crate metadata mytags-vocals --apply` tags it
  and `route resort` files it. Only `route inbox --export` and `route
  unplaced --export`, which read an export and no database, still file `with
  vox` by the vocal score, the rule a landing writes the tag by.
- `audit titles` and `audit vocals` read the whole collection off a copy of
  the database, and each file, and write nothing; both refuse while rekordbox
  runs. `audit titles` sorts every row as `agrees`, `differs` (the head's key
  or tempo is not rekordbox's), `no-head` (rekordbox has a key or a tempo for
  it), `no-head-unanalysed`, `tag-differs` (the row's title and the file's
  title tag disagree about the head), `tag-unread` (the title would agree or
  be unchecked, but its file was not found or its tags could not be read) or
  `unchecked` (a head with nothing to check it by), and notes a near head, one
  the parser does not read as leading. `crate analyze adopt` corrects a
  `differs` row, and stamps a `no-head` row rekordbox gave both a key and a
  tempo, on the landed rows, or on every analysed row with `--library`. `audit
  vocals` sorts every row by the tagger's own answer, as `agrees`,
  `untagged-vocal`, `tagged-under-cut`, `no-level`, `hand-differs` (a phone
  answer and the `vox` tag disagree), `file-unreadable` or `no-file`; `crate
  metadata mytags-vocals --apply` tags an `untagged-vocal` row that never
  carried the tag. A `no-level` row names rekordbox's own vocal reading, read
  as adopt reads it: the level it would take at the strength floor and
  whether that clears rekordbox's cut, which `crate analyze adopt --library`
  gives it (`read`), or `outside-root` when its file lies outside the library
  root, which adopt leaves; or why there is none (`not-analysed`, `absent` for
  a row analysed with Vocal off, `missing`, `unreadable`), counted under the
  summary's `no_level`. Each lists the rows to act on, every line opening with the
  track's artist and title, up to `--limit` (200), and ends with a line
  counting every kind whatever the limit.
- Audits and reports are read only. `audit duplicates` never deletes and
  remembers intentional alternates. `report genres` names genres with 50 or
  more tracks and no top level folder.
- `repair paths` proposes a shorter name for each file rekordbox would reject
  (over the path budget, or repeating its title); accept or reject each with
  `review resolve`, then `repair paths --apply` renames the accepted ones,
  never a file the collection references.
- `repair numbers` numbers the live rows of a playlist 1 to N in the order
  rekordbox shows them, for every playlist under the folders Cratekit writes
  (BY GENRE + ENERGY, INBOX, INSPIRATION, Record Labels, Sets and Long Tracks,
  each Custom Playlists year, and the Favorites folder when one live playlist
  carries the favourites' name) and any you name with
  `--playlist`, never another app's folder. rekordbox's Remove from Playlist
  takes out the row whose stored number equals the row's shown position, so a
  playlist numbered with gaps loses the wrong track when you remove one by
  hand. Each playlist is shown with its row count and how far its numbers run,
  at `repair.numbers.confirm`; no track joins or leaves. It is rehearsed before
  every apply that writes, as `repair rows` and `repair link` are (U1180):
  `crate repair numbers --rehearse` writes the same plan on a copy of the
  database, reads it back, checks the copy and records the digest, nothing in
  the library written; each gate shows `plan writes`, `rehearsal requirement`
  and `rehearsal_verdict`, and an approval no equal rehearsal of today's code
  covers is refused `rehearsal-required`, whoever answered, naming the command
  that rehearses it. A plan that writes nothing is asked as before and needs
  none. A playlist holding a
  row whose removal mark cannot be read is shown and left alone. `crate
  doctor`'s `library.playlist_numbers` line counts the playlists it would
  number. Every track Cratekit adds to or removes from a playlist (`adopt
  move`, `inbox analyzed`, `sync pair`, `favorites refresh`, `organize`, a
  landing) now leaves that playlist 1 to N, its removed rows at 0. `sync
  removed` keeps rekordbox's own Remove from Collection rule, which lowers the
  rows after a removed track but leaves an older gap, and a playlist no
  write touches keeps the gaps older versions left, so run the repair once,
  and again whenever the doctor line counts one.
- `repair records` looks through Cratekit's own records for an account
  credential an older version kept: the address of a request the provider
  refused, with the account's session identifier in it. Plainly it counts, for
  each kind of record, how many hold one, and changes none of them. `--apply` takes
  it out, keeps every other word of the address and the record, and counts
  again. It prints counts and kinds alone, never a value, an address or a track.
  - It rewrites why a job or a track failed, the job reports, the downloads'
    quality records, the label sync record, the review queue, the leftovers
    log, and any other record Cratekit rewrites under a lock. A database keeps
    nothing in its unused space or its log afterwards.
  - It names and leaves what a job was asked to do, an identity other records
    use, a record a stored digest may cover, a log, a run record, a download's
    saved tail, a file a stopped write left behind, and a file or folder it
    cannot read. A drive that is away is said, never counted as clean.
  - It refuses with nothing written while a job runs or another command holds a
    record it would write; wait, then run it again. A run stopped part way
    leaves every file readable, and the next one finishes.
  - It never opens a backup, a snapshot, the rekordbox database or a music
    file. A backup or snapshot taken before still holds what it held, and nothing
    is signed out.
- `inbox rotate` moves a batch older than `reports.intake_stale_days` (30),
  counted from the last landing that added tracks to it,
  into `INBOX / Archive / <year>`, the year of the batch's creation, making
  the year folder when it is absent. It then removes an archived playlist
  that a landing made, never a track, for one of two reasons (U1232): one
  playlist elsewhere holds every track of it, at any age, or
  `reports.intake_expired_days` (90) have passed since its newest landing.
  A playlist in INBOX or its Archive, in the genre or the label tree, of the
  Favorites, named as a month of them, `Sets and Long Tracks`, another app's, a smart one, or one in a
  deleted folder never counts as that one. Only the playlist goes: every track
  stays in the collection and in every other playlist. The screen names each
  one, why, and the playlist that holds its tracks, which is read again as the
  removal is written. One you made by hand, one that was there before the first
  landing that names it, one with no date, one paired with an account playlist, and every one while a session record cannot be read, is
  kept and listed; so is a year folder left empty, which you may delete in
  rekordbox. A batch it moves on one run is judged on the next. When the
  account playlist of a removed one gains a track later, its landing makes a
  new INBOX playlist. The rotation also moves the old layout over by itself: a playlist loose in
  Archive is filed into its year, a folder named `Old` under INBOX is renamed
  `Archive` when there is none, and when both are there Old's playlists are
  filed into Archive's years and the emptied Old is listed for you to remove
  in rekordbox, never removed by the rotation. A playlist with no creation
  date stays where it is, listed. Archive and its years are never mirrored to
  the account. In the same commit it leaves INBOX reading newest playlist
  first by when it was created, or, for an account playlist a later landing
  added tracks to, by that landing (U1217; a tie to the higher ID), then
  `Archive`, then `Analyze`, a work list and not music to play, last (U1248),
  Archive reading its years newest year first, and each year newest first, so a
  batch lands at the top of its year (U1119); a folder of your own under INBOX keeps its place and is listed so.
  A run with nothing to move or file but a folder out of order plans the
  reorder alone; the screen's `order` line counts the rows repositioned in
  each folder. Every write is a change on the rehearsal rule: run `crate inbox
  rotate --rehearse` first, or an apply is refused `rehearsal-required`.
  `--if-writes` ends a plan that writes nothing with no question. `inbox refill --pass
  PASS` refills a pass's mirrored INBOX playlists from the account, and `inbox
  refill --jobs JOB [JOB ...]` those a landing or `inbox split` gave jobs
  named by hand (U1171). It is on the rehearsal rule (U1180): each track it adds
  is an add, and each row its playlist already holds that the write renumbers a
  change, a removed row among them, so a playlist you emptied by hand in
  rekordbox is refilled after `crate inbox refill --pass PASS --rehearse`, and
  one that only gains tracks reads `skipped`. A track you take off the
  playlist after a rehearsal makes a gap that rehearsal never closed, so the
  gate asks for another, as `intake inspiration`'s does. `crate
  report intake-aging` reads every playlist in INBOX's Archive and its years,
  or in an `Old` not yet moved over, as `kept`, never stale, expired, undated
  or failed, whatever its age or date.

**Adopting an existing library.** `crate adopt scan` queues a census; `crate
adopt apply` shows the plan at `adopt.apply.approve` and files tracks and
writes their genre tags. It is on the rehearsal rule (U1096): the gate shows
`plan writes`, `rehearsal requirement` and `rehearsal_verdict`: each
membership it inserts an add (one already held is neither), and each row
already held in a playlist it inserts into, its genre Favorites among them
where a favourite it files joins, that a commit moves as it closes that
playlist's gaps a change; an apply the
rule requires a rehearsal for is refused `rehearsal-required` before a job is
queued, and again by the job if a gap appears after. The approval only queues
the job: nothing is written until it is run, and the answer's
`approved-not-run` warning gives the command, `crate --run RUN_ID adopt apply
--job JOB_ID` (U1213), as `adopt move`, `route resort`, `tag retag`, `export
playlist`, `sync favorites` and `sync all` do. An adoption the library has
moved under by the time its job is run closes as `decision-stale` with nothing
written, so run `crate adopt apply` again; one another run already applied
finds everything filed and settles; and while a file it could read then cannot
be read, it refuses and stays queued. `crate adopt apply
--rehearse` files the plan on a copy and records it under the plan's digest
and its gaps, and `--if-required` answers `skipped` and copies nothing when
no rehearsal is required; a plan that only adds is filed on handles marked
adds only. `crate organize`'s adoption is rehearsed with its rekordbox side, every time (U1194). A row whose file resolves outside `library.root`,
such as rekordbox's own sampler presets made readable by a
`location_prefix_map` rule, is counted `outside-root`, excluded, and named
under `outside_root` at the gate; adoption, `adopt move` and the genre moves
leave it alone, and the tag verbs still read it. A row the genre tree leaves
alone (U1169), its file under the tools folder (`library.tools_dir`,
`Music/Tools` under the root unless set) or its genre punctuation alone, as a
separator's row of hyphens is, is counted `left-alone`, excluded, and named
under `left_alone` at the gate, so neither `adopt apply` nor the filing after a
landing files it, and the landing's screen shows it placed nowhere, left alone;
a plan with none digests as it did before. A row inside the root that
cannot be placed still fails the whole pass.

**The genre moves recorded before U1117.** Until U1117 only `tag set`
recorded the folder a row leaves, and only where its old genre named one, so
a track filed in Electronica / Other while it had no genre, and given one
since, sits in its proper folder and in Electronica / Other besides. `crate
adopt backfill` lists every row Electronica / Other holds whose genre names
another folder, and offers one only when Cratekit wrote that genre: the row
still says what Cratekit last left (a change made by hand in rekordbox reads
`changed-by-hand`, and a row with no baseline `no-baseline`), its file carries
the same one word (`file-differs` otherwise), a genre write by a verb in the
tag write log, the file's genre hand mark (`tag set`, a `tag suggest --set`
pick, the phone) or an accepted `tag retag` answer of that genre is on record
(`no-write-on-record` otherwise), and no `tag rows` copy of a hand change is:
a change made by hand in rekordbox that `tag rows` copied to its file, with the
hand mark, reads `copied-from-a-hand-change` and is never offered. A session
record that cannot be read could hide such a copy, so on that run only a `tag
retag` answer counts, every other row reads `no-write-on-record`, and the
answer says so (`adopt-backfill-records-unread`). Rows that
still need a genre, and rows whose genre is Electronica / Other's own, are
counted and not listed. The gate, `adopt.backfill.approve`, records the
offered rows as leaving the folder for `crate adopt move` and writes nothing
else, inside a session a restore takes back. Every entry is a removal the
move will make, so it is on the rehearsal rule as a plan of changes: an
apply is refused `rehearsal-required` until `crate adopt backfill --rehearse`
has written the same plan on a copy with today's code. Then run `crate adopt
move`, which adds each track to its new folder before taking it out of
Electronica / Other.

**Genres.**

| Verb | Does |
|---|---|
| `tag backlog [--catalogue]` | Sorts every row adoption leaves under needs genre, and any such row whose file is outside the library root, by cause, names the verb that settles each and one question per genre word no folder takes; writes nothing. |
| `tag campaign [--alias WORD=GENRE] [--folder WORD] [--leave-word WORD] [--catalogue] [--rehearse] [--rehearsed DIGEST]` | Applies the backlog under one gate: `tag rows`, `tag suggest` at the floor, the answered words, then `tag rows` again; writes file and row, and names `route resort`. An apply needs `--rehearse` first. |
| `tag rows [--leave ID] [--rehearse]` | Writes each row's genre from its file where they disagree, except a row whose genre was changed by hand in rekordbox, whose genre is copied to its file with the hand mark instead. A row it moves out of a genre folder, Electronica / Other for one that had no genre or one too coarse, is recorded for `adopt move`. |
| `tag suggest [--band] [--leave ID] [--set ID=GENRE] [--catalogue] [--playlist PATH] [--rehearse]` | Suggests a genre for rows with none, from artist, folder and optionally the catalogues, across the library or only the rows named playlists or folders hold; writes file and row, and records each row Electronica / Other holds as leaving it for `adopt move`. |
| `tag set GENRE [--row ID] [--rows-from FILE] [--playlist PATH] [--leave ID] [--rehearse]` | Gives the rows named a genre the taxonomy declares, over the one they carry; writes file and row, and names `adopt apply`, and `adopt move` where a row leaves a genre folder, or names a row whose file is outside the library root as one neither files. |
| `tag retag FOLDER` | Replaces a genre too coarse to be final, never one set by hand. |
| `tag remap` | Rewrites genres a tag job filed by a mapping the taxonomy has since changed, never one set by hand. |
| `tag measure [FOLDER] [--sample N] [--floor N] [--seed N]` | Measures how well a small model trained on the library's own tracks names a genre, beside `tag guess`'s rule and the commonest genre; writes no genre, only its report and its kept listening. |
| `tag second GENRE \| --clear (--row ID \| --rows-file PATH \| --playlist PATH) [--leave ID]` | Sets or clears a second genre on chosen files, which files each track into that genre's folder too, in its own energy band; writes no row. |
| `tag peak ROW... [--from-playlist PATH] [--clear] [--leave ID] [--rehearse]` | Marks chosen tracks Peak by hand, or clears the mark, on each file, and moves each track between its energy band and its genre's Peak playlist; writes file and tree, never an energy level. |
| `tag energy low\|med\|high ROW... [--from-playlist PATH] [--leave ID] [--rehearse]` | Puts chosen tracks in Low, Med or High by hand: the nearest level inside the band and its hand mark on each file, any Peak mark taken off, and each track moved to that band's playlist; writes file and tree, never a genre. |
| `taxonomy alias WORD GENRE [--folder]` | Saves an unplaced genre word as an alias of a genre folder and retags the files whose one genre is that word. |
| `taxonomy folder WORD [--like GENRE]` | Makes the word a genre folder of its own with energy bands, copying family, tempo window and rating. |
| `taxonomy upgrade` | Adds the classes, buckets, source vocabulary tables (`[vocabulary.discogs]`, `[vocabulary.deezer]`) and the Peak band (`[energy.peak]`) the shipped template has and your copy lacks, never changing one your copy holds. A table you hold gains only the rows shipped after it, and only for a word no row, alias or tagging rule of your copy answers and a folder it has. |

**Three genre writers are rehearsed first (U1179).** `tag rows`, `tag suggest`
and `tag set` rewrite a genre in every item, so each gate shows `plan writes`,
`rehearsal requirement` and `rehearsal_verdict`, and an `apply` with no equal
rehearsal of today's code is refused `rehearsal-required`, whoever answered,
with nothing written. The refusal names the command to run, the same verb and
flags under the same run with `--rehearse`, for example:

```
crate tag set "Deep House" --row ID                      # shows the plan and its gate
crate --run RUN tag set "Deep House" --row ID --rehearse # the rows on a copy, recorded
crate run decide RUN tag.set.confirm apply
crate --run RUN tag set "Deep House" --row ID            # writes it
```

The rehearsal writes the plan's genres to the rows of a copy of the database,
reads them back and checks the copy. It writes no music file and nothing in
your library, and it says how many files it left unwritten: writing a file's
own tag is the one part only the apply does. `tag suggest --catalogue
--rehearse` asks no catalogue. It reads the answers the plan kept, and refuses
`decision-stale` when one is no longer kept. A plan that has changed since its
run's gate refuses `decision-stale` too, and a plan with nothing to write
rehearses nothing. An apply after an equal rehearsal that wrote every file and
row records the verb as proven. `tag campaign` writes genres through its own
gate and needs its own rehearsal, below; `swipe apply` writes through its own.

**Measuring a genre model (U1203).** `crate tag measure` answers one question,
whether a small model that learns from your own tracks could name a genre well
enough to build on. It writes no genre, opens no database, asks no service and
sends nothing anywhere. It needs the vocals extra, whose network turns each
track into 2,048 numbers saying how it sounds, and prints the install command
when the extra is missing.

It learns only from genres a person or a catalogue gave. A genre `tag guess`,
`tag suggest` or `tag campaign` wrote is never learned from or scored against,
nor is one on a file every catalogue missed, a record label's genre, a file with
two genres, or a word too broad to be a genre folder; the report counts each. A
guess is known by this machine's tag write log, which goes back 90 days, and is
followed through a rename by the words of the file's name; the report counts one
it cannot follow. A file whose genre has no record of who gave it, which an old
guess would be, is measured apart, and the report gives the figures without those
files, which decide, and with them.

Tracks are dealt into five parts, and each part is named by a model taught on
the others, with every track taken out first that shares an artist, a guest, a
remixer or a title with one being named, as the tags spell them. The report, `genre_measure.md` in the library's state folder,
gives the share right overall and for each genre, the pairs it mixes up most,
and how often it is right and how much it leaves unanswered when it may answer
only at a given confidence. The same tracks go to `tag guess`'s rule, each with its
own genre hidden and the rest of the library's genres as they are, and to always
saying the commonest genre. The rule is given no playlist, where a sync pass also
gives it the ones a track came in with, so in a pass it may do better. A model that does not beat both is reported as not worth
building on. A genre with fewer than 30 tracks (`--floor`) or five artists is
named and left out of the figures.

```
crate tag measure --sample 300   # listens to 300 tracks, and says the seconds each took
crate tag measure                # the whole library, keeping what was already heard
```

A `FOLDER` measures the tracks in it alone; the rest of the library is still read,
for the rule.

Listening is the slow part, so each track's numbers are kept as they are made, in
`genre_features.jsonl` beside the report. Stop the run whenever you like and run
it again: only the tracks not yet heard, or changed since, are heard. The same
kept numbers and the same `--seed` give the same figures.

**Giving chosen tracks another genre.** `tag set GENRE` is for tracks you
decide belong in another genre folder, whatever genre they carry now. Name the
rows by content identifier (`--row`, repeatable), by a file of identifiers one
a line (`--rows-from`, blank lines and anything after a `#` skipped), or by a
playlist's path from the top of the tree, each name joined by ` / `
(`--playlist "INBOX / Picks"`); a folder whose own name holds ` / `, as a genre
folder's often does, is written as it is (`--playlist "BY GENRE + ENERGY /
House / Funky House / Disco / High"`). A path that names no plain playlist, or
two nodes, refuses. The genre must be one the taxonomy
declares as a genre folder files by, and is refused before anything is read
otherwise, with the taxonomy's own reason (too coarse, filed by no exact
declaration, or no row of its own in a folder that files by source genre) and
the genres that work: first those nearest the word, a folder's own when the
word names the folder, then every other. The refusal's detail carries
`reason`, `offered` and `usable`. A `tag suggest --set` pick and a batch given
to `swipe record` are refused in the same words, and a phone is sent the
reason alone (U1214). It reads the backup acknowledgment, then shows every
named row with its genre on the row and the file, what changes, and the genre
folder it leaves (the one the tree files it in under its old genre) at an
explicit gate (`tag.set.confirm`); a row is left and named when it has left
the collection, its file is missing or unreadable, its file holds several
genres, it already carries the genre on both and its file is marked set by
hand, or `--leave CONTENT_ID` holds it. The run that applies takes the plan
again and refuses `decision-stale` if anything moved. It writes the file's
genre tag with its hand mark, and then the row's genre, and nothing else.

**Suggesting genres for one batch (U1153).** `tag suggest --playlist PATH`
offers only the rows the named playlist holds, by its row id or its path from
the top of the tree as `playlist add` takes one (`--playlist "INBOX / New
Batch"`); a folder takes every playlist under it, and the option repeats. Every
other row still votes, so a row is suggested exactly as a whole library run
would suggest it. A path that names no playlist, two nodes, a removed or smart
playlist, or a folder holding no playlist refuses before any catalogue is
asked; a smart playlist under a named folder is passed and listed at the gate
under `scope`. `--leave`, `--band` and `--set` work inside the scope as they do
across the library, and an identifier outside it is named as matching nothing
in the scope. The scope is part of the plan's digest and is kept on the run,
so `crate --run RUN tag suggest` plans the same scope with no `--playlist`
given, and a continue naming another scope refuses
(`review-selection-invalid`) rather than widen it.

**A genre you set by hand stays set (U1025).** Every genre you choose, with
`tag set`, with a `tag suggest --set` pick, or on the phone through `swipe
apply`, is written with a hand mark in the file, a `CratekitGenreHand` tag
holding the day it was set. A file that already carries the genre you name
but no mark takes the mark alone, and its row is not written. No automatic
pass changes a marked genre: `tag retag` passes over a marked file however
coarse its genre (`set-by-hand`) and never asks about it, and `tag remap`
leaves it (`set-by-hand`) even when it carries the word a tag job wrote. The
passes that only fill a blank genre do not ask the mark; an unfile carried in
from the account clears the mark with the genre, so they meet one only on a
file whose genre was cleared some other way. A mark is changed only
by choosing again, with `tag set` or the phone, which marks the new genre;
an edit on the account that `organize` carries in, and a `taxonomy alias`
that renames the word, are your own acts and still change it, and the mark
stays, except that an unfile clears it. A genre you accept on a `tag retag`
review question is not marked yet, and a `verified` tap on the phone marks nothing.

**A genre or vox you change by hand in rekordbox stays changed (U1026).**
Cratekit keeps a record of each row's genre and vocal My Tags as it last
left or saw them. `tag rows` reads a row that now says another genre
than that record, and another than its file, as changed by hand
(`changed-by-hand`): it never writes over the row, and copies its genre to the
file with the hand mark, so no later pass changes it either; a genre made blank
by hand, or one whose file holds several genres, is only left. Every Cratekit
writer of a row's genre or vocal tags moves the record, so its own change never
reads as yours. `metadata mytags-vocals` reads a `vox` taken off by hand as a No
vocals answer and one put on as a Vocals answer, over the score and over an
older phone answer; neither it nor `swipe apply` ever adds back a value you
took off, a gender among them, and a Vocals answer given on the phone after you
took `vox` off reads `no effect` with that reason (R-3366). A row with no
record yet, every row on the first
run, is judged as before and counted as not judged (`unjudged`), and a
database put back from an older copy by hand is judged the same way, since its
rows would otherwise all read as changed. A restore of a Cratekit session puts
the record back with the rows. An unreadable record refuses
(`row-baseline-unreadable`); deleting it starts the record again. A restore of a
`tag set` session puts each file's mark back as it was.
When the library has no genre row for the word yet, as for a genre folder you
have just added to the taxonomy, the gate shows `genre_row` as `mint`, a run whose gate was declined says so
(`set-genre-row-to-make`), and the apply makes the one genre row on the
commit that links the first rows to it, and only if a row is written; nothing
in rekordbox needs doing first, and a restore of the run's session takes the
row back with the rows. A file that will not
take the genre keeps its row's old genre and the run ends refused under
`tag-set-unwritten` after the rest landed. A restore of the run's session puts
the rows back and each file's old genre. Then run `crate adopt apply`, which
files each row in the new genre folder by its energy band, and, where the gate
showed a row leaving a genre folder, `crate adopt move`, which takes it out of
that folder's energy band, `with vox`, genre sub and Favorites; the run's
answer names what applies. A row whose file is outside the library root is
written and named as one neither verb files or moves, since adoption leaves it
alone. Where adoption held a row back (it still sat in a
band of the old folder that the new genre's folder also claims, as R&B's bands
are for Soul), `adopt apply` files nothing for it and the move files its band:
the next `crate adopt apply` then files its `with vox`, and `crate favorites
refresh` its Favorites. A playlist you made in the old folder, Candy among
them, keeps the row, and so does that folder's Favorites while one does.

**The Peak band.** Every genre folder that splits by energy can hold a Peak
playlist beside Low, Med and High, for the peak of the night: `Peak`, or
`Peak Energy` in a folder whose bands are labelled that way. NO ENERGY LEVEL
FILES A TRACK INTO IT. The energy measure tops out, so it cannot tell a peak
track from a high one, and the call is yours: a track is Peak when its file
carries the Peak mark (`CratekitPeakHand`, the day you set it, which rekordbox
does not show). `crate tag peak 1234 5678` marks the rows named, and
`crate tag peak --from-playlist "Sets / Peak Time"` every track of one
playlist, named folder by folder, which is only read. Behind
`tag.peak.confirm` it writes the mark on each file and, in the same write,
moves the track in each genre folder that files it from its level's band into
that folder's Peak playlist, making the playlist the first time a track there
is marked, so a folder with no peak track shows none. `--clear` takes the mark
off and moves the track back to the band its level names. The energy level is
never changed by either, so a Med track you mark is filed Peak and returns to
Med when you clear it. The gate lists every chosen row with what it leaves,
joins and makes, and why any is left: a row gone from the collection, a file
that cannot be found or read, a file with no genre, a genre whose folder
has no energy split (Chill / Ambient, say), which has no Peak band and is
named, or a place the write cannot reach, because the genre folder is not in
the tree yet (`route resort` makes it) or two playlists there share the
place's name (settle that in rekordbox). Such a row is left whole, its file
unwritten, so a file is never marked with nowhere to file it. A clear takes
the track out of every Peak playlist it holds, one in a folder its genre no
longer names too. `--leave ID` holds a row out.

Every write is rehearsed first. Run the same command with `--rehearse`: it
takes the plan again on a copy of the database in a scratch area of its own,
moves the memberships there, checks the copy and records the plan's digest,
writing no file and nothing in the library. Then run it without `--rehearse`
and answer the gate, which shows the rehearsal's verdict; an apply with no
equal rehearsal is refused `rehearsal-required`. A run that stopped half way
is finished by running it again. `crate restore run` of its session puts the
memberships and each file's mark back.

No automatic pass sets or clears the mark, and every one files by it: a
landing's analysis and `analyze restamp` write the energy level and leave the
mark, `analyze adopt` leaves it, and `route resort`, `rebuild`, `adopt apply`
and the filing after a landing file a marked track Peak. `adopt move` moves a
marked track from its level's band into Peak, and takes a marked track out of
a Peak playlist only with its genre, when you gave it another one. Sift's
Peak button marks a track as `crate tag peak` does, at `crate swipe apply`
(U1126), and a phone's Low, Med or High answer or `crate tag energy` on a
marked track takes the mark off and files the track in that band, so the latest
answer always says where it is.

A track you drag into a Peak playlist in rekordbox without marking it is
never taken out by an automatic pass: `adopt move` names it as left. It is
not protected from your own answers, though: a phone's band answer, `crate tag
energy` or an edit on the account that puts it in a band moves it there, and the next `route
resort` also adds it to its level's band. Mark it with `crate tag peak` to
keep it Peak. A library set up before the band shipped gets it with
`crate taxonomy upgrade`.

**A band set by hand.** `crate tag energy low 1234 5678` puts the tracks named
in Low, and `med` or `high` in that band; `--from-playlist "Sets / Warm Up"`
takes every track of one playlist, which is only read, and `--leave ID` holds a
row out. It is what a Low, Med or High answer in Sift does, from the terminal,
for a track Sift does not deal again. Behind `tag.energy.confirm` it writes the
energy level nearest the file's own inside the band, with the hand mark that
keeps `analyze restamp` and a landing's analysis off it, takes a Peak mark off,
and moves the track to that band's playlist in each genre folder that files it,
out of any other place in the genre tree that routing does not file it into, in
one write. With no vocal calibration on the machine, a `with vox` it holds in
such a folder stays, and none is joined. The gate lists each playlist it leaves and joins. A track already in the band gets the mark alone. No genre, title,
tempo, beat grid or key is written.

A row that cannot be filed there is left whole and named with why, and the rest
are written: gone from the collection, a file that cannot be found or read, no
genre, a genre routing leaves out of the tree, a genre whose folder has no
energy split, no level that files into the band, or the band's playlist not in
the tree of a folder that files the track (`route resort` makes it) or there
twice (settle that in rekordbox). Every write is rehearsed first, as `tag
peak`'s is: run the same command with `--rehearse`, which moves the memberships
on a copy and writes no file, then answer the gate; an apply with no equal
rehearsal is refused `rehearsal-required`. `crate restore run` of its session
puts the memberships back, and each file's level, hand mark and Peak mark.

**A second genre folder.** A track can sit in a second genre folder of BY
GENRE + ENERGY beside the one its genre names, with its energy band in each.
`crate tag second "Tech House" --row 1234` writes `Tech House` into the file's
own `SecondGenre` tag (rekordbox does not show it), behind
`tag.second.confirm`; `--playlist "BY GENRE + ENERGY / Deep House / Med"`
chooses a playlist's tracks, named folder by folder, and `--clear` takes the
second genre off. The gate lists every chosen row with its second genre before
and after, which is the undo, and why any is left: a second genre naming the
folder the file's genre already names, or a file whose genre names no folder.
The next `adopt apply` (or `organize --only adopt`) files the track into the
second folder too, unless its file is outside the library root, and from then on `adopt move`, `converge`, `rebuild`,
`route resort` and `favorites refresh` keep it in both, an energy change
moving it in both. This holds for a pair one of whose folders took tracks
over from the other (Soul and R&B): the band of the one is the track's own
band there, never a place `adopt move` takes it out of. A track with one
genre is filed exactly as before. A cleared second genre leaves the track in
that folder until it is taken out there, by hand in rekordbox: `rebuild`, the
remedy `converge` names, adds and never removes. The one exception is a Soul
track's cleared R&B: its R&B band is Soul's split place again, which
`adopt move` takes it out of. Until it is out, `converge` says `differing`
and lists it among the tree's differences as `unexpected:BUCKET/BAND:ROW`, by
the folder's and band's stable identifiers and the track's row, whether or
not anything else is filed into that playlist (the line shows the first 20
entries: a count of the `untagged` vocal memberships first when there are
any, then at most five `not-compared` ones), and `route resort` and
`rebuild` list it as left behind. Under a folder
renamed in rekordbox it is listed the same way when a write recorded that
playlist, or recorded the folder and nothing else is filed into that band:
`adopt apply`, `rebuild` and `route resort` each record the playlists they
file into, `adopt apply` only where nothing is recorded yet. Otherwise it
cannot be tied to one destination: under a renamed folder no write recorded,
or beside a folder a `rebuild` or `adopt apply` made again under the genre's
name, a playlist bearing a name a genre files into (a band, Favorites, a
genre sub) and holding a track the tree files is named
`not-compared:FOLDER/PLAYLIST`, first in a `differing` line, or `converge`
says `not-compared` where nothing else differs, never `matching`. A folder of
your own under the tree's root whose playlists bear such names and hold filed
tracks reads the same way. Look in it in rekordbox for a track its genre no
longer files, or give the folder back its genre's name where no other folder
bears that name (a `rebuild` or `adopt apply` after the rename makes a folder
of that name again) and it is compared. It is not a difference, so a
`rebuild` still clears a tree's flag over it. So no left behind count includes
a track in one: `route resort`'s gate names every such playlist under `playlists
not compared` beside its `left behind` count, and a driven `route resort` or
`rebuild` carries a `playlist-not-compared` warning naming each one, in the
words `converge` uses. A Candy playlist, which a person
fills by hand, is never compared this way.
On the account, an edit inside one of the two folders leaves the other
(below, under Organize).

`taxonomy alias` and `taxonomy folder` keep the old copy beside it under a
dated name and refuse a word too coarse to be a genre (such as `Electronic`),
one already filed, or a genre the taxonomy does not declare. A word that is a
genre folder's name in another case takes only `taxonomy alias WORD "Exact
Name"`, which retags without touching the taxonomy. After an alias, run `tag
rows`, then `route resort`.

**The needs genre backlog.** `tag backlog` reads every row adoption files
nowhere for want of a genre, and a row with the same want whose file is
outside the library root, which adoption excludes as `outside-root`, and puts
each in one cause: its file carries a
genre the row lacks (`tag rows` writes it), no genre on the row or the file
(`tag suggest` weighs it), a word too coarse to be a genre (`tag retag`), a
genre word no folder takes, or a file whose genre could not be read. A row
whose file is not here is in no cause and is counted apart, by why. A row
with no genre is proposed a genre only at `tag suggest`'s `high` band, the
floor, and each proposal names its source (the catalogue that matched and
its own word, or the neighbours) and its share of the votes; with
`--catalogue` the catalogues are asked as `tag suggest --catalogue` asks
them and the answers are kept a week, so `tag suggest --catalogue` reads the
same ones, and a catalogue line counts, for each catalogue, the rows it was
asked about, matched, missed and could not read, and the rows it was not asked
about, among them those it was passed over on once it had refused this
client. The words no folder takes are grouped across spellings and ranked
by rows. Each answer is planned by `taxonomy alias` and `taxonomy folder`
themselves on your active copy, so a word is offered only answers those
verbs take: an alias of the genre folder the rows' artist and folder
neighbours agree on at `medium` or better, its own folder, or left for hand
tagging. Its own folder is recommended when it would file 50 rows or more,
otherwise the alias, otherwise leaving it. Each answer says how many rows it
would move: a folder files a row whose row carries that spelling, or whose
file does and `tag rows` would write it; an alias moves a row whose file
holds the word alone, and only when the library has a genre entry for the
alias's genre. A word already saved as an alias, or another case of a genre
folder's name, has one answer and asks nothing; a word neither verb takes is
named with why. The report ends with the campaign, the existing verbs in the
order that settles the backlog with the rows each moves, the rows left by
hand with what would settle them, any row `tag rows` would move into needs
genre, and needs genre now and after. It opens the database only to read and
writes nothing.

**The campaign.** `tag campaign` applies that backlog under one gate,
`tag.campaign.approve`, in place of five verbs and five gates. Answer each
word the backlog asks about on the command line, `--alias WORD=GENRE`,
`--folder WORD` or `--leave-word WORD`, and give the same answers on the run
that applies; a word the backlog does not ask about, one answered twice, or
an answer `taxonomy alias` or `taxonomy folder` would refuse is refused
before anything is written, and an unanswered word is left for hand tagging.
An answer the taxonomy copy already holds, given again on a later run, is
taken as given. Every word is planned before the gate by `taxonomy alias`
and `taxonomy folder` themselves, and the gate shows every row `tag rows`
writes from its file, every proposal and answer, every file an alias retags
(each audio file under the library root whose one genre is the word, a file
no row names included), the files it leaves or could not read, and the rows
the backlog could not read. The rows that then follow their retagged files
are bound by the backlog's digest and counted in the campaign's steps. Its digest
covers the backlog, the answers and those files, by their path under the
root, and names no copy, so a library, an answer or a file that moved
between the plan and the approval refuses as stale, and a rehearsal on
a disposable copy digests equal to the live plan. The answer also holds only
for the database file its gate showed, so the same plan over another copy of
the library refuses as stale. Then each step runs
through its own verb, planned on the library the steps before it left: `tag
rows` for the rows the backlog served, `tag suggest` at the floor for the
proposals it showed with the genre it showed, each settled word's one answer
and each answered word, each planned again and refused as stale if it would
retag a file the gate did not list, then `tag rows` again for the rows that
follow, never writing a row whose file carries the word in another spelling
than the one the answer filed. A row
the backlog did not show, a routed row `tag rows` would move into needs genre
above all, is never written, and a proposal that appeared or moved once the
earlier steps wrote is left for the next run. A step that refuses stops the
campaign there, naming what landed and what did not run; what landed stays,
and a second run plans only what is left. The report gives needs genre before
the campaign and after each step, as measured. Filing the tracks into BY
GENRE + ENERGY is left to `route resort`, which shows every add and asks its
own gate.

**Rehearse the campaign before you apply it.** Every part of a campaign
rewrites a genre a row or a file already had, or your taxonomy copy, so an
apply is refused `rehearsal-required`, whoever answered the gate and before the
first step runs, until the same plan was rehearsed. The refusal names the
command, with the answers you gave:

```
crate tag campaign --alias "WORD=GENRE"                      # shows the plan and its gate
crate --run RUN tag campaign --alias "WORD=GENRE" --rehearse # the steps on a copy, recorded
crate run decide RUN tag.campaign.approve apply
crate --run RUN tag campaign --alias "WORD=GENRE"            # writes it
```

The rehearsal plans the campaign again on a copy of the database and refuses,
naming the lines that differ, if that plan is not the one read on your library.
Then it runs the same steps there: the rows `tag rows` and `tag suggest` write,
and each answered word saved to the copy's own taxonomy. It writes no music
file and nothing in your library. **One part cannot be rehearsed, and the
report says so**: a row that follows a file an alias retags is read from that
file, and a rehearsal retags none, so those rows are listed as planned and not
rehearsed. Rows a `--folder` answer files are rehearsed, since no word retags
their files. A row you changed by hand keeps its genre, and an apply that writes
another row following a word also copies that genre to its file, if the file
holds one genre: the gate counts each such row, the rehearsal names it, and only
the apply writes it. With `--catalogue` a rehearsal asks no catalogue: it reads
the answers the plan kept, and refuses `decision-stale` when one is no longer
kept. Another answer, another proposal, one more file carrying a word, or a
Cratekit whose write code changed needs a new rehearsal. `--rehearsed DIGEST`
only sets a digest you type beside the plan's at the gate, and never stands for
a rehearsal.

**Removing tracks.** `crate delete review` offers the files behind rows you
removed in rekordbox; confirmed ones go to the system Trash only. Its gate names every file a `trash` answer moves, by artist, title and size, and counts apart a file you already rejected, which it keeps. It refuses
while any active row records a path it cannot resolve, naming each prefix and
the `library.location_prefix_map` rule that would resolve it; rows that are no
local file, rekordbox's streaming rows and `soundcloud:` locations among them,
are left out and counted on the gate. A row rekordbox deletes outright on
Remove from Collection leaves no mark for it to read, so its file is offered
when a Cratekit record names the row: `crate sync removed` or `crate swipe
apply` took it out and recorded it, or a native landing made it, since every landing names the rows
it makes on its session record. Such a removal is numbered the first time a
review sees the row gone, so it is offered once, and the review that takes a
library's first position takes the ones already gone as history. A track no
record names, a hand import or a track landed before landings named their
rows, is not offered when you remove it by hand in rekordbox, so you trash its
file yourself. A restore, a bare metal recovery or a database copied back
takes a landing's rows away as a removal does, so a landed track is offered
only while rekordbox still holds another track of the same landing, or every
playlist the landing made: none of those is in a database from before the
landing. Deleting the landing's playlist in rekordbox does not stop its later
removals being offered while one of its tracks is still there. A landing whose
every track is gone, and whose playlist you deleted, reads as rolled back: its
files are kept, and the gate counts such landings as `landings read as rolled
back` while one holds a removal no review has offered or taken as history. A
landing that made no playlist of its own (every track went to All Favorites
and a month, or a label year, already there, U1121; it joined a batch
playlist already there; a set landed into its playlist from before; or every
track was for a paired playlist in a working folder, U1239) has
nothing left to show it stood once every track is gone, and nothing tells a
removal of its tracks from a restore that took them: its files are kept too,
and the gate counts such landings apart as `landings with no playlist of
their own, files kept`, without naming the files. A file you removed that
way stays on the volume until you trash it by hand.
Landings made before landings recorded each track's identity are offered on
their playlists alone. `crate
sync removed` lists the downloaded tracks you took off their playlist on the
account and, behind its gate, takes them out of the collection first. `crate
tombstone list` shows what was
removed; `--revoke ID` lets that version be acquired again. A tombstone names
the version as a listing spells it, the `KEY - BPM` head the landing stamps on
the title read off, so a track a dislike removed stays out while the account
still lists or hearts it; one recorded with the head on, before that, still
holds its listing back. A removed track
also stays off its label's year playlists: `label playlists` never adds it,
`label heard` never merges it in from a dated playlist (nor a track `label
prune` took off that year), and `label prune` takes it off, a single named for
its track included.

**Review queue.** `crate review list [--queue Q] [--kind K] [--pass PASS]
[--since TIME]`, each row with when it was raised, the verb that raised it and
its sync pass, `review show
ID`, `review resolve ID --verdict accepted|rejected [--option X]` (or
`--where FIELD=VALUE` for many), `review clear ID` to ask again,
`review export PATH` and `review import PATH` (never overwrites a local
verdict).

### Analyse audio and score vocals

```bash
crate analyze run /path/to/folder
crate analyze vocals /path/to/folder [--recursive] [--unscored]
crate analyze restamp /path/to/folder [--recursive] [--scored-by RUN_JOB_ID]
crate analyze calibrate LIBRARY_ROOT --recursive
crate analyze validate /path/to/labelled-folder
crate metadata mytags-vocals [--apply | --rehearse [--if-required]]
```

- `analyze run` needs the `analysis` extra; `analyze vocals` needs the
  `vocals` extra too, and is the one verb that runs the vocal model. Cratekit never writes a beat
  grid, tempo element or average BPM field, in any container; no flag turns
  that on.
- `analyze run` writes energy and a drift to the file's tags, and since U974
  no vocal tag (a level a file already carries stands)
  (`drift` reads `steady`, `variable` or `unknown`; `driftlevel` is the
  spread), and the mark `analyzed` (`TXXX:CratekitAnalyzed`, its MP4 and
  Vorbis twins) in the same write, with a file's stem as its title tag only
  when it has none (the lossy marker set before it when the stem carries
  one), the title the landing lands and `analyze adopt` stamps.
  Since U343 it measures no key and writes no head and no `initialkey`, and
  renames nothing: the key and
  the head come only from rekordbox, after the visit, through `analyze
  adopt`. The tempo is still measured, for the drift (and the `dyn` My Tag
  the landing writes from it), and is reported, never written. It skips a
  file carrying the mark, or a name carrying a head (what a run before U343
  left), so a file measured before or since is never measured again. A
  track's vocal level comes from rekordbox after the visit, through `analyze
  adopt`. By hand, `analyze vocals` scores a folder with the model and names
  it in `voxdetector`, and `analyze vocals --unscored` scores only the files
  `analyze run` measured that carry no `voxlevel`; a file `analyze adopt` stamped keeps a name with no head and
  is skipped by its mark. `analyze restamp` writes the energy tag alone. A
  level you chose on the phone (U1024) or with `tag energy` carries a hand mark, and neither writes
  over it: `analyze run` writes the rest, `analyze restamp` reports the file
  `set-by-hand`.
  Doctor's `install.extras` row says whether `analyze vocals` can run here;
  a sync pass never needs it.
- `analyze run` measures a track's energy exactly as `analyze restamp` does,
  over the same central two minutes (decoded alone, or for a file only ffmpeg
  reads cut from one whole decode), so one file under one calibration,
  measured over the same audio, gets one level from either verb.
  Until U344 the run read the energy from the whole track it decoded for its
  tempo and key, which gave a level one step apart on a track sitting on a
  level's edge. `analyze restamp --scored-by RUN_JOB_ID` leaves out each file that
  `analyze run` job scored at its present name under the calibration active
  now, whose `energylevel` tag still reads that level and whose length did
  not move with the run's own tag write, and restamps the rest. Its JSON
  answer counts what it left out (`progress.left_out` when queued,
  `progress.analysis.left_out` when driven); a job that is not a finished
  run over that folder leaves nothing out, with a `restamp-left-out-nothing`
  warning. The tail passes it; by hand, a restamp without it restamps every
  file as it always has.
- `analyze run` measures tempo, drift and energy in worker processes
  ahead of the one process that writes, as many as the
  machine's memory affords up to its cores less two. The answer's
  `analyze.pool` line says how many ran, in the job's last drive that
  measured any file, and what held the count there: swap
  already in use (1 GB or more refuses a pool, and macOS keeps counting swap
  until a restart), memory 85 percent or more in use, the memory available
  for the batch's costliest track (a long one, or one stored at a high
  sample rate), or the ceiling. One worker means the run was
  serial, and the results are the same at any width.
- `analyze run` reads no key since U343, which took the chroma stage out of
  the run: on the fixed synthetic set with no vocal model
  (`scripts/analyze_stages.py stages --no-vocals`, a flag U974 took out with
  the vocal stages, three passes each on a
  four core Linux container), 104.8 to 108.3 seconds before and 69.5 to 72.0
  after, the chroma and key stage 34.0 to 36.5 of them. Over 300 library tracks the key it
  used to read agreed with rekordbox's own 161 times, and rekordbox's key
  replaced it on two titles in three after the visit, so the run now leaves
  the key to rekordbox. The answer's `head_agreement` records how far the
  run's tempo agreed with rekordbox's (2026-09-30, 299 files) and carries no
  key counts; `scripts/head_agreement.py --analyse` measures the tempo alone.
- `analyze run` runs no vocal model since U974: on the same set (`stages`,
  three passes each, interleaved, on a four core Linux container, the base
  timed with the shipped architecture's untrained weights) the run took 280.6
  to 343.8 seconds before, 209 to 276 of them the vocal decode and model, and
  66.7 to 69.8 after, its decode, tempo, drift and energy the same. On the Mac
  at sitting 94 the vocal half was 87 of 122 seconds over 20 library tracks.
- The analysis reads every file the installed librosa reads exactly as it
  always did. A stereo track is mixed to mono with one add rather than
  librosa's mean, the same samples bit for bit and about a quarter of a
  second sooner each time a track is decoded; on a librosa release Cratekit
  has not measured, librosa's own mix is used. A file libsndfile cannot open, an M4A (AAC or ALAC) on
  librosa 1.0, is decoded through `ffmpeg` instead, into memory, writing
  nothing. On librosa 1.0 an M4A whose audio ffmpeg reports an error in is
  `skipped-undecodable`, as a damaged FLAC is; a cover image it cannot read
  is not an error in the audio. Without `ffmpeg`, `analyze run` settles such
  a file `skipped-no-decoder` rather than `skipped-undecodable`, `analyze
  vocals` gives the vocal reason `vocal-no-decoder`, `analyze restamp`
  settles it `features-unavailable`, and `analyze calibrate` counts it among
  the unreadable tracks, as each does any file it cannot measure. Doctor's `binary.ffmpeg` row names the analysis verbs
  it stops. The extra needs librosa 0.10.2 or newer.
- `--recursive` queues every folder under the one named as one resumable
  job; linked folders are not walked. `analyze run` has no such flag.
- `analyze calibrate` fits only over the whole library walked recursively;
  anything else fails `calibrate.sample` unless `--accept-partial`. The energy
  fit samples 500 tracks at an even stride (`--sample N`); `--vocal-cut`
  sets the vocal cut by hand. `analyze restamp` carries a new calibration
  across the catalogue.
- `metadata mytags-vocals` plans My Tags from vocal scores, a person's
  Vocals or No vocals answer from the phone, or a `vox` put on or taken off
  by hand in rekordbox since the last run (U1026), read first and marked
  `decided`; its totals count the rows it had no record to judge a hand
  change by as `unjudged`. `--apply` stops at the `metadata.mytags-vocals.confirm` gate, which shows
  the plan's digest and counts and takes no inline answer. Answer it with
  `crate run decide RUN_ID metadata.mytags-vocals.confirm apply --actor NAME`
  (or `abort`), then run `crate --run RUN_ID metadata mytags-vocals --apply`,
  which plans again and writes nothing if the digest moved. A plan that names
  no value, none at all or a No vocals answer alone, asks nothing; values
  already on their rows are still shown and asked, and the apply counts them
  `already`. It is on the rehearsal rule (U1180): every tag it writes is new, so
  its gate reads `skipped` unless it adds more than `gates.rehearsal_threshold`
  tags or its write is unproven or changed since its last equal rehearsal, when
  `crate metadata mytags-vocals --rehearse` writes them on a copy first and an
  approval without it is refused `rehearsal-required`. Without
  a current backup acknowledgment `--apply` refuses before the gate.

### Build a set, master a recording

```bash
crate setbuild /path/under/the/library/anchor.aiff --count 8 --role after
crate setbuild --named "Artist Title"
crate setbuild --unowned "Some Track" --key 8A --bpm 124
crate setbuild --from-sets --unowned "Artist - Title"
crate setbuild --from-sets --named "Artist Title" --saved-pages saved-tracklists/
crate setbuild --from-playlist "Crates / Deep Pool" --from-playlist "Crates / Peak Pool" \
  --continue "Sets / Begun" --minutes 120 --shape climb --rows-out set.txt
crate master /path/to/REC001.wav /path/to/REC002.wav --lufs -16 --output-dir /path/to/out
```

`setbuild` ranks owned tracks compatible with the anchor in key and energy,
offline. It reads the library itself and never Cratekit's own state folder,
the download staging folder or the `<staging>-duplicates` folder beside it, so
a rehearsal's working copy, a download not yet filed or a second copy a sync
pass set aside is never an anchor or a pick; an anchor given inside any of
them, where it sits under the library, is refused saying which.

`setbuild --from-sets` answers a different question: what DJs actually played
around the anchor. It takes the anchor the same three ways (a path,
`--named`, or `--unowned "Artist - Title"`, which needs no `--key` here) and
reads two tracklist sources, set79, whose tracklists are identified by machine,
and MixesDB, whose tracklists people edit. 1001tracklists, whose tracklists
people edit too, answers only a signed in browser, so Cratekit never fetches
it: at an attended sitting a person opens each tracklist page that played the
anchor, every mix of its release, in the browser, saves it, and passes the
files or their folder with `--saved-pages PATH` (repeatable), read as a third
source. A saved page holding no tracklist, as the page the site gives anything
but a signed in browser, or a file that cannot be read, is named beside the
other sources' sets. For
every set that played the anchor it reports the DJ, the set's title and date,
the source and address, the anchor's position, and the tracks up to two
positions either side, an entry listed as `ID`, `?` or unknown shown as
unidentified and never matched. The neighbours are then merged by artist and
title, ranked by how many sets played them near the anchor and then by the
nearest position, and each is marked owned, missing or unsure through the
same match `match run` uses. set79 is read with no search, login or cookie:
the anchor's track page is asked for by its name, `Title - Artist` first as
set79 writes most names and `Artist - Title` second, and its sets and their
tracklists are read from there. set79 writes some names title first and some
artist first, so the anchor is found either way round, a name with a version
such as `(Extended Mix)` on one side is read by it, and any other set79 name
is read title first and matched both ways against the library, turned round
when the other order is matched better there, and, when the account's
catalogue cannot match it, asked for the other way round. A title with a
version is also looked for on set79 without it. An owned anchor neither set79
nor MixesDB finds under its full spelling, every artist and its mix, is asked
of them again under its first artist and bare title, said on the gate as
`asked as`; a saved page is read under either spelling. A source that cannot be reached, or whose
page no longer has the shape Cratekit reads, is named in the report while the
other source's sets still show, and a track set79 has no page for is said as
not listed there; with no set found at all the verb refuses, saying whether
both sources were read. Pages are kept for a week, so a second run
on the same anchor asks the sites nothing. `--key`, `--bpm`, `--count`,
`--role` and `--vox-threshold` shape a ranking `--from-sets` does not make, so
each is refused beside it.

Behind the explicit `setbuild.from_sets.confirm` gate it then makes two private
playlists in a `Pairings` folder on the streaming account: `<anchor title>`,
the anchor first and then every track played one position from it, and
`<anchor title> related`, the tracks played two positions away and the other
tracks on the anchor's own release. A track is in one of the two, never both,
owned and missing alike. Each neighbour takes the version its tracklist names;
with none named, the Extended Mix when the catalogue has one, else the
original. A neighbour the strict match refuses, a featured artist or a title
on several releases, is searched again under its first artist and bare title
and picked loosely: the same title, the first artist among the track's, the
version named or else the Extended Mix or the original, never a VIP, a rework
or a remix nobody named, and of two copies of one version the one not on a
compilation. A loose spelling you accepted in review is used as it was
accepted, and one you rejected is never picked. Each loose pick and the other
copies it chose between are shown on the gate under `loose picks`, and written
only when that gate is answered `apply`; a row you settled in review under
its tracklist spelling is never picked loosely. One still unmatched is named on the gate and left out.
Answered and continued (`crate run decide <run> setbuild.from_sets.confirm
apply --continue`), the run writes the plan its gate showed: the tracks the
catalogue matched when it planned are kept on the run, so the continue reads
no set page and searches nothing, and a catalogue that answers a search
otherwise a minute later changes nothing. The gate's digest covers only what
is written, the two playlists, their folder and the tracks each adds, so it
stops only when that changed on the account meanwhile (a playlist another run
made, a track you added by hand), naming each playlist and track that did.
The next `crate sync all` queues both like any playlist you made by hand, and
sync's own match keeps an owned track from downloading twice. A second run on
the same anchor reuses both playlists and adds only what is new, never putting
back a track you took off; if a playlist was already downloaded and marked
taken, the gate warns that the new tracks will not download. It never touches
a set's playlist or an INSPIRATION playlist.

`setbuild --from-playlist` orders a set from playlists you name, to a length,
and builds around no anchor. Each `--from-playlist` names a playlist by its
path (each folder's name joined by ` / `) or its row id, as `crate playlist
add` finds one, and the tracks of those playlists are the only candidates; a
folder, a smart playlist or a removed playlist is refused. `--continue` names
a playlist already begun: its tracks are left out and the order starts from
its last live track. `--minutes` is the music the set runs to, which runs longer
than the mix it makes, and the order lands within `--margin` minutes of it (5
by default), or the answer says how many minutes short it is, and whether the
whole pool holds too little music or the order stopped where no track left
fit (a wider `--margin` then lets it land). Each step keeps the key or moves
one place on the Camelot wheel while a track that fits can and the vocal rule
below allows it, and a step that cannot is named with the wheel's tier it took
and whether the pool or the vocal rule broke it. The tempo follows `--shape`: `level` at the opening tempo (the
default), `climb` to the pool's fastest, or `dip` to its slowest over the
first third and then a climb; each step's tempo change is shown and the
largest is named. Two strong vocals are kept apart, by each file's stored
vocal level against the vocal cut tagging uses (`--vox-threshold` sets it), a
strong vocal following a strong vocal only when nothing else that fits is
left, and that step is named. A level with no detector recorded, a file with
no level and a file not read are each said to be unproven, never read as no
vocal. The key, tempo and length come from the collection, read on a copy of
the database, and nothing in the library, on the account or in a tag is
written; `--rows-out FILE` writes the order's row ids, one per line, for
`crate playlist add --rows`, refuses a file already there, and says so when
the order places nothing and no file is written. The command
orders and you choose: it reads nothing from the audio. The anchor forms and
`--count`, `--role`, `--key`, `--bpm` and `--from-sets` are refused beside it,
and its own flags without it.

`master` joins a split recording's parts in the order given (named
for the first part plus `_set`), levels it to `--lufs` (-14 by default) and
writes `<name>_mastered.flac` beside it or in `--output-dir`. It never touches
the source and refuses to replace a master without `--overwrite`. Before any
work it reads every part, scanning each for dead air, quieter than -50 dB for
30 seconds or more: a silent run at a part's start or end is cut at the join,
a part silent throughout (a recorder's unfinished temporary file) is left
out, and a silent run inside a part is kept; `--keep-silence` joins every byte
instead. The scan decodes each part once, about two minutes for a ten hour
set, and once more a part whose file does not say its length, and the last
part kept, whose end is read more closely (below), with any part before it
that the dead air reaches back into. A part with no
samples at all is refused; take it off the command line. After those reads, and before the archive is taken or anything is
written, it refuses `destination-too-small` when a destination cannot hold
what the run writes: a master estimated over 4 GiB on a FAT32 stick, or less
free space than the master and the run's intermediates need. Name
`--output-dir` on a roomier volume then. The archive in `_originals`, beside
each part, is a clone on a Mac's own APFS disk, made at once and taking no
space until one of the two files changes, and a full copy on any other disk or
where a clone is refused; either way it is read back and matched to the part
by its sha256 before anything else runs. The room check leaves a clone out
only when the part and its archive read as one APFS disk. A clone shares the
disk's own blocks with the part, and a copy beside the part is on the same
disk, so neither is a second disk: copy the parts to another one too. After the encode it reads the
master's length back and refuses a master shorter than what was kept,
removing it. The drive that finishes the job (`--job`) says, as warnings,
every part left out, every cut, every run of dead air kept inside a part,
the master's length against what was kept, and the notices worth hearing: a
target lowered for want of room and a master over its ceiling, both described
below; a
16 or 24 bit source that peaked above 0 dBTP clipped when recorded and
mastering cannot undo it; a float source (32 or 64 bit) that did keeps those
peaks instead of cutting them off (a mixer that clipped before the recorder
is not something it can tell); and a
loudness range that fell by more than 2 LU suggests a longer drift window, a
setting of the engine that the verb does not take yet. Its
data carries the same under `progress.master`.

A master is the levelled recording moved by one constant gain, never
compressed to get louder. The gain keeps the true peak under -1 dBTP, so a set
whose peaks are already near full scale has little room, and a target it
cannot reach, the default or your own `--lufs`, is lowered to the loudest
level one gain does reach. The finished job then says so as the warning
`loudness-lowered`, with the level asked for, the level used and the peak that
held it, and `progress.master` carries both levels and the gain as `target`
(`asked_lufs`, `used_lufs`, `gain_db`). The `after` figures, loudness, range
and true peak, are measured from the master as written. One that measures over
the ceiling is kept and said, as the warning `master-over-ceiling`; one that
cannot be measured is refused `encoder-failed` and removed, and the recording
is unchanged. A float recording holding a sample that is not a number is
refused the same way, since its loudness cannot be measured past it.

While a job runs, `crate job show JOB_ID` from another terminal says what it is
doing as `stage` (`measuring the recording`, `encoding the master`) and when
that began as `updated`. The three measurements take most of the time.

Two more warnings come with it. The master carries the day it was recorded as
its date tag, and the warning says which day and how it is known: the first
part's own date, or with none its file time less its length, since a recorder
dates a file when it finishes it. A copy that does not keep the file times
(`cp` without `-p`) makes that the day of the copy. A date before 1990 or
still to come counts as no date, and a master with neither carries none; a
recorder whose clock went back to 2000 is believed, so read the day the
warning gives. And when the recording ends in 30 seconds or more of dead air
that faint bumps broke into runs, so that some of it is still in the master,
the warning gives the time to cut it at on the master's clock, for a last `CUT` row
of the cue sheet: the end is followed back through any sound shorter than a
second with 5 seconds of dead air before it. Music at the end is not named
while it stays above -50 dB or its sounds last a second, but a last passage of
short notes far apart can be, which is why nothing is cut for it: listen from
there first. `--keep-silence` looks
for no dead air and so names none.

#### Split a mastered night into sets

```bash
crate master split /path/to/night_mastered.flac --cues /path/to/cues.tsv --event "Event, Town" --release 016 --artwork /path/to/cover.jpg
```

`master split` turns one mastered night and a cue sheet into one file per set,
ready to upload to SoundCloud as an album. The cue sheet is two tab separated
columns, `start` (`H:MM:SS`, fractional seconds allowed, such as `3:45:30.5`)
and `dj`; a first row reading `start` and `dj` is a header, and a blank line
or one opening with `#` is skipped. `CUT` as the name drops that span. Each
set runs to the next row's start and the last to the end of the master.

```
start	dj
0:00:00	First DJ
1:10:00	Second DJ
5:00:00	CUT
5:20:00	First DJ
```

Every set fades in and out over `--fade` seconds (1 by default) at both ends,
is cut at the sample, and outside the fades is bit identical to the master.
`--formats` picks the folders, `FLAC/` alone by default, since SoundCloud takes
lossless uploads and the MP3s are most of a split's time; `--formats flac,mp3`
writes both. `FLAC/` is at the master's bit depth and rate, compression level 8, the upload SoundCloud
recommends, and `MP3 320/`, LAME at 320 kbps and its best quality, about a
third of the size, for a slow connection or for sharing. LAME takes no rate
above 48 kHz, so the MP3 of a higher rate master is written at 48 kHz, or at
44.1 kHz for 88.2 or 176.4 kHz; the FLAC keeps the master's rate. They land in a folder
named for the album beside the master, or in `--output-dir`.

Each file is named for its title. With `--release 016` the title is
`016a - <event> · <dj>`, one letter per set in play order (at most 26);
without it, `<event> · Set <n> · <dj>`, the number padded once there are ten
or more. Either way the names sort in play order, and SoundCloud's uploader
takes each track's title from its file name. Each file is tagged with its
title, the DJ as artist, the album (`--album`, by default
`<release> - <event>`, or the event alone), the event as album artist, the track as
`n/total`, the year (`--year`, or else the year of the date `crate master` put in the
master, and this year only when the master carries none; the report names the
year and where it came from) and a comment naming the
event and the set; `--artwork` takes a JPEG or PNG, crops its centre square
and embeds it in every file.

Before anything is written it refuses: a start at or past the end of the
master, starts out of order, a set shorter than twice the fade, a cue file
with no rows, a name holding a slash, an event, release or album opening with
a dot, any output that already exists unless `--overwrite` is given, and a
format folder already holding a file this split would not write (an earlier
split under another release, or a DJ name since corrected), since an upload
of the folder would carry it into the album; move those files out or name
another `--output-dir`. A hidden file such as Finder's `.DS_Store` is not
counted. Files encode six at a time into hidden partial
names, each one's length is read back against its span (within 0.1 s, an MP3
one frame more), and only when every file is whole are they all put in place,
so a failed run keeps nothing and replaces nothing. The master is never
written.

The report lists each file with its length and size, each format's full
upload size, and the total length against SoundCloud's upload allowance (2
hours on a free account, 3 hours on Artist, unlimited on Artist Pro, per its
help centre in December 2026). A file over 4 GB uncompressed or 24 hours,
which SoundCloud refuses, is a warning to act on, never a refusal. It ends
with the upload steps in order, since uploading stays your act: confirm the
plan covers the total length, drag every file of the `FLAC` folder onto the
upload page at once (an album by default), drag the cover onto the artwork
box, fill in the text fields and the album link and publish, set the release
date on the album's own page after publishing (SoundCloud will not save an
album edit without one), and allow about an hour for a 4 GB night at about 1 MB/s. The browser
extension cannot place these files (a 10 MB limit and a framed form), so a
session fills only the text fields. The `record-a-set` skill walks through
`master` and then `master split`.

### Back up and restore

```bash
crate backup run --dry-run
crate backup run [--check | --full] [--library-emptied] [--only database|files]
crate backup prune
crate restore list
crate restore run [SESSION_ID] --dry-run
crate restore run --from-backup --target /path/to/empty/dir
crate restore bare-metal --target /path/to/replacement --accept-replacement --dry-run
crate restore prune
crate report tag-writes [--since DATE]
```

**Backup** mirrors the library to the rclone remote, archives changed files
by date and snapshots the database. `[backup]`'s `dest`, `archive_root` and
`db_dest_root` are each an rclone `remote:path`. The database part refuses
while rekordbox or its agent runs, so doctor reports the two ages apart.
The mirror leaves out volume clutter, the database files (the snapshot
carries them), and the library's rehearsal areas, the scratch each rehearsal
on a copy leaves in the library's state folder, which is nobody's state and
is never restored; each is left out only when it sits under the library root.
It also leaves out the write snapshots below (U1127): every guarded write
keeps a whole copy of the database under the state folder's
`history/snapshots`, about thirty days of them, and the mirror sent each one,
a quarter of one measured backup. The dated database snapshots are what a
lost volume is restored from, so a restore brings back the database and not
the per write rollback points older than it; what the mirror already holds of
them stays on the remote until removed there by hand, and doctor's `write
snapshots` line says the files backup leaves them out.

**What the phone answered and the review queue** are kept in two small SQLite
databases in the state folder, and a phone can be answering while a backup
runs. So the files backup never sends those live files (U1231): after the rest
of the library is sent, it takes one whole copy of each, holding everything
committed to it by then, checks that the copy opens, and sends that in its
place. The helper files SQLite keeps beside each (`-wal` and `-shm`) come and
go while the phone is in use and are left out by the database's own name, and
what an older Cratekit sent of them is moved to the dated archive. A database
that cannot be copied whole fails the files backup, naming it, after the music
is sent and with no age recorded, since the backup would lack what is in it, and
so does one that was there when the backup was planned and is gone when it is
sent, or one first made while a backup that had none to send was running; the
next backup sends that one. A full check sends both again and archives the copies they replace; a quick
run sends one only when what it holds changed.
A restore that copies the mirror first folds such a helper file already at the
target into its database, or renames it with `.set-aside` after its name when it cannot,
so nothing old is replayed over what was restored. The first files backup after
upgrading to this is a full check.

`backup.exclude` names folders the files backup never sends (U1124), each
relative to the library root, such as `exclude = ["Sets", "Music/Scratch"]`
under `[backup]`: a folder of long recordings that would add an hour to the
backup a sync waits on. Each is anchored at the root, so `Music/Scratch` leaves
out that folder and no other folder of the same name deeper in the tree. A file
under one is never sent and never counted as a change, so a run whose only new
files are there is a skip. What the mirror already holds of a folder left out
stays on the remote, since no command deletes what an exclude passes over;
remove it there by hand if it should go. The first run after the list changes
is a full check, since the record of the last backup was kept for the old list.
A restore still brings back whatever the mirror holds of a folder left out, and
`crate fork` still copies it. The key is refused, naming the entry and why,
when an entry is absolute, climbs out with `..`, names the root, is not written
as plain names joined by single slashes, holds a character rclone reads as a
pattern (`* ? [ ] { } \`) or a line break, or names the database fileset,
rekordbox's analysis share beside a database under the root, or the library's
state folder, a folder holding any of them, or one inside the share or the
state folder, whatever its case. Absent or empty, nothing more is left out. Doctor's
files portion age names the folders left out, so the age is never read as
covering them.

`--only database` or `--only files` backs up that portion alone (U1102), the
way the menu bar app does when rekordbox quits and on its schedule; the
database portion still refuses while rekordbox or its agent runs and still
snapshots into a new dated folder. While the database portion copies, it
watches the process table: if rekordbox or its agent opens, the copy is
stopped, the portion refuses `rekordbox-running`, and no age is published, so
nothing half copied counts as a backup. A database that changed since it was
planned, read before the marker and again once everything has copied, refuses
`backup-database-changed` the same way (U1237), and the last backup's age
stands. Stopped before the marker that says which library the snapshot is
from, the snapshot stays unmarked; stopped later, while its settings or
analysis share copy, it holds a whole database and is marked, and the refusal
says which.

**No write lands while the database is being copied** (U1237). Every guarded
write refuses `database-backup-running` while a backup's database portion runs,
naming the job, and writes nothing; run it again once the backup has finished.
The files portion holds no write back. A backup asked for while a write is
under way waits up to two minutes for it to end, then refuses
`session-lock-held` with nothing of the database sent and the last age
standing. A backup or a write that is killed lets go with its process, so
nothing is ever cleared by hand. `crate restore run` and the rebuild's recovery
are never refused for a backup: a backup they overtake refuses
`backup-database-changed`. A rehearsal writes its own copy and is not held.

Each
portion's record keeps how long its last run took, how many files it sent and
how many bytes, which doctor's backup age lines and the menu bar app show.

**Where a backup's time went** (U1127) is in the same record and in each
portion's outcome under `measures`: `sending_seconds`, the time rclone spent
transferring, against `listing_seconds`, the rest of the portion (the walk,
the listing, the comparison and the record); and for the files portion `sent`,
the files sent as `new`, `changed` or `renamed` with their bytes, read off the
line rclone logs for each file, and `uploaded_bytes`, the new and changed
bytes alone, since rclone's own byte total also counts what it moves on the
remote. A number that could not be read is null, never zero. Doctor's files
age line says them: `40 seconds listing and comparing and 900 sending; 12 new,
30 changed and 4 renamed on the remote`. A full check passes rclone
`--track-renames` on its hash strategy, so a file renamed or moved in the
library whose content is the same is moved on the remote instead of sent
again, and one whose hash differs is sent and the old name archived. A quick
run sends a renamed file whole; `rename_candidates` in its outcome counts the
added files that are a removed one's size and time, and their bytes, which is
what a move would have saved.

**The dated database snapshots on the remote** are kept by the same rule as
the write snapshots below, newest five and every one under thirty days. After
a database portion completes, it deletes the snapshots that rule no longer
keeps among those taken from 2026-12-11 on; a rotation that cannot list the
remote or remove a folder deletes nothing more, says so as a warning, and
never fails the backup. Only a snapshot whose one marker names this library is
ever deleted: an unmarked one (taken before markers, or stopped part way) and
another library's are kept. The older backlog is `crate backup prune`'s: it
lists the remote once, shows every snapshot the rule would delete and how
many it keeps, unmarked or another library's, and asks
`backup.prune.confirm`; `prune` lists the remote again and deletes only what
it showed and the rule still deletes, `abort` deletes nothing, and a remote
that does not answer is refused (`snapshot-listing-failed`) before it asks.

A run is one of three kinds, and its report says which, what changed, how
long it took and when the next full check is due:

- **full check**: lists the remote and compares every file by size and
  modification time, as every backup did before. It runs when the last one is
  seven days old, when Cratekit has no trustworthy record of what the last
  backup left (the first run, after a failed full check or an interrupted run, or after the
  library, mirror or excludes changed, or another installation or an older
  Cratekit backed the library up since), when a folder cannot be read or
  vanishes while it is read, when more than 10,000 paths changed, when a
  changed name is in decomposed Unicode form, when any name in the library
  holds a line break or carriage return, or when asked with `--check`. `--full` is a full check that lists the remote folder
  by folder (most of an hour, independent of the recursive listing), and
  doctor's `backup.full_comparison` asks for one every thirty days.
- **quick**: between full checks, the library is compared with Cratekit's own
  record of what the last backup left, and only the files added, changed or
  removed are sent or moved to the dated archive, without listing the
  remote's contents (only the top folders of the mirror and the archive root,
  below).
- **skip**: nothing changed, so nothing is sent.

Before any of the three, the files backup proves the root is the library,
since an empty folder left where an unmounted volume was would otherwise be
mirrored as a library with no files, moving the whole remote into the
archive. It refuses `library-root-foreign` when the library's recorded volume
identity is read and is not the root's. Once the two destinations are read as
this library's (below, which is checked before the root's files), it refuses
`library-root-unproven` when the
root holds no file at all, none outside the library's own state folder while
the last completed backup held some, or under a tenth of what it held outside
the folders `backup.exclude` names today; after that list changes, the count is
taken again from the record of the last backup, and with no record left there
is no tenth to compare until a backup completes. The
refused files backup sends no file, archives nothing and leaves the files age
as it was; the database part runs or refuses on its own, as always. Mount the
volume and run it again. A library emptied on purpose is backed up with
`--library-emptied`, which passes only a root still carrying the library's
own record of a completed files backup, kept in its state folder, and never
passes the identity. A library holding only its state folder, a new one or
one emptied before, is mirrored with rclone told to delete nothing from the
remote, so a remote holding files it lacks fails that run rather than
archiving them; a skip and a quick run of its state folder are planned as
any other.

**Each library backs up to its own mirror and archive root.** Two libraries
may share one cloud drive, never `backup.dest` or `backup.archive_root`: a
second library synced onto the first one's mirror would turn it into a copy of
itself. So each of the two carries a marker, the empty file
`library-volume.<identity>` in its top folder, written by the first files
backup there before it sends anything, so a first backup cut off part way is
retried as this library's (a rehearsal writes none; a marker that cannot be
written stops the backup before it sends), and kept out of the sync, which is
why the first backup after upgrading is a full check. Before anything
is sent, the files backup lists each of the two once and refuses
`backup-destination-foreign` when one is marked for another library, or holds
files and no marker while this library's record of its backups does not name
it (the record names the mirror of the last completed files backup, and its
archive root once a backup since the markers were introduced has completed); it refuses `backup-destination-unreadable`
when one cannot be listed, a skip and a quick run included, since each lists
the two top folders. Nothing is sent or archived either way. An empty or
absent folder is claimed by the first backup to it, and a mirror this library
wrote before the markers existed is claimed with no step while the record
naming it is readable, which is the library's own state folder: a root that is
an emptied mount point has none, so a mirror with no marker is refused
`backup-destination-foreign` there before `library-root-unproven` is reached,
sending and archiving nothing. A library whose
`volume_id` is not a plain name, a UUID or serial, writes no marker and is
warned: nothing then keeps another library off its destinations, and a first
backup of it cut off part way is refused when retried, which an empty folder
answers. `crate setup` reads the same markers when the module is on and refuses
another library's destination before saving, and doctor's
`backup.destinations` says whose each one is. `db_dest_root` **may** be shared:
each dated snapshot carries its own marker, the analysis share is kept per
identity, and a restore with no stamp takes the newest snapshot marked for this
library among the eight newest that carry a marker, so a library whose snapshots
are more than eight behind another's on the same root is restored by naming its
stamp. A copy whose database never finished carries no marker and is stepped
over without counting, among the 48 newest folders at most (U1243).

A quick run that completes resets the files age, since the remote then holds
everything. A skip resets it too, because the comparison proved nothing
changed. The database is snapshotted only when it differs from the last
snapshot (always with `--check` or `--full`), and an unchanged one resets the
database age without a copy. A run that fails or stops part way resets no age.
A full check that fails leaves no record, so the next run is a full check. A
quick run that fails keeps its record with every path it was sending or
archiving marked unknown (U1127), so the next run is quick again and sends or
archives exactly those, comparing each with the remote, never a skip over
them. It keeps none, so a full check follows, when the run was refused by its
own check before the archive (a removed file found there again, as one
replaced by a link is on every run), when the run before it failed too, when
the library cannot be walked again or another installation backed the library
up meanwhile, and when the run was killed outright. Doctor's
`backup.full_check` says when the last full check ran and when the next is
due, and `backup.age.*` names the kind of run that set each age. With the database outside the library root, the `share` folder beside
it (rekordbox's analysis files) is mirrored to `analysis-share/` under
`db_dest_root`.

**What makes a files backup large** is audio rewritten by a tag change, since
the mirror sends a changed file whole. Every tag write Cratekit makes to a
file it holds, cover art embedded or repaired included, is logged with the
file, the fields, the verb that made it, the time and the file's size before
and after (the downloader's own tagging of a new download, and the tags an
intake conversion copies onto the file it makes, are not, being new files), and a write that asks for what the file already
holds saves nothing: its bytes and modification time stay as they were, so the
backup has nothing to send, and the log records it as a no op. A verb that
sets some fields and removes others on one file saves it once.
`crate report tag-writes` reads the log since the last files backup (or since
`--since DATE`, local midnight unless a time is given, or every row when no
backup is recorded; its `window` check says which): the
files rewritten, how many times each and by which verbs, ranked, the bytes the
next backup sends for them, and the verbs ranked by rewrites. A last backup it
cannot read, or a log line it cannot parse, is a failed check rather than a
clean count. The log is `tag_writes.jsonl` in the installation's state folder,
never on the music volume, so no backup carries it, and rows older than 90
days are dropped.

**Restore** puts the database and its coupled state back to a recorded write
session. It does not undo values written into audio files, with one
exception: the title tag, key tag, `voxlevel` and `voxdetector` an `analyze adopt` session kept, and the
genre and its hand mark a `tag set` session kept, and the Peak mark a `tag peak` session kept, and the energy level and marks a `tag energy` session kept, are put back, for that session and for every session after it, committed or not, the
earliest kept value winning, before the restore says it finished. A file that
does not take its old tags back is named and the restore ends refused under
`restore-tags-unwritten`; run the same restore again once it can be written.
A dry run writes none of them and refuses the same way over a file that is
gone or cannot be read. The answer's `file_tags` totals count the files
planned and read back. It asks
`restore.run.confirm`, and reaching past a later session that committed work
needs `--discard SESSION_ID` for each.

**A restore lets go of what each playlist pair remembers of rekordbox**
(U1220). `sync pair` tells a removal from what each side held at the last sync,
and read against an older database that would take every track added since off
Tidal. So once the live database was replaced, by a session's snapshot or by
`--from-backup`, the rekordbox side of every pair is cleared and nothing the
pair holds of the account is; the answer's `playlist_pairs` total counts the
pairs and a `restore-pairs-forgotten` warning says so. The next `sync pair`
takes no track off either side for one a rekordbox playlist lacks, puts it back
there from the collection, and remembers the pair anew. A twin the backup gave
an older name of its Tidal playlist's is renamed as on Tidal again (R-3336). A
track whose landing
the restore undid is in no collection, so it stays on Tidal. Its landed file is
still in the library, since a restore moves no music, and is never downloaded
beside it (R-3304). The restore names each such file with the command that lands
it again, `crate intake file FILE`, under `restore-landings-undone` and in the
answer's `landings_undone` total, with how many were not found where their
landing put them, and each `sync pair` names those its pairs
list under `sync-pair-landing-undone` until you run it; the sync after that puts
the track in its rekordbox playlist. `intake land` refuses the folder, since the
library owns it. A file moved since is only counted: run the same command on
where it is now. A track whose file is not where its landing put it waits where
a sync had queued it, and is queued for download where none had. A track another
landed row holds is that row, and its undone file is named by the restore alone. Landings that could not be read are
said under `restore-landings-unread`, the restore standing. A track taken off Tidal or a rekordbox playlist since the last
sync that database holds may come back, so take it off again after that sync. A
refused or dry run, one with `--target`, and one that failed with the database
as it was clear nothing. One that failed after the database was replaced, as
when a file beside it would not copy, or after its log was cleared, clears them
all the same and its refusal says so. A pairs record that cannot be read or written is named under
`restore-pairs-not-forgotten`, the restore standing: repair it before the next
`sync pair`. A copy of the database put back by hand is told by the sync itself,
which reads it the same way and says so under `sync-pair-rekordbox-forgotten`.
It goes by rekordbox's own update count, which each pair keeps: a database that
counts fewer than the pair says is an older one. A copy that has counted past
that number is told by its rows (R-3308): rekordbox stamps each row it changes
with a number it gives out once, and the last sync keeps which rows had the last
numbers given out, about 500 rows. A row that carries one of those numbers and
was not there belongs to another copy, and every pair's rekordbox side is then
let go of. It cannot be told where the copy holds no such row, as when the work
since only took rows out or changed one row over and over, where every number it
shares with the last sync went there to a change of more than 64 rows at once,
nor before the first sync that kept the numbers. So restore with `crate restore
run`, and read the account gate's removals after a copy by hand.

- `--from-backup` pulls the newest snapshot of this library's volume;
  `--snapshot STAMP` names one; `--snapshot-volume IDENTITY` accepts a
  snapshot taken before a drive was replaced, for that one restore;
  `--include-mirror` pulls the music too, and refuses a mirror marked for
  another library unless `--snapshot-volume` names that library's volume, as
  `restore bare-metal` does.
- `--target DIR` rehearses the database half elsewhere, rolling nothing back,
  and refuses the library or anything inside it. It puts `share` back beside
  the restored database; a live restore withholds it, so move it into place
  yourself, with rekordbox closed.
- `restore bare-metal` recovers mirror then database onto a new empty volume
  when the drive died. It refuses while the old library is readable, onto a
  target holding a database or the empty mount point the lost drive left, or
  with nobody at a terminal. If it stops in the database half, remove the
  database file and the companions the refusal names, nothing else, and run
  it again; a mirror half that stopped needs nothing removed. A recovery that
  completes records the recovered state as the new drive's. The playlist pairs
  the mirror brought may be newer than the snapshot's database, so once it is
  down the recovery lets go of their rekordbox side as `restore run` does
  (R-3307), on the new drive alone, with the same `playlist_pairs` total and
  `restore-pairs-forgotten` warning, and has the record name the new drive, or
  `sync pair` would refuse it as another library's. Give setup below exactly the
  identity that total carries as `volume`. It
  does so too when it fails with the database already down. A pairs record it
  cannot read is moved aside there, whole, and named under
  `restore-pairs-set-aside`: `sync pair` then takes nothing off either side, and
  leaves out each playlist whose copy the other side holds until the two are
  paired again. A record that names neither the lost drive nor the volume
  `--snapshot-volume` named is left as it was, under `restore-pairs-left`: move it
  out of the state folder before `sync pair`, which refuses one of another volume
  and would act on one that names the new drive, as a library kept on it before
  left there. The same warning says when the record could not be rewritten, so the
  recovery is to be run again, and when the new drive reports no identity for it
  to name. A dry run,
  and a database that was never on the lost drive, change no pair, so in that
  layout the record still names the lost drive and `sync pair` refuses it once
  setup records the new one. Afterwards run `crate doctor` and
  `crate setup --library-root PATH --volume-id ID` to record the new drive,
  then `crate converge`. The mirror and the archive root still carry the
  lost drive's marker, so setup refuses `backup-destination-foreign` and
  names the file `library-volume.<old identity>`: delete it from both with
  `rclone deletefile` and run setup again. The recovered library's record of
  its backups claims them for the new drive at its next backup when the
  mirror carried that record, which it does from the second backup sent to
  it; a library recovered after only one, refused again, backs up to empty
  folders instead.

**A restore needs no rehearsal** (U1196). Many verbs that change what the
library holds refuse an apply no rehearsal on a copy matched; `restore run`
and `rebuild` never do, because both are what you reach for when the library
is already wrong. The restore's gate says so under `rehearsal requirement`,
and names under `dry run` the command that walks this same restore first, its
session, its discards and, for a pull, its snapshot spelled in it. The walk
asks the same question, passes the same checks and performs no step. Everything
else a restore asks stays: the gate, each discard named, the backup
acknowledgment, and rekordbox closed.

**The snapshots each write leaves.** Every guarded write first copies the
database into the library's snapshot store (about 280 MB at 11,000 tracks),
the undo `restore run` spends. The store keeps the newest five and every one
under thirty days old, and deletes the rest; a snapshot a session still open
names is always kept. A write that ends cleanly prunes the store after it,
but only among snapshots made from 2026-12-11 on, and never after a write
that failed, was refused or was abandoned. A session still open keeps the
snapshot its record names. Where it names none, or one that is gone or that
no restore could be run from, the newest
one from before it began that a restore could be run from is kept, with any
newer one passed over on the way to it (left by a write that failed, say).
The rest are pruned (U1236). A prune
that cannot run (a session record it cannot read, a restore not seen to
finish, a store it cannot read) keeps every snapshot, never fails the write,
and says why in that write's session record. Snapshots made before then are deleted only by `crate restore prune`,
which lists every snapshot the rule would delete with its size and asks
`restore.prune.confirm`; `prune` deletes exactly what it listed, `abort`
deletes nothing. A write session still open keeps only the snapshot its own
record names, the one `restore run` would undo it from, and the screen lists
it with the session before it asks, beside each open session whose write took
no snapshot and so holds none (an XML bridge import waiting for the cutover
is one). It refuses, before it asks, when a session record cannot be read
(`restore-prune-session-open`), since what that session holds is unknown, or
when a restore has not been seen to finish (`restore-reconciliation-outstanding`).
Doctor's `restore.snapshots` line counts the store and its size, names
`crate restore prune` while it holds snapshots the rule would delete; while
any are past the rule it names the open sessions holding some of them, or
names those the prune after a write keeps as the way back to before an open
session, and apart from them those no restore could be run from, which the
gated prune would delete, or says the open sessions hold
none of them. When the last prune after a write
refused, it says when and why, until a later write's prune runs. The
files backup leaves the store out, so a prune changes nothing on the remote.

### When rekordbox updates itself

A verb that opens the database to write is judged against the rekordbox
version you pinned, the tree writes of `route` and `rebuild` among them. When
rekordbox updates itself, the first such write under the new version copies the
database to a temporary folder and checks five things there: the key still
opens it, its schema version is the pinned one, SQLite's integrity check reads
ok, the tables Cratekit reads still read, and the schema fingerprint (every
table and column, never a row) is the one recorded. All five hold and the new
version is accepted, recorded in the installation's state folder, and the
write goes on; the pin in `config.toml` stays as you wrote it. It is probed
once, and doctor's `rekordbox.pins` line reads ok, naming the version, the day
it was accepted and whether a write has confirmed it.

A rehearsal on a copy (`--rehearse`, and the one a gate asks for) reads a copy
of that record in its scratch folder, so it accepts or refuses the installed
version as the live write would. What it records there, a probe's acceptance
or a write's confirmation, goes with the folder and never reaches the
installation's record, so a version first met by a rehearsal is probed again
by the live write, and doctor reads it as accepted only after that.

The fingerprint is recorded by `crate setup` with the pin, or by the first
committed write under the pinned version of a verb that opens the database to
write. Until one is, a new version refuses those writes as before
(`app-version-pin-drift`). A version accepted earlier whose database no longer
matches its fingerprint refuses with `app-version-probe-refused`, read off the
open database with no copy, and loses its acceptance.

When the check fails, those writes refuse with `app-version-probe-refused`,
naming the check and, for the fingerprint, the tables and columns added,
removed or changed. A refused version is probed again at the next write, so a
database put back as it was is accepted with no one asked. For a changed
fingerprint, read the difference, then:

```bash
crate rekordbox accept
```

It runs the same check, with rekordbox and its agent quit, shows the
difference at its gate, and on `apply` records the installed version and the
new fingerprint as the baseline, naming at the gate a version record it could
not read and would replace. It refuses a changed schema version or a key that
does not open, which need a Cratekit update, and a failed integrity check or
canary read, which are the database's own trouble, not a new pin. Over an
unchanged database it records the version with no gate.

### Give a second person their own library

Two people who shared one library part ways with `crate fork`, run on the
first person's Mac with both drives attached. It makes on the second drive a
library the second person owns from then on, and the two are never merged or
synced afterwards.

```bash
crate backup run --check
crate fork --target /path/to/second-drive --drive-name source --dry-run
crate fork --target /path/to/second-drive --drive-name source
```

- **What the drive is called.** A library is the drive it lives on, so the
  drive's name is the library's name in Finder and rekordbox. The fork asks
  which of three, showing both drives' names: `source` gives the second drive
  the first drive's name, so rekordbox's stored paths match on the second Mac
  as they are and no `library.location_prefix_map` rule is needed; `new` takes
  a name you type; `keep` leaves the drive's own name, and is what an empty
  answer takes. Without a terminal answer with `--drive-name source`, `new`
  with `--new-drive-name NAME`, or `keep`; a run with neither refuses before
  anything is copied. A name is checked first against the drive's
  filesystem: not empty, no colon, no leading dot, no space at either end, at
  most 255 bytes on APFS and Mac OS Extended, 11 characters on exFAT and 11
  capitals on FAT; a drive of any other filesystem refuses `source` and `new`,
  and on a Mac a drive whose name cannot be read is refused whatever the
  answer. The rename is `diskutil rename`, macOS only (any other platform
  accepts `keep` alone); it runs after every check and before the first byte
  of the fork, and the drive is then found again by its volume identity,
  never by its path. `--dry-run` renames nothing, and its report says the
  name the drive would take.
  The first person's drive is never renamed. With both drives attached, a
  drive given the first drive's name mounts beside it under a suffixed path
  such as `/Volumes/<name> 1`; the fork writes there, while every path it stores
  is under the plain name, `/Volumes/<name>`, where the drive mounts on the
  second Mac once the first drive is not attached. The fork's report, read
  with `crate --output json fork`, names the answer, the drive's name before
  and after, whether a rename ran, and that plain root.

- **What it carries.** The music and rekordbox's own `PIONEER` folder, copied
  off this drive with the library's own excludes and checked by content;
  the database, from the newest snapshot this library's backup took, marked
  with its volume identity; and the library's own decisions: the taxonomy,
  the tree registry and convergence, routing intents, tombstones and
  declines, the adoption ledger and genre moves, the calibrations. The paths
  a carried record stores are moved onto the new drive.
- **What it leaves.** Nothing of the first person's accounts: no playlist
  pairs, outbound record, source or label watermarks, mark record, favorites
  state, review queue, phone answers or Bandcamp record. Nothing of this drive's history or
  backups either: no session log, snapshots, backup facts or
  acknowledgment, undo logs or caches. Nothing from this Mac's configuration
  or keychain. Each state entry declares which of the three it is, travels,
  starts empty or left behind, and why.
- **What it refuses**, before writing a byte: a target that is not a mounted
  drive of its own, that is this library's drive (told by identity, never by
  name), that holds a rekordbox database where this one lands or a library
  state folder; a snapshot that is missing, says it is another library's, or
  is older than the database's last change (read off the file's change time
  as well, so a database a restore rolled back counts as changed); and state
  it cannot read in the shape it is written in. The refusal over the snapshot
  asks for `crate backup run --check` first, which snapshots the database even
  when its bytes match the last snapshot, as a rolled back one's do; a plain
  `crate backup run` takes no snapshot then. The live database is never opened.
- **Stopped part way**, by a transfer that failed, rekordbox opened or the
  database changed while the music copied, it leaves a fork record that says so, and setup and
  every writing verb refuse that drive until `crate fork` is run again onto
  it, which resumes; after a rename that is the drive's new mount, which a
  failed transfer's refusal names. A resumed fork does not ask the drive's name again: it reads
  the answer off the fork record, and refuses a drive renamed since. The record says finished only when everything else is
  written. The source's configuration, state and backups are as they were.
- **The second Mac.** The second person installs Cratekit as the README
  says, then runs `crate setup` against the drive. Setup records the drive's
  identity, even where a configuration on that Mac still names the first
  drive, and when rekordbox recorded the tracks under another drive name
  it offers a `library.location_prefix_map` rule onto the fork's own root,
  never onto the first person's drive. A rule a configuration on that Mac
  already records is left as it is, so on a Mac set up for the first library,
  remove `library.location_prefix_map` from the configuration before running
  setup at the fork. A drive given the first drive's name (`--drive-name
  source`) needs no rule at all, since rekordbox's stored paths match it as
  they are; under any other name rekordbox remaps its stored paths itself. They sign in to their own
  streaming account (`docs/adapters.md`), set their own `[backup]`
  destinations in setup, and take their first `crate backup run`. `crate
  doctor` on a fresh fork shows no pairs, no marks, no watermarks, a library
  not yet bound to a streaming account, and that no backup has run. The fork's
  first account verb binds it to the account they signed in as.

## Answering a gate

A gated verb exits with the gate's name, its options and a run id. Most gates
are **explicit**: only a separate `crate run decide` answers them, never `-d`
on the verb's own line.

```bash
crate run show RUN_ID
crate run decide RUN_ID GATE OPTION [--actor YOUR_NAME]
crate --run RUN_ID VERB ...          # continue the same run
crate run decide RUN_ID GATE OPTION --continue   # answer and continue in one
crate run decide RUN_ID GATE OPTION --expect-digest DIGEST   # only over the plan you saw
```

A fresh invocation without `--run` mints a new run, which meets the gate again.
Without `--actor` the answer is recorded as `cli` at a terminal and `session`
without one; the menu bar app answers as `app`, from its gate window, over the
digest the window showed and with `--continue` (see The menu bar app), and a
paired phone's Approve (U1010) as the phone's own id, `phone-` and twelve hex
digits, on the swipe apply gate and, with landing approval on for it, on a
landing's (U1187). An answer recorded as a phone's id on a landing takes the
app's verdict rule, whatever route recorded it. With `--continue` the answer is the continued verb's envelope with
`decision-recorded` first, and each of that verb's lines is said once: its
`provider-spend` line counts its own calls, and a keychain line or a call
ceiling stop it met is named once (U1131).

- `crate run show RUN_ID` shows the gate the run waits at as its refusal
  showed it, the question, the options, the plan and its digest, from any
  terminal and without running the verb again: the screen is kept with the run
  when the gate refuses, and dropped when it is answered (`run decide`, `run
  retire`) or passes. `--output json` carries it
  as `data.summary.gate`, null when nothing waits. A plan past 64 KiB is kept
  short, the first items of each list and a count of the rest, and says so
  with the command that shows it whole. A gate that opened before screens were
  kept says it has none to show and names that command, `crate --run RUN_ID
  VERB ...`. On `organize`'s account gate it also reads the library, and adds
  `library written since this plan began` when a mirrored folder changed (U1246).
- A run that ended on an error nothing expected is kept with why (U1226), and
  so is every `sync land` and `sync night` that failed: `crate run show
  RUN_ID` says when, the reason and the words, and `data.summary.failed` names
  the file its traceback is in. It keeps no answer and no gate, so there is
  nothing on it to continue.
- A gate that shows a plan is answered only once its run has shown it. On a
  verb with two gates (organize, sync pair, intake land, export set, label
  playlists, playlist redate with `--account`), answering the second early is
  refused as `gate-not-reached`.
- `--expect-digest DIGEST` binds the answer to the screen it was given over:
  it is recorded only while the run offers that digest for the gate, the one
  `run show` printed. If another process planned again in between, it is
  refused as `decision-digest-mismatch`, naming both digests and `crate run
  show RUN_ID`, and nothing is recorded. An answer as `app`, or as a
  phone's id, on a gate that shows a plan needs the flag, and is refused without it as
  `decision-digest-required`; a gate with no digest, such as
  `session.ack.backup`, takes the app's answer without one. Without the flag
  an answer binds whatever plan the run offers when it is recorded.
- If the plan moves between the answer and the apply, the run refuses as stale
  and writes nothing. When the gate found the move, the refusal shows the new
  plan; an answer recorded after it applies that plan. Otherwise start a fresh
  run.
- A database writer's gate names other runs of the same verb open or answered
  in the last twelve hours (`gate-sibling-run`). It refuses nothing.
- Every gate offers `abort`, a recorded answer that ends the run with no
  further writes, except the two `sync pair` gates (`apply` or `skip`).

| Gate | Go | Verb |
|---|---|---|
| `route.inbox.apply` * | apply | `route inbox` |
| `name.apply.confirm` * | apply | `name apply` |
| `intake.land.confirm` * | apply | `intake land`, xml bridge |
| `repair.paths.confirm` * | apply | `repair paths --apply` |
| `run.retire.confirm` * | apply | `run retire` |
| `profile.set.apply` * | apply | `profile set` |
| `intake.land.native` | apply | `intake land`, database native |
| `intake.file.native` | apply | `intake file`, database native |
| `intake.shelve.native` | apply | `intake shelve` |
| `intake.inspiration.approve` | apply | `intake inspiration` |
| `intake.set.account.confirm` | apply | `intake set` |
| `tag.retag.confirm` | apply | `tag retag` |
| `tag.rows.confirm` | apply | `tag rows` |
| `analyze.adopt.confirm` | apply | `analyze adopt` |
| `metadata.mytags-vocals.confirm` | apply | `metadata mytags-vocals --apply` |
| `rekordbox.accept.apply` | apply | `rekordbox accept` |
| `tag.remap.confirm` | apply | `tag remap` |
| `tag.suggest.confirm` | apply | `tag suggest` |
| `tag.set.confirm` | apply | `tag set` |
| `tag.second.confirm` | apply | `tag second` |
| `tag.peak.confirm` | apply | `tag peak` |
| `tag.energy.confirm` | apply | `tag energy` |
| `tag.campaign.approve` | apply | `tag campaign` |
| `taxonomy.upgrade.apply` | approve | `taxonomy upgrade` |
| `taxonomy.alias.apply` | approve | `taxonomy alias` |
| `taxonomy.folder.apply` | approve | `taxonomy folder` |
| `route.resort.apply` | apply | `route resort` |
| `adopt.apply.approve` | approve | `adopt apply` |
| `adopt.move.approve` | approve | `adopt move` |
| `adopt.backfill.approve` | approve | `adopt backfill` |
| `inbox.rotate.approve` | approve | `inbox rotate` |
| `inbox.refill.approve` | apply | `inbox refill` |
| `inbox.split.approve` | apply | `inbox split` |
| `sync.removed.confirm` | apply | `sync removed` |
| `sync.removed.retire` | retire | `sync removed --retire` |
| `swipe.apply.confirm` | apply | `swipe apply` |
| `swipe.unlist.confirm` | apply | `swipe unlist` |
| `swipe.unheart.confirm` | apply | `swipe unheart` |
| `inbox.analyzed.approve` | apply | `inbox analyzed` |
| `favorites.backfill.approve` | approve | `favorites backfill` |
| `favorites.add.approve` | approve | `favorites add` |
| `favorites.refresh.approve` | approve | `favorites refresh` |
| `favorites.split.approve` | approve | `favorites split` |
| `favorites.order.approve` | approve | `favorites order` |
| `organize.rekordbox.approve` | approve | `organize`, rekordbox side |
| `organize.account.apply` | apply | `organize`, account side |
| `sync.all.favorites.confirm` | sync | `sync all` |
| `sync.favorites.confirm` | sync | `sync favorites` |
| `sync.mark.confirm` | apply | `sync mark` |
| `sync.unmark.confirm` | apply | `sync unmark` |
| `sync.taken.confirm` | apply | `sync taken` |
| `sync.strip.confirm` | apply | `sync strip` |
| `sync.pair.rekordbox` | apply (or skip) | `sync pair` |
| `sync.pair.account` | apply (or skip) | `sync pair` |
| `sync.twins.approve` | approve | `sync twins` |
| `playlist.add.approve` | approve | `playlist add` |
| `playlist.redate.approve` | approve | `playlist redate` |
| `playlist.redate.account` | approve | `playlist redate --account` |
| `sync.release.approve` | approve | `sync release` |
| `label.sync.confirm` | apply | `label sync --go` |
| `label.playlists.confirm` | apply | `label playlists` |
| `label.playlists.crawl` | crawl | `label playlists`, over 500 calls |
| `label.mark.confirm` | apply | `label mark` |
| `label.prune.confirm` | apply | `label prune` |
| `label.heard.confirm` | apply | `label heard` |
| `export.playlist.confirm` | export | `export playlist` |
| `export.prune.confirm` | apply | `export prune` |
| `export.set.confirm` | apply | `export set` |
| `export.set.rename` | apply | `export set --rename` |
| `export.archive.confirm` | apply | `export archive` |
| `setbuild.from_sets.confirm` | apply | `setbuild --from-sets` |
| `delete.review.confirm` | trash | `delete review` |
| `repair.rows.confirm` | apply | `repair rows` |
| `repair.link.confirm` | apply | `repair link` |
| `repair.numbers.confirm` | apply | `repair numbers` |
| `tree.cutover.approve` | approve | `tree cutover` |
| `tree.revert.approve` | revert | `tree revert` |
| `rebuild.accept` | accept | `rebuild`, INBOX |
| `restore.run.confirm` | restore | `restore run` |
| `session.ack.backup` | acknowledged | `session ack` |
| `session.release.confirm` | release | `session release` |
| `account.rebind.confirm` | rebind | `account rebind` |
| `write.cloudsync.unreadable` | proceed | any database writer |

\* Not explicit: also answered inline with `-d GATE=OPTION`.

`write.cloudsync.unreadable` fires when Cratekit cannot tell whether a cloud
sync client is also writing the library. Proceeding is a decision about a
second writer; treat "could not read" as unknown, not safe.

### Retiring old gates

```bash
crate run retire --older-than 7d
crate -d run.retire.confirm=apply run retire --older-than 7d
```

Answers `abort`, as `session`, on every open gate idle longer than the
threshold (`reports.open_gate_stale_days`, 7 by default), after one confirm.
Idle counts from the run's start or last resume. A gate with no `abort`, or
whose verb is gone, is kept and named. Queued jobs are untouched.

### The backup acknowledgment

Every database write needs a backup acknowledgment on record; it lasts twelve
hours. Run `crate doctor` first: it shows both backup ages and, on
`backup.acknowledgment`, whether one is on record and when it expires. All
three live on the library volume, so with it ejected each reads `not
asserted` rather than never recorded or none: mount it and run doctor again.

From a terminal:

```bash
crate session ack
crate run decide RUN_ID session.ack.backup acknowledged --actor YOUR_NAME
crate --run RUN_ID session ack
```

A session working for you, with no terminal, or the menu bar app, in one
command:

```bash
crate session ack --as session
crate session ack --as app
```

It mints only while both backup ages are under five days, and refuses
otherwise, or when either age is unknown, as
`backup-acknowledgment-backup-too-old`; an acknowledgment already valid, of
either rule, is reported, not minted again, only while both ages read under
five days now, and over an older one it refuses the same way and leaves the
record as it is (U1177). When it can tell the library volume is not at
the configured root, every way of minting, from a terminal or in one
command, refuses before it reads an age or writes
anything, as `library-volume-unmounted` or `library-volume-mismatch`, and
says what it found at the configured root. Mount the library volume there
and run it again. Where the volume's identity can be read, as on a Mac
with the identity setup records, that covers the volume ejected, even where
it leaves its folder behind, mounted somewhere else, another volume at the
root, and the library folder missing from the volume. Where none can be
read, it refuses a root that is not there and a folder left where volumes
mount on the system's own disk, and it cannot tell another volume, or a
folder on one, at the root, nor a volume mounted by hand outside the
system's mount folders. The app is held to the ages even at a terminal,
and so is an answer to the gate given `--actor app`. The record says which
rule minted it, `session-ages` or `terminal`, and in `decided_by` who
answered, `session`, `app` or the name given.

**The ages are read again at the write** (U1177). An acknowledgment minted
by the ages rule, by a session, the app or a phone, answers for its twelve
hours only while both backups stay under five days: every live write reads
both ages again, after the library volume is checked and before the session
lock is taken, and refuses `backup-acknowledgment-backup-too-old` with the
remedy `run-backup` once either is five days old or of unknown age, so
nothing is written, the session log included. Run `crate backup run`, which
no age ever refuses, then answer again. An acknowledgment a person gave at a
terminal is judged by its twelve hours alone, as before, and a restore or
the rebuild's membership recovery reads no age at all. Every gate of a verb
that writes the database shows the ages under `backup_ages`, as read when
the gate stopped: each portion's age, the acknowledgment's rule, who decided
it and when it expires, and for one the ages rule minted, `refuses_from`,
when the oldest backup turns five days. It is for reading only: the gate's
digest and what its answer binds to never include it. Each session record
names the rule its acknowledgment was minted by and who decided it, in
`acknowledgment_rule` and `acknowledgment_decided_by`.

## Safety

- **No beat grid, ever.** No tempo element, BPM tag, average BPM field or
  ANLZ grid, in any container. rekordbox does its own analysis.
- **The live database** is written only through the guarded write (see [How it
  works](#how-it-works)). Verbs that only read take a copy.
- **Files** are trashed only by `delete review`, `swipe apply` and `intake
  unland`, to the system Trash, never deleted.
  Renames go through `name apply` and `repair paths --apply`, behind gates;
  `analyze run` renames nothing since U343.
- **The account** is written behind explicit gates. Exports and label
  playlists add only; removals happen only where a verb names them on its
  gate (`export prune`, `export set --prune`, `label prune`, `label heard`,
  `sync pair`, organize's `root` and `mirror`, `swipe unlist`, and `swipe
  unheart`, the one verb that takes a heart off).
- **Rollback**: `crate restore list` shows what a restore would undo.

### Using DEADCA7 beside Cratekit

DEADCA7 pushes playlists into one top level `DEADCA7` folder, with its cues,
grids and waveforms. Cratekit never writes into that folder (a write that
would is refused), never offers it a home in `organize`, and refuses a
taxonomy tree of that name. Doctor says whether DEADCA7 is installed, when it
last pushed, and warns when that push is newer than your last database backup:
run `crate backup run` then. Both tools need rekordbox closed; do not push
from DEADCA7 while a verb runs, or the verb's next commit refuses. A folder
named DEADCA7 below the top level is yours. DEADCA7 dates the rows it pushes
`0001-01-01`; Cratekit reads them in any time zone (as 2 January of year 1)
and never rewrites them.

## When something refuses or stalls

Read the refusal's reason and remedy before retrying, then `crate doctor`.

| Symptom | Do |
|---|---|
| "Decision required" | `crate run show RUN_ID`. |
| A job that never moves | `crate job show JOB_ID`; queued work needs `crate job resume`. `crate status --owed` names each approved job nobody ran, with its command. |
| A blocked job | `job show` gives the cause, usually a review item or a credential. |
| A resume that refuses the same way | `crate job cancel JOB_ID` and queue a fresh one. |
| `provider-call-ceiling` | The command hit the provider call ceiling (`[provider] calls_per_command`, 500, or for the account mirror a sync pass plans, `[provider] mirror_calls`, 1,000). Run the printed command; `--calls N` raises it for one run, as `crate --calls N job resume JOB_ID`, with `--calls-per-hour` beside it when N is above the hour's budget, 1,500. |
| `provider-budget` | The account has made as many provider calls in the last hour as this command may (`[provider] calls_per_hour`, 1,500, reads stopping at 1,125), counted across every command and copy. Wait until the time it names, then run it again or `crate job resume JOB_ID`; `crate --calls-per-hour N` raises the hour for one run. A `--calls` above the whole hour is refused the same way: lower it, or raise the hour with it. A `label sync` walk over every label refuses first when its estimate will not fit; ask one label with `--next --label NAME`, or one genre's labels with `--genre GENRE`. |
| `provider-night-budget` | The night pass has made as many provider calls as its line allows, the lower of what is left of `[provider] night_calls` (1,200, noon to noon, counted across every process) and one command's ceiling (500), for the account mirror the pass plans last what is left of `night_calls` as the firing began, or what it spent cannot be read. A stop at the line needs nothing: the night pass's next firing continues it, or continue it at the Mac with `crate sync land --pass-run RUN`. A spend that cannot be read refuses every firing of that night and names the ledger and the gate's state file to look at; the next night starts afresh. |
| `provider-no-answer`, or a message that Tidal did not answer in time | A call to Tidal met only silence, usually because the connection died, for example while the Mac slept: no connection within `[provider] connect_timeout_s` (10 seconds), or nothing for `read_timeout_s` (60). It is not a refusal and your sign in is not in question. The call ended and other commands can go on. A read had already been asked again where reads are, up to six times in all, so over a dead connection one read can take about six and a half minutes to say so, and a queued job, which goes on to its next track, that long for each. Check the connection, then run it again. Where the message says a change may have been made all the same, look at Tidal for it first: a playlist created twice is two playlists. An export whose new playlist got no answer stops there: delete the empty playlist if it was made, then resume the job. |
| `staging-held` | Another pass is downloading into the staging folder (`sync land`, `label sync --go`, `intake land-set` or `sync night`), named in the message, or `crate schedule install` or `remove` is changing the night's schedule. Wait for it to end, then run this again. |
| `schedule-launchctl-failed` | launchctl refused to load or unload the night pass's agent; its own words are in the message. An install that failed at the load leaves nothing installed, unless launchd may still hold the agent, when its plist is kept and the message says so; a bootout of the earlier agent that failed leaves it installed as it was. Read `crate schedule show`, then run the verb again. |
| `schedule-agent-unusable` | The agent `crate schedule show` read cannot be read, its `crate` is gone, launchd holds it with no plist, or it is anything but the agent install writes; the message names each difference. `crate schedule install` replaces it; `crate schedule remove` takes it away. |
| `schedule-agent-unwritten` | The night pass's plist could not be written or removed, the reason in the message. On a replace, the earlier schedule is booted out and its plist kept until the next login. Make your `Library/LaunchAgents` writable and install again. |
| `schedule-platform-unsupported` | `crate schedule install`, `show` and `remove` need launchd, which is macOS's. Run `crate sync night` from this platform's own scheduler, or by hand. |
| `schedule-crate-unresolved` | The `crate` an install would schedule is not an executable file. Run `crate schedule install` from the `crate` you installed. |
| `swipe-login-item-launchctl-failed` | launchctl refused to load or unload the swipe service's login item, or launchd could not be read; its own words are in the message, which says whether the plist was kept. Read `crate schedule show --swipe-serve`, then run the verb again. |
| `swipe-login-item-unwritten` | The login item's plist could not be read, written or removed, the reason in the message. Grant the path, or remove what stands in its way. |
| `swipe-login-item-unsupported` | `crate swipe serve --install`, `--uninstall` and `--installed`, and `crate schedule show` and `remove` with `--swipe-serve`, need launchd, which is macOS's. Run `crate swipe serve` by hand or from this platform's own service manager. |
| `swipe-login-item-port-unfixed` | A login item needs a fixed port, so `--install` refuses `--port 0`. Leave `--port` out for 8473, or name one. |
| `swipe-login-item-crate-unresolved` | The `crate` an install would keep running is not an executable file. Run `crate swipe serve --install` from the crate you installed. |
| `app-version-pin-drift` | rekordbox updated and no database fingerprint is recorded to judge it by. `crate rekordbox accept` with rekordbox quit ([When rekordbox updates itself](#when-rekordbox-updates-itself)). |
| `app-version-probe-refused` | rekordbox updated and a check failed, on a copy or, for a version accepted earlier, on the open database; the message names the check. A changed fingerprint: read it, then `crate rekordbox accept`. A changed schema version or key: update Cratekit. A failed integrity check or canary read: the database's own trouble, `crate doctor` first. |
| `rekordbox-absence-unconfirmed` | A process the check could not read, usually one still exiting. Wait, then continue with the printed `crate --run RUN_ID ...`. Inspect with `ps -p PID -o pid,stat,comm`. |
| `backup-acknowledgment-missing` | [The backup acknowledgment](#the-backup-acknowledgment). |
| `database-backup-running` | A backup is copying the rekordbox database, its job named in the message, and nothing was written. Wait for it, usually a few minutes, then run the same command again. A job already queued is continued with `crate job resume JOB`. |
| `backup-database-changed` | The database changed while a backup copied it, by a restore or another program, so no age was published and the last one stands. Run `crate backup run` again. |
| `session-lock-held` from a backup | A write was still under way after the two minutes the backup waits. Nothing of the database was sent; run `crate backup run` again once it has ended. |
| `backup-destination-foreign` | `backup.dest` or `backup.archive_root`, named in the message, is another library's, or holds files no marker or record says are this library's. Set it to an empty folder of this library's own; nothing was sent or archived. |
| `backup-destination-unreadable` | A backup destination could not be listed, so whose it is is unknown. Check the remote is reachable and its credential current in rclone, then back up again. |
| `library-volume-not-mounted` | A folder would have been made, or the night pass would have run, on a drive that is not mounted: the message names the path and where the drive mounts, which may be a drive other than the library's. Nothing was made in its place, and no provider call was made. Attach that drive and run it again. A scheduled night pass tries again by itself up to three times, hourly in its own window. For the night pass, a Mac asleep on battery unmounts its external drives, so keep it awake with the drive attached at the night's hour, or move the hour with `crate schedule install --at HH:MM`. Full Disk Access does not help; it answers `path-permission-denied`, a mounted path this account may not reach. |
| `library-root-unproven`, `library-root-foreign` | The backup found no library at the root, usually the volume not mounted. Mount it and run `crate backup run` again; `--library-emptied` only for a library emptied on purpose. On a root that is an empty mount point, a mirror holding files and no marker is refused `backup-destination-foreign` first: mounting the volume answers that too. |
| `sync land` lists intake jobs left open | `crate job cancel --stale-days DAYS --dry-run`, then without `--dry-run`. A queued `crate organize` download is taken by the next new pass. |
| An unknown verb | `crate profile show`: its module is off. |
| A tree "unconverged" | `crate converge`, `crate rebuild`, `crate converge`. Lines reading `untagged:` are settled by tagging or taking out, not by the rebuild. |
| A stale lock from a machine that is gone | `crate session release`. |

Exit codes by band:

| Code | Meaning |
|---|---|
| 0 | ok |
| 1, 2 | internal error, usage |
| 10, 11, 12 | decision required, decision stale, waiting on a person |
| 20 to 27 | the library refuses: busy, rekordbox open, unavailable, version pin, unconverged, unreadable, another writer, a missing prerequisite |
| 30, 31, 32 | this install: precondition, module unavailable, acknowledgment required |
| 40, 41, 42 | upstream: auth, unavailable, refused by policy |
| 50 | interrupted |

A cancelled job is its own state, never a failure.

## Where things live

| What | Where |
|---|---|
| Configuration | `config.toml` in the platform config folder (`~/Library/Application Support/cratekit/` on macOS; `CRATEKIT_CONFIG_DIR` overrides) |
| Job queue, the tag write log (`tag_writes.jsonl`), the music file steps a rehearsal reads (`file_steps.jsonl`), the latest pass's timings (`pass_timings.json`), the owned whole playlists passes left (`owned_left.json`), ISRC answers, swipe clips and covers (`swipe_clips/`), the rekordbox versions accepted and their database fingerprint (`rekordbox_versions.json`) | the installation's state folder (`CRATEKIT_STATE_DIR` overrides); doctor's `provider.isrc-cache` line names the ISRC file |
| Provider pacing and the hour's budget | the platform's own state folder, which `CRATEKIT_STATE_DIR` does NOT move, so a copy run spends from the live hour; `CRATEKIT_PROVIDER_GATE_DIR` overrides; doctor's `provider.budget` line names the file |
| Library state, active taxonomy, write sessions, snapshots, which volume the state belongs to, a fork's record | `.cratekit/` under the library root |
| Credentials | the OS keychain |
| Backups | the rclone remotes in `[backup]` |

The configuration is TOML. `crate setup` writes it. Its sections are
`[library]`, `[paths]`, `[profile]`, `[modules]` (one toggle per module, which
wins over the profile's preset), `[taxonomy]`, `[naming]`, `[acquisition]`,
`[analysis]`, `[rekordbox]`, `[backup]`, `[reports]`, `[outbound]`,
`[recognition]`, `[provider]`, `[labels]` and `[swipe]`. Every key, with its default
(required keys have none, and setup asks for each):

| Key | Default |
|---|---|
| `schema_version` | required (setup writes it) |
| `library.root` | required, the library folder on the music volume |
| `library.volume_id` | required, the volume's identity, never a mount path |
| `library.db_path` | required, the rekordbox database |
| `library.db_outside_root_acknowledged_on` | unset (the date you accepted a database outside the library root; unset refuses one there) |
| `library.music_dir` | `"Music"` |
| `library.processed_dir` | `"Processed_Tracks"` (where `intake shelve` files a batch) |
| `library.sets_dir` | `"Set_Recordings"` |
| `library.state_dirname` | `".cratekit"` |
| `library.location_prefix_map` | `[]` (setup offers a rule when rekordbox records paths under another base) |
| `library.keep_folders` | `["WIP", "GIG READY", "ARCHIVE", "Bandcamp Purchases"]` (the root folders whose playlists keep a disliked or removed track; at least one) |
| `library.tools_dir` | `"Music/Tools"` (a folder under the root, relative to it; the genre tree leaves the separators and other tools in it alone) |
| `paths.download_staging` | required, where downloads land first |
| `profile.name` | required, `slim`, `full` or `custom` |
| `modules.<module>` | unset (the profile decides; `true` or `false` overrides it) |
| `taxonomy.template` | `"default"` |
| `naming.lossy_marker` | `"[MP3]"` |
| `naming.path_budget_bytes` | 250 |
| `naming.filename_max_bytes` | 255 |
| `acquisition.adapter` | `"vendored"` (see [`adapters.md`](adapters.md)) |
| `acquisition.quality` | `"hi_res"` (the hi res master when rekordbox exports its rate, CD quality otherwise; `"lossless"` is CD quality always) |
| `acquisition.pacing_delay_s` | unset (the adapter's own pacing) |
| `acquisition.concurrency` | 1 (under `hi_res`, the vendored adapter downloads one at a time whatever it says) |
| `acquisition.lossless_policy` | `"strict"` (or `"allow_lossy_marked"`, which marks every lossy file) |
| `analysis.jobs` | unset (probed from memory, never from a CPU count) |
| `analysis.energy_calibration` | `"auto"` (no verb reads it yet) |
| `analysis.tempo_floor` | 80 |
| `analysis.tempo_ceiling` | 160 |
| `analysis.drift_cut` | 1.5 |
| `analysis.rekordbox_vocal_strength` | 1 (the weakest frame of rekordbox's Vocal analysis that counts, 1 to 4) |
| `analysis.rekordbox_vocal_cut` | 10.0 (the percent of such frames at which a track rekordbox scored has vocals) |
| `rekordbox.pinned_pyrekordbox` | `"0.4.4"` |
| `rekordbox.pinned_db_version` | `"6000"` |
| `rekordbox.pinned_app_version` | unset (unset refuses every database write; setup proposes one) |
| `rekordbox.validated_on` | unset (the date the pin was confirmed against a real write; a version accepted after an update keeps its own date in `rekordbox_versions.json`, never here) |
| `rekordbox.app_path` | unset |
| `backup.remote` | unset (read from the destinations) |
| `backup.dest` | unset, an rclone `remote:path` |
| `backup.archive_root` | unset, an rclone `remote:path` |
| `backup.db_dest_root` | unset, an rclone `remote:path` |
| `backup.exclude` | unset, folders under the library root the files backup never sends (U1124) |
| `reports.intake_stale_days` | 30 |
| `reports.intake_expired_days` | 90 (the days after its newest landing at which `inbox rotate` removes a playlist from INBOX / Archive, U1232, and the intake aging report's expired band for one under INBOX outside its Archive; the report reads one in Archive, or in an `Old` not yet moved over, as kept) |
| `reports.open_gate_stale_days` | 7 |
| `gates.rehearsal_threshold` | 300 (a plan holding more items is rehearsed on a copy even when it only adds; 0 rehearses every plan) |
| `outbound.export_stale_days` | 7 (past this age an export's plan says it is old; never a refusal) |
| `outbound.pair_skip_folders` | `["ARCHIVE"]` |
| `outbound.twin_homes` | `{}` (a table of Tidal root folder to the rekordbox top level folder its twins live under, U1204; a year folder is refused) |
| `outbound.twin_name_homes` | `{}` (a table of the first word of a Tidal playlist's name, case ignored, to the rekordbox top level folder its twin lives directly in, U1219; `outbound.twin_homes` wins; a word given twice but for case is refused) |
| `outbound.pair_order_every_pair` | false (only GIG READY pairs keep Tidal's order) |
| `recognition.host` | `"identify-us-west-2.acrcloud.com"` |
| `recognition.monthly_calls` | 1000 (a refusal past it, never a warning) |
| `provider.min_interval_s` | 1.0 |
| `provider.cooldown_s` | 900 |
| `provider.calls_per_command` | 500 |
| `provider.isrc_cache_days` | 30 (0 turns the ISRC cache off) |
| `provider.calls_per_hour` | 1500 (over any sixty minutes) |
| `provider.reserve_share` | 0.25 (kept for writes and downloads) |
| `provider.night_calls` | 1200 (the night pass's budget, noon to noon, every firing) |
| `provider.night_calls_per_hour` | 1000 (the hour the night pass holds the account to, room for a whole account mirror plan) |
| `provider.mirror_calls` | 1000 (the account mirror a sync pass plans, or `calls_per_command` where higher, held to the hour's budget) |
| `provider.connect_timeout_s` | 10 (seconds a Tidal call may take to connect, 1 to 120) |
| `provider.read_timeout_s` | 60 (seconds a Tidal call may hear nothing, 1 to 120; an answer that keeps coming is never cut off) |
| `labels.offer_per_sweep` | 10 |
| `labels.new_playlist_age_days` | 30 |
| `swipe.skip_days` | 7 |
| `swipe.like_days` | 180 |
| `swipe.favorite_days` | 365 |
| `swipe.dislike_kept_days` | 365 |
| `swipe.unanswered_days` | 14 (a dealt track never swiped waits this long before it is dealt again) |
| `swipe.like` | "keep" (a like records only; "playlist" also puts the track in Liked) |
| `swipe.dislike` | "remove" (a dislike removes as `swipe apply` does; "mark" removes nothing and puts the track in Disliked) |
| `swipe.new_days` | 30 (how far back Sift's New downloads reaches by Date Added, read on the Mac) |
| `swipe.night_clips` | 500 (how many phone clips one `crate sync night` cuts, about a second each; the rest wait for the next run) |
| `swipe.auto_apply` | false (true applies a phone's dislikes and favourites with nobody at the gate once the swiping has stopped for a minute, U994, U1229, and when rekordbox quits with the menu bar app running, U1012) |
| `swipe.auto_apply_max_removals` | 50 (the most tracks a run or a phone's automatic Approve may remove with nobody at the gate; a plan that removes more waits for a person, and 0 makes every removal wait, U1235; and the most an `organize` a session approves may unfile, U1242) |

Each `swipe` wait is a whole number of days from 1 to 3650. `swipe.like` is
`keep` or `playlist`, `swipe.dislike` is `remove` or `mark`, and a phone's cap
can only weaken the dislike (see Pairing). `swipe.night_clips` is a whole
number from 1 to 50,000, and `swipe.auto_apply_max_removals` a whole number, 0
or more, read again before each run.

An ISRC answer is shared by every verb, so a rehearsal and the live run pay
for a lookup once. A copy run that redirects `CRATEKIT_STATE_DIR` should point
`CRATEKIT_ISRC_CACHE_DIR` at the live state folder. The provider gate needs no
such step: it never follows `CRATEKIT_STATE_DIR`, so a copy run's calls are
counted in, and stopped by, the live hour's budget.

A code is asked of the provider only when it can be an ISRC: twelve
characters once hyphens and spaces are dropped and it is upper cased, two
letters, three letters or digits, then seven digits. Any other code, such as
the longer ones a recognition service sometimes answers, is not found with no
call and nothing kept, and the run's ISRC lookups line names it. The provider
client's own log lines never reach the terminal; when it logs an error during
a run, the envelope names it under `provider-client-log`.

## Working with an AI assistant

Twelve operator guides ship with the package, one per workflow area. Keep the
agent's workspace outside the Cratekit clone:

```bash
mkdir -p ~/cratekit-work
cp operator/AGENTS.md operator/CLAUDE.md ~/cratekit-work/
crate skills install --into ~/cratekit-work/.claude/skills
```

`crate skills install` with no `--into` writes to the agent skills folder in
your home directory, shared by every project. Run it again after upgrading;
it refreshes stale copies.

| The agent may | You do |
|---|---|
| run `doctor`, `status`, reports and audits | run anything that writes |
| read a refusal and name the remedy | answer a gate by name |
| propose the verbs and the order | record the backup acknowledgment once either backup is five days old |
| read back what a run reports | quit rekordbox and its agent |

## Going deeper

| For | Read |
|---|---|
| Which workflows have run for real | [`cutover.md`](cutover.md) |
| Signing in, switching downloader | [`adapters.md`](adapters.md) |
| A term that means something specific here | `CONCEPTS.md` |
| Known problems, recorded and not fixed | [`residual-findings.md`](residual-findings.md), the older ones in `ledger/` |
| Past problems and their causes | `solutions/` |
| Working on Cratekit | [`DEVELOPING.md`](DEVELOPING.md), [`METHOD.md`](METHOD.md) |
