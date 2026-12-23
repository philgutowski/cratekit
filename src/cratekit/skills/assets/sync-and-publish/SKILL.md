---
name: sync-and-publish
description: Bring the library current from every enabled source, and publish one library playlist back out to a streaming account. Use when someone says sync, catch up the library, pull what is new, sync my hearted tracks or favourites, or export a playlist, and when a queued sync or export sits at a confirm gate, exits asking for a decision, or refuses the same way on every resume.
---

# Sync and publish

Two directions across one queue. Inward is every enabled source's increment.
Outward is a playlist written to a streaming account, add only, and only after
somebody confirms it.

Nothing here is required to use the product. These verbs run from the command
line without any skill installed, and this exists so the queueing model, the
gates, and the add-only rule are not things a person has to infer from a
refusal.

## Sync queues, it does not run

`crate sync all` queues each enabled source's own increment, the same job that
source's own verb would queue, and reports every source: what it queued and
under which job, and why anything was not queued. Labels are not among them.
Label releases are taken with `crate label sync`, which asks label by label, and
the pass names that verb rather than sweeping them. There is no monolithic gated
run to sit and watch, so the verb returning almost immediately is the design
rather than a failure.

```bash
crate status
crate sync all --export COLLECTION-EXPORT
```

Run the status verb first. It answers per source sync state, open runs, and
unconverged trees, which is what says whether the last increment finished
cleanly before you queue another one on top of it.

The export is what the favourites source reads. Without it the other sources
still queue and favourites is reported as not queued, with the reason. When
favourites is enabled the pass asks one confirm gate, `sync.all.favorites.confirm`,
before it queues anything at all, so answering it and running again never queues
a source twice.

Every job queued by one invocation shares a single run identifier, so all the
sources append to one importable file instead of producing one apiece. That
shared run is the reason an incremental sync never multiplies the hand import,
and it is why queueing sources one at a time by hand costs you an import per
source.

Which sources exist is a property of the profile, not of this verb. A slim
profile enables playlists alone, which has no worker yet, so a slim pass queues
nothing, names playlists as not built, and reports a no-op rather than an ok.
That is the profile answering, not the sync failing.

## Driving the queue

The queue is the thing to watch after `sync all` returns.

```bash
crate job list --state queued --state running
crate job show JOB-ID
crate job resume JOB-ID
crate job cancel JOB-ID
```

`--state` is repeatable and refuses a state it does not declare rather than
matching nothing, because a filter that silently matches nothing looks exactly
like an empty queue and the next move is to conclude the job vanished. The
declared states are queued, running, blocked, succeeded, failed, and cancelled.
Cancelled is its own state rather than a flavour of failed, so a job somebody
stopped on purpose is never read as one that broke.

`--job` on a source's own sync verb does not start anything. It continues the
increment already queued under that identifier, which is what a resume
re-invokes. `sync all` takes no `--job`, because it queues nothing under its own
name: resume the source's job instead.

```bash
crate sync favorites --job JOB-ID
```

## A cursor advances only on a clean pass

Each source keeps a cursor recording its last clean completion. It advances only
when every item that was in scope finished without error, so a partial failure
leaves it where it was and the next increment covers that ground again. That is
deliberate. The cursor is an audit record of how far a source got, not a floor
the next run filters by, and treating it as a floor is how a failed item becomes
permanently invisible.

A source whose every listing call failed raises rather than recording an empty
pass, because "nothing new" and "could not ask" are different answers and only
one of them should move a cursor.

## Favourites move both ways, and neither way removes

`crate sync favorites` is the outbound half. It reads the favourites playlist out
of a collection export and hearts each matched track on the account. It writes
nothing in the library: no colour, no Favorite tag and no playlist membership,
and the pass that queues the sweep says so in its own report, before any heart
is written. The inbound half is
`crate intake playlist favorites`, which resolves the account's hearts against
the library and queues the ones it does not own for acquisition.

```bash
crate sync favorites --export COLLECTION-EXPORT
crate sync favorites --export COLLECTION-EXPORT --run-id SHARED-RUN-ID
```

The export is not optional here either. This verb decides what to write by
reading it, so an invocation without it refuses with `outbound-export-required`
before anything is queued.

Neither half removes anything, and that is structural rather than a default. The
heart-back engine has no remove path at all, and an argument whose name sounds
like one is recognised and then ignored, so no combination of inputs un-hearts a
track or un-colours a row. The reason is worth carrying: a heart marks a
favourite rather than ownership, un-hearting is a one tap action, and mirroring
a removal would cost a downloaded file for a fingertip.

`--run-id` is this verb's own argument and carries the intake run shared with
the other sources in a sync. It is not the root `--run` flag, which carries the
run a gate decision was recorded against. Two different runs travel with this
verb, and conflating them is how a confirmed sync ends up in the queue with
nothing able to advance it.

## The confirm gates

Favourites sync and playlist export each declare a confirm gate before anything
reaches the account, and both are explicit. Explicit means there is no blanket
affirmative anywhere: no config key, no environment variable, no flag that says
yes to everything. Each gate is answered by name, on one run.

Answer it on the invocation when you are the one running it:

```bash
crate --decision sync.favorites.confirm=sync sync favorites
crate --decision export.playlist.confirm=export export playlist PLAYLIST-KEY
```

Or let it refuse and answer afterwards, which is the case that actually matters:
a detached job parked at a gate, a run that exited hours ago, a second person on
the same library.

```bash
crate run show RUN-ID
crate run decide RUN-ID sync.favorites.confirm sync --actor NAMED-OPERATOR
```

An unanswered gate exits with a decision-required code carrying the gate name,
its options, and the run identifier, so read the refusal rather than guessing
what the gate is called. The answer is recorded with the actor who gave it and
against the digest of the plan that was offered. If the plan moves, the decision
reads as stale and the gate asks again rather than applying yesterday's yes to a
run that has since grown.

## The other gate favourites can reach

Favourites sync writes rekordbox rows, so it can also reach the shared gate
raised when the guarded writer cannot read Cloud Library Sync state. Its options
are proceed and abort, and it is explicit for the same reason the confirms are:
going past a guard that could not rule out a second writer is a per run act by a
named actor, never a setting.

Do not answer that one by reflex. Run the health check, leave the application
closed while these verbs write, and read "could not read the state" as unknown
rather than as safe.

```bash
crate doctor
```

## Export is add only, and it confirms before it writes

`crate export playlist` takes the stable identifier of a library playlist, never
its title, and refuses when the identifier is missing rather than guessing.
Tracks the service cannot match are reported instead of being silently dropped,
so the report is the thing to read afterwards, not the count.

```bash
crate export playlist PLAYLIST-KEY
crate --output json export playlist PLAYLIST-KEY
```

Reach for the JSON form when something other than a person is reading the
result, because the human rendering is free to change and the payload is not.

A re-export of the same local playlist updates the remote playlist this library
already wrote rather than creating a second one, because the outbound ledger
holds the remote identifier. That ledger survives a library rollback on purpose.
The account does not roll back with the library, and a forgotten remote
identifier is exactly how the next export duplicates everything. Each added
track is recorded before the next write, so an interrupted export resumes
without adding anything twice.

## When a resume refuses the same way every time

A resumed export or favourites sync carries the run its confirmation was
recorded against, so the respawned process meets the gate with the decision
already in place. A job frozen by an older build carries no such run, resumes
without it, mints a fresh one, and exits decision-required again, forever. The
symptom is a job that is confirmed and still cannot move.

Cancel it and queue a new one rather than resuming it a fourth time.

```bash
crate job show JOB-ID
crate job cancel JOB-ID
crate sync favorites
```

## What lands locally

A sync run writes one importable file into the staging directory, named for the
run, and every source in that run appends to it. The file is registered when it
is created and counts as intake only once it is marked complete, so debris left
behind by a crash is not picked up by the next run. While the import is still
owed, it surfaces as a pending human action on the run rather than as a line of
output that scrolls away.

```bash
crate run show RUN-ID
crate status
```

Marks are held back until that local file exists and is non-empty, and they
are rechecked before they are applied. A mark changes no title on the
streaming account: it records the playlist as taken in Cratekit's own record,
so no later sync offers it again. Marking first is how a crash would leave a
playlist taken while the library has nothing to import.

A playlist made from a tracklist with `crate export set` is never swept, so no
pass marks it. It leaves the top of the account by a step of its own, once an
intake file or an INSPIRATION playlist carries its name or the library holds
its tracks. A set still short of a track stays and names what it lacks, and a
library that cannot be read files nothing. The step stops at the same account
gate as the marks, and a `--pairs` pass leaves it waiting there.

```bash
crate organize --report --only sets
crate organize --only sets
```

Playlists the account carries with an old `DOWNLOADED ` prefix still read as
taken. To retire that prefix, run `crate sync taken` once, which records every
one of them, then `crate sync strip`, which takes the prefix off each behind
its own gate and can be run again after a provider's call ceiling stops it.
