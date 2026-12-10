# Residual findings

Findings that are accepted but not yet fixed. The Definition of Done requires
this file to be current before each merge, so a known problem is a recorded
decision rather than something a future reader has to rediscover.

Each entry says what was found, why it was not fixed here, and what closes it.

The older findings are archived by number range in `docs/ledger/`, every entry
byte for byte as filed, and `board.py residuals --search WORDS` searches them
all. An amendment to an archived entry is made in its archive file.

---

## R-2282. A genre chosen whose file did not take is a warning in swipe apply, where tag set refuses

**Found:** at the review of #1164, U1000, 2026-12-01.

**The mechanism.** `crate tag set` refuses `tag-set-unwritten` when a file moved
since the plan, refused the write or read back wrong, after the rest landed
(`src/cratekit/tagging/genre_set_cli.py`). `swipe apply` calls the same writer and
reads the same `FilesWritten`, but leaves those answers waiting, says so under
`swipe-apply-genre-waits`, and the pass exits 0, since a refusal there would come
after the favourites and could not stop what already landed. It is a conservative
call of U1000's, recorded because the card says every refusal `tag set` makes
stands.

**Measured cost.** Driven at the engine level only
(`tests/test_swipe_genres.py`, a file rewritten between plan and write): the answer
waits and is named, nothing is lost, and the next pass tries again. An exit 0 over a
named warning is the cost; a script reading only the exit code is told the pass was
clean.

**Closes when:** the pass exits with `tag set`'s refusal code over the warning once
everything else is settled, or the card's wording is amended. Ledger only.

---

## R-2283. A dislike left as not the track the phone was shown keeps its row from every phone until it is answered again

**Found:** at the review of #1164, U1000, 2026-12-01; the shape is U986's and U990's.

**The mechanism.** `swipe plan` answers a dislike whose row's artist, title or
location no longer match what the phone was dealt `left`, and the answer stays
waiting. `deck.order` holds back a row whose standing swipe is a waiting dislike,
so the row is dealt to no phone while it stands, and every `swipe apply` lists it
as left.

**Measured cost.** Driven by U1000's round two review with a batch recording the
dislike under another title: a year later another phone is dealt rows 1 and 3 and
never row 2. The realistic producer, a track renamed after it was dealt, was not
driven. Nothing is written or lost; the track is not judged again until a phone
answers it, which it cannot be dealt to do.

**Closes when:** a left dislike's row is dealt again after its wait, or `swipe
verdicts` offers a way to settle it. Ledger only.

---

## R-2284. A swipe apply refusal after a genre write has landed names no tag set session, and the next pass settles that genre no effect

**Found:** at the review of #1164, U1000, 2026-12-01.

**The mechanism.** `swipe apply` writes each genre chosen through `tag set`'s
`apply_set`, one guarded session a genre, before any disliked row leaves
(`src/cratekit/swipe/apply.py`, `apply`). When a later genre's write, or the
removal after them, refuses, the refusal goes up as it came, or wrapped by U992's
`_placed_then` when favourites were placed: neither names the `tag-set` session
of a genre already written. The answers are not settled, so the next pass finds
those rows already carrying the genre and settles them `no effect, the file and
the row already carry it` rather than `applied`.

**Measured cost.** Driven by the review with the second genre's `apply_set`
monkeypatched to refuse: exit 11 naming only that refusal, row 1 durably given its
genre with its session unnamed, and its answer settled `no effect` on the next
run. The genre is written and restorable through `crate session list`; what is
lost is the name in the refusal and the answer's word. No real producer of the
second refusal was driven (rekordbox starting mid pass, a read back failing).

**Closes when:** a refusal after a genre write names each genre session written,
and a genre answer whose row already carries the genre a recorded `tag-set` session
of this pass wrote settles `applied`. Ledger only: a wording and a state word, no
loss.

---

## R-2285. The approved sentence for swipe apply with no person at its gate names removals and favourites, not the genre writes U1000 added

**Found:** at the build of #1164, U1000, 2026-12-01.

**The mechanism.** Idea #1148 carries the sentence approved for CLAUDE.md, to land
with U994 (#1158), letting `crate swipe apply` answer its own gate when a phone
syncs: it removes disliked rows, moves their files to the Trash and writes
favourites. U1000 puts the genres chosen on the phone through the same pass, plan,
digest and gate, so a gate answered with no person would also write file tags and
rows' genres, which the approved sentence does not name.

**Measured cost.** None yet: U994 has not landed, and today every `swipe apply`
gate is answered by a person or the app over the digest shown.

**Closes when:** U994 either names the genre writes in the sentence it lands,
with Phillip's approval, or holds them behind a person's gate. Ledger only; U994's
card is where it is read.

---

## R-2286. swipe apply's rehearsal compares the genre plans on its copy but writes none of them there

**Found:** at the build of #1164, U1000, 2026-12-01.

**The mechanism.** `swipe apply` rehearses its placement and removal on a copy of
the database with the library state redirected. The genre writes (U1000) go
through `tag set`'s `apply_set`, whose first write is the file itself and whose row
write waits on the file's read back, so they cannot be applied to a copy without
writing the real file. The rehearsal plans them on the copy and its digest must
equal the live one, which proves the plan, not the write. `tag set` itself has no
rehearsal.

**Measured cost.** None driven: the row write is `tag set`'s guarded one, read
back after the commit, and its refusal stops the pass before any row leaves. What
is not had is a rehearsal of the `GenreID` write itself on the copy.

**Closes when:** `tag set`'s row write can be rehearsed on a copy without its
file, or a decision says the plan's equality is enough. Ledger only.

---

## R-2287. A synced playlist the account no longer lists keeps every disliked version from settling

**Found:** at the review of #1165, U1001, 2026-12-01.

**The mechanism.** `swipe unlist` leaves a synced playlist the account no
longer lists, as `unlisted`. While any synced playlist is left, no version
settles (`swipe/unlist.py`, `read` and `plan`). So a playlist deleted on the
account, still named by the sweep cursor or the taken record, keeps every
recorded dislike queued, and every pass reads every synced playlist again.

**Measured cost.** Driven by the reviewer: the queue never drains. Nothing
is lost and the report names the playlist each time, so the cost is reads
and a repeated line.

**Closes when:** the read reuses `sync removed`'s not found sighting and
retirement (U320), so a retired playlist no longer stops a settlement.
Ledger only.

---

## R-2288. A disliked version left on a playlist as a doubt is settled and never asked about again

**Found:** at the build of #1165, U1001, 2026-12-01.

**The mechanism.** Two listed tracks carrying the version's ISRC, or its
folded artist and full title, are a doubt. The track stays and the plan says
so. Once every synced playlist read whole, the version settles anyway
(`swipe/unlist.py`, `plan`). That was the conservative call, so a doubt is
not repeated on every pass.

**Measured cost.** By design. A doubt is shown once on the gate screen and
in the report, and a person takes the track off by hand.

**Closes when:** Phillip asks for doubts to stay queued, or for a verb that
lists them. Ledger only.

---

## R-2289. swipe unlist takes the identity of the first download report naming a file, where sync removed leaves a file two rows claim

**Found:** at the review of #1165, U1001, 2026-12-01.

**The mechanism.** `versions` (`swipe/unlist.py`) keeps the first report row
whose resolved paths name the disliked file. If two reports name one file
with different provider ids, the second is never matched.

**Measured cost.** Not driven. At worst a version stays on a playlist under
the second id, which errs toward keeping.

**Closes when:** a file two reports name is matched by every id they carry,
or is said. Ledger only.

---

## R-2290. A dislike's reservation in the outbound ledger vouches for taking tracks off a playlist the product did not make

**Found:** at the build of #1165, U1001, 2026-12-01.

**The mechanism.** The client's `remove_tracks` refused every playlist that
is neither product made nor half of a pair (R-836, U130). Nearly every
playlist the library syncs is one of Phillip's own, so U1001 could not take
a disliked version off one through the existing write. Decision 4 on #1148
asks for exactly that removal, so U1001 added a third voucher, taken as the
conservative way to honour it. It applies to `remove_tracks` alone, never
`order_tracks`, and only for the very tracks a removal in the ledger's
`dislikes` map holds reserved on that playlist. `swipe unlist` writes the
reservation just before the call and releases it after, in a `finally`. A
pass releases any reservation a killed run left before it plans, and a
settlement clears its own (`modules/outbound/ledger_dislikes.py`,
`TidalAccount._vouched`).

**Measured cost.** None measured. The review drove a killed run, then the
real client removing an unreserved track while the reservation stood. The
fix round closed that: the voucher now names its tracks, and stale
reservations are released. The four other callers of `remove_tracks` were
read, not driven, toward a reserved playlist.

**Closes when:** Phillip confirms the widening at the first live run (the
attended card this unit files), or asks for a narrower route. Ledger only.

---

## R-2291. swipe unlist does not say when session records could not be read, and a version then matches by name alone

**Found:** at the review of #1165, U1001, 2026-12-01.

**The mechanism.** `swipe_unlist` drops the unreadable records
`session.scan_log` returns (`swipe/unlist_cli.py`). A version whose download
report sat in one is matched by its artist and full title only, where
`sync removed` warns with its records unreadable cause.

**Measured cost.** Not driven. With no provider id or ISRC, the version can
be left as a doubt, or missed where the account spells its title
differently, and then settle with a clean report.

**Closes when:** the verb warns, as `sync removed` does, and settles nothing
while a record is unreadable. Ledger only.

---

## R-2292. A revoke that lands while `swipe apply` runs leaves a removed track's answer kept, with a false reason and no off account record

**Found:** at the review of #1193, R-2270, 2026-12-01.

**The mechanism.** `crate swipe phones --revoke` takes no lock that `crate swipe apply` holds. If the revoke commits after the apply pass has removed a row and before `store.settle_pass` moves its answer (`swipe/apply.py`), the revoke keeps the answer with `REVOKED` as its reason, `settle_pass` then reads it as settled, the off account record U991 writes beside an applied answer is never written, and every later `swipe apply` warns that the dislike was undone on the phone afterwards.

**Measured cost.** Driven only by a monkeypatch that runs the revoke inside `settle_pass`; two real processes were not raced. A person pays a false verdict and warning, and the track stays on the account's playlists. A revoke between the gate and the approval, or during the rehearsal, was driven and is safe (no op, or a stale decision with nothing written).

**Closes when:** `settle_pass` treats an answer kept with `REVOKED` after its removal as applied, or the revoke and the apply pass share a store lock, with a test of the interleaving. Ledger only: no row or file is lost, the removal itself was approved at the gate.

---

## R-2293. The unattended apply is one run at a time within one service process, not across processes

**Found:** at the review of #1158, U994, 2026-12-01.

**The mechanism.** `swipe/auto_apply.py`'s `Runner` holds its one run at a
time with an in process lock. A second `crate swipe serve` on another port, or
a person running `crate swipe apply` at a terminal while the app's run is
under way, is not held back by it, and the app does not read the sibling run
warning that approving both would race two writes.

**Measured cost.** Not driven with two processes. The write handle replans and
refuses a moved digest (`decision-stale`), and the destructive session's own
lock stands between two writers, so the second is refused rather than racing;
the cost expected is a wait said as plan refused.

**Closes when:** a library scoped file lock is held around `run_once`, or a
test with two processes shows the second refused with nothing written. Ledger
only.

---

## R-2294. The unattended run's rehearsal redirects the process environment while the service's routes keep answering

**Found:** at the review of #1158, U994, 2026-12-01.

**The mechanism.** `crate swipe serve` now dispatches `swipe apply` in its own
process, on the runner's thread. The rehearsal (`intake/rehearsal.py`,
`redirected`) sets the configuration and state directories in `os.environ` and
resets the configuration cache for the whole process, while the HTTP threads
keep answering phones.

**Measured cost.** None found: the routes read the clip folder, the answers
store and the taxonomy from paths fixed when the service started. Not driven
with a request landing inside a rehearsal.

**Closes when:** the run is dispatched in a child process, or the routes pause
while a run rehearses, or a test lands a request inside a rehearsal and reads
the right store. Ledger only.

---

## R-2295. A swipe serve killed by SIGTERM or SIGHUP stops an unattended run wherever it is

**Found:** at the review of #1158, U994, 2026-12-01.

**The mechanism.** `swipe/serve_cli.py` joins the runner when the service
stops on Ctrl-C, and the runner's thread is not a daemon, so a normal stop
lets a run under way finish. A SIGTERM or SIGHUP (a terminal window closed, a
launch agent stopped) has no handler and ends the process mid run.

**Measured cost.** Not driven. A run cut after rows left the collection is
finished by the next run, as a stopped `swipe apply` is (U991's finishing
path); a run cut inside the database write is the write handle's own
transaction.

**Closes when:** `swipe serve` turns SIGTERM and SIGHUP into the same stop as
Ctrl-C, or a test kills a run mid pass and the next run finishes it. Ledger
only.

---

## R-2296. An unattended run that waits at its gate leaves its run record open

**Found:** building #1158, U994, 2026-12-01.

**The mechanism.** Every unattended run asks `swipe apply --unattended`,
which records a run at its gate; when the answer as `app` is then refused (the
plan moved, rekordbox opened), the run keeps its recorded answer and is never
continued. The next batch starts a new run, so these accumulate under the
runs directory.

**Measured cost.** Not driven over time. Each is a small file; an answer bound
to its digest cannot apply a moved plan, and `crate run retire` takes old
gates away.

**Closes when:** the service retires the runs it leaves, or a sitting's
`crate run retire` is shown to take them. Ledger only.

---

## R-2297. A swipe login item's bootout that launchd settles late is read as a failure, and --installed exits 0 with problems

**Found:** at the review of #1203, U1008, 2026-12-01.

**The mechanism.** `cli/swipe_login.py: _boot_out` reads `launchctl print` once right after `bootout`. Real launchd can answer the bootout before the service has gone, so a replace or an uninstall may refuse with "launchd still holds the login item" while it is still leaving, as `crate schedule` does for the night's agent. Separately, `--installed` exits 0 with outcome no op whatever its `problems` list holds, where `crate schedule show` fails; the summary carries every problem as data for the menu bar app that will read it.

**Measured cost.** Not driven against real launchd, which a cloud container cannot run; on the fake the refusal is correct and running the verb again succeeds. No consumer reads `--installed`'s exit code yet.

**Closes when:** the bootout is read again for a bounded few seconds before refusing, and the menu bar card that shows the login item (filed behind the menu bar hold) decides whether problems fail the verb. Ledger only.

---

## R-2298. An installed swipe login item is reported ok while its service cannot start, and the probe accepts any page on the port

**Found:** at the review of #1203, U1008, 2026-12-01.

**The mechanism.** `crate swipe serve --install` proves only that launchd loaded the agent, not that `crate swipe serve` starts under it: with no configuration file, or with the port already held by another process, the agent exits with `config-unusable` or `swipe-serve-unavailable` and launchd starts it again about every ten seconds, appending each refusal to `schedule/swipe-serve.log`. `--installed` then reads loaded, and its probe (`cli/swipe_login.py: probe`) reads any 200 on `GET /` as the swipe service answering, so a foreign server on the port shows every row ok.

**Measured cost.** Driven by the round one reviewer on fakes: 247 and 332 bytes a start, about 2.9 MB a day at launchd's documented throttle (the rate not measured). The likely producer, a terminal `crate swipe serve` left open at install, ends well when it closes. A plain `http.server` stood in for the foreign server.

**Closes when:** install loads the configuration and checks the port before bootstrap, reads the probe again shortly after it, and the probe asks a route only the swipe service answers. Ledger only: the status says loaded truly, and the log is the place a person reads why.

---

## R-2299. Whether rekordbox reads a My Tag link marked removed as taken off is unmeasured, and mytags-vocals now tags such a row again

**Found:** at the build of #1196, R-2277, 2026-12-01.

**The mechanism.** A No vocals answer on a tagged track takes the vocal My Tags off by setting `rb_local_deleted` on each `djmdSongMyTag` link and keeping the row (`rb_nodes.remove_my_tags`, through the guard's `untags` admission). Every Cratekit reader (`write/vox_tag.py`) reads a marked link as no tag, so routing follows it. Whether rekordbox's own My Tag view and its export read the marker the same way, and whether rekordbox marks a link it takes off by hand or deletes it, was not measured: the container has no rekordbox. Since `add_my_tag` now reads the marker as the reader does (the mechanism of R-2063), `metadata mytags-vocals --apply` tags a row again whose link reads marked removed, unless a hand No stands for it; on base it reported that link `already`.

**Measured cost.** None driven. If rekordbox ignores the marker, a track a No took `vox` off still shows `vox` in rekordbox while Cratekit files it outside `with vox`. If rekordbox marks a link a person takes off by hand, `mytags-vocals --apply` puts the tag back when the file's score clears the cut and no hand No stands.

**Closes when:** the first real phone sync (#1162) reads, on a throwaway track, what rekordbox shows after a No took its `vox` off, and a My Tag taken off by hand in rekordbox is read back from the copy. Ledger only: it closes at an attended sitting.

---

## R-2300. ensure_my_tag_value mints a djmdMyTag id as an int, the shape the link table's fix removed

**Found:** at review round two of #1196, R-2277, 2026-12-01.

**The mechanism.** `rb_nodes.ensure_my_tag_value` creates a `djmdMyTag` row with `ID=db.generate_unused_id(..., is_28_bit=True)`, an int, while every row read back carries a text id. Round one of R-2277 found the same shape in `add_my_tag`, where an int link id beside a marked link in one flush made the commit raise `Could not sort objects by primary key`, and fixed it there with `str()`. A clash in `djmdMyTag` needs an existing text keyed row of that table dirtied in the same flush, and no writer in `src` modifies an existing `djmdMyTag` row.

**Measured cost.** None. Two mixed passes that create int keyed values beside marked links were driven and neither produces it; reachability is otherwise unmeasured.

**Closes when:** the id is coerced to text at its source, `ID=str(...)`, as `docs/solutions/database-writes` prescribes for a minted content id, with a test. Ledger only.

---

## R-2301. A building session's Paused comment reads as a dead hold, so the queue offers paused work as resume

**Found:** at the review of #1202, U1007, 2026-12-01.

**The mechanism.** `cloud_state` in `scripts/board.py` reads any session heading it does not know as a hold. #1083 and #1085 each end on a building session's `**Paused.**` of 2026-11-30, so after eight hours `board.py cloud` lists both as `resume ... the session is gone` and offers them first.

**Measured cost.** On 2026-12-01 the queue offered both paused cards to new threads; the review replayed their real comments on base and branch alike. Whether a pause meant "do not take" was not asked.

**Closes when:** a pause is carried by the `on-hold` label U1015 added, which the queue already honours, or the skill's heading table names `Paused` with its meaning and the reader honours it, or building sessions stop posting it. Ledger only: it needs a decision on what a pause means before it is a card.

---

## R-2302. A swipe apply stopped between making Liked or Disliked and recording its id leaves a playlist that reads as a person's

**Found:** at the build of #1168, U1003, 2026-12-01.

**The mechanism.** `marks._add` makes the playlist inside the additions
commit, and its id reaches the answers store only once that commit has landed
(the witness calls `made` even when the commit then raises). A process killed
between the two leaves a live playlist named Liked or Disliked that the store
does not record: the next pass makes another, and the first, being nobody's
record, counts as a playlist of yours, so it keeps its rows from removal.

**Measured cost.** The review of round one forced the store's write to fail
after the commit (by patching it, so the producer is not driven): the pass
ends in an internal error, the Liked it made is never recorded, and a later
dislike of that row is kept with `kept_by` naming Liked, against the brief's
rule that neither playlist protects a track; the next pass makes another.
A process dying in the same window does the same. The cost leans safe, a row
kept rather than removed, and a duplicate playlist a person can delete.

**Closes when:** the playlist's id is recorded before its commit (an id chosen
first) or a pass adopts an unrecorded Cratekit playlist from its session
record. Ledger only.

---

## R-2303. Once Liked or Disliked is recorded, a swipe apply with nothing to do opens a copy and refuses while rekordbox runs

**Found:** at the review of #1168, U1003, 2026-12-01.

**The mechanism.** `apply.waiting_work` says there is work whenever a Liked or
Disliked is recorded, since a setting changed back may owe it removals, so the
pass opens a read only copy of the database to plan. With nothing waiting on
`main` before this card it opened none.

**Measured cost.** Driven at review: after a marked pass, a second run is a no
op; with rekordbox running the same run exits `rekordbox-running` instead.
Nothing would have been written either way.

**Closes when:** the no op is decided from the store alone where it can be, or
the refusal reads as a no op when the plan would write nothing. Ledger only.

---

## R-2304. Liked and Disliked drop a track whose title, artist or file path changes after its answer

**Found:** at the review of #1168, U1003, 2026-12-01.

**The mechanism.** `marks._live` admits a row only while it is still the track
the phone was shown (`plan._shown`), as every other swipe answer is judged, so
a title edited in rekordbox takes the row out of Liked or Disliked at the next
pass, said on the gate as taken out.

**Measured cost.** Driven at review with a title changed by hand. No Cratekit
verb writes a title, artist or path after landing, so the producer is
rekordbox, not driven.

**Closes when:** a membership is kept for a row whose identity holds by row id
and the change is a tag edit, or the gate says why. Ledger only.

---

## R-2305. sync removed counts Liked and Disliked as playlists of yours, so a marked track in Disliked is kept from it

**Found:** at the review of #1168, U1003, 2026-12-01.

**The mechanism.** `swipe plan` counts the recorded Liked and Disliked as
Cratekit's own, but `sync removed` has its own set, the intake and routing
trees with the twin, and does not read the answers store, so either playlist
keeps a track from `sync removed` as a playlist of yours.

**Measured cost.** Read from `sync/removed.py`, not driven. It errs safe: a
track kept, not removed.

**Closes when:** `sync removed` reads the recorded playlists too, or the
difference is a decision. Ledger only.

**Closed 2026-12-03, U1059 (issue #1344).** Liked and Disliked sit outside
every keep folder, so neither keeps a track from `sync removed` or `swipe
apply`.

---

## R-2306. The gate's memberships renumbered is too low when Liked gains a row after one the same pass removes

**Found:** at the review of #1168, U1003, 2026-12-01.

**The mechanism.** The plan counts the memberships the removal renumbers before
anything is written, and the Liked and Disliked commit lands before the
removal, so a row Liked gains after a member the removal takes is renumbered
too and was not counted.

**Measured cost.** Driven at review: rows 1 and 2 liked, then row 1 disliked
and row 3 liked; the plan says 3 renumbered, the rehearsal and the live pass
renumber 4. The rehearsal's true figure is on the same gate.

**Closes when:** the plan counts the renumbering over the memberships as the
marks will leave them. Ledger only.

---

## R-2307. The phone app does not yet show what its like and dislike do, though the deal now says

**Found:** at the build of #1168, U1003, 2026-12-01.

**The mechanism.** The deal reply carries `swipes`, what this phone's like and
dislike do now under the weaker of the library's setting and its cap, so the
app can say on the card whether a dislike removes. `src/cratekit/swipe/web/`
does not read it yet, so a phone capped `mark` still looks the same as one
that removes.

**Measured cost.** A person swiping left on a phone capped `mark` is not told
on the card that nothing will be removed; the History shows `kept` with the
marked reason once the pass runs.

**Closes when:** the app reads `swipes` and words the card and the left swipe
from it, with a browser scenario. Ledger only.

---

## R-2308. Three calls U1003 made without Phillip, a phone paired before caps marks, an unpaired phone id is uncapped, Liked and Disliked sit at the root

**Found:** at the build of #1168, U1003, 2026-12-01.

**The mechanism.** The brief left three things open, and the conservative call
was taken for each. A phone paired before this card carries no cap, and
`store.read_context` reads it as `mark`, so its dislikes stop removing until
`crate swipe phones --cap PHONE remove` says otherwise; the other way would
let a phone remove without anyone saying so. An answer from a phone id that no
pairing holds can only come from `crate swipe record` on the Mac, run by the
library's owner, so no cap weakens it and the library's setting alone decides;
this is also what keeps every existing swipe test unchanged, as the brief
requires. Liked and Disliked are made at the playlist root, outside every tree
Cratekit owns, so no tree's convergence reads them.

**Measured cost.** None driven: each is the behaviour the tests in
`tests/test_swipe_settings.py` hold. A DJ who paired a phone before this card
sees its dislikes mark instead of remove until the cap is set.

**Closes when:** Phillip confirms or reverses any of the three. Ledger only.

---

## R-2309. A marked dislike is known only by its reason text, and the no route test reads the contract rather than the service's routes

**Found:** at the review of #1168, U1003, 2026-12-01.

**The mechanism.** `marks.marked_before` knows a dislike was marked by its
settled reason equalling `plan.MARKED_WHY` exactly, so rewording that sentence
would take every earlier marked track out of Disliked. And
`test_no_route_changes_a_cap_or_a_setting_and_the_deal_says_what_swipes_do`
walks the routes in `web/contract.json`, a list kept by hand, rather than the
service's own route table; all eight served routes are in it today.

**Measured cost.** Maintainer facing, not driven.

**Closes when:** the marked state has its own column or state, and the route
walk reads the service's table. Ledger only.

---

## R-2310. The cloud container has no rclone, so about 130 backup and restore tests stay machine bound on Linux

**Found:** at the census of #1201, U1006, 2026-12-01.

**The mechanism.** `tests/test_backup_quick.py`, `tests/test_backup_unproven_root.py`, `tests/test_backup_comparison.py`, and most failures in `tests/test_restore_cli.py`, `tests/test_restore.py` and `tests/test_backup_cli.py` drive the real `rclone`, a declared binary of the backup module, and the container has none. A fake would stop proving the transfer, so U1006 left them. Installing rclone in the session was refused by the container's permission rules, so the remedy is the cloud environment's own setup installing a pinned rclone, after which `cloud_battery.py baseline` should lose this group.

**Measured cost.** Maintainer facing: every cloud battery carries the group, and a real backup or restore failure inside it is invisible on Linux. No user pays.

**Closes when:** the cloud environment provides rclone and a baseline measured there no longer lists the group. Ledger only.

---

## R-2311. The Linux machine bound groups U1006 did not take, besides rclone

**Found:** at the census of #1201, U1006, 2026-12-01.

**The mechanism.** After U1006 the Linux baseline still holds, besides the rclone group, small groups bound to the Mac for real: `hdiutil` volume proofs (`tests/test_hardware_fixtures.py`, `tests/test_adoption_hardware.py`, part of `tests/test_doctor.py`), `chflags`, a read only system volume, the timing calibration pinned to one Mac and the CPU count (`tests/test_analysis_workers.py`, `tests/test_pool_sizing.py`), pyrekordbox refusing Linux, and tests whose refusal happens in a child process root launches, which regains its overrides at `execve`. The record of U1006 counts each.

**Measured cost.** Maintainer facing: each stays in every cloud baseline, read against the base.

**Closes when:** a card takes a group by giving its tests what they need without a skip. Ledger only.

---

## R-2312. U1006's mutation row A2, the write probe's mode bit check, kills no test on Linux

**Found:** at the review of #1201, U1006, 2026-12-01.

**The mechanism.** Row `A2_write_probe_mode_bits` in `docs/mutation/u1006.md` drops the `os.access` write check in `core/cause.py`'s write probe. The one test that pins it, `tests/test_doctor.py::test_the_write_probe_classifies_every_way_a_write_is_refused`, still fails on Linux because it runs `chflags`, which only macOS has, so the row is a zero on Linux.

**Measured cost.** Maintainer facing: the guard is pinned on the Mac, not in the cloud. The reviewer drove the mutation against the three named files and the seventeen files holding every converted test, and none fails.

**Closes when:** the test's `chflags` step has a Linux counterpart or the macOS table reads the row killed. Ledger only.

---

## R-2313. On a GitHub macOS runner the backup comparison checks a file a test says it skips

**Found:** by the nightly macOS run's first full run on the U1005 branch, 2026-12-01.

**The mechanism.** `tests/test_backup_comparison.py::test_nothing_changed_sends_nothing_and_says_so` (fast and full) and `::test_the_resumed_verb_says_what_the_comparison_did` fail on macos-15: the first pass reports `checked` 1 where the test expects 0. They are machine bound on Linux. The Mac recorded red lines in this file under U980 (#1116); whether they are the same ids was not measured.

**Measured cost.** Three failing ids in every nightly verdict, run https://github.com/philgutowski/cratekit/actions/runs/46663587985. Not driven further.

**Closes when:** the comparison or the test is read on a runner and the difference is named and fixed. Ledger only.

---

## R-2314. On a GitHub macOS runner the loudest window of the clip start lands at 68.5 seconds, not 60

**Found:** by the nightly macOS run's first full run on the U1005 branch, 2026-12-01.

**The mechanism.** `tests/test_swipe_clip_start.py::test_the_loudest_window_is_the_loud_stretch_of_the_middle` reads 68.5 where it expects 60 plus or minus 1. The runner had ffmpeg 9.0.2_1 from Homebrew; why it differs from the Mac was not measured.

**Measured cost.** One failing id in every nightly verdict, run https://github.com/philgutowski/cratekit/actions/runs/46663587985. Not driven further.

**Closes when:** the fixture or the window search is read against the runner's ffmpeg and the difference named. Ledger only.

**Closed 2026-12-01, U1016 (issue #1215).** The difference is rounding, not
ffmpeg: the loud stretch's windows are equal in the audio, their summed levels
differ only in the last bits, and that rounding differs by platform, so a plain
argmax took a later window. `_loudest_start` now takes the first window within
`LOUDEST_TIE_DB` of the loudest, and a guard with later windows nudged a few
units in the last place kills a revert to argmax on Linux. The Mac's standing
battery reads the test green at the next attended sitting.

---

## R-2315. On a GitHub macOS runner git's maintenance lock breaks the mutation driver's template copies

**Found:** by the nightly macOS run's first full run on the U1005 branch, 2026-12-01.

**The mechanism.** Four tests in `tests/test_mutation_driver.py` error in setup: `shutil.copytree` of a template repository meets `.git/objects/maintenance.lock` and fails on a file gone mid walk. The runner had git 2.56.1; what creates the lock, and whether the Mac's git does, was not measured.

**Measured cost.** Four error ids in every nightly verdict, run https://github.com/philgutowski/cratekit/actions/runs/46663587985. 

**Closes when:** the fixture makes its template repository with background maintenance off, or copies ignoring that lock. Ledger only.

---

## R-2316. The nightly macOS run's verdict reads red on a test bound to Phillip's Mac

**Found:** at the review of #1200, U1005, 2026-12-01.

**The mechanism.** `tests/test_hardware_fixtures.py::test_committed_calibration_loads` reads the timing calibration captured on Phillip's Mac (11 CPUs) and fails on a GitHub macOS runner (3 CPUs) by design. The workflow may add no skip, so `.github/workflows/macos-battery.yml` reads red on every night until that test answers a machine that is not the calibrated one.

**Measured cost.** One failing id in every nightly line, read off run 46660859121 on the branch. A reader must read the line failure by failure, as METHOD-local now says, rather than take its colour.

**Closes when:** the calibration test tells a machine with no calibration of its own from a broken calibration, or Phillip decides at a sitting that the nightly verdict does not stand in for the standing battery. Ledger only: the line names the failure and nothing is decided by its colour yet.

---

## R-2317. The nightly macOS verdict's counts and ids are junit's, not pytest's

**Found:** at the review of #1200, U1005, 2026-12-01.

**The mechanism.** `scripts/macos_battery_summary.py` counts the junit report: an error folds into failed, an xfail into skipped, an xpass into passed, a test failing then erroring in teardown is listed twice, and an id is `classname::name`, which pytest does not accept as a path.

**Measured cost.** On a 14 item scratch suite pytest printed `6 failed, 4 passed, 1 skipped, 1 xfailed, 1 xpassed, 4 errors` and the script `4 passed, 10 failed, 2 skipped`. No decision reads the counts yet; the docstring says what they are.

**Closes when:** the script reads pytest's own terminal summary or maps a junit id back to its node id. Ledger only.

---

## R-2318. The macOS battery workflow's text tests let some mutations of the workflow live

**Found:** at the review of #1200, U1005, 2026-12-01.

**The mechanism.** `tests/test_macos_battery_workflow.py` reads the workflow as YAML and its text. Round one's review killed 10 of 35 mutations; the fix round pinned the verdict lines, the summary's environment, continue on error on the three checks and the upload path. Round two drove 9 more and 8 lived: `mkdir -p "$OUT"` dropped, the save step's cache hit condition dropped, continue on error on the Verdict step or the job, `|| true` after the brew install, the Tools step moved after the suite, the summary handed another report path, and `OUT` moved back inside the checkout. A deselect through `PYTEST_ADDOPTS` in a step's environment, or a `-k` written attached, also lives. A step failing before the checks (brew, the install) leaves no verdict line in the log.

**Measured cost.** No input reaches a wrong verdict today; it was measured by mutation, not by a run.

**Closes when:** the no skip test reads the suite step's environment and every pytest argument, or the run itself is checked against the count of collected tests. Ledger only.

---

## R-2319. The nightly macOS run installs no analysis extra, so it skips the analysis tests the Mac runs

**Found:** at the review of #1200, U1005, 2026-12-01.

**The mechanism.** `.github/workflows/macos-battery.yml` installs `.[dev]`, as the brief asked, so librosa, scipy and soundfile are absent and eight analysis test files skip.

**Measured cost.** 13 skipped on the runner against the Mac's 1; the 12 extra are those files, six of them whole modules. METHOD and METHOD-local now say so. The cache hit path of the venv cache has not run on a runner yet either.

**Closes when:** the workflow installs `.[dev,analysis]` and a run reads the skips down to the Mac's, or Phillip decides the nightly run need not cover analysis. Ledger only.

---

## R-2320. crate status still loads the write and catalogue packages while a night pass waits at its gate

**Found:** at the review of #1199, U1004, 2026-12-01.

**The mechanism.** The glance settles a waiting night record through `sync_night.settle`, whose `_landed` imports `cratekit.intake.native` to ask whether the pass has landed. That import brings in `cratekit.acquire` and `cratekit.write`, 24 modules and `keyring`. In the `waiting-at-gate` and `waiting-at-acknowledgment` states, `crate status` loads 128 Cratekit modules against 65 in every other state.

**Measured cost.** Time only, driven with a night record planted through the verb's own writer: warm medians of about 430 ms against about 230 ms with no waiting record. U1004's guard covers the states with no waiting pass.

**Closes when:** the landing check reads `landings_of_pass` from a module that does not import the write package, and the probe in `tests/test_cli_lazy.py` plants a waiting record. Ledger only, since the cost is time.

---

## R-2321. A job run under nohup from a shell with a terminal is decided attended, so its keychain read may still prompt

**Found:** at the review of #1208, U1013, 2026-12-01.

**The mechanism.** `secrets.attended` is the gates' controlling terminal test (`core/terminal.py`). A command started under `nohup` from a terminal keeps that terminal, so it reads the keychain with prompts allowed; the brief named such a job as unattended. A worker the job engine spawns runs in a new session and is decided unattended, as is the launchd night.

**Measured cost.** Driven in a pty under `nohup` with standard input null: the read was made with interaction allowed. Whether a sitting's own shells hold a terminal on the Mac was not measured; a person at that terminal can answer the prompt, so the cost is a wait, not a wrong answer. The guide says a command typed at a terminal may still ask, even under `nohup`.

**Closes when:** a run can say it is unattended (a flag or an environment variable the night and the job engine set) and the keychain read honours it. Ledger only.

---

## R-2322. crate keychain allow exits 0 with outcome ok while a row says an item is still closed, and its human output drops why nothing was asked

**Found:** at the review of #1208, U1013, 2026-12-01.

**The mechanism.** `cli/verbs/keychain.py` returns an ok envelope whatever the rows say; a `needs-approval` or `denied` row is a `fail` row under an ok headline. `summary.said`, `interpreter` and `asked` are not rendered for a person.

**Measured cost.** Driven: unattended, the human output reads `keychain.allow: ok` above `[FAIL] keychain.provider-session: needs-approval`, exit 0; with Deny the same. Each row tells the truth, so nobody is told something false, only something mixed.

**Closes when:** the verb ends with a warning, or a non zero code, when any row is not readable, and the human rendering says who was asked. Ledger only.

---

## R-2323. A keychain save macOS admits whose read back it then refuses says nothing was read or changed, after changing the item

**Found:** at the review of #1208, U1013, 2026-12-01.

**The mechanism.** `secrets._mac_save` updates in place, then reads the value back with the same interaction rule. If macOS admits the update and refuses the read, `_approval_needed(name, "read")` says "Nothing was read or changed", and the index is not told the name.

**Measured cost.** Driven only over a double that admits any update: exit 30 `keychain-approval-needed`, the false sentence, the item holding the new value. Whether macOS gates update and read differently for one program was not measured.

**Closes when:** the read back's refusal after a successful update says the value was saved and only its read back was refused, or the Mac shows the two are gated alike. Ledger only.

---

## R-2324. The keychain seam is chosen only for keyring's macOS backend, so a chainer backend or a seam that cannot load falls back to delete and add without a word

**Found:** at the review of #1208, U1013, 2026-12-01.

**The mechanism.** `secrets._security` returns the seam only when `keyring.get_keyring()` is `keyring.backends.macOS.Keyring`, and None on any exception. A keyring configured with its chainer backend on the Mac, or a framework that fails to load, uses keyring's save, which deletes and adds, and doctor's `keychain.approval` reads "not asserted: this keychain backend keeps no list".

**Measured cost.** Driven with the chainer backend: the seam is not chosen and doctor says not asserted. Whether any of the three interpreters on the Mac resolves a chainer was not measured; the default resolves the macOS backend.

**Closes when:** on macOS the seam is chosen whenever the Security framework loads, or doctor fails when it is not chosen on Darwin. Ledger only.

---

## R-2325. A locked login keychain answers the same status as an item needing approval, so the unattended refusal may name Always Allow where unlocking is the remedy

**Found:** at the review of #1208, U1013, 2026-12-01.

**The mechanism.** With interaction not allowed, macOS answers `errSecInteractionNotAllowed` (-25308) both when an item's access list would prompt and when the keychain is locked. `secrets._mac_read` maps that status to `keychain-approval-needed`, whose step is `crate keychain allow`.

**Measured cost.** Not driven: the container has no keychain. On the Mac, a night run while the login keychain is locked would be told to allow the program, and running the allow command at a terminal would prompt to unlock, which also clears it, so the remedy still works by another road.

**Closes when:** the refusal reads the keychain's lock state (`SecKeychainGetStatus`) and names unlocking when it is locked, proven at an attended sitting. Ledger only.

---

## R-2326. A heart put back between a failed unheart and its rerun is taken by a second dislike of the same track

**Found:** at round two of the review of #1166, U1002, 2026-12-01.

**The mechanism.** Two disliked favourites that match one heart take it off
once in a pass. If that pass fails after the first took it and before it
settled, and a person hearts the track again before the rerun, the first
version is left (a heart was taken for it) but the second matches the heart
and takes it (`swipe/unheart.py`, `plan`).

**Measured cost.** Driven on the engine with hand built versions: the plan
was the first left, the second take off. The producer, a person hearting the
track in that window, was not driven, and two dislikes of one track on two
rows is itself rare.

**Closes when:** a heart the ledger records as taken for any version is
never taken again by another. Ledger only.

---

## R-2327. A favourite the library keeps under a differently spelled name does not keep a disliked twin's heart

**Found:** at round two of the review of #1166, U1002, 2026-12-01.

**The mechanism.** `swipe apply` records a removed favourite as no favourite,
so its heart stays, when a favourite the library keeps carries the same
folded artist and title (`swipe/apply.py`, `favourites_among`). A kept twin
with no artist where the removed row names one, or titled with its mix
("track 1 (Original Mix)"), does not agree, so the removed row is recorded a
favourite and `swipe unheart` may take a heart the twin also stands for.

**Measured cost.** Driven to the record only: both runs recorded the removed
row a favourite. The unheart half was not driven for these inputs. A heart
taken this way leaves the ledger's recorded hearts, so the next `sync
favorites` hearts it again if it matches the twin; that heal was not driven.

**Closes when:** the comparison reads the twin's ISRC from its file, or
Phillip asks for a looser name test. Ledger only.

---

## R-2328. A disliked favourite the hearts job downloaded is matched by artist and title alone, and a miss settles for good

**Found:** at the review of #1166, U1002, 2026-12-01.

**The mechanism.** `swipe unheart` takes each version's provider id and ISRC
from the download report `removed.downloaded` reads, and that reader names no
report for a file the hearts job downloaded (`account_playlists._named`
returns None for a hearts job). Such a version is matched by its folded
artist and full title alone. When the account spells the artist differently
(a guest artist on one side only), nothing matches, the gate says the account
hearts no disliked favourite, and answering it settles the version
(`swipe/unheart.py`, `plan`).

**Measured cost.** Driven by the reviewer on a fixture: the heart stays on the
account, and no later pass asks again. How often the live library's hearts
downloads differ in artist spelling is unmeasured. The heart staying is the
conservative direction, never a heart wrongly taken.

**Closes when:** the hearts job's downloads are named in the session records
with their provider id and ISRC, or a miss stays queued. Ledger only.

---

## R-2329. analyze adopt names head-at-end for a stamp refused for another cause, and still stamps a second head on a key and tempo in lower case or uneven spacing

**Found:** at review round two of #1220, U1018, 2026-12-01.

**The mechanism.** `analysis/head_adopt.py`, `_shapes`: `head-unread` reads a
leading head only in the spaced, upper case form the engine writes, so
`13a - 124 - Romeo`, `13A-124 - Mike`, `13A  - 124 - Quebec` and
`8a - 125 - Lima` are stamped a second head, as on main (R-1986's class).
`refused_stamp` reads a trailing head loosely, so a title the stamp refused
for another cause that also ends like a head, ` Oscar - 3a - 12` set with a
leading blank in the database, is named `head-at-end`.

**Measured cost.** Driven at review round two through the native landing, the
visit and the gate: the four titles take a second head in the row, the title
tag and the key tag, restorable from the session record; round one's wider
pattern left them, at the price of leaving 19 of 62 shapes main stamped. The
false reason is a word on a row left; the native landing strips the leading
blank, so it did not produce it. No back catalogue title of either shape was
measured; the attended title audit can count stamped items whose old title
begins with digits and a letter at its gate.

**Closes when:** the audit measures how many live titles carry such a shape,
and the leading pattern is widened to what it finds, or R-1986 closes in
`stamp_head`. Ledger only.

---

## R-2330. analyze adopt --library prints a gate and an answer of about two megabytes over five thousand rows, and its left counts as a Python dict

**Found:** at review round one of #1220, U1018, 2026-12-01.

**The mechanism.** `analysis/head_adopt_cli.py` puts every item of the plan in
the gate's shown plan and in the answer's `data.items`, as every plan verb does
through `tagging/plan_verbs.py`, `payload`. Over a pass that is tens of rows;
over the whole library it is every active row. The human gate renders the
`changes` mapping's `left` value with Python's own repr, `{'not-analysed': 3}`.

**Measured cost.** Driven at review round one on one container over 5,014 rows
(1,504 stamped, 503 not analysed, real FLAC copies): the gate envelope was
2,341,397 bytes of JSON, the human gate 1,965,271 bytes in 5,071 lines, the
answer 2.34 MB again. Gate 1.29 to 1.67 s over 3 runs, apply 3.72 s for 1,508
writes, restore 1.1 s, peak RSS 247 MB, so linear and no time cost. A
rehearsed sitting prints the plan three times, near 14 MB at a live library's
size. Nothing is lost or written wrong; a person reading the gate scrolls.

**Closes when:** the library gate shows the counts and the writing items, the
rows left summarised by reason with their identifiers on request, and the human
gate renders `left` as words. Ledger only.

---

## R-2331. analyze adopt's outside-root leave reads a gone volume as outside, misses dots after a link below the root, and changes what every scope leaves

**Found:** at review round two of #1220, U1018, 2026-12-01.

**The mechanism.** `analysis/head_adopt.py`, `_resolved`, leaves a row whose
resolved file `adopt/scan.py` `within_root` does not place under the library
root. It is shared by every scope, so the session, pass and INBOX / Analyze
scopes leave such a row too, where main stamped it; the brief asked for the
other scopes to plan exactly as before. `within_root` reads names before it
asks the disk, so a recorded path `<root>/link/../X.flac`, with `link` a link
to a folder outside the root, reads as inside and its file is written; and a
root reached by a link whose volume is gone answers `outside-root` where the
file is only missing.

**Measured cost.** Driven at review round two on `_resolved` and through the
verb with rows moved by SQL: a rule target outside the root is left in every
scope (main wrote it); the link and dots path is written outside the root on
main and on the branch alike; the gone volume is named `outside-root` instead
of `file-missing`, and nothing is written. A landing's own rows are recorded
under the root by name and never reach the walk; no producer of a hand added
row under a rule out of the root, of a dotted recorded path, or of a missing
volume at plan time was driven.

**Closes when:** `within_root` resolves a path's links before it compares
names, a directory that cannot be asked is named as unread rather than
outside, and the record says whether the landing scopes keep the leave.
Ledger only.

---

## R-2332. The swipe app's Safari tab floor also applies where nothing is drawn under the status area

**Found:** at the build and review of #1235, U1020, 2026-12-01.

**The mechanism.** The 62px top floor is gated on WebKit and `display-mode: browser`, which CSS cannot narrow further. So it also applies to Chrome and Firefox on iOS (WebKit, their toolbar above the page), Safari with its address bar at the top, Safari in landscape, and an iPhone with no Dynamic Island (the SE's status bar is 20px).

**Measured cost.** Not driven, since no WebKit runs in the container: at most a 62px gap above the top bar in those layouts, the card keeping the rest of the height. Nothing is hidden or untappable.

**Closes when:** Phillip's iPhone shows how much the gap costs in those layouts, and a narrower gate (a script reading the visual viewport, say) is chosen if it matters. Ledger only.

---

## R-2333. The swipe app's glow is clipped to its 520px column on a wide screen

**Found:** at the review of #1235, U1020, 2026-12-01.

**The mechanism.** U1020 made `#app::before` absolute rather than fixed, so Safari no longer tints its top bar from it. `#app` has `overflow: hidden` and a 520px maximum width, so on a screen wider than that the glow is sized to and clipped by the column.

**Measured cost.** Driven by the review with screenshots: at 390 wide the two differ by at most 3 per channel; at 1024 wide the glow is a tinted column with hard vertical edges. An iPad or desktop only, cosmetic.

**Closes when:** the glow is drawn by an element that spans the viewport without being fixed, or the column look is accepted. Ledger only.

---

## R-2334. The swipe app's sheets still start under Safari's blurred status area in a Safari tab

**Found:** at the review of #1235, U1020, 2026-12-01.

**The mechanism.** U1020 keeps the top bar below a 62px floor in an iPhone Safari tab, where the status area reports no inset. `.sheet` in `src/cratekit/swipe/web/app.css` still pads its top with `env(safe-area-inset-top)` alone, so the History, Source and Genre sheets start at the top edge there.

**Measured cost.** Driven with the `top_inset` scenario's WebKit emulation: the close button's top is at 10px and the heading's at 15.5px in a Safari tab, under the blur; in the Home Screen app they sit at 69px. The card named only the top bar, and #1236 edits the same files next, so it was left. Nothing is lost; the close button reads washed out.

**Closes when:** `.sheet` pads `max(env(safe-area-inset-top), var(--top-floor))`, with a scenario that opens a sheet in a Safari tab. Ledger only.

---

## R-2335. The glance reads whether answers apply on their own from the setting, the phone from the running service

**Found:** at the review of #1204, U1009, 2026-12-01.

**The mechanism.** `swipe/status.py`'s `facts` takes `on`, whether a phone's
sync applies on its own. `crate status`'s glance passes `swipe.auto_apply` as
the configuration reads it now; `crate swipe serve` passes whether it built a
runner, which it does once, when it starts. A setting turned on while the
service runs reads `none` in the glance and `needs_person` on the phone, and
nothing applies the answers until the service is restarted. Turned off, both
read `needs_person`, since U994's run keeps an `off` outcome.

**Measured cost.** Driven by the review as a unit probe only. No menu bar
app reads the glance yet (U1011 is on hold), so nobody sees the glance's
word today.

**Closes when:** the service records whether its runner is live where the
glance can read it, or reads the setting before each run decides, so both
read one fact. Ledger only.

---

## R-2336. The swipe waiting reason is the last unattended run's, not a reading of the Mac now

**Found:** building #1204, U1009, 2026-12-01.

**The mechanism.** `swipe/status.py` reads `rekordbox_open` or
`backup_stale` off the last unattended run U994 recorded. Once rekordbox is
quit or a backup made, the phone's line and the glance's `swipe.reason` (and
`attention: swipes-waiting`) still say it until the next batch a phone sends
starts a run, as U994's wait lifts only then. The card names the reason U994
records, so this was the conservative reading.

**Measured cost.** Not driven live. The glance's own `rekordbox` and
`backup` keys read the Mac now beside it, so a reader of the glance can see
both; the phone sees only the recorded reason.

**Closes when:** a wait lifts on its own (a run tried when rekordbox quits or
a backup lands), or the reason is shown with the time it was recorded.
Ledger only.

---

## R-2337. A sync pass with a failing row and no refusal behind it, beside the unasked write, still stops naming the export

**Found:** at the second review round of #1209, U1014, 2026-12-01.

**The mechanism.** When `sync all` queues nothing, the favourites write half refuses `outbound-export-required`, and another row fails with no refusal behind it (a hearts listing short against its count), `sync land` raises `sync all`'s refusal as it came, as before U1014, so the stop's first step is "export the collection from rekordbox", which the pass cannot take. The real failure is in the stop's detail.

**Measured cost.** Driven with the real adapter over a client declaring 5 hearts and serving 0. Whether the live provider ever serves none against a positive count is unmeasured; the live shape on record, 12 of 197 withheld, queues the hearts job and never reaches this path.

**Closes when:** the stop names the failing row, as a reason of its own. Ledger only, since the live input is unmeasured.

---

## R-2338. A sync pass stopped by another source beside the unasked write drops sync all's guided line

**Found:** at the second review round of #1209, U1014, 2026-12-01.

**The mechanism.** `sync all` appends "labels are not swept by sync all; take them with: crate label sync" to its first refusal only. When that refusal is the favourites write half's, `sync land` rebuilds the stop from the next refusal in `detail.refusals`, which carries its own steps alone, and an origin without `sync all`'s inner boundary.

**Measured cost.** One hint line missing from a failed pass's steps; the failure itself is named rightly. Driven with the hearts listing down.

**Closes when:** the guided steps ride every refusal `sync all` records, or `sync land` appends them. Ledger only.

---

## R-2339. Seven guards of sync land's read of sync all's refusal kill no test alone

**Found:** at the review and mutation table of #1209, U1014, 2026-12-01.

**The mechanism.** `_queued_nothing` in `cli/sync_land.py` checks the refusal's reason, that it carries a report, refusals and warnings, that a source is held and nothing queued, and puts the report on a stop named from another refusal. Rows M2 to M7 and M11 of `docs/mutation/u1014.md` remove each alone and no test fails: the guards cover one another, and the refusals and failing row reads after them decide every state `sync all` produces.

**Measured cost.** None. Round two drove seven states and nine doctored details through it; every one ends as the stop naming the export or the right named stop, never a clean report. No composite was measured.

**Closes when:** a test drives each guard alone, or the redundant ones are folded into one. Ledger only.

---

## R-2340. crate audit vocals ends with internal-error when the swipe answers store is not a database

**Found:** at review round one of #1219, U1017, 2026-12-01.

**The mechanism.** `vocals.mytags.hand_answers` opens the store with no guard for a file that is not SQLite, so garbage bytes there raise past both `metadata mytags-vocals` and the new `audit vocals`, exit 1, where a refusal naming the store belongs. A wrong schema version already refuses as `swipe-store-unusable`.

**Measured cost.** Driven at review round one by writing garbage over a real store; no producer known.

**Closes when:** `swipe.store.open_store` refuses an unreadable file under `swipe-store-unusable`, for every caller. Ledger only.

---

## R-2341. A whole library audit refused over a majority of unmapped rows still prints a counts line of zeros

**Found:** at review round two of #1219, U1017, 2026-12-01.

**The mechanism.** `modules/audit_listing.py`, `payload`, always closes the checks with a counts line, and both verbs build the payload before reading the refusal, so a refused run prints `titles.counts: agrees 0, differs 0, ...` under the `library-paths-majority-unresolved` cause over rows it never read.

**Measured cost.** Driven at review round two over five rows under an unmapped prefix. The refusal above the line is plain, so no one is shown a clean report.

**Closes when:** the refused payload carries no counts line, or one saying no row was read. Ledger only.

---

## R-2342. crate audit titles notes near-head on a plain title ending in a key and a number, and misses a head written with en dashes or a key only head

**Found:** at review rounds one and two of #1219, U1017, 2026-12-01.

**The mechanism.** `analysis/title_audit.py`, `near_head`, asks the naming engine's parser at every position of a title with a body after it. So `Boeing 747B-8` (read as `7B-8`) and `Catch 2B-22` carry the note, while a head written with en dashes in place of its hyphens and `08A - Alpha` do not. The note is only a hint on a listed `no-head` row; the row's kind is right either way.

**Measured cost.** Driven over 26 titles at review round one and 11 at round two, on the head that merged; no live count.

**Closes when:** the attended title sweep reports the note's live hits and misses, and the rule is narrowed to what it finds. Ledger only.

---

## R-2343. crate audit vocals sorts a file whose voxlevel tag is not a number as no-level, the reason a level that is absent gets

**Found:** at review round one of #1219, U1017, 2026-12-01.

**The mechanism.** `tags.read_vox_from_file` answers None for a present value that is not a whole number, as the tagger reads it, so a `voxlevel` of `loud` is sorted `no-level` with the detail that the file carries no vocal level. The audit keeps the tagger's read on purpose, so the two never parse a level apart.

**Measured cost.** Driven at review round one with a written `loud`. No producer of such a tag is known; every Cratekit writer stamps an integer.

**Closes when:** a reader of the level distinguishes a malformed value (`tags.read_energy_checked` is the pattern) and both the tagger and the audit name it. Ledger only.

---

## R-2344. crate audit vocals lists a row whose vox association rekordbox marked removed as untagged-vocal, and the tagger writes nothing for it

**Found:** at review round one of #1219, U1017, 2026-12-01.

**The mechanism.** `vocals/audit.py` reads the tag through `vox_tag.vox_tagged`, which skips an association whose `rb_local_deleted` is set, while `rb_writer.add_my_tag` counts that row as already tagged. A level 80 row with a removed association is listed `untagged-vocal`, the apply reports `written 0, already 1`, and the next audit lists it again. Its detail says the apply tags a row that never carried the tag, so the wording no longer claims it, but the row stays listed.

**Measured cost.** Driven at review round one on a disposable database. Whether rekordbox leaves a removed My Tag as a soft deleted association is unmeasured (R-2063), so no live row is known.

**Closes when:** R-2063 is measured; if rekordbox does keep such rows, the audit names them as removed in rekordbox, or R-2277 gives the tagger a way to settle them. Ledger only.

---

## R-2345. Several behaviours of crate audit titles and crate audit vocals are bound by no test

**Found:** at review rounds one and two of #1219, U1017, 2026-12-01.

**The mechanism.** Round one's mutations of the new code left survivors in `tests/test_crate_audit.py`: the soft delete filter in `vocals/audit.py`, the `no_op` outcome of `audit vocals`, the `untagged-vocal` and `tagged-under-cut` wording, the kinds' listing order past the first two, the tag in the `tag-differs` detail, and `rekordbox.closed` among `audit.titles`' doctor checks. The fix round bound the unreadable file, the title soft delete filter and `no_op`, the negative limit, the fitted cut, the track name in the detail and the order within a kind. Round two's 22 mutations of the fix left eleven more: an `unchecked` row or a hand answered row with an unreadable file, the artist half of a listed line (no test row has an artist), the content id fallback of the name, the counts line's text, the `tag-unread` and vocal `file-unreadable` wording, the listing order of `tag-unread` and of the vocal kinds, and the old adopt claim in the `no-head` detail. `test_a_title_is_sorted_by_adopt_s_own_agreement` never calls adopt, though the reviewer drove 207,900 heads through both with no disagreement.

**Measured cost.** None today: each behaviour is right at the merge, driven.

**Closes when:** a later unit touching these verbs binds each. Ledger only.

---

## R-2346. Ready offline counts the pack but never reads whether the app's own files are kept, so it can say ready where the app cannot open

**Found:** at the review of #1238, U1022, 2026-12-01.

**The mechanism.** `readyLine` in `swipe/web/app.js` reads the pack and the browser's persistence, never whether the service worker installed and holds the shell. On a plain `http` origin, where no worker registers, a fill ends `Ready offline: 12 tracks` and the offline reload fails.

**Measured cost.** Driven on `http://sift.test` in Chromium. The one producer checked, the service, binds loopback only, so a phone arrives by Tailscale's HTTPS front and the worker registers; a worker that failed to install on https was not driven.

**Closes when:** the line also reads `navigator.serviceWorker.controller` and the shell cache, and says when the app itself would not open offline. Ledger only.

---

## R-2347. A deal or playlists call that never answers has no time limit, so Fill now stays on Packing and the source sheet shows no loaded line

**Found:** at the review of #1238, U1022, 2026-12-01.

**The mechanism.** `api.call` in `swipe/web/api.js` sets no timeout, and `showLoaded` in `app.js` runs only after the playlists call settles. A request the network holds open leaves Fill now disabled and the source sheet empty of its loaded line.

**Measured cost.** Driven in Chromium with the fake holding the deal, and then playlists, open: Packing at 1, 10, 30 and 60 seconds; Loading playlists for 30 seconds. What iOS Safari's own timeout does on a captive plane network is unmeasured.

**Closes when:** the phone's JSON calls carry a time limit that ends as no answer (status 0), and the loaded line is drawn before the tree is asked for. Ledger only.

---

## R-2348. A connection lost in the middle of a deal of fifty leaves up to 49 dealt tracks unstored and held back by the Mac for its wait

**Found:** at the review of #1238, U1022, 2026-12-01.

**The mechanism.** The Mac records a track as dealt when it answers the deal (`swipe.unanswered_days`, fourteen as shipped), and the phone stores it only once its clip is fetched. Fill now deals fifty at a time, so a connection lost mid deal strands up to 49, where a deal of six stranded at most five.

**Measured cost.** Driven: the Mac dealt 112, the phone stored 72, 40 held back; the phone said so honestly (`The Mac could not be reached. Ready offline: 72 tracks`). The cost is those tracks coming round two weeks later, nothing lost.

**Closes when:** a deal the phone could not store is released on the Mac, or the wait counts only tracks whose clip was fetched. Ledger only.

---

## R-2349. A pack upgrade the browser refuses for space leaves the deck loading for ever while History reads Ready offline with no tracks

**Found:** at the review of #1238, U1022, 2026-12-01.

**The mechanism.** Version 2 of the phone's pack (`swipe/web/pack.js`, `upgrade`) moves each clip into its own store inside the upgrade transaction, which needs room for a second copy while it runs. A refusal aborts the upgrade, every later open fails, and `usage` reads an empty pack as `Ready offline: 0 tracks, 0.0 MB` over rows it could not read; the deck asks for no deal.

**Measured cost.** Driven by making `put` throw QuotaExceededError inside the upgrade over a version 1 pack of five. The browser's own refusal was not produced, so reachability is unmeasured; the candidate is a phone already at its space cap when the new version arrives.

**Closes when:** a failed open says so on the deck and in History, and offers to clear the pack (the answers are kept apart and lose nothing). Ledger only.

---

## R-2350. Several guards of the flight pack are held by no browser scenario, so removing one passes the suite

**Found:** at the review of #1238, U1022, 2026-12-01.

**The mechanism.** Round two removed each guard of the fix alone and ran all 38 scenarios: the clip's delete beside its row in `Pack.update`, `take`'s missing clip guard, the upgrade's delete of a clipless row and its `bytes`, `if (choosing)`, the reset of `reachable` after a failed choice, the outbox's immediate follow on after a full send of 200, the genre list's lead line and the non zero status genres note each survived. Under the first, a read back leaves the clip held (11 rows, 12 clips).

**Measured cost.** None at the head; a later change can drop any of them unseen. The browser's real quota refusal over two stores was also not produced (Chromium's quota override did not take), only the scripted one.

**Closes when:** scenarios open the `media` store beside the rows and time the follow on sends. Ledger only.

---

## R-2351. The Sift waveform strip takes its height from the cover on small phones

**Found:** at the review of #1254, U1028, 2026-12-01.

**The mechanism.** The strip sits in the deck's column between the card and the vocals and genre buttons, and the card's cover is sized from what height is left, so the strip's 50px (30px under the short phone rule) and the column's gap come out of the cover.

**Measured cost.** Cover width, main against the branch: 243 to 195px at 320 by 568, 297 to 249px at 375 by 667, unchanged at 338px at 390 by 844 (review round one). `layout_narrow`'s 150px and `top_inset`'s 120px floors hold, the latter after the short phone rule was given its 30px strip.

**Closes when:** Phillip says the smaller cover on a small phone is fine, or the strip moves over the foot of the cover. Ledger only.

---

## R-2352. Six of the Sift waveform's guards are reached by no browser scenario

**Found:** at the review of #1254, U1028, 2026-12-01.

**The mechanism.** `src/cratekit/swipe/web/wave.js` guards a late decode drawing over the next card (`if (this.track !== track) return;` after the decode), a second frame loop (`if (this.frame) return;` in `run`), the playhead following a held drag (`this.scrub` in `at`), the loop stopping on pause, the end clamp `duration - 0.01`, and the `pointercancel` reset; `app.css` hides `.timeline` with no card. Review round one removed each and every scenario still passed; it drove the first four by probe and saw each change behaviour (card 2 wearing card 1's bars when card 1 decoded late, 819 draws a second, a playhead stuck at 0 under a drag, 63 draws a second while paused). Rows 1 to 15 of `docs/mutation/u1028.md` are killed; row 16, the late decode, survives.

**Measured cost.** None at this head: every guard holds. A later change can break any of them under a green run.

**Closes when:** a scenario holds each, for the late decode with a decode slowed by an init script so it lands after a swipe. Ledger only.

---

## R-2353. The menu bar app's minute refresh keeps a run record for every crate status call, and status slows as they grow

**Found:** at the plan of #1085, U966, 2026-11-25.

**The mechanism.** The brief asks the app to refresh every minute and when
its menu opens, and the app runs `crate --output json status` to do it. The
dispatcher saves a run record for every verb that finishes, `status`
included (`cli/__init__.py`, `gates.save(state)` after the handler), and run
records are never pruned (`cli/gates.py`). `crate status` then lists and
loads every record twice, once for its own run lines and once for the glance
(R-2084). So the app grows the directory it reads by one record a call, and
each call reads all of them.

**Measured cost.** Driven on this container with the real `crate` over a
synthetic installation: three `crate --output json status` calls left three
new run records of 259 bytes each. At one call a minute that is 1,440 records
a day, about 370 KB of text and one file each. U960's review measured the
verb at 0.40 to 0.69 seconds with 200 records and 1.39 to 1.54 seconds with
20,000, which the minute refresh reaches in about two weeks. Past that the
time is unmeasured; if it keeps growing in step, the app's 30 second timeout
is reached in months, and from then on every refresh fails and the icon reads
`fail` for a reason that is the app's own. `crate run show` and anything else
that lists runs carries the same records. Not measured on a Mac.

**Closes when:** a polling read keeps no run record (the dispatcher skips the
save for a verb the registry declares as a read with no gate, or `status`
takes a flag the app passes), and `crate status` loads the records once
(R-2084). An engine card, outside the app's files. It earns an issue because
the app as specified produces it, and a status that the app can no longer
read in time is a workflow that cannot finish.

---

## R-2354. The menu bar app's minute tick and menu open refresh are reached by no test

**Found:** at review round one of #1085, U966, 2026-11-25.

**The mechanism.** `StatusModel` in `app/Sources/CratekitBar/CratekitBarApp.swift`
starts the minute loop and observes `NSMenu.didBeginTrackingNotification` to
refresh when the menu opens. `CratekitBar` is an executable target no test
imports, so only the constants (`StatusRefresher.interval`, the call's
timeout) and the refresher are tested; removing the loop or the observer
fails nothing. The observer is registered for every menu (`object: nil`), so a
later card that adds another menu also starts a status call when it opens.
Whether a menu style `MenuBarExtra` redraws a menu that is already open when
the refresh lands is unmeasured; the menu's last line says when its reading
was taken, so an old one is seen as old.

**Measured cost.** Not driven: no Swift runs on this container, and the
runner has no menu bar to open. A person would see a status that stops
refreshing only by reading the time on the menu's last line.

**Closes when:** the install card (#1088) reads the refresh on the Mac (the
time on the last line moves each minute and on opening), or the wiring moves
into a tested type in `CrateEngine`. Ledger only: nothing is lost or
misreported, and the time is shown.

---

## R-2355. The menu bar app reads only one of the glance's two unreadable shapes under a key it does not know, and some failure paths have no test

**Found:** at review round two of #1085, U966, 2026-11-25.

**The mechanism.** `Glance.otherUnreadable` (`app/Sources/CrateEngine/Glance.swift`)
says a key this app does not know when its value is `{"unreadable": ...}`,
but not when it is a list holding such an item, the other shape
`status_glance._anything_unreadable` counts; such a glance reads `fail` with
no line naming the source. An unknown key whose `unreadable` member is not a
string fails the whole reading rather than being passed over. The `signalled`
case's standard error clause and the sort of the unknown keys are reached by
no test, and a failure line that carries a long standard error can be about
540 characters wide in a menu row that does not wrap.

**Measured cost.** Driven by review round two through a Python port of the
Swift (no Swift runs here) on glances written by hand: a newer engine adding
a list key at version 1 would give a `fail` icon and heading with no line
naming what failed. The producer, a newer engine, does not exist; the
current `status_glance.glance` builds a fixed key set, so the one candidate
driven does not produce it. The menu row's width was not measured on a Mac.

**Closes when:** the decoder reads both unreadable shapes under an unknown
key and passes over a malformed one, a test drives a signalled call with
standard error and two unknown keys, and the install card (#1088) reads a
long failure line on the Mac. Ledger only: maintainer facing until a newer
engine adds a key at the same version.

---

## R-2356. The swipe reason is worded as what the last apply found, and none promises a sync that a genre or vocals answer does not get

**Found:** at review round three of #1085, U966, 2026-12-01.

**The mechanism.** `cratekit.swipe.status.reason` reads the latest
unattended run (`unattended_runs`), not the latest apply (`applied_by`).
`docs/GUIDE.md`'s status section and `CONCEPTS.md`'s glance entry say
`swipes-waiting` means the last unattended *apply* found rekordbox open or a
backup stale, so beside the glance's `last_apply`, an apply that succeeded,
the wording pins the hold on the wrong run. And `reason` answers `none` when
any waiting kind is one an unattended run applies, so a dislike and a genre
waiting together read `none`, which its docstring calls "the next sync
applies them", although the genre answer waits for a person.

**Driven.** `status.reason(['dislike', 'genre'], None, on=True)` returns
`none`. The `status_swipes_waiting` fixture holds an apply on 2025-12-31 and a
later run that waited on rekordbox.

**What this card did.** The menu bar app says "the last unattended run
found", and for `none` "Nothing recorded holds them", promising no sync. The
engine's wording and the `none` code are U1009's, left for its module.

**Cost.** Wording only: nothing is applied or held differently.

---

## R-2357. The energy buttons describe the dealt genre after the genre is changed on the card

**Found:** at the review of #1242, U1023, 2026-12-01.

**The mechanism.** The deal reads `energy_split` and `energy_band` from the row's genre in the library. Choosing another genre on the phone changes the card's genre label but not those two fields, so a Chill / Ambient card changed to Deep House keeps the buttons greyed, and a Deep House card changed to Disco keeps the model's band from the old bucket.

**Measured cost.** Driven both ways by the review. Nothing is written from an energy answer until U1024, so no library state is wrong; the phone shows a stale mark, and a card whose genre is corrected into a split folder cannot take an energy answer until it is dealt again.

**Closes when:** U1024, which applies energy answers, decides the band against the genre that will stand, or the deal sends the split per genre. Ledger only.

---

## R-2358. A phone that loads one shell file old and the other new can show energy buttons that record nothing

**Found:** at the review of #1242, U1023, 2026-12-01.

**The mechanism.** The service worker races each shell file against the Mac for three seconds and falls back to its cache per file, so the first load after an update can pair an old file with a new one. `app.js` null checks the energy buttons, so an old `index.html` with the new `app.js` runs without them. The reverse, the new `index.html` with the old `app.js`, shows three live energy buttons with no handler: a tap records nothing.

**Measured cost.** Driven by the review with a harness serving the mix; the race that produces it in the field was reasoned from `sw.js` and not driven. The next load, with both files fresh, cures it. The three null checks kill no browser scenario, since none serves an old shell.

**Closes when:** the worker fetches the shell as one versioned set, or a scenario serves each mix. Ledger only.

---

## R-2359. A replaced energy answer stays waiting, so swipe verdicts counts every energy tap as unresolved

**Found:** at the review of #1242, U1023, 2026-12-01.

**The mechanism.** Low then High on one row records two energy answers, both `waiting`. A replaced vocals answer is settled `no effect` by `swipe apply`; nothing settles an energy answer until U1024, so `crate swipe verdicts` lists both and its `unresolved` counts both.

**Measured cost.** Driven by the review: `unresolved` 2 for one row. `swipe plan`, `swipe apply` and the unattended run are each a no op and leave them waiting, as the brief asks. A count, not a wrong write.

**Closes when:** U1024 settles a replaced energy answer `no effect` as `swipe/vocals.py` does for vocals. Ledger only.

---

## R-2360. An unsent vocals or energy mark disappears from the card when the app is reopened

**Found:** at the review of #1242, U1023, 2026-12-01.

**The mechanism.** The card's mark for an answer not yet sent lives on the track object in memory (`handLocal`, `energyLocal`). Reopened offline, the same track comes back from the pack without it, while the outbox still holds the answer and sends it later. Vocals behaved so before U1023; energy mirrors it.

**Measured cost.** Driven by the review: tap High offline, reload, the card shows nothing chosen; the answer is still sent and recorded. The person may tap again, which replaces the unsent answer with the same value.

**Closes when:** `renderJudge` reads an unsent answer for the row from the outbox. Ledger only.

---

## R-2361. The phone says Delete for a dislike that a phone capped to mark only marks

**Found:** at the review of #1236, U1021, 2026-12-01.

**The mechanism.** U1021 labels the `dislike` answer Delete on the phone, as Phillip asked. A phone whose cap, or a library whose `swipe.dislike` setting, says `mark` never removes the track: `crate swipe apply` puts it in Disliked and reads `kept`. The deal's `swipes.dislike` already tells the phone which it is, and the app does not read it (the ledger's U1003 entry, the phone app does not show what its swipes do).

**Measured cost.** Read, not driven. On a phone capped to mark, the word overstates what the Mac will do; nothing is removed that the word did not promise.

**Closes when:** the app reads `swipes.dislike` and labels the answer Delete only when it removes, or Phillip says Delete stays the word either way. Ledger only.

---

## R-2362. A quick Undo tapped while the next card is held mid drag answers the restored track

**Found:** at the review of #1236, U1021, 2026-12-01.

**The mechanism.** The quick Undo's click is ignored while a card is `busy` or `leaving`, not while it is held by a drag. Delete track 1, hold track 2 past the Keep threshold, tap Undo with another finger, let go: track 1 is back on top and takes the Keep, and track 2 is never answered. Also, on phones 667 points tall and shorter, the bar covers part of the next card's Keep and Delete stamps for its five seconds.

**Measured cost.** Driven with a mouse held and a programmatic click; two touch sequences through Chromium's touch pipeline did not deliver the click, and iOS Safari was not measured. The stamps were measured by screenshot at 375x667 and 320x568.

**Closes when:** `gesture.js` exposes a drag in progress and the click guard reads it, and the bar sits clear of the stamps on short phones. Ledger only.

---

## R-2363. Quick Undo and pause guards that kill no browser scenario

**Found:** at the review of #1236, U1021, 2026-12-01.

**The mechanism.** Reverting any of these passes every scenario in `tests/browser/swipe_app.cjs` (both review rounds measured them): the fallback to `putBack` when `TrackQueue.restore` refuses, which Delete on the last card, Look again, Undo reaches every time; `reset` releasing and clearing the card kept for a quick undo; the CSS rule that swaps the pause and play icons; the toast when the quick Undo finds its answer already sent; the bar's `z-index`, which a real tap on a short phone needs; the dismissals in `api.onUnpaired`, `choose`, the History row and the button handler, each covered by another; the `busy` half of the click guard; the visibility test inside `resume`, dead since the one hidden caller passes `hidden`; `resume` ignoring which clip is loaded; `offerUndo` clearing the old timer; `restore` checking the id. Two assertions in `quick_undo_guards` (the next answer dismissing the bar, History taking it) run after the bar is already gone for another reason.

**Measured cost.** None driven today; each is a claim no test holds.

**Closes when:** a scenario drives each, or a guard shown unreachable is removed; the `putBack` fallback is reachable and stays. Ledger only.

---

## R-2364. The quick Undo's five seconds are a timer, the hold is the wall clock

**Found:** at the review of #1236, U1021, 2026-12-01.

**The mechanism.** The quick Undo after a Delete lives for `QUICK_UNDO_MS` on a `setTimeout`; the outbox's hold is measured from `queuedAt` on the wall clock. If the phone suspends the page's timers for longer than the hold and an `online` event then sends what is due, the Delete can be sent while the bar still shows. The tap then says "Already sent to the Mac." (added in the fix round) and the track does not return.

**Measured cost.** Driven only with a simulated clock (`clock.setSystemTime` with timers held); whether iOS holds a page's timers through a suspension this way was not measured. With ordinary clocks no path sent the Delete while the bar showed.

**Closes when:** the bar's life is measured from the answer's `queuedAt` against the wall clock, or a scenario on an iPhone shows timers are not held. Ledger only.

---

## R-2365. Nothing fails when a new automatic writer of a file's genre does not ask the hand mark

**Found:** at review round one of #1244, U1025, 2026-12-01.

**The mechanism.** The rule in `write/hand_marks.py` is that every automatic writer of a marked field asks `is_hand_set`. Ten call sites write the genre tag today: two mark (`genre_set`, `suggest`), two ask (`retag`, `remap`), two are a person's own act by the card's decision (`taxonomy_word` alias, `organize` mirror edits), two fill only a blank genre (`tag.py`, `guess.py`), and two put back a recorded value (`restore_tags`, `adopt/revert`). No test lists them, so an eleventh can skip the rule silently, and #1243's energy writers will need the same census.

**Measured cost.** None driven; a guard on a future path.

**Closes when:** a static test enumerates every `write_genre` and `write_tags` call naming `genre` under `src` and holds each to one of the classes above. Ledger only.

---

## R-2366. A file written for its hand mark alone is shown at tag set's and swipe apply's gates as a genre change

**Found:** at review round one of #1244, U1025, 2026-12-01.

**The mechanism.** When a person names the genre a track already carries and its file has no `genrehand` mark, `tag set` plans a file write for the mark alone. The gate shows `file_writes` yes with the same word before and after, `swipe apply` reads it as `genre` and counts the file in "N file(s) written", and nothing on either screen names the mark.

**Measured cost.** Wording only: what is written is right, and a restore puts the mark back.

**Closes when:** the plan carries the mark as its own surface and both screens say "marked set by hand" for such a row. Ledger only.

---

## R-2367. No test fails when tag set or tag suggest stops reading back the hand mark it wrote

**Found:** at review round one of #1244, U1025, 2026-12-01.

**The mechanism.** `genre_set.write_files` and `suggest.write_files` read the `genrehand` mark back after the one write and name a file `wrong` when it does not carry it. Removing either read back kills no test (rows M1 and M2 of the round's mutation table, 545 collected, 0 failed). Writing the genre and the mark in two `write_tags` calls instead of one also kills nothing (M19).

**Measured cost.** Not driven to a failure: six containers were driven and none reports a write that lacks the mark. The cost would be a genre a person set left unmarked, and so open to `tag retag` and `tag remap`.

**Closes when:** a test drives a writer that takes the genre and drops the mark, and one that fails between two writes. Ledger only.

---

## R-2368. A tag remap item left as set by hand can name the word of one record and the genre wanted by another

**Found:** at review round two of #1244, U1025, 2026-12-01.

**The mechanism.** `remap._settle` turns a planned write on a marked file into a `set-by-hand` item through `left`, which takes `word` and `recorded` from the last record in force while `wanted` comes from the record that explains the file. With two catalogue records on one file (`Pop` wrote `Dance / Pop`, `Alternative` wrote `NonElectronic`) the marked item shows `Alternative` and `NonElectronic` beside a wanted `NonElectronic / Pop`. Neither that item's `wanted` nor the order of the mark against the comparison is pinned by a test (mutations M4 and M5 of round two, 195 passed).

**Measured cost.** Nothing is written; the listed item reads inconsistently. No verb was driven to two such records on one file.

**Closes when:** the item takes `of=` the explaining record, and a test pins the item and the order. Ledger only.

---

## R-2369. A restore of a tag set session from before the hand mark can clear a genre and leave a later mark on the file

**Found:** at review round two of #1244, U1025, 2026-12-01.

**The mechanism.** A `tag set` record written before U1025 keeps no `genrehand`, so a restore leaves the mark as it is by design. When that record's genre is blank and the file now carries a later genre with its mark, the restore clears the genre and leaves the mark, and a pass that fills the blank genre afterwards writes a genre the mark then protects. `tag folder` and `tag guess` neither ask nor clear a mark.

**Measured cost.** Driven on `restore_tags.befores` and `put_back`: the file reads no genre and a mark, `is_hand_set` true. The chain that produces it through the verbs (an old session, an unfile, a later pick, a restore across them) was not driven.

**Closes when:** a restore that clears a marked field clears its mark too, or the fill only writers clear a stale mark in the same write. Ledger only.

---

## R-2370. tag retag counts no file it passed over as set by hand, so its report says nothing of them

**Found:** at review round one of #1244, U1025, 2026-12-01.

**The mechanism.** `retag.select` passes over a marked coarse file with `set-by-hand`, but the verb never shows `Selection.passed`, so a run reports `"set-by-hand": 0` in its job summary for such a file; only a file marked after the job was queued, which `retag_one` leaves, is counted. Under the shipped taxonomy no marking verb can produce a marked coarse genre (`tag set` and the phone refuse a coarse word, `review-selection-invalid`), so the input arises only from a mark that outlived its genre, which this card's fix round closed for the account's unfile.

**Measured cost.** Six candidates were driven through the marking verbs and none produces the input; the report's silence is unmeasured beyond that.

**Closes when:** the retag plan shows its passed files with their reasons, or the input is shown unreachable by a test. Ledger only.

---

## R-2371. A genre a person accepts on a tag retag review question is written with no hand mark

**Found:** at review round one of #1244, U1025, 2026-12-01.

**The mechanism.** `tag retag` asks a person when it has no specific answer, and writes the genre the person accepts through `retag_one`, with `tags.write_genre`. That is a person's choice, and it carries no `genrehand` mark, so a later automatic pass is not told it was set by hand. The brief named three marking writers (`tag set`, `tag suggest --set`, the phone through `swipe apply`) and this was outside it.

**Measured cost.** Driven: an accepted verdict wrote `Deep House` and the file reads unmarked. No later automatic pass that would overwrite a specific genre was driven: `tag retag` selects only coarse words and `tag remap` only words a tag job recorded, so the cost is unmeasured.

**Closes when:** `retag_one` writes the mark with a genre that came from an accepted review answer, read back. Ledger only.

---

## R-2372. No test fails when organize's unfile stops reading back that the hand mark it cleared is gone

**Found:** at review round two of #1244, U1025, 2026-12-01.

**The mechanism.** `organize/mirror_edits.py: _write_tags` clears the hand mark of every field an unfile clears and reads back that none is still marked. Replacing that read back with `True` kills no test in `tests/test_organize_mirror_edits.py` (97 passed). The read back now asks `hand_marks.is_hand_set`, so a file whose tags cannot be read reads as still marked and is named untagged.

**Measured cost.** Not driven: six containers were driven and none produces a clear that reports success and leaves the mark.

**Closes when:** a test drives a clear that leaves the mark. Ledger only.

---

## R-2373. The human gate screen prints a rehearsal's differing lines twice, once as a list

**Found:** at the review of #1083, U964, 2026-12-01.

**The mechanism.** A native landing's screen carries the lines both in `rehearsal_verdict.lines`, which human output renders as a Python list, and under `differs from the rehearsal`.

**Measured cost.** Cosmetic, driven at review: the human screen is longer, the JSON is as specified.

**Closes when:** the human renderer shows the verdict's word and fields and leaves the lines to the prose key.

---

## R-2374. A label go's landing is never rehearsed, so an app answer to it is always refused none

**Found:** at the review of #1083, U964, 2026-12-01.

**The mechanism.** `label sync --go` runs the shared tail and then `tail.land` alone (`cli/label_sync.py`); only `sync land` and `sync bandcamp` call `tail.rehearse`. Its landing's gate therefore reads `rehearsal_verdict` `none`, and an answer recorded as `app` on it is refused `rehearsal-verdict-refused`. The card's brief said `label sync --go` rehearses inside the verb; it does not, and did not before this card.

**Measured cost.** Not driven: read from the source. A session answering as `session` is unchanged; only the menu bar app cannot land a label go, and no app card drives one yet.

**Closes when:** `label sync --go` rehearses through `tail.rehearse` with its landing's arguments, as `sync land` does, or the app cards say a label go is a terminal's.

---

## R-2375. The rehearsal path set is measured on one plan shape, and a batch folder path inside vox.rows and dyn.rows reads as a write

**Found:** at the build and review of #1083, U964, 2026-12-01.

**The mechanism.** `land_cli.REHEARSAL_PATH_FIELDS` is pinned by a rehearsal driven with the mapping off on the fixture library's plan: no set archive, no account playlists, no label filing. A scratch path in a field only those plans carry is not in the set. `vox.rows` and `dyn.rows` hold the batch folder path beside each row's reading in one field, so a plan whose batch folder alone is spelled differently reads `differs-in-writes`.

**Measured cost.** Conservative in both cases: the verdict reads a write, the app is refused and the session stops and reads the lines. Five candidates for a wrong `differs-in-paths` were driven at review (a renamed file, an extra file, a changed time, a respelled folder, a target with rows added) and none produced one.

**Closes when:** the membership test is driven over a set landing, an account pass and a label filing, and the readings in `vox.rows` and `dyn.rows` are compared apart from their path, or the conservative reading is accepted as the rule.

---

## R-2376. A source switch's release lives only in the page's memory, so a reload before the next deal loses it

**Found:** at the build of #1247, U1027, 2026-12-01.

**The mechanism.** `Pack.switchTo` (`src/cratekit/swipe/web/pack.js`) keeps the
rows it let go in `this.released`, a set in memory, and the next deal names
them. `pack.js` keeps nothing in localStorage by `tests/test_swipe_web.py`'s
separate stores test, and a new IndexedDB store would be a schema change for
one list. A page reloaded, or a browser that dropped the tab, between the
switch and the next deal forgets the list, and those rows stay held on the Mac
for `swipe.unanswered_days`, as before U1027.

**Measured cost.** Not driven. In the app the next deal follows the switch at
once, so the window is the time one deal takes, or longer while offline.

**Closes when:** the release is kept where a reload reads it back, or the Mac
learns what the phone holds by another seam. Ledger only.

---

## R-2377. A dealt track the pack never wrote, for a clip that would not load or a refused space, stays held fourteen days

**Found:** at the review of #1247, U1027, 2026-12-01.

**The mechanism.** `Pack.dealOnce` (`src/cratekit/swipe/web/pack.js`) now names
as released a dealt track it dropped because the source changed (U1027's round
one). A track dropped because `fetchRow` could not load its clip, or because the
browser refused the space (`QuotaExceededError`), is not named: the Mac keeps it
as dealt to that phone and holds it for `swipe.unanswered_days`. Releasing a
track whose clip will not load would deal it again at once and fail again, so
the conservative call kept today's hold.

**Measured cost.** Not driven. A clip that fails to load is rare (the deal
deals only rows with a clip, U993), and the refused space case stops dealing.

**Closes when:** a deal tells the Mac which tracks it could not take, with a
rule for a clip that keeps failing. Ledger only.

---

## R-2378. Rows a stopped deal lets go after the new source ran out are not named until the next switch

**Found:** at the review of #1247, U1027, round two, 2026-12-01.

**The mechanism.** When a source switch stops a deal in flight, `Pack.dealOnce`
(`src/cratekit/swipe/web/pack.js`) adds the tracks it never stored to
`released` only once the clip fetch then under way returns. If the new source
is exhausted before that (`this.exhausted`, and the queue's own flag), no deal
follows to name them, so they stay held on the Mac until the DJ switches
source again, or for `swipe.unanswered_days` if the page reloads first.

**Measured cost.** Simulated by the reviewer with a fake that stalled one clip
eight seconds while a small playlist ran out; not driven on a phone. At most
one deal's six rows, on a source whose only unanswered rows were in flight.

**Closes when:** a release added under a stopped run clears the source's
exhaustion, in the pack and the queue, so a deal follows. Ledger only.

---

## R-2379. Three of U1027's pack guards are held only by their source text, and one by nothing

**Found:** at the review of #1247, U1027, round two, 2026-12-01.

**The mechanism.** In `Pack.dealOnce` (`src/cratekit/swipe/web/pack.js`), the
`run.stop` check after `fetchRow`, the put back of the named ids when a deal
throws, and taking them out while the deal is in flight are pinned only by
`tests/test_swipe_web.py`'s text assertions, since the browser scenarios are
run by hand and not collected. `this.released.delete(row.content_id)` on a
write is pinned by nothing. Only the first `run.stop` release, round one's
defect, is held by a behaviour scenario, `switch_midfill`.

**Measured cost.** None driven. Removing the second check stores a row under
the old source after a switch, hidden and unreleased until the next switch.

**Closes when:** a browser scenario drives each, or the pack's logic gains a
Node test the suite collects. Ledger only.

---

## R-2380. The menu bar app's Sync shows a clean "nothing to land" over a no_op pass whose rows failed or warned

**Found:** at the review of #1086, U967, 2026-12-01.

**The mechanism.** `SyncEnding` in `app/Sources/CrateEngine/SyncPass.swift` maps every `sync land` envelope that ends `no_op` with exit 0 to `nothingToLand`, and the menu shows the step it ended at and nothing else. A pass whose every download was refused ends `no_op` with a failing `sync.land.download` row and the `sync-land-download-refused` warning, and a pass with nothing new and one intake job left open ends `no_op` with a failing `sync.land.left-open` row; neither the failing rows nor the warnings reach the menu.

**Measured cost.** Driven by the round one reviewer over the sync land fakes: both read as "Sync found nothing to land". Phillip is not told that tracks were refused or a job was left open, though the envelope says so. Not BLOCKING, since the verb's own outcome is `no_op`.

**Closes when:** the ending shows each failing check row and each warning under "nothing to land". Ledger only: wording in the app, and the gate view card (#1087) reads the same envelopes.

---

## R-2381. The menu bar app's rehearsal verdict is recorded from the real verb only as none

**Found:** at the review of #1086, U967, 2026-12-01.

**The mechanism.** `SyncEnding` reads `data.summary.rehearsal.verdict`, the object U964 (#1083) gave `sync land`'s summary. U964 landed while U967 was in review, and `sync_land_gate.json` was regenerated over it: the sync land suite's fakes land on the xml bridge, where no rehearsal runs, so the one verdict a fixture records is `none`. A matched or differing verdict is read by `SyncTests.testTheRehearsalsVerdictIsNamedWhenTheSummaryCarriesOne` from a summary changed by hand.

**Measured cost.** None driven: the menu names whatever word the summary carries. Only a native intake tree's verdict is untested from a recorded envelope.

**Closes when:** `tests/test_app_fixtures.py` records a gate fixture over a native intake tree with a rehearsal that ran. Ledger only; the gate view card (#1087) reads the same verdict.

**Closed 2026-12-01, U968 (issue #1087).** `tests/test_app_gate_fixtures.py`
records `crate run show` on a real native landing at each verdict, equal,
differs in paths, differs in writes and none, each after a rehearsal that ran
(none after none), and `GateTests` reads each from that recorded envelope.
`sync land`'s own summary is still recorded only as `none` over the sync land
suite's fakes; the gate window reads the verdict off `run show`, not off it.

---

## R-2382. A night pass that stopped and names a pass to continue is not continued by the menu bar app's Sync

**Found:** at the review of #1086, U967, 2026-12-01.

**The mechanism.** The card asks Sync to pass `--pass-run` when the night record "names a pass to continue". `sync_night._continued` reads that from the record's `continue_pass`, on an outcome of `stopped`, but the glance's `night` carries only `outcome`, `line`, `gate_run`, `pass_run` and `staging` (`status_glance.NIGHT_FIELDS`). So `SyncAvailability.passToContinue` continues only a night pass `waiting-at-acknowledgment`, its `pass_run`; it does not guess from `pass_run` on a `stopped` record, since not every stopped pass continues.

**Measured cost.** Unmeasured on a real night: the record was built by hand. A Sync after such a night starts a fresh pass; the next night firing still continues the stopped one.

**Closes when:** the glance carries `continue_pass` and the app passes it. Ledger only, an engine change for a later card.

---

## R-2383. The menu bar app shows sync land's own vocals gate as a refusal it cannot continue

**Found:** at the review of #1086, U967, 2026-12-01.

**The mechanism.** On a profile with the vocals module, `sync land` can stop at its own gate (`sync.land.without-vocals`), exit 10, outcome `blocked`, resumable. `SyncEnding` reads any refusal as `refused`, showing the cause's message and `remedy: answer-decision`, with no run id, and Sync then starts a fresh pass, which asks the gate again.

**Measured cost.** Driven by the round one reviewer on the full profile. Phillip is told the pass was refused, and Sync alone cannot get past the gate; the session's `crate run decide` and `crate --run` do, as before.

**Closes when:** the gate view card (#1087) shows and answers that gate and continues the pass with `--run`. Ledger only.

---

## R-2384. The pass the menu bar app left waiting is remembered only while the app runs, and a quit loses the pass's envelope

**Found:** at the build of #1086, U967, 2026-12-01.

**The mechanism.** `sync land` writes no night record, so the pass a Sync left at the acknowledgment or at an earlier step's gate is held by `SyncController` in memory, from the ending's `summary.pass_run`. An app restarted in between starts a fresh pass. And a pass runs in its own process group, so quitting the app leaves it running, but its pipes close: the round one reviewer drove crate with both closed and it ran its work to the end and exited 120, its envelope lost.

**Measured cost.** After a restart, a pass begun is not continued from the app; the fresh pass may report nothing to land while its tracks wait in staging, as `u967` round one's first BLOCKING finding drove. The glance still shows the running job and any gate. The run record of the pass keeps its envelope's facts.

**Closes when:** `sync land` records the pass it left waiting where the glance reads it, or the app reads the latest `sync.land` run record on start. Ledger only, an engine change for a later card.

---

## R-2385. A cloud session cannot delete the branches its Swift mutation rows were pushed on

**Found:** at the mutation table of #1086, U967, 2026-12-01.

**The mechanism.** A Swift guard's mutation is read on the App workflow from a pushed commit. U967 pushed each row on its own branch, `cloud/1086-mut-m1` to `cloud/1086-mut-m15`, so the fifteen ran in parallel. Deleting them afterwards was refused by this container's GitHub proxy, both by `git push --delete` and by the REST refs endpoint (HTTP 403).

**Measured cost.** Fifteen stale branches on origin, each one commit off `3e7b8865` with one guard reverted. No pull request names them and nothing merges them, but they show in the branch list.

**Closes when:** Phillip deletes them, or the cloud-unit skill says to push a Swift mutation row on the unit's own branch, reverted and restored in turn. Ledger only.

---

## R-2386. The menu bar app's next Sync continues a pass a person has since landed by hand

**Found:** at round two of the review of #1086, U967, 2026-12-01.

**The mechanism.** A Sync that stopped at the acknowledgment shows the pass's steps, which say to mint the acknowledgment and land with `crate intake land`. If a person does that, the app still holds the pass (`SyncController`, from `summary.pass_run`) and the next Sync passes `--pass-run` for it. That call runs no `sync all`, so it ends "nothing to land" at `missing`, and only the Sync after it fetches the account's new music.

**Measured cost.** Driven by the round two reviewer with the hand landing simulated (the file owned in the library, staging emptied), not driven through `intake land`'s gate: one false "nothing to land" and one lost click. Continuing a pass already landed writes nothing.

**Closes when:** the app drops the pass it holds once the glance or a run record shows its landing, or the gate view card (#1087) answers the landing itself and clears it. Ledger only.

---

## R-2387. A plan that only updates Liked and Disliked shows a phone's Approve with no count beside it

**Found:** at the build of #1205, U1010, 2026-12-01.

**The mechanism.** Phillip chose counts only on the phone: remove, favourite, genres and vocal tags. A plan whose only work is Liked and Disliked, a dislike from a phone capped `mark` or a like with `swipe.like = playlist`, has all four at zero, so the phone shows "To apply" and Approve with nothing counted. The conservative call kept to the four counts the card names rather than add a fifth.

**Measured cost.** Not driven on a phone. A person sees an Approve with no number and may not know what it does; what it does is write the two playlists the terminal's gate shows.

**Closes when:** Phillip says whether the phone should count Liked and Disliked changes too. Ledger only.

---

## R-2388. After the Mac's rules refuse an Approve, the phone shows no Approve again until its next status read

**Found:** at the review of #1205, U1010, 2026-12-01.

**The mechanism.** A 409 `approval-waits` reply puts its reason on the phone's status line and hides the counts and Approve, and the phone does not read the status again at once, since the Mac's own reading (with `swipe.auto_apply` off, `needs_person`) would replace the reason it just said. The status and the counts are next read after a sync's read back, at Start after a reload, or when the connection comes back.

**Measured cost.** Driven by the review in a scratch browser scenario: an hour with no sync left the line "Waiting: rekordbox is open" and no Approve. A person who quits rekordbox swipes once or reopens the app to see Approve again. Friction, nothing false or written.

**Closes when:** the phone reads the counts again after a short wait, or offers Approve again with the refused line kept, with a scenario for it. Ledger only.

---

## R-2389. The refused Approve's line on a phone with none of its own answers waiting is untested

**Found:** at the review of #1205, U1010, 2026-12-01.

**The mechanism.** `statusLine` in `web/app.js` says the wait's reason when this phone has answers of its own waiting or its own Approve was refused (`facts.refused`). The `phone_approval` scenario always has answers of its own waiting, so changing the clause back to `mine` kills no scenario; the line is then empty for a phone approving another phone's answers. On that path `data-waiting` stays `false`, so the line is not emphasised.

**Measured cost.** Driven by the review: the mutation leaves 35 scenarios passing; the path itself works as written when driven by hand. A display path, no write.

**Closes when:** a scenario approves with `waiting: 0` and reads the refused line, and `data-waiting` follows it. Ledger only.

---

## R-2390. A phone's Approve refused as changed inside its run leaves that run open at the swipe apply gate

**Found:** at the review of #1205, U1010, 2026-12-01.

**The mechanism.** `swipe/approve.py` plans and compares the phone's digest before it drives `crate swipe apply`, so an ordinary stale Approve mints and runs nothing. If a batch lands in the window between that check and the run, the run offers another digest, `run decide --expect-digest` refuses with `decision-digest-mismatch`, and the Approve answers 409 `approval-stale` with nothing written. The dispatched run is left waiting at `swipe.apply.confirm` with no decision, so `crate status` reads attention `gate` naming it until a person answers or retires it. U994's unattended run leaves a run the same way on any refusal at its decide.

**Measured cost.** Driven by the review with a planted wrapper on the window: nothing is written, and the glance says `gate` over a run nobody will continue. Maintainer clutter; a later answer is still gated as normal.

**Closes when:** an Approve or an unattended run refused at its decide retires its own run (`run retire`), with a test that the glance reads `ok` after. Ledger only.

---

## R-2391. A phone's Approve holds its request open for the whole apply, rehearsal included

**Found:** at the build of #1205, U1010, 2026-12-01.

**The mechanism.** `POST /api/v1/approve` runs the apply in the request's own thread, under the one apply lock, and answers when it ends, rehearsal on a copy included. A phone that locks its screen or loses the connection meanwhile gets no reply; the apply carries on and is kept as the last run, and the status reads `applying` while the lock is held, then the last apply, so the next status read says what happened.

**Measured cost.** Not driven on a real phone. On a large library a phone may show "The Mac did not answer." for an apply that then succeeded.

**Closes when:** the Approve is answered at once with the run started, as the unattended runner is kicked, and the phone follows `applying` to the end. Ledger only.

---

## R-2392. With rekordbox open a phone shows no Approve and no reason, since the counts cannot be read

**Found:** at the review of #1205, U1010, 2026-12-01.

**The mechanism.** `GET /api/v1/approval` plans on a read only copy, which refuses while rekordbox or its agent runs, so it answers 503 and the phone hides the counts and Approve. With `swipe.auto_apply` off the status reads `needs_person`, as U1009 reads it, so the phone says the Mac needs a person and never that rekordbox is why, until an Approve is tapped, which cannot be shown.

**Measured cost.** Driven by the review: setting off, rekordbox planted running, before any Approve; 503, no Approve, the line reads "Waiting: the Mac needs a person". Nothing is written or claimed falsely; the phone says less than it could.

**Closes when:** the approval route answers a refusal of the copy with the status code (`rekordbox_open`) and the phone shows it on its line, or the status reads rekordbox's state now. Ledger only.

---

## R-2393. The swipe menu's Install before any login item is read takes crate's default port, and its phones list is ordered by when a call started, not when the store answered

**Found:** at the review of #1206, U1011, 2026-12-01.

**The mechanism.** `SwipePanel` installs on the last login item's port it read; Install is also offered while the service is not read yet or its read failed, and then `crate swipe serve --install` runs with no `--port`, so a login item on another port is replaced on 8473. Separately, a phones list is kept only from a call started after the last one kept, so a read that starts after a revoke but runs its query before the revoke commits is kept, and shows the revoked phone until the next read.

**Measured cost.** Neither Swift path was driven, since the container has no Swift toolchain. The Python half of the first was: an install with no port over a login item on 9000 lands on 8473. Reaching it from the menu needs Install chosen before the launch read returns, or after a failed read.

**Closes when:** Install is withheld until the service has been read, and the phones list is replaced by the latest call to finish, read against the terminal at the next attended sitting. Ledger only.

---

## R-2394. The menu bar app's Restart reinstalls the swipe login item from the app's environment, so a location override set at install is dropped

**Found:** at the review of #1206, U1011, 2026-12-01.

**The mechanism.** Restart and Install run `crate swipe serve --install`, which writes the night schedule's environment into the plist from the environment it runs in. The app runs crate in a minimal environment (`HOME`, the locale keys, `TMPDIR`, `PATH`), so a `CRATEKIT_LIBRARY_ROOT` or other location override set when the login item was installed from a terminal is not carried over, and `--installed` reports no problem with a plist that lacks it.

**Measured cost.** Driven in the review on the test seams: install with the override set, then the menu's uninstall and install without it, and the plist's override is gone, so the service serves the default library. Whether Phillip's Mac sets any override is unmeasured; the app's other reads already share this environment.

**Closes when:** `--installed` reports the plist's environment overrides and the app's Install passes them, or the app's environment carries the person's overrides. Ledger only.

---

## R-2395. The swipe menu revokes a phone with no confirmation and shows when a phone last synced as a raw stamp

**Found:** at the review of #1206, U1011, 2026-12-01.

**The mechanism.** The Phones submenu's Revoke runs `crate swipe phones --revoke` on one tap, though a revoke is permanent and pairing again gives a new id; and each phone's line shows `last_synced` as the stored UTC stamp, not a local time or an age.

**Measured cost.** Not driven, no Swift toolchain in the container. A revoke made by mistake costs one pairing; the stamp is true but hard to read.

**Closes when:** Revoke asks once before it runs, and the line shows the stamp as an age or local time, read against the terminal at the next attended sitting. Ledger only.

---

## R-2396. crate swipe serve --installed shows the Mac's Tailscale address without checking that tailscale serve fronts the swipe port

**Found:** at the review of #1206, U1011, 2026-12-01.

**The mechanism.** `tailscale_address` reads `BackendState` and the MagicDNS name from `tailscale status --json`, and the check row reads `ok` and the menu says "Phones reach it at" whenever the tailnet runs and the name exists. Nothing reads `tailscale serve status`, so a front that was reset, or points at another port, is not seen.

**Measured cost.** Driven on the Python seam in the review: a running tailnet with a name and no serve configured gives an `ok` row. A person told the phone can reach the Mac when it cannot would look elsewhere first; the swipe row's own answering line is still true. The card asked for the address only.

**Closes when:** `--installed` reads `tailscale serve status --json` and says whether the HTTPS front proxies the service's port, with the menu line worded on it. Ledger only.

---

## R-2397. The menu bar app's gate window shows a gate's facts in key order, not in the order the verb showed them

**Found:** at the build of #1087, U968, 2026-12-01.

**The mechanism.** `GateScreen.facts` reads `run show`'s `gate.shown` through Foundation's JSON decoding, which keeps no key order, so the window lists the facts sorted by name. The terminal's `run show` prints them in the order the verb showed them (U961 keeps that order in the run record as JSON text), and `crate --output json` writes them in that order too.

**Measured cost.** Not driven on a person: every fact is shown, only in another order, so a plan's `count` and `digest` can sit apart from its `items`. Nothing is hidden and nothing is answered differently.

**Closes when:** the app decodes `shown` with an order keeping reader, or `run show` carries the order as a list of names. Ledger only.

---

## R-2398. The menu bar app knows a gate's no answer by a fixed list of words, not from the registry

**Found:** at the build of #1087, U968, 2026-12-01.

**The mechanism.** The card asks every option but the gate's no answer to ask one confirmation. A `GateSpec` declares no answer as such, so `GateScreen.noAnswers` names the three the registry uses today: `abort`, `stop` and `skip`. A later gate whose no answer is another word gets a confirmation on that word too, and an explicit gate asks one on every option, both the conservative side.

**Measured cost.** None today: every gate in the registry ends in one of the three (measured over `registry.ENTRIES`). A new word costs one extra confirmation, never an answer without one.

**Closes when:** `run show` carries which option answers no, read from the registry. Ledger only.

---

## R-2399. crate status prints a run id that crate run show refuses, since status keeps no run record

**Found:** at review round one of #1265, R-2353, 2026-12-01.

**The mechanism.** Since R-2353 `crate status` keeps no run record of a call
that answers, but its envelope and its human render still carry a run id
(`cli/render.py`, the `run:` line). `crate run show <that id>` answers
blocked, "no run recorded with the identifier", and points at `run decide`.

**Measured cost.** Driven: on main the same id answers `run.show: ok`. Nothing
false is said and nothing needed is refused; every failed run already has the
same shape.

**Closes when:** the status envelope says its run is not recorded, or `run
show` names a verb that keeps none. Ledger only.

---

## R-2400. status's own glob loader is reached only from tests, and still lets a record that is not a CratekitError escape

**Found:** at review round one of #1265, R-2353, 2026-12-01.

**The mechanism.** `crate status` always hands `_run_report` the records
`status_glance.read_runs` loaded, so `status._globbed_runs`, the fallback
when none are handed in, is reached only by `_run_findings` in
`tests/test_doctor.py` (two tests named for the verb). It catches only a
`CratekitError`, while `read_runs` keeps any exception, so the two loaders
disagree: `_run_findings()` over a record of `{"version": 1}` raises
`KeyError`. The new FAIL line's exception name and text are also asserted by
no test.

**Measured cost.** None to a person: no verb reaches the fallback. Driven in
review rounds one and two.

**Closes when:** the fallback reads through `read_runs` (moving the two doctor
tests onto the verb), or is removed. Ledger only.

---

## R-2401. The registry's plain read rule for a verb that keeps no run record admits verbs that write installation state

**Found:** at review round one of #1265, R-2353, 2026-12-01.

**The mechanism.** `Entry.__post_init__` refuses `records_run=False` only on a
verb with gates, a decision, a queued job, a destructive flag or a declared
write surface. Forty eight of 149 entries pass, among them `run.decide`,
`login`, `setup` and `swipe.record`, which write installation state the
write surfaces do not name.

**Measured cost.** None today: only `status` opts out, pinned by
`test_status_is_the_only_verb_that_keeps_no_run_record`, so a second verb
opting out fails that test.

**Closes when:** the registry can say a verb writes installation state, and the
rule reads it. Ledger only.

---

## R-2402. crate status fails whole on a run record that loads but whose verb is not a name, at the old gate fold

**Found:** at review round two of #1265, R-2353, 2026-12-01.

**The mechanism.** `_run_report` in `cli/status.py` calls `gates.old_gate`
outside any handler; a record that loads with `"verb": ["x"]`, an open gate,
and an age past the retire threshold raises `TypeError` there. The glance's
`gate_runs` wraps the same step. The comment at the load failure line, "never a
crash that hides the runs beside it", holds for a load failure only.

**Measured cost.** Driven with a hand written record: exit 1,
`internal-error`, no checks, no glance. The same on main. No producer was
driven; no verb writes a list as a verb, so reachability is unmeasured.

**Closes when:** the fold's step is wrapped as `gate_runs` wraps it. Ledger only.

---

## R-2403. The swipe service's unattended removal cannot reach the volume's Trash, so a removed row's file stays in its folder

**Found:** at sitting 114, U998 (#1162), 2026-12-01.

**The mechanism.** `crate swipe serve`, started by its launchd login item, ran `crate swipe apply --unattended`, which took the disliked throwaway out of the collection and tombstoned it, then refused to move its file: `deletion/trash.py` found the volume's `.Trashes/501` not writable by this account (`os.access` false) and, by design, did not unlink. The same interpreter from an interactive shell reads the folder as writable. macOS guards Trash folders by its privacy controls, so the login item's process, which has no such grant, is refused there though it writes the database on the same volume.

**Measured cost.** One file left in its batch folder with its row gone, waiting for `crate delete review`. U998 stopped by its own rule, `swipe.auto_apply` turned off.

**Closes when:** U1032 (#1280, filed at the sitting) lands and U998 shows the service's removal moving the file to the volume's Trash.

---

## R-2404. Where Sift's frame takes the screen's height in a viewport truly that short, the page scrolls

**Found:** at the review of #1274, U1032, 2026-12-01.

**The mechanism.** `html` and `body` are 100 percent tall with no overflow rule, so a frame of the screen's height inside a viewport that really is shorter makes the document scrollable; the review panned it 59px with one wheel event in Chromium, the top bar leaving the screen. The gate fires only on an iPhone's Home Screen app short by its own top inset, where the reading is that the viewport is not truly short.

**Measured cost.** Emulated only; whether iOS pans there is unmeasured.

**Closes when:** the frame's case is read on an iPhone, and the page holds its scroll if it is ever truly short. Ledger only.

---

## R-2405. Five of Sift's new spacing values and the short rule's three new lines kill no scenario

**Found:** at the review of #1274, U1032, 2026-12-01.

**The mechanism.** `spacing` reads the gaps at three sizes against floors, so a value reverted to the base's still passes where the floor allows: the buttons' height clamp, the actions' padding and the short rule's `--gap`, `.timeline` margin and `--row-gap` lines among them. `navigator.standalone` set and the gate's frame lines are held by `frame_standalone`.

**Measured cost.** The review's mutation pass: 12 of 18 survived the first head; the fix round's table, `docs/mutation/u1032.md`, kills its own rows. A change to these values would show only in a screenshot.

**Closes when:** a scenario reads each value at a size where it is not at its floor, or the values are accepted as look only. Ledger only.

---

## R-2406. Sift's wider gaps come out of the cover, about 5 to 10 percent on every screen above the short rule

**Found:** at the review of #1274, U1032, 2026-12-01.

**The mechanism.** The stage is the deck's only flexible box, so each gap `clamp()` grows takes its height from the card, whose width follows the stage's height.

**Measured cost.** Driven by the review: 393x852 with insets 248.8 to 225.5px; 430x932 312.8 to 274.1; a Safari tab at 393x659 119.2 to 112.3. The short rule's sizes at 640 and under are unchanged. Phillip's own phone gains, since the frame's fix gives back about 59pt.

**Closes when:** Phillip reads the balance on his phone and keeps it, or the gaps' ceilings come down. Ledger only.

---

## R-2407. Sift's Home Screen frame fix rests on a reading of one screenshot, never on an iPhone

**Found:** at the review of #1274, U1032, 2026-12-01.

**The mechanism.** `app.js` gives the frame the screen's height when an iPhone's Home Screen app reports a viewport shorter than its screen by its own top inset. The cause was read off Phillip's screenshot: about 94pt below the four buttons, against the 42pt a healthy frame leaves (34 of bottom inset and 8 of padding), which is within a few points of the 101 that a frame short by the 59pt top inset leaves. No iPhone was driven, so whether `innerHeight` reads short there, at launch and after a turn, is unmeasured. If the phone is healthy the gate never fires and the spacing alone applies; if it is short by something other than its inset, the band stays.

**Measured cost.** Not driven on iOS. Emulated in Chromium by `frame_standalone`.

**Closes when:** the Home Screen app on Phillip's iPhone shows the four buttons just above the home indicator. Ledger only.

---

## R-2408. A mytags-vocals apply answer is never spent, so the same run writes again with no new answer

**Found:** at the review of #1268, U1030, 2026-12-01.

**The mechanism.** The confirm gate's digest covers the cut and the planned items, never what the library already holds, so it is equal before and after its own apply. Continuing the same run again after the tags were taken off writes them back with no new answer, and a second session record. `gates.record` lets a later answer replace a recorded `abort` on any gate, this one included.

**Measured cost.** Driven with a SQL delete standing in for a hand in rekordbox, then the same run continued: exit 0, 2 written. Replaying an old run is a deliberate act, and a fresh run would show the same screen and write the same rows, so the reachability through a person is unmeasured.

**Closes when:** an applied gate is spent, so a later continue of the same run asks again. Ledger only.

---

## R-2409. A mytags-vocals run whose plan empties after its gate keeps reading as waiting at that gate

**Found:** at the review of #1268, U1030, 2026-12-01.

**The mechanism.** `metadata mytags-vocals --apply` returns before the gate when the plan adds no value. A run stopped at the gate whose plan then empties (a vocal reading lowered) continues OK with nothing to write, but the run record keeps `open_gate` and its kept screen, and an answered `apply` stays recorded and binds a later equal plan. Since the fix round, a plan that a hand No empties after its `apply` answer also returns OK with nothing written, where round one's head refused it `decision-stale`: the early return sits before `ctx.gate.require`, so the digest is never compared.

**Measured cost.** `run show` and the sibling warning name a gate the verb no longer asks. No write is wrong. Driven at the review.

**Closes when:** the verb settles the open gate when it returns early over an empty plan. Ledger only.

---

## R-2410. A mytags-vocals abort cannot settle while rekordbox runs, and an apply reads every file's vocal tags three times

**Found:** at the review of #1268, U1030, 2026-12-01.

**The mechanism.** The plan before the gate is read through a write intent open, so a running rekordbox or an unreadable cloud sync state stops `--apply` where it did before U1030. The cost is that a recorded `abort` continued while rekordbox runs refuses `rekordbox-running` rather than ending `no_op`, and since the fix round read the backup acknowledgment before the plan, an `abort` continued after the acknowledgment lapsed refuses `backup-acknowledgment-missing` (exit 32) too; `analyze adopt` has the same shape. And an apply walks the tags three times: once at the gate stop, and twice on the continue (the plan before the gate, then the plan again on the write handle), where main walked once.

**Measured cost.** Driven on a one row fixture: three reads of `voxlevel` per apply. Time on the real library is unmeasured. The abort refusal writes nothing.

**Closes when:** the continue skips the first walk when its answer is `abort`, or the time on the real library is measured and found small. Ledger only.

---

## R-2411. The write.cloudsync.unreadable gate takes an answer that no verb opening the library reads

**Found:** at the review of #1268, U1030, 2026-12-01; present on main before it.

**The mechanism.** `crate run decide RUN write.cloudsync.unreadable proceed` is accepted with exit 0, but the continue refuses `cloud-sync-unreadable` again: the open's canary (`rb_writer.assert_cloud_sync_readable`) is reached with `force_cloud_canary` false, and no caller outside `rb_writer.py` passes it from the recorded answer. Driven on `metadata mytags-vocals --apply`; `_open` there is unchanged by U1030, so the shape is main's, and other verbs declaring the gate were not driven.

**Measured cost.** A person who answers `proceed` is refused again and cannot finish the write until the settings file reads. The refusal is honest and writes nothing; the cost is a declared answer that does nothing.

**Closes when:** a verb declaring the gate reads its recorded `proceed` into the open, or the gate is dropped from the entries whose open cannot take it. Ledger only, since the write it would allow is the risky one.

---

## R-2412. U1024's conservative calls on an energy band chosen, each a product choice Phillip may reverse

**Found:** at the build of #1243, U1024, 2026-12-01.

**The mechanism.** Four choices the card left open, each taken the conservative way in `src/cratekit/swipe/energies.py` and its callers. (1) An energy answer waits for a person at the gate, as a genre chosen does (#1158's call): it is in `auto_apply.APPLIED_KINDS` and not in `apply.UNATTENDED_KINDS`, so `crate swipe apply --unattended` leaves it waiting with the reason `waits for a person to run crate swipe apply`. (2) A row whose genre is written on the same pass has its energy answer `left` with `GENRE_TOO`: the band is chosen inside the genre the file has when the pass plans, so it waits for the next pass rather than band the row under its old genre. (3) A row already in the chosen band whose file carries no `energyhand` mark is given the mark alone (the answer reads `energy`, level unchanged), as a genre confirmed is (U1025), so a later restamp cannot move it; only a marked row in the band reads `no effect`. (4) A phone's Approve (U1010) drives the full verb, so it applies energy bands too; its counts gained `energy` so the phone is shown them.

**Measured cost.** None driven: each is the safer of its two ways. (2) costs a second attended pass for a row given both a genre and a band on the phone in one sitting.

**Closes when:** Phillip confirms or reverses any of the four; ledger only.

---

## R-2413. Four guards of U1024's band move kill no test, each behind a second layer that holds alone

**Found:** at the mutation table and review round two of #1243, U1024, 2026-12-01.

**The mechanism.** (1) `energies.band_place`'s `if not split` (row M06): with it removed, the loop over levels finds no sub whose id is a band in a bucket with no split, and returns None anyway. (2) `mirror_edits.plan_band_moves`' `target[0] != truth.genre` (row M12): `target_tags` tries the file's own genre first, so it returns another word only for a genre no level of which files into the band. (3) The band branch of `mirror_edits._write_tags` reading the level back: the mark's read back fails alongside it on every file driven. (4) `analysis.cli.handle_restamp` failing a file whose mark cannot be read: with the step removed, the file is measured and its write fails with the same cause. Review round two also showed the band branch's keeping of a second Vorbis GENRE value has no test, driven correct today with a two valued FLAC.

**Measured cost.** None driven: in each case the outer layer held on every input tried, and the inputs that would separate them (a genre whose bucket splits yet no level reaches the band, a file whose tags fail to read but still write) were not produced. At the 25 row cap no composite pass was run.

**Closes when:** a test drives each separating input, or the redundant layer is removed. Ledger only.

---

## R-2414. An analyze run over a hand banded file reports the model's energy level, which it did not write

**Found:** at review round two of #1243, U1024, 2026-12-01.

**The mechanism.** `analysis.cli._finalize` leaves a marked file's `energylevel` and writes the rest, but the item's report still carries the measured `energy`. A run over a file banded by hand at 2 reports `analyzed`, `energy: 6`, while the file keeps 2.

**Measured cost.** Driven. The one consumer, `analyze restamp --scored-by`, compares the report's level with the file's tag, so no wrong write follows; the cost is a job report naming a level it did not write. Whether a person reads that field is unmeasured.

**Closes when:** the report says the level was left `set-by-hand`. Ledger only.

---

## R-2415. A marked file already in its chosen band reads no effect at swipe apply while its row sits in another band playlist

**Found:** at review round one of #1243, U1024, 2026-12-01.

**The mechanism.** `energies.plan_energies` reads `no effect, it is already in that band, set by hand` from the file's level and mark alone, and never reads the row's memberships. A pass that stopped after the file write and before the membership commit, or a membership moved in rekordbox, leaves the row in its old band, and the answer settles without moving it.

**Measured cost.** Driven by writing level 7 and a mark onto a file whose row is in Med, then a High answer: no effect, row still in Med. The producer, a pass stopped between the file write and the commit, was not driven. The next `crate route resort` files the row by the file's level, so the band is put right at the next organize.

**Closes when:** the in band check also plans the memberships and moves a row whose memberships differ. Ledger only.

---

## R-2416. A routing tree recorded unconverged stops a whole attended swipe apply after its gate when one energy band waits

**Found:** at review round one of #1243, U1024, 2026-12-01.

**The mechanism.** `energies.apply_energies` writes through `organize.mirror_edits.write`, which first asks `convergence.assert_tree_writable` on the routing tree. The plan, the rehearsal (which compares the energy writes and never writes them) and the gate all pass over a tree recorded unconverged; the apply then refuses `tree-unconverged` with every answer waiting, the dislikes included. The same dislikes alone apply. The favourites' placement asks the same tree, so this is the precedented shape.

**Measured cost.** Driven with `convergence.mark_unconverged` on a disposable library: exit 24 after approval, nothing written. The real producer, a restore made before a cutover (`restore_perform`), was not driven, so reachability is unmeasured.

**Closes when:** the plan asks the tree's convergence for an energy band and leaves the band `left` with that reason, so the rest of the pass applies. Ledger only.

---

## R-2417. A phone paired as never removes is offered an Approve and "your OK" for a plan that removes, which the Mac refuses each time

**Found:** at the review of #1278, U1033, 2026-12-01.

**The mechanism.** The approval route offers the counts and Approve to any paired phone; one capped `mark` is refused with a 403 on a plan that removes, the toast says so, and the next status read offers the same Approve and "waiting for your OK" again.

**Measured cost.** Driven by the review on the real service: each tap a 403, the same line back. Nothing is written.

**Closes when:** the approval route tells a phone capped `mark` that a removal is in the plan, and the phone offers no Approve for it. Ledger only.

---

## R-2418. Sift's rule that hides the empty notice kills no scenario

**Found:** at the review of #1278, U1033, 2026-12-01.

**The mechanism.** `.notice` is hidden by `:has()` while both the line and the approval are hidden, which is only before the first status read; every scenario measures after it.

**Measured cost.** The review measured the stage 13.5px shorter without the rule, before the first read only.

**Closes when:** a scenario measures the deck before the status answers. Ledger only.

---

## R-2419. Sift's notice card rests on :has() and display: contents, read only in Chromium

**Found:** at the review of #1278, U1033, 2026-12-01.

**The mechanism.** The card's look, and hiding the empty notice, use `:has()` (Safari 15.4) and `display: contents` on the approval group; Sift already needs Safari 16.2 for `color-mix()`. In Chromium the status role, the counts and the button keep their accessibility through `display: contents`.

**Measured cost.** Not driven in WebKit; only Chromium is in the container.

**Closes when:** the card reads right on Phillip's iPhone. Ledger only.

---

## R-2420. The attended orchestrator checks nothing about the browser being signed in to the streaming site, and has no rule for an account change it cannot make

**Found:** at the review of #1284, U1034, 2026-12-01.

**The mechanism.** The sitting 114 edit moved every throwaway account edit to the session, through the browser tool signed in to the streaming site. Readiness does not check that sign in, and the skill names a fallback only for an undo the session could not make, not for the change itself.

**Measured cost.** Not driven. A sign in that has lapsed is found mid sitting, as a need for Phillip's hands readiness never asked.

**Closes when:** readiness reads the browser's sign in to the site, and the account check says what happens when the change cannot be made. Ledger only.

---

## R-2421. The attended orchestrator now makes its own account undo, and the same paragraph still says never delete or unfollow

**Found:** at the review of #1284, U1034, 2026-12-01.

**The mechanism.** Since the sitting 114 edit, the attended-orchestrator skill's account check has the session make a throwaway change on the streaming site and make its undo. The undo of a playlist the session made is a delete, and of a heart a removal, yet the paragraph still ends "Never buy, delete, unfollow, or send anything outside the project", which the brief required kept. The site paragraph also says "undo it where the card says" while the account check undoes always.

**Measured cost.** Not driven. A session reading the never literally leaves its throwaway on the account.

**Closes when:** one clause says the never covers what the session did not make, in Phillip's wording, and the two undo sentences agree. Ledger only.

---

## R-2422. The read back of tag rows' copy of a hand row's genre and mark kills no test

**Found:** at the mutation table of #1245, U1026, 2026-12-01.

**The mechanism.** `tagging/rows.py` `copy_files` reads each copied file's genre and hand mark back and names one that does not read as written; mutation M16 of `docs/mutation/u1026.md`, which drops the check, kills none of the 25,328 tests collected. No container the review drove (seven) produces a write that reports success and reads back otherwise.

**Measured cost.** None driven: a copy that did not read back would be counted as copied and recorded, so its row would next read as agreeing with a file that does not carry its genre. No producer was found.

**Closes when:** a test stands in a tag writer that reports success and writes another value, and asserts the row is named and stays a hand row. Ledger only.

---

## R-2423. A row held out with tag rows --leave on every run is never recorded, so the first run without it writes over a hand change

**Found:** at the review of #1245, U1026, 2026-12-01.

**The mechanism.** `tag rows` records the rows its plan saw agreeing or left, but never a row `--leave` holds (`tagging/rows.py` `plan_rows`), so a held row keeps whatever baseline it had. A row held out since before U1026 has none, and the first run without `--leave` reads it unjudged and writes it from its file, named in the not judged count.

**Measured cost.** Driven at the review: after two runs holding row 10, the first run without the flag planned a write, counted as not judged. A row held out after a run that read it keeps its baseline and is kept as a hand row.

**Closes when:** a held row that agrees with nothing is recorded as seen, or `--leave` is retired now that a hand change is kept without it. Ledger only: the plan names the row as not judged.

---

## R-2424. The native landing reads every row's vocal tags after its commit unguarded, so an unreadable removal marker reports a landed row as not added

**Found:** at the review of #1245, U1026, 2026-12-01.

**The mechanism.** `intake/native.py` `apply_rows` records the baseline after its commit through `metadata_cli.record_vocals`, which reads every vocal association with `vox_tag.vocal_carriers`. One association whose removal marker cannot be read refuses there, after the rows landed, and the landing reports that no row was added. The `_vox_read_back` a few lines below catches the same refusal because the commit has landed.

**Measured cost.** Driven at the review with one marker set to NULL by SQL: exit 25 over a row that was added. No producer of a NULL marker was driven.

**Closes when:** the landing's baseline record catches a refusal after the commit as `_vox_read_back` does, leaving the rows unjudged and saying so. Ledger only.

---

## R-2425. A library with no live Vocals category reads every row as carrying no vocal tag, so a renamed category reads as hand removals

**Found:** at the review of #1245, U1026, 2026-12-01.

**The mechanism.** `vocals/mytags.py` `in_rekordbox` reads `vox_tag.vocal_carriers` answering None, no live category of the name, as no row carrying any vocal tag, as the tagger and the audit read it. A category renamed in rekordbox after a run then reads every row that carried `vox` as a hand No, and the verb adds nothing; the tags are still on the rows under the new name.

**Measured cost.** Driven at the review with the category renamed by SQL: the row read `decided: no` and nothing was written, so nothing was lost. A rename inside rekordbox was not driven. Telling a library that never had the category from one whose category was renamed needs a record of the category itself.

**Closes when:** the baseline or the verb records the category it read the tags under, and a missing one is unjudged rather than empty. Ledger only: no tag is written or removed.

---

## R-2426. A database put back by hand is told by rekordbox's update count alone, which stops holding once the count passes the baseline's

**Found:** at the review of #1245, U1026, 2026-12-01.

**The mechanism.** `write/row_baseline.py` reads a database whose local update count is lower than the one the baseline recorded as put back from an older copy, and judges no row. Once rekordbox's own use raises the count past the recorded one, the older rows read as changed by hand: `tag rows` copies their stale words onto their files with the hand mark, and `mytags-vocals` reads stale vocal tags as hand answers. The convergence check uses the same reading, but there it marks a tree.

**Measured cost.** Driven at the review with the count raised by SQL: two rows copied stale words onto their files. That rekordbox raises the count on its own edits by enough to pass the margin was not measured. A Cratekit restore is not affected, since the baseline is COUPLED and comes back with the rows.

**Closes when:** the baseline keeps a stronger identity for the database it was recorded on (a row level update count, or the fingerprint convergence keeps), or a restore found out of band clears it. Ledger only: it needs a database put back by hand, outside Cratekit.

---

## R-2427. Over an unreadable row baseline, swipe apply places a favourite and the native landing moves files before either refuses

**Found:** at the review of #1245, U1026, 2026-12-01.

**The mechanism.** Each writer of a row's genre or vocal tags asks `row_baseline.assert_readable` before its own session, but `swipe apply` runs its favourite step before its vocal and genre steps reach the check, and `intake land` moves the batch's files into the library before `native.apply_rows` asks. An unreadable baseline then refuses with `row-baseline-unreadable` after the favourite is placed, or with "no row was added" over files already moved, which stay.

**Measured cost.** Driven at the review with the baseline file made unreadable by hand: the favourite was placed and the run exited 30 on every sync until the file was fixed; the landing named the moved file. No producer of an unreadable baseline was driven, so reachability is unmeasured.

**Closes when:** `swipe apply` and `intake land` ask the baseline before their first write, with the other refusals they check at the start. Ledger only: nothing is lost, and the refusal names the file and the step.

---

## R-2428. The menu bar app's apply when rekordbox quits shares no lock with the swipe service's own run

**Found:** at the build of #1207, U1012, 2026-12-01.

**The mechanism.** `crate swipe serve --apply-waiting` runs `auto_apply.run_once` in its own
process, and the service's runner and a phone's Approve hold `Runner.guard`, a lock held
only within the service's process. A phone batch that arrives in the seconds after rekordbox
quits can start the service's run while the app's runs. Both mint, plan and rehearse. The
review drove the interleave: one run brought to its gate, the other applied, then the
first answered over the digest it had offered. It exited 0 with the database bytes
unchanged, each answer applied once and the status reading `none`, kept as an applied run
that wrote nothing.

**Measured cost.** None measured in the interleave driven: no row or file lost, nothing
written twice, nothing false said. Other interleaves, such as both writing at once, rest on
the database's write lock and were not driven. The conservative call was to reuse U994's rule
unchanged rather than add a lock across processes.

**Closes when:** the runner's guard becomes a file lock that both processes take, or the app
asks the running service to kick its own runner. Ledger only.

---

## R-2429. CLAUDE.md's one unattended writer constraint names only a phone's sync, not the menu bar app's run when rekordbox quits

**Found:** at the review of #1207, U1012, 2026-12-01.

**The mechanism.** CLAUDE.md's standing constraints say `crate swipe apply` is the one verb
that writes the live database with no person at its gate, "run when a paired phone syncs".
Since U1012, the menu bar app also starts that same unattended run, through `crate swipe
serve --apply-waiting`, when rekordbox quits with answers waiting on it alone. That is
Phillip's answer on #1207 ("removals apply by themselves under #1158's rule"), under every
rule of U994 unchanged. The line is Phillip's decision record. The build did not edit it
and asked on the card instead.

**Measured cost.** Nothing written differs, and every rule the constraint names still holds.
The cost is that a session reading CLAUDE.md alone learns of one trigger, not two.
GUIDE, CONCEPTS and METHOD-local were corrected in the same pull request.

**Closes when:** the constraint names the app's run when rekordbox quits beside a phone's sync,
or Phillip says the line stands as written. Ledger only.

**Closed 2026-12-01, by Phillip's answer on #1207.** He agreed the line should name both
triggers; CLAUDE.md's standing constraint now reads "run when a paired phone syncs or when
the menu bar app sees rekordbox quit with answers waiting on it alone (U1012)". The rules the
run keeps are unchanged.

---

## R-2430. Five of swipe unlist's held read guards are held by no verb level test

**Found:** at the review of #1281, U1037, 2026-12-01.

**The mechanism.** Round one changed each of these and the three touched test
files stayed green: `SyncedReads.tracks` without its `timedelta(0) <=` bound
on a read stamped in the future; `swipe unlist` reading in the synced order
rather than `engine.ordered`'s (the order is tested on the function alone);
the `read` figure counting a playlist the account no longer lists; `_tracks`
accepting a stored track of more than three fields; and
`removed.whole_listing` dropping a row the reader set aside (U213) from
`tracks`, so a disliked version on such a row would go unmatched and settle.
The last is shared code now; whether `main`'s copy inside `unlist.read` was
held was not measured.

**Measured cost.** Driven as mutations only; each passes the suite. No input
was driven that makes the shipped code take any of these paths wrongly.

**Closes when:** a verb level test reads the waiting version's playlist before
a ceiling stop, one matches a disliked track on a set aside row from a fresh
and a held read, and one each pins the future bound, the `read` figure and the
three field shape. Ledger only: a test gap, no shipped defect.

---

## R-2431. swipe unlist trusts a held read's count and stamp for a week, a span no live read has measured

**Found:** at the build of #1281, U1037, 2026-12-01.

**The mechanism.** `removed_kept.MARKED_FOR` is seven days: `swipe unlist`
answers a synced playlist from a held read while the account lists it with
the count and last updated stamp it listed when read. `sync removed` measured
the stamp moving on a write within its six hours (sitting 86); nothing has
measured it over days, or for a change the provider makes itself (a track
relinked or withdrawn) rather than a person or Cratekit.

**Measured cost.** Not driven live. A change that moved neither count nor
stamp would leave a disliked version on that playlist and settle it. The cold
cost the week bounds is about 2,300 calls at 743 playlists (sitting 114), paid
at most once a week, over the 1,500 ceiling, so that first run parks and the
next continues without reading a held playlist again.

**Closes when:** an attended pass compares a held read past six hours against
a fresh read of the same playlists and finds them equal, or a difference
shortens the bound. Ledger only: it closes at an attended sitting.

---

## R-2432. A Trash refused before the write is answered with the Full Disk Access steps whatever is wrong with it

**Found:** at the review of #1280, U1036, 2026-12-01.

**The mechanism.** `deletion.run._assert_trash_reachable` attaches `TRASH_ACCESS_STEPS` and `grant-path-access` to every unusable status `trash.reachable` returns, so a Trash path that is a regular file, a link to nothing or on another filesystem is answered with the privacy grant, which cannot fix it, and a person already at Terminal is told to apply from Terminal.

**Measured cost.** Driven at the round one review with the Trash path a regular file: the wrong remedy, nothing written. Not driven on a Mac.

**Closes when:** `TrashStatus` carries whether the fault is a denial, and only a denial names Full Disk Access.

---

## R-2433. The Trash check refuses a whole swipe pass over a file the deletion pass would have left in place

**Found:** at the review of #1280, U1036, 2026-12-01.

**The mechanism.** The check asks the Trash of every leaving row's file on disk, not only those the deletion pass's categoriser would call deletable, so a row whose size the pass cannot prove, plus an unreachable Trash, refuses the pass, favourites included, though nothing would move.

**Measured cost.** Driven at the round one review (a NULL FileSize): a pass blocked with a fix named, nothing lost. Conservative by design; GUIDE says the check is over every file on disk.

**Closes when:** the check reads the categoriser's verdict, or this is kept as the conservative call.

---

## R-2434. The read only answers store reads leave a wal and shm file beside the store

**Found:** at the review of #1280, U1036, 2026-12-01.

**The mechanism.** `swipe.status._read_only` opens the store with `mode=ro`; the store is in WAL mode, so SQLite makes `answers.db-shm` and `answers.db-wal` beside it. `crate swipe serve --installed` says it writes nothing, and `crate status`'s swipe read (U1009) has the same shape.

**Measured cost.** Driven: two sidecar files, no data written. No user cost found.

**Closes when:** the reads use a form that makes no sidecar, or the wording says what is made.

---

## R-2435. A Trash that passes the swipe check and refuses the move leaves the row out, and the installed row clean

**Found:** at the review of #1280, U1036, 2026-12-01.

**The mechanism.** `trash.reachable` handles a link to nothing at the Trash folder itself but walks past one higher up (`_nearest_existing` follows the link to a writable folder), and a Trash sealed between the write handle's check and the move is not asked again. Either way the row leaves, the move refuses, the file stays (as before U1036, named in the report), the run is kept `applied`, and `--installed` reads no Trash refusal, since it reads only kept refusals.

**Measured cost.** Both planted by hand at the round two review; no producer on a Mac driven.

**Closes when:** `reachable` refuses a dangling link on any component, and a refusal at the move is kept where `--installed` reads it.

---

## R-2436. After a stopped pass, a Trash wait tells History nothing was removed beside a dislike whose row already left

**Found:** at the review of #1280, U1036, 2026-12-01.

**The mechanism.** A run kept `partly applied` is followed by a run the Trash check refuses; History's words for each waiting answer become the Trash wait's "so nothing was removed", true of that run but not of the row the stopped pass already took out.

**Measured cost.** Driven with the suite's planted stop at the round two review: a false sentence on the phone, nothing lost, the file still in place for the next run.

**Closes when:** the Trash wait's words say what that run did rather than what the library holds, or the partly applied words are kept while rows wait to finish.

---

## R-2437. Any applied service run lifts the installed Trash warning, a favourites only one included

**Found:** at the review of #1280, U1036, 2026-12-01.

**The mechanism.** `swipe.status.trash_refusal` reads a Trash refusal as past once any later service run is kept `applied`; a run that only placed favourites never asked the Trash.

**Measured cost.** Driven at the round two review: the row turns to info ("a run has applied since; the next removal asks the Trash again"), which is true, while the service still cannot write the Trash; the fix pointer is gone until the next removal refuses.

**Closes when:** the service keeps whether a run asked the Trash, and only such a run lifts the warning.

---

## R-2438. Three U1036 guards no test kills, the write handle's check for a finishing row, one probe per Trash and the unreadable row's warning

**Found:** at the review of #1280, U1036, 2026-12-01.

**The mechanism.** The round two review's mutants survived the suite: the write handle's check built from the offered rows only (the finishing test stops before the gate, so only the copy's check is pinned), skipping every Trash after the first (no test has leaving rows on two Trashes), and `--installed`'s "could not be read" row without its warn status.

**Measured cost.** None today; each was driven to the right answer on the head. A regression in any would ship green.

**Closes when:** a test drives each: a finishing row with the Trash sealed between the copy's check and the write, two Trashes with the second sealed, and a store at an unknown schema read by `--installed`.

---

## R-2439. U1038's empty title fallback in unlist._identity kills no test

**Found:** at the review of #1285, U1038, 2026-12-01.

**The mechanism.** `bare(one.title).strip() or one.title` keeps the recorded title when the head strip leaves nothing; dropping `or one.title` passes every test.

**Measured cost.** None a person pays: an empty title matches nothing, as the recorded head alone would not either. Maintainer facing.

**Closes when:** a test pins a title that is all head. Ledger only.

---

## R-2440. swipe unlist trusts a landing's recorded provider id over a title match, and the head strip can take a trailing key and tempo off a real title

**Found:** at the review of #1285, U1038, 2026-12-01.

**The mechanism.** `unlist._identity` takes the provider id `account_mirror.landed_tracks` gives a content row and matches by it alone, so a row whose id a landing recorded for another track would take that track off; records that disagree already drop the id. Its title fallback reads the head off with `naming.strip_heads`, which also takes a trailing `- 1A - 100` off a title such as `Intro - 1A - 100`, so that version could match the same artist's `Intro`.

**Measured cost.** Not driven: the first needs a content id reused or a landing rolled back while its record stands (pyrekordbox ids are random 28 bit), the second a real title ending in a key and tempo that reaches the title fallback. Both were driven only through `versions` with hand made inputs.

**Closes when:** the landed id is checked against the version's title or ISRC before it is trusted, and only a leading head is read off. Ledger only.

---

## R-2441. swipe unlist settles past a synced playlist the account listing leaves out without opening its id, so a live playlist omitted from a listing keeps the disliked track for good

**Found:** at the review of #1285, U1038, 2026-12-01.

**The mechanism.** U1038 made an `unlisted` read block no settle, as the card asked, so retired playlists stop holding every dislike. `unlist._read` does not open an unlisted id, where `sync removed`'s `read_one` does. The reviewer drove a synced playlist the listing omitted while its id still opened and held the version: the plan took nothing off, settled the version, and a rerun had nothing queued.

**Measured cost.** The track stays on that playlist for good, and the gate screen says no synced playlist lists it. Reachability is unmeasured: the producer is an account listing that leaves out a live playlist (the listing has no total, R-385), and no input producing one was driven.

**Closes when:** an unlisted id is opened as `sync removed` opens it, blocking the settle unless it answers not found or is retired. Ledger only.

---

## R-2442. The Tailscale command line setting rests on Tailscale's documentation, not on a run of the Mac app's binary

**Found:** at the review of #1295, U1039, 2026-12-02.

**The mechanism.** `swipe_login.tailscale_status` runs the found `tailscale` with `TAILSCALE_BE_CLI=1`, the setting Tailscale's CLI page documents for forcing the Mac app's binary to act as its command line tool when a script would otherwise open the app. The suite proves the setting reaches the binary through a fake `Tailscale`; no run of the real binary from a process with no terminal was possible in the cloud container. Without a terminal the binary may also read its input; the seam leaves input as the caller gave it, since the suite could not tell a closed input from pytest's own.

**Measured cost.** Not driven. If the setting is not honoured by the installed Tailscale version, the swipe menu keeps reading a timeout and Tailscale's window keeps appearing, as before this unit.

**Closes when:** U969 (#1088) opens the menu bar app's menu several times with Tailscale's window watched and the swipe menu names the address. Ledger only.

---

## R-2443. The delete review gate's sizes round across a unit and are display text in the JSON

**Found:** at the review of #1286, U1035, 2026-12-02.

**The mechanism.** `deletion.cli._size` picks the unit before rounding, so 999,950 to 999,999 bytes read `1000.0 KB` and 999,950,000 reads `1000.0 MB`; and `shown.files[].size` is that display string where `data.items[].size` in the same envelope is an integer of bytes.

**Measured cost.** Cosmetic, read at both review rounds; nothing is offered or trashed differently.

**Closes when:** a size rounds before it picks its unit, and the gate's JSON carries the bytes beside the readable size.

---

## R-2444. A track's tag text prints raw on the delete review gate, terminal control bytes and all

**Found:** at the review of #1286, U1035, 2026-12-02.

**The mechanism.** U1035 puts each offered file's artist and title on `delete.review.confirm`'s screen. `cli.render._item_value` quotes a value only for a comma, equals sign or line break, so an escape byte in a tag reaches the terminal as written, and a crafted title such as `Evil\x1b[1A\x1b[2KGone` could erase a neighbouring line of the screen a person reads before trashing files.

**Measured cost.** Driven at the round one review with the title written to the row by SQL: the sequence printed raw. Whether rekordbox keeps an escape byte from a file's tag is unmeasured, and no file is trashed that the gate did not offer.

**Closes when:** the gate screen renderer prints control characters in a carried value escaped, with a test driving an escape byte through it.

---

## R-2445. An undo neither of the phone's stores can save is sent to the Mac if Sift is left before it saves

**Found:** at the review of #1304, U1042, 2026-12-02.

**The mechanism.** With both of the phone's stores refusing writes, an undo, Remove or replaced answer is held in memory only. The deck stops, and its line says that leaving Sift before it saves sends the answer taken back. If the person leaves anyway, the next start reads the answer from the stores, which never learnt of the undo, and sends it after the hold. A Delete taken back can then reach the Mac and `crate swipe apply`.

**Measured cost.** Driven by review round two on a stub that refuses every outbox write (`lsall,dbwrite`); whether both stores refuse together on a real iPhone is not measured. The person is told before it can happen.

**Closes when:** an undo is refused outright while neither store can save it, leaving the answer as it was, or Phillip judges the warning enough. Ledger only.

---

## R-2446. The phone's list of gone answer ids is kept to the last two thousand

**Found:** at the review of #1304, U1042, 2026-12-02.

**The mechanism.** `outbox.js` keeps the ids of answers taken off the phone (read back, undone, removed, replaced) in both stores, so a store that lagged behind cannot bring one back at the next start. The list keeps the last `GONE_MAX`, 2000. If one store's writes keep failing while its reads still work, for more than two thousand removals in a row, an undone id falls off the list and that store's stale copy could bring the answer back.

**Measured cost.** Not driven. It needs a store that reads but never writes for a whole flight's worth of answers, while the other store holds; the deck counts the failing store's lag nowhere, since one store saving is enough.

**Closes when:** the gone list is pruned by what both stores have committed rather than by count, or a store that keeps failing its writes is said on the phone. Ledger only.

---

## R-2447. Sift's unsaved warning counts a removal as an answer

**Found:** at the build of #1304, U1042, 2026-12-02.

**The mechanism.** The deck's stop line, `Answers cannot be saved on this phone: N answers unsaved.`, counts an undo, Remove or replacement that neither store took as one unsaved answer, since a start would bring that answer back. The words say answer for both; the conservative call was one line and one count rather than a second sentence for removals.

**Measured cost.** Words only: the count is right, and the deck stops either way.

**Closes when:** the line names removals apart, if Phillip finds the single count unclear. Ledger only.

---

## R-2448. Dismiss is offered only on an older gate that offers abort, so the landing without vocals and both pairing gates can only be opened

**Found:** at the build of #1303, U1041, 2026-12-02.

**The mechanism.** The Older submenu's Dismiss answers `abort` (`MenuSummary.dismissOption`), and three declared gates offer none: `sync.land.without-vocals` (`go`, `stop`) and `sync.pair.account` and `sync.pair.rekordbox` (`apply`, `skip`). Answering `stop` or `skip` was not taken as the same abandonment, since `skip` on a pairing gate lets the run go on to its other side. So such a gate gets Open... only, and stays in Older until it is answered in the gate window or retired by `crate run retire`.

**Measured cost.** An older gate of those three cannot be cleared from the menu in one step; it stays counted in `Older (N)`. Nothing is written or lost. Not driven on a real record.

**Closes when:** each gate's declaration names its own no answer and Dismiss sends that one, or Phillip decides these three keep Open only. Ledger only.

---

## R-2449. The menu bar app still has three places where its words are not yet plain: the swipe service's problems, a night pass cause, and Review swipes

**Found:** at the review of #1303, U1041, 2026-12-02.

**The mechanism.** The Phones submenu still renders U1011's swipe menu: a problem reading the service names its verb (`crate swipe serve --installed could not be read`), and it nests a `Phones` submenu inside the `Phones:` line. A stopped night pass shows its cause only when the cause parsed from the night record's `line` reads as plain words (`MenuSummary.plainNight`); the glance carries no `reason` code, so a cause that names a command, a flag or a value is left to the window and the menu says only that the pass stopped. `Review N swipes...` opens the window's Phones and swipes section, which shows what waits and why but holds no apply action of its own; applying stays at the swipe apply gate or the phone.

**Measured cost.** Words only: a problem line in a submenu names a verb, and a night stop's cause can be one click further. Nothing false is said. The night parse was driven on 17 real lines by the review.

**Closes when:** the glance's `night` carries the stop's reason code and the app words each one from a table, as gates are, and the swipe menu's lines are given plain words. Ledger only.

---

## R-2450. Four branches holding U1041's Swift mutations are left on origin, because the cloud proxy refuses a branch delete

**Found:** at the mutation table of #1303, U1041, 2026-12-02.

**The mechanism.** A Swift guard's mutation is measured by a pushed commit and its App run (the cloud-unit skill, step 7). U1041 pushed its four as `cloud/1303-mut-s1` to `s4` so the unit branch never carried one. Deleting them was refused by the session's proxy both ways: `git push --delete` with HTTP 403, and `DELETE git/refs/heads/...` with "Write access to this GitHub API path is not permitted through this proxy".

**Measured cost.** Four stale branches, each one commit off `cloud/1303-...` at `7fed95a`, each marked never to merge. Nothing reads them.

**Closes when:** they are deleted from a session or a person that may delete a branch, and the skill says to measure a Swift row on a branch the unit's own merge removes, or that this proxy cannot delete one. Ledger only.

---

## R-2451. One run of the swipe app's browser suite failed one scenario the review did not capture

**Found:** at the review of #1305, U1043, 2026-12-02.

**The mechanism.** The review ran `node tests/browser/swipe_app.cjs --all` four times on the branch: 77 passed and 1 failed once, then 78 passed three times. The failing scenario's name was not captured, so it is not tied to U1043, whose change is a stylesheet and a scenario that only reads computed styles. The build's own run was 78 passed, 0 failed.

**Measured cost.** One failure in four runs on a loaded container; the suite is run by hand, never in CI.

**Closes when:** a run that fails names its scenario and the timing it lost is fixed, or forty runs pass in a row. Ledger only.

---

## R-2452. The swipe app's top bar may still read soft if Safari's own top blur reaches past U1020's floor

**Found:** at the review of #1305, U1043, 2026-12-02.

**The mechanism.** On `main` before U1043 the glow, `#app::before`, was already at `z-index: -1` inside `#app`, which isolates its stacking, so in Chromium the top bar already painted above it. U1043 gives the bar its own layer and removes the glow's `filter: blur(30px)`, the one change that alters rendering, on the reading that WebKit rasterizes a blurred layer at low resolution and composites the bar through it. Neither cause can be driven on Linux. If the bar still reads soft on Phillip's iPhone, a cause U1043 does not touch fits his report as well: Safari's own soft blur under its status area reaching further down than U1020's 62px floor, which would also explain sharp status icons over soft controls.

**Measured cost.** None measured here; Chromium renders the bar sharp on `main` and on the branch.

**Closes when:** Phillip reads the bar sharp in a Safari tab and the Home Screen app, or, if it is still soft, the next card measures how far Safari's top blur reaches and moves the floor. Ledger only.

---

## R-2453. Rows whose file will not cut take the night's clip cap again every night

**Found:** at the review of #1301, U1040, 2026-12-02.

**The mechanism.** A row whose file ffmpeg cannot decode leaves no index entry, so `clips_cli._uncut` offers it again each night, and `cut_for` takes the first `swipe.night_clips` uncut rows in identifier order. Undecodable rows at the head of the library are retried every firing and take cap slots before rows that would cut.

**Measured cost.** Driven at the round one review with `swipe.night_clips = 2` and two undecodable rows first: three nights cut nothing and the index stayed empty. At the default 500 it needs 500 such rows at the head; how many rows fail in the library of record is unmeasured.

**Closes when:** a failed cut is remembered by the file's fingerprint and passed over until the file changes, or failed rows go to the back of the night's order, with a test of a cap filled by failing rows.

---

## R-2454. A landing interrupted during its phone clip cut prints no report of what it landed

**Found:** at the review of #1301, U1040, 2026-12-02.

**The mechanism.** `intake.land_cli._land_native` cuts the added rows' clips after the landing has written and filed, before it answers with its envelope. An interrupt during the cut (a keyboard interrupt, a signal) ends the verb with the rows landed and staging empty, but the landing's report and its warnings are never printed.

**Measured cost.** Driven at the round two review with a keyboard interrupt in the cut: both rows landed, a rerun answered `no_op` with no items, and the first run's report was lost. The window existed before U1040 and the cut widens it by the cut's length, a second or so a track. What a `sync land --pass-run` continuation reads after it is unmeasured.

**Closes when:** the landing's report is printed or recorded before the cut, or an interrupt in the cut still answers with it, with a test.

---

## R-2455. A night firing refused before its pass cuts no phone clips, so the fill stalls while a pass waits

**Found:** at the review of #1301, U1040, 2026-12-02.

**The mechanism.** `sync_night` cuts clips only after a pass it ran; a firing refused before the pass, as every firing is while staging holds a pass waiting at its landing gate, cuts nothing and its line says nothing of clips.

**Measured cost.** Driven at the round one review with one file in staging: the line read the refusal and no cache was made. The choice keeps a refused firing to its refusal; cutover's record shows nights refused this way, during which the library does not fill.

**Closes when:** a firing refused for staging held still cuts clips under the cache lock, or the refusal's line says the fill waits, with a test.

---

## R-2456. The floating glass scenario reads neither the short phone's control size nor the dark glass edge

**Found:** at the review of #1310, U1044, 2026-12-02.

**The mechanism.** `floating_glass` in `tests/browser/swipe_app.cjs` runs at 390 by 844 only, so the `max-height: 640px` rule that keeps the mark, pause and history at 40 px is never read; cutting them to 36 px survives. It reads the glass edge's style, never its colour, so dropping the dark `--glass-edge` (dark mode then takes the light, white at 0.7) survives too.

**Measured cost.** None on the branch: the reviewer measured 40 by 40 at 375 by 553, and the dark edge is declared. Two guards that kill nothing.

**Closes when:** the scenario adds a short phone case reading the controls' size and reads the edge colour in dark. Ledger only.

---

## R-2457. Whether WebKit masks the top veil's backdrop blur, and whether Safari tints its bar from it, is unmeasured

**Found:** at the review of #1310, U1044, 2026-12-02.

**The mechanism.** U1044's veil, `.topbar::before` and `.sheet::before` in `src/cratekit/swipe/web/app.css`, is an absolute element reaching the screen's top edge with a backdrop blur faded by `mask-image`. Chromium draws it as meant. Two WebKit behaviours cannot be driven on Linux: whether iPhone Safari applies the mask to the backdrop blur (if not, the blur ends in a hard edge at the controls' foot), and whether a Safari tab tints its own top bar from an absolute element at the top edge, which U1020 saw only for a fixed one. The same class as R-2452.

**Measured cost.** Not driven; only Phillip's iPhone shows it.

**Closes when:** Phillip reads the top of Sift in a Safari tab and the Home Screen app and the blur fades softly with no tinted band. Ledger only.

---

## R-2458. The tracks a full pack lets go to make room are named only on a later deal, so a reload before it leaves them held fourteen days

**Found:** at the review of #1311, U1045, 2026-12-02.

**The mechanism.** `Pack.makeRoom` (`swipe/web/pack.js`) lets go the oldest
unanswered tracks outside the chosen source after a deal's clips load, and
adds them to `released`, which only the next deal sends. The last room a top
up or a Fill now makes waits in the page's memory until the deck asks again;
an app iOS kills, or a reload, loses the list, and the Mac holds those rows
for `swipe.unanswered_days`. On `main` before U1045 the first deal after a
switch named them, so the window is now longer.

**Measured cost.** Driven in the review (`r_lost_release`): two rows let go
and never named. Those tracks are not dealt to that phone for fourteen days;
nothing is lost.

**Closes when:** the list is kept in the pack's database, or makeRoom runs
before the deal that names it. Ledger only.

---

## R-2459. Offline, a playlist whose tracks on the phone are all swiped shows the Mac did not answer rather than an empty deck

**Found:** at the review of #1311, U1045, 2026-12-02.

**The mechanism.** The brief asked that a playlist with none of its tracks on
the phone show an empty deck offline. The branch instead disables such a
playlist in the source sheet while the Mac is out of reach, the conservative
call, so it cannot be chosen. A playlist chosen with some tracks on the phone
and swiped to its end offline asks the Mac, fails, and shows "Loading the next
tracks" with "The Mac did not answer", as Whole library does on `main` when
its pack runs out offline.

**Measured cost.** Driven in the review (`r_offline_runout`): the deck says
the Mac did not answer, and another playlist can be chosen from the sheet.

**Closes when:** the deck says offline that this source has no more tracks on
the phone and offers the source sheet. Ledger only.

---

## R-2460. An order chosen online first deals the tracks the pack already holds, in that order, before the library's own newest or oldest

**Found:** at the review of #1312, U1046, 2026-12-02.

**The mechanism.** Choosing Newest added or Oldest added calls `queue.reset`, which takes the deck from the pack at once, sorted by `added`, and the pack asks the Mac for a deal in the new order only once it is short of its size. So a full pack of shuffled tracks plays first, in date order among themselves, and the deals in the new order come after it. A pack held from before this unit carries no `added` on its rows, so those tracks sort as having no day, last, until they are answered and dealt again.

**Measured cost.** Driven by the review on a scratch copy of the browser suite: a pack of 12 filled under Shuffle from 60 tracks, Newest chosen online; the first 12 cards were the pack's own, newest first, then the library's newest. Nothing false is said, and offline this is what the card asks. The order is right within what the phone holds, not across the library, until the pack turns over.

**Closes when:** a change of order made where the Mac answers awaits one deal in the new order before the deck is taken again. Ledger only: no data lost, nothing false said, no workflow blocked.

---

## R-2461. A deal by date added orders the lapsed waits by day too, a call the card left open

**Found:** at the build of #1312, U1046, 2026-12-02.

**The mechanism.** The card keeps never judged rows first and lapsed waits after. It does not say how the lapsed group is ordered under Newest or Oldest. `deck.order` sorts both groups by the day added, so under a date order a lapsed row no longer comes in the order its wait lapsed. The shuffle keeps the longest lapsed first, unchanged.

**Measured cost.** None driven. It is the conservative reading of "sort by date added", and the phone sorts what it holds by day anyway, so the two halves agree.

**Closes when:** Phillip confirms it, or asks for the lapsed group to keep its lapse order. Ledger only.

---

## R-2462. Sift's Stats count only what this phone gave since its storage was last cleared

**Found:** at the build of #1315, U1048, 2026-12-02.

**The mechanism.** The swipes, days and answers on the Stats sheet are a tally in the phone's local storage (`swipe.tally`, `src/cratekit/swipe/web/stats.js`), written as answers are given and taken back. Answers given on another phone, before this card landed, or before the browser cleared the app's storage are not in it; the sheet says since when it counts. A count from the Mac's own record (`crate swipe verdicts`) would need a new route.

**Measured cost.** None false: the sheet names its start date. A DJ with two phones sees each phone's own share.

**Closes when:** a route gives the Mac's counts by day and kind and Stats shows them beside the phone's, or Phillip says the phone's own counts are enough. Ledger only.

---

## R-2463. Four of the Stats sheet's guards kill no test, and the refused Remove path is not driven

**Found:** at the review of #1315, U1048, 2026-12-02.

**The mechanism.** In `src/cratekit/swipe/web/app.js` and `stats.js`, round two's reviewer reverted each guard against `stats_page`, `stats_tally`, `phone_approval`, `status_notice` and `mac_status`: `give()` taking a replaced unsent answer off the tally, the Stats dot following a refused Approve with none of this phone's answers waiting, `loadStats` reading the status afresh before the Mac card, and the summary counting a track's newest answer of a kind each survive. History's Remove of a refused answer taking it off the tally is not driven by any scenario either. The reviewer drove each by hand and each does what it says.

**Measured cost.** None on the branch; a later change that breaks one would pass the suite, and Stats would then count a replaced answer, miss a wait's dot, show two times for one apply, or count an older answer.

**Closes when:** `stats_page` or a new scenario drives replace then undo, a refusal with none of this phone's answers waiting, the clock moving before Stats opens, two sent answers of one kind, and a refused Remove. Ledger only.

---

## R-2464. A pack at the margin makes room for a source only until it holds the size, or 100 for As many as fit

**Found:** at the review of #1313, U1047, 2026-12-02.

**The mechanism.** Round one found a pack at the margin dealt nothing for another source. The fix lets a deal at the margin make room, as a full pack does (U1045), while the chosen source holds fewer than the size, or 100 for As many as fit, which has no size of its own. A conservative bound so the pack does not churn its whole content for a source.

**Measured cost.** A playlist chosen on a pack filled to the margin by As many as fit holds up to 100 of its tracks, not as many as the room would hold were the rest let go. Driven by `margin_makes_room`.

**Closes when:** a later card asks for a larger bound. Ledger only.

---

## R-2465. Four U1047 guards kill no scenario, among them the margin's measured track size and its stop when nothing fits

**Found:** at the review of #1313, U1047, 2026-12-02.

**The mechanism.** `fits()` divides the room by the average size of the tracks held, falling back to 450 KB; the margin scenarios use 450 KB clips, so the constant and the measure read alike. The version 3 upgrade writes each row's `answer` as a string and `seq` as a number so the order index holds it; every writer of versions 1 and 2 already did, and the review checked both producers and found no row the repair changes.

A deal bound by the room asks for no more than fits (`roomBound`); since the round one fix stores no more than fits beside what was let go, asking for six only fetches clips it then lets go, so no scenario tells the two apart.

A deal at the margin that loaded tracks, stored none and made no room ends its run (`!fitting && loaded.length`); with it removed the review drove 65 deals in about 3 seconds against clips that fail, but no scenario in the suite reaches it.

**Measured cost.** Maintainer facing: four guards the author could not kill. Nothing a person pays.

**Closes when:** a scenario with clips of another size, or a row with no key, is added. Ledger only.

---

## R-2466. As many as fit holds 1000 in all on a browser that gives no storage estimate

**Found:** at the build of #1313, U1047, 2026-12-02.

**The mechanism.** With no `navigator.storage.estimate`, `fits()` has no margin to read, so As many as fit holds `FIT_FALLBACK`, 1000, the old largest size, across every source. The ready line then names no space. iOS 17 and later give an estimate, so the card's phone never takes this path.

**Measured cost.** Fewer tracks than the phone could keep on such a browser; nothing lost. Driven by `no_estimate_fit` with the estimate removed.

**Closes when:** never needed on a current iPhone. Ledger only.

---

## R-2467. The storage margin binds every pack size, not only As many as fit

**Found:** at the build of #1313, U1047, 2026-12-02.

**The mechanism.** The brief names the margin (the greater of 500 MB and a tenth of the browser's quota) for As many as fit. `pack.js` `fits()` reads it before every deal whatever the size, so a fixed 2000 or 5000 on a phone with little free space stops at the margin with `The pack stops here to leave room for your answers.` A conservative call, so the outbox (U1042) always keeps room.

**Measured cost.** None to answers; a phone short of space holds fewer than the size chosen and says why. Driven by `margin_binds_every_size`.

**Closes when:** Phillip confirms the margin for every size, or asks that a fixed size ignore it. Ledger only.

---

## R-2468. A top up and a playlist count still read every row of the pack

**Found:** at the review of #1313, U1047, 2026-12-02.

**The mechanism.** U1047's order index makes a take walk only the rows it returns and a Whole library count read none. `short()`, `dealOnce` and `makeRoom` still read every row with `getAll` on each deal, and a playlist count walks every unanswered row on the index.

**Measured cost.** Measured by the review in the container's Chromium at 5000 rows: a take 3 to 5 ms, a Whole library count under 1 ms, a playlist count 162 to 177 ms, `short()` 122 to 186 ms per deal. Not measured on an iPhone; a fill of 5000 against the fake ran in under a minute.

**Closes when:** a deal and a playlist count are measured slow on the phone, then the rows store gains a source index. Ledger only.

---

## R-2469. crate swipe clips status --recut is accepted, cuts nothing and says nothing of the flag

**Found:** at the review of #1316, U1049, 2026-12-02.

**The mechanism.** `clips_cli.build` takes `--recut` beside any scope, and
`status` returns before any cut, so `crate swipe clips status --recut` exits 0
with the counts and no word that the flag was ignored. `--prune` beside
`status` behaves the same way by design.

**Measured cost.** Driven in the review: exit 0, `held_short` 2, nothing recut,
no warning. A person reads `held_short` and can run `--all --recut`; nothing
is lost.

**Closes when:** `status --recut` is refused or warns. Ledger only.

---

## R-2470. A save whose read back is denied warns with no Security status, and the read's status guard kills no test

**Found:** at the review of #1322, U1052, 2026-12-02.

**The mechanism.** `secrets._mac_save` reads the item back after an update or add. A read back refused with an unknown status now carries `status`, so the warning names it, but the Deny branch of `_mac_read` (-128) raises with no status, and no test fails when the read's `status=status` is removed.

**Measured cost.** Driven in review with a scratch test: a read back of -25293 warns `CredentialBackendUnavailable with Security status -25293`; one of -128 warns the class alone. Whether an attended save can pass the update and then be denied on the read is unmeasured. Wording of one warning; no data is lost.

**Closes when:** the Deny branch carries its status and a test pins the read's status in the warning. Ledger only.

---

## R-2471. The double of keyring's bindings models every Security constant as a string, so a literal where api.k_ belongs passes

**Found:** at the review of #1322, U1052, 2026-12-02.

**The mechanism.** In `tests/test_keychain_approval.py` the double's `k_` returns the constant's name and its `create_query` makes that a `("CFString", name)`, the same as a literal string. Replacing `api.k_("kSecUseAuthenticationUIFail")` with the bare string in `MacSecurity._query` passes all 39 tests. On the Mac it would send a CFString instead of the constant, so an unattended read could prompt. On the base before U1052 as well.

**Measured cost.** Driven in review as a mutation that survives. No code produces the literal; the cost is a guard the cloud suite cannot see.

**Closes when:** the double's `k_` returns a distinct constant object the query keeps apart from a CFString. Ledger only.

---

## R-2472. A clip ffmpeg cannot decode is reported with ffmpeg's message cut mid word, so the reason reads "cessing input"

**Found:** at attended sitting 115, 2026-12-02, A250 (#1240), `crate swipe clips --all`.

**The mechanism.** `cratekit.analysis.decode` raises `DecodeFailed` with the last 400 characters of what ffmpeg wrote (`said[-400:]`). ffmpeg's FLAC decoder ends with two long thread lines, so the 400 characters start inside the line that names the error, and the reason shown begins mid word: "ffmpeg could not decode the file: cessing input", the tail of "Invalid data found when processing input", followed by the raw thread lines.

**Measured cost.** Sitting 115's `crate swipe clips --all` (run `2026-12-02T00:46:04Z-fb8b5867bbd3c534`) left 3 of 11009 rows uncut, each a FLAC, and printed this reason for each in the run's output and its failing checks. A reader learns the file would not decode but not why without the raw lines; the three files were not opened further.

**Closes when:** the decode failure names ffmpeg's error line whole (for example the last line that names an error rather than a fixed character count), read on a file ffmpeg refuses. Ledger only: the outcome is right, only its wording is cut.

---

## R-2473. The phone's offline pack controls sit under History, where a person looking for them does not find them

**Found:** at attended sitting 115, 2026-12-02, A250 (#1240).

**The mechanism.** In CK Sift, the Home Screen app, the controls that fill the offline pack (Tracks to carry offline 100, 300, 600 or 1000, Fill now, and the Ready offline count) are on the History screen, behind the clock icon. History is otherwise the list of answers already given, so nothing on the deck points to the pack.

**Measured cost.** Phillip could not find the pack option at the sitting; the session found it under History through iPhone Mirroring. His word: "history seems like an odd place for it, but that's fine for now". No card tonight, at his word.

**Closes when:** the pack controls move to a place of their own, or the deck links to them, read on the phone. Ledger only, by Phillip's word that it is fine for now.

---

## R-2474. remove_from_collection deletes a membership already marked removed, which rekordbox's own Remove from Collection leaves in place

**Found:** at attended sitting 115, 2026-12-02, A252 (#1275).

**The mechanism.** `rb_removal.remove_from_collection` deletes every `djmdSongPlaylist` row naming the removed content ID, marked `rb_local_deleted` or not. A252 measured rekordbox 7.2.20's Remove from Collection on a throwaway that held four live memberships and one already marked removed (TrackNo 0, in INBOX / Analyze, marked by an earlier visit): rekordbox deleted the four and left the marked one unchanged in every column, naming no content row afterwards.

**Measured cost.** One extra delete of a row that names nothing afterwards either way. Nothing differs in rekordbox's view, and the read back passes; it is a difference from rekordbox's shape, not a fault a person sees.

**Closes when:** the removal leaves a marked membership in place as rekordbox does, or the solutions entry `rekordbox-remove-from-collection-deletes-my-tag-links-outright.md` says why this product keeps deleting it. Ledger only: harmless either way.

---

## R-2475. The menu bar's swipe line counts only the answers an applier settles, while crate swipe verdicts lists every waiting answer, and neither says which it counts

**Found:** at attended sitting 115, 2026-12-01, U969's read back of the installed app (#1088).

**The mechanism.** The menu shows the glance's `swipe.waiting`, read by `cratekit.swipe.status.read`, which counts only the answers an applier settles (a dislike, a favourite, a vocals answer, a genre) and leaves out a like, a skip and an energy answer. `crate swipe verdicts --state waiting` lists every answer in the waiting state. Both are right by their own rule, and neither line names its rule, so a reader comparing them sees a gap with no reason.

**Measured cost.** At 21:40Z the menu read 48 waiting and the verdicts listing 123. Read again by kind at 01:45Z on 2026-12-02: the listing held 203 waiting (64 skip, 42 vocals, 38 genre, 28 like, 23 energy, 7 dislike, 1 favourite) and the glance 88, exactly the vocals, genre, dislike and favourite rows. No count is wrong; the cost is a reader's confusion.

**Closes when:** the menu line, or the verdicts listing, says which answers it counts (for example "88 to apply" beside "203 waiting"). Ledger only.

---

## R-2476. The menu bar app has no settings window, so its crate path is set only by defaults write though the app's own line sends a person to the settings

**Found:** at attended sitting 115, 2026-12-01, U969's read back of the installed app (#1088).

**The mechanism.** The app reads the path to `crate` from one defaults key, `cratePath` (`CrateSettings.cratePath` in `app/Sources/CrateEngine/CrateSetup.swift`), and declares no settings scene, so nothing in the app writes that key. When it is unset the menu reads "Set the path to crate in the settings", a window that does not exist. The sitting set the path, and moved it to the development checkout's `crate` once U1039 landed, with `defaults write` from a terminal.

**Measured cost.** Driven at the sitting: the unset and the wrong path states each read right in the menu, and the only way to answer them was a terminal command. A person without one cannot point the app at `crate` at all.

**Closes when:** the app offers a settings window, or a menu item, that sets and checks the crate path, and the unset line names what it opens. Ledger only: a setup step a terminal still answers, below the board bar.

---

## R-2477. The menu bar app's status item sits behind the camera notch when the menu bar is full, so it cannot be seen or clicked

**Found:** at attended sitting 115, 2026-12-02, U969's read back of the installed app after U1039 (#1088).

**The mechanism.** macOS places a new status item to the left of those already there. With many status items on a laptop whose display has a camera notch, the app's item was placed at x 814 of 1512 across the menu bar, under the notch, where macOS draws nothing and takes no click. This is how macOS places status items, not something the app chooses.

**Measured cost.** Phillip saw no menu bar icon after the app was reopened; the session read its position, x 814 of 1512. The app's every line is reachable only once other status items are hidden or quit.

**Closes when:** the app's documentation names the notch and the remedy (fewer status items, or a menu bar manager), or the app offers another way in, such as a window opened from the Dock or a shortcut. Ledger only: a placement fact of macOS with a known remedy.

---

## R-2478. A recording tombstoned with its head before U1050 and again after holds two records, and lifting it takes two revokes

**Found:** at the review of #1320, U1050, 2026-12-02.

**The mechanism.** A record written with its head before U1050 keeps its own
identifier, folded on read; a deletion of the same recording after U1050
writes a second record under the headless identity. The consult names the
newer record, and revoking it leaves the older one suppressing the listing.

**Measured cost.** Driven by the round one review: after revoking the named
record, the listing was still suppressed, reported under the older record's
identifier. A second `tombstone list --revoke` lifts it; nothing false is
reported. The sitting 115 metronome is this shape if it is removed again.

**Closes when:** a revoke lifts every record the fold maps to the same
headless identity, or the old records are rewritten. Ledger only.

---

## R-2479. The head fold reads only a leading spaced head, so an old tombstone with a head at its end or written without spaces still suppresses nothing

**Found:** at the review of #1320, U1050, 2026-12-02.

**The mechanism.** U1050's recorder and its fold of records written before it
read only the leading head (`naming.split_head` under the library's
template), the one the landing writes. A record whose title carried a head at
its end (`Strobe - 08A - 128`), or a head without spaces (`08A-128-Strobe`)
followed by a composed version, is not folded, so its listing is not
suppressed.

**Measured cost.** Driven by the round one review on store records of both
shapes: the listing `Strobe (Extended Mix)` was not suppressed. No producer of
either shape in a rekordbox Title was measured; the landing writes the leading
spaced form. Reading heads at both ends instead cut a title that only ends
like a head (`Area 51 - 9B - 140`) and withheld another recording, which is why
the round one fix read the leading head only.

**Closes when:** a live library row of either shape is measured, and the fold
reads it without cutting a title that is not a head. Ledger only.

---

## R-2480. The tombstone identity stamp does not measure the configured lossy marker, so a marker edited between runs hides a deletion from a resumed run

**Found:** at the review of #1320, U1050, 2026-12-02.

**The mechanism.** From U1050 the recorder reads the head off by the library's
declared template, which includes `naming.lossy_marker`. `identity_scheme`
measures the composition rules on the plain template, so a changed marker
composes a different identity for a marked row under the same stamp, and
`tombstone_predicate` asks by identity rather than by the row.

**Measured cost.** Driven by the round one review: a row recorded under the
marker `[MP3]` is known to the predicate, and under a configuration whose
marker is `[LQ]` the stamp is unchanged and the predicate says not recorded.
`_settle_a_confirmed_absence` would then write a second record and warn that
nothing was moved to the Trash. The producer is a person editing the marker
between a run that trashed and its resume; not driven through a verb.

**Closes when:** the stamp includes the configured template, or the predicate
also asks by the row for a marked title. Ledger only.

---

## R-2481. The label verbs ask the tombstone store without the head fold, so a track removed with its head before U1050 stays on its year playlist

**Found:** at the review of #1320, U1050, 2026-12-02.

**The mechanism.** U1050 folds the `KEY - BPM` head off a tombstone written
before it inside `acquire.match_cli.suppression_view`, the one view every
acquisition pass builds. `label.tombstoned.Tombstoned` and the label sweep's
suppression reader build their own consult from the store's identifiers and
do not fold, so a record written with its head before U1050 answers no label
question. Records written from U1050 on carry the headless title and are
answered there too.

**Measured cost.** Driven by the round one review on a store record
`04A - 122 - Iron Lake`: the acquisition view suppressed `Iron Lake`, and
`Tombstoned` and the sweep reader both answered not removed. Not a regression,
since `main` missed these too. The whole `label playlists` or `label sweep`
verb was not driven over such a record, and whether a label catalogue lists
one of the live library's old removals is unmeasured.

**Closes when:** the label consults ask through the same view as acquisition,
the one shared reader R-1530 asks for, or the old records are rewritten. Ledger
only.

---

## R-2482. The source guards on who passes deletions or unlinks read module and callee, so a second caller inside the writer passes unseen

**Found:** at the review of #1321, U1051, 2026-12-02.

**The mechanism.** `test_only_the_collection_removal_asks_a_commit_to_admit_a_delete`
in `tests/test_sync_removed.py` and U1051's
`test_only_the_collection_removal_asks_a_commit_to_admit_an_unlinking` in
`tests/test_removal_mytag.py` compare the set of `module::callee` pairs that
pass the keyword. `CollectionRemoval.commit` passes it to `commit_guarded` in
`core/rb_writer.py`, so any second function in that module calling
`commit_guarded(..., unlinks=...)` or `deletions=...` adds no new pair.

**Measured cost.** Driven by the review on a copy of the tree: a second such
caller appended to `rb_writer.py` left both guards green. No such caller exists;
the SQL confinement still binds any removal that reaches the database through
`CollectionRemoval`, but a new commit path in the writer would not be named.

**Closes when:** the guards count the callers by enclosing function (or by
call site) rather than by module and callee. Ledger only: a guard that misses a
case no producer exists for, on a maintainer facing surface.

---

## R-2483. A removed track's My Tag links are deleted under their own admission, beside the removal set rather than in it

**Found:** at the build of #1321, U1051, 2026-12-02.

**The mechanism.** The brief asked that `djmdSongMyTag` join
`COLLECTION_REMOVAL_TABLES`. `tests/test_rb_writer_guard.py` pins
`DELETABLE_TABLES` to A185's seven tables and refuses `deletions` naming the
link table, and a cloud session may not edit that file. So the link table is
`REMOVAL_LINK_TABLES` in `src/cratekit/core/rb_tables.py`, admitted by its own
`unlinks` argument to `guard_violations`, which admits a hard delete there and
no soft delete marker, and `REMOVAL_REACH` is the union every reader of "what
a removal deletes" now asks. The behaviour is the brief's; the shape is two
sets where it named one.

**Measured cost.** None to a person. A maintainer reads two sets where one
would do, and a later table measured to leave with its track has to choose
which it joins: one whose marked rows go too belongs in the removal set, one
whose marked rows stay belongs beside it.

**Closes when:** a session that may edit the guard suite decides whether to
fold the link table into `COLLECTION_REMOVAL_TABLES` with its marked row filter,
or keeps the two admissions and says why in the pin's docstring. Ledger only.

---

## R-2484. Sift reads an approval reply without may_remove as never removes, holding back the Approve for any plan that deletes

**Found:** at the review of #1328, U1053, 2026-12-02.

**The mechanism.** `neverRemoves` in `src/cratekit/swipe/web/app.js` treats a plan that deletes as not approvable unless the approval read says `may_remove: true`, so a reply without the field offers no Approve and sends none for such a plan.

**Measured cost.** None reachable: the service always sends the field (U1053) and the phone's shell is served by the same Mac, so an older Mac never answers a newer shell. Driven by the review with a stood in reply; no producer driven.

**Closes when:** a Mac and a shell of different versions can meet, at which point the phone should say the Mac must be updated. Ledger only.

---

## R-2485. An automatic Approve whose reply never settles while Sift stays open is not sent again until the browser fails the request

**Found:** at the review of #1328, U1053, 2026-12-02.

**The mechanism.** While the request is in flight the digest is kept as sent and not refused, so later status reads in the same page send nothing; only when the fetch fails does the attempt count as refused and the next read send it again. A reopen sends it again at once (U1053's fix).

**Measured cost.** Driven by the round two review with an approve route that never answers: one Approve over six status reads, the answers waiting at the gate meanwhile. Whether a real WebKit request to a Mac that vanished without a reset ever fails on its own is unmeasured.

**Closes when:** the Approve request carries a timeout after which the attempt counts as refused. Ledger only.

---

## R-2486. Sift's Approve automatically ships off by default, against the card's on, while CLAUDE.md calls a phone's Approve a person answering the gate

**Found:** at the build of #1328, U1053, 2026-12-02.

**The mechanism.** The card asked for Approve automatically on by default and for CLAUDE.md's standing constraint on a phone's Approve to be rewritten to allow it. The build thread was told not to edit CLAUDE.md and to take the conservative reading of its words, "a person answering the same gate as the phone's id", so `AUTO_DEFAULT` in `src/cratekit/swipe/web/app.js` is `false`: the phone approves with no tap only after the person holding it turns the switch on in Stats, a standing answer given on that phone. A Question for Phillip on #1328 offers on by default with the rule rewritten (recommended) or off.

**Measured cost.** One tap in Stats per phone before answers are approved on their own; until then the counts wait for a tap there, as before U1053. Nothing is written that the person did not allow.

**Closes when:** Phillip answers the card's question; on by default flips the one constant, rewrites CLAUDE.md's constraint and GUIDE's Approve paragraph, and changes `test_the_swipe_screen_holds_no_approval_and_the_cache_moved_for_u1053` and the `auto_approve` scenario's default. Ledger only.

---

## R-2487. Two Sift tabs open at once both send an automatic Approve for one digest, and the applied tab's Stats then says it was not approved

**Found:** at the review of #1328, U1053, 2026-12-02.

**The mechanism.** The last automatic Approve is kept in local storage, but two pages of the app open at once each send their own at the same status read. The Mac applies one and refuses the other with nothing waits, and the shared outcome key, written last by the refused one, makes both tabs' Approvals note read `Not approved: nothing waits to be applied now` beside a status line that says Applied.

**Measured cost.** Driven by the round two review with two pages in one browser context and the Mac's duplicate reply emulated: nothing written twice, one misleading outcome line. The producer is two Safari tabs sharing storage; the Home Screen app has storage of its own.

**Closes when:** the outcome of a duplicate refused because the plan was already applied is not kept over an applied one, or the app holds one tab at a time. Ledger only.

---

## R-2488. The Tailscale order test's casefold assertion can never fail as written

**Found:** at the review of #1332, U1056, 2026-12-02.

**The mechanism.** `test_a_tailscale_on_path_comes_before_the_mac_apps_binary`
asserts `str(on_path).casefold() != str(app).casefold()`, but the two fakes sit
in folders whose names differ (`bin`, `Tailscale.app`), so the assertion holds
whatever the file names are. The folder layout is what keeps them apart; the
assertion only documents it, and removing it changes no test outcome.

**Measured cost.** None to a person: maintainer facing, read by the review
round, not driven further.

**Closes when:** the assertion is dropped, or replaced by a suite guard that
fails on any two fixture paths in one folder that differ only in letter case.
Ledger only.

---

## R-2489. A cloud battery baseline measured while the tree is edited records the edit's own failures as the machine's, so compare excuses them

**Found:** at the reading of U1052's battery record, U1055, #1331, 2026-12-02.

**The mechanism.** `scripts/cloud_battery.py: cmd_baseline` writes every failing id into `.cloud-battery/baseline.txt` whatever `measured_tree` says of the tree. A dirty or moved tree reaches only the run record's `clean_tree` field, which `compare` never reads before it subtracts the baseline's ids. That field is gone by then anyway: the run record is one shared file, which the next `compare` overwrites, and the header of `baseline.txt` carries no clean flag. U1052 (#1322) ran its baseline while its first edits were made. Its `feat(u1052)` commit `d61349a` added `value.encode("utf-8")` to `core/keychain_mac.py`. So `tests/test_reserved_causes.py::test_the_at_risk_population_is_recomputed_from_the_tree_and_pinned` failed in that baseline and was kept as the machine's: 177 excused ids, against 176 in U1050's, U1053's and U1056's (U1051's 177 is the same red, taken into a baseline on a red `main`). The record saw the unclean run record, but checked only that the failure list named none of the touched test files. The pin test is not one of those files, so it was missed. `compare` at `f4f9c3e`, whose tree carries the literal and no pin entry, read 0 newly failing, and the red merged as `6c8c76d`. U1050 found it after merging main again and pinned the entry at `7c600e7`.

**Measured cost.** One red pin on `main` for three hours, from U1052's merge at 15:33 UTC to U1050's at 18:33 UTC. U1050's battery and the Mac's standing battery each read it as a new failure, and U1055 was filed for it. No shipped verb is touched.

**Closes when:** `baseline` refuses to write its ids, or `compare` refuses to read them, when the tree the baseline measured was not clean at one commit, with a test that edits a file during a baseline run and sees the refusal. Ledger only: the cost falls on the merge battery, not on a person using the verbs.

---

## R-2490. An unattended swipe apply settles a marked dislike saying it sits in Disliked, while it writes no Disliked row

**Found:** at sitting 116, U998 (#1162), 2026-12-02.

**The mechanism.** An unattended pass plans no Liked or Disliked write (`plan_apply(mirror=False)`), by design, leaving Disliked to the next pass a person gates. Yet `apply` settles the answer `kept` with `plan.MARKED_WHY`, "marked, so it stays in the collection and sits in Disliked", so `swipe verdicts` and the phone's History say the track is in Disliked when it is not. `marks.marked_before` reads the settled mark, so the next attended apply does add the row.

**Measured cost.** Seen on Stephan Bodzin, Powers of Ten: settled 20:36:25Z by run `2026-12-02T20:36:25Z-f90eec67dbf1143c` as `app`, absent from Disliked (7 rows, all from the morning's attended apply) at 20:48Z. No data is lost; only the reason is wrong until a person's pass runs.

**Closes when:** a mark an unattended pass settled carries its own reason (for example that it joins Disliked at the next attended apply), `marks.marked_before` accepts it, and a test reads both. Ledger only.

---

## R-2491. crate keychain allow run from a coding session's shell is refused with no prompt, so only Terminal can approve an interpreter

**Found:** at sitting 116, A251 (#1249), 2026-12-02.

**The mechanism.** After the provider session was saved by one interpreter, `crate keychain allow` and the attended skill's keychain touch, run from the session's own shell for the night's and the installed interpreters, each returned Security status -25293 and raised no SecurityAgent window. The same `crate keychain allow`, pasted by Phillip into Terminal, raised the prompt, and Always Allow made all three interpreters read five of five.

**Measured cost.** Two hand steps for Phillip at Terminal in one sitting, and an orchestrator that cannot repair a locked out interpreter itself. Why the session's shell cannot raise the prompt (no window server session for its process, or the security session it inherits) was not measured.

**Closes when:** U1054 (#1330) keeps every interpreter's access through a save, so no prompt is needed, or `crate keychain allow` says plainly when it is run where no prompt can be shown. Ledger only.

---

## R-2492. One old gate left waiting keeps the menu bar app's Sync unavailable, whatever run it belongs to

**Found:** at sitting 116, U970 (#1089), 2026-12-02.

**The mechanism.** The menu bar app offers Sync only while no gate waits (`SyncPass.swift`), and it counts every waiting gate in the runs folder, however old and whichever verb opened it. Sitting 116 found seven waiting, the oldest from 2026-10-31 (a backup acknowledgment, an `inbox.analyzed`, three landings and two `delete review` gates), none of them a pass the app could continue, and the menu offered no Sync until each was aborted from a terminal.

**Measured cost.** Seven `run decide ... abort` calls as `session` at Phillip's word before the first app pass could start. A person with only the app has no way to clear them, and the menu does not name which gate holds Sync.

**Closes when:** the app names the gate that holds Sync, or Sync ignores a gate it cannot continue and older than a stated age. Ledger only.

---

## R-2493. The access carrying keychain save is unmeasured on the Mac, and a refused access warns on every save

**Found:** at the build and the review of #1330, U1054, 2026-12-02.

**The mechanism.** U1054 saves a keychain item with `SecItemUpdate` (or
`SecItemAdd`) carrying `kSecAttrAccess`, an access object made with
`SecAccessCreate` over `SecTrustedApplicationCreateFromPath` for every
approved interpreter on disk. The cloud has no Security framework, so three
things are unmeasured: whether `SecItemUpdate` takes `kSecAttrAccess` at all,
whether changing an item's access list needs the owner's authorization (a
prompt, or `errSecInteractionNotAllowed` with nobody there), and whether the
key partition list still asks. The policy chosen conservatively: an access
carrying save the keychain refuses, `errSecInteractionNotAllowed` included,
falls back to the plain save with interaction still not allowed, so the
refreshed value is stored and the run warns `keychain-access-not-kept` by
name, rather than losing a refresh token the provider may already have
rotated. A Deny is never asked a second time.
`scripts/keychain_access_probe.py` measures the access list across an update
with the `security` tool on a throwaway keychain, the nearest the tool comes;
it does not call `SecItemUpdate` from a Python interpreter.

**Measured cost.** Not driven. If macOS refuses the access change on every
unattended save, every night that refreshes the session warns
`keychain-access-not-kept` and the other interpreters need `crate keychain
allow` again, as before U1054, but named rather than silent.

**Closes when:** A251 (#1249) steps 2 and 3 read on a copy carrying U1054: a
refresh from one interpreter shows no `keychain-access-not-kept`, and `crate
doctor` from the other two reads every item readable with no prompt; the
probe's three lists are written in that sitting's record. Ledger only, since
A251 is already open for it.

---

## R-2494. An unattended swipe apply whose only answer is a dislike kept by a hand made playlist ends with nothing to apply and leaves the answer waiting with no reason

**Found:** at sitting 116, U998 (#1162), 2026-12-02.

**The mechanism.** A phone's batch holding one dislike of a track a hand made playlist holds started the service's unattended apply, which planned it kept (`swipe plan` read "in a playlist of yours") and ended as `nothing to apply`, without settling the answer. The answer stayed `waiting` with an empty reason until a later batch carried a write, and that run settled it kept.

**Measured cost.** Run `2026-12-02T22:28:45Z-a964efbf34193b20`, on Bunker Analog, Stereo Test: about five minutes waiting with no reason on the phone's History, settled by run `2026-12-02T22:33:34Z-67f5bcc68cf4f828`. Nothing was written wrongly.

**Closes when:** an unattended pass with only kept answers settles them as kept, the way a pass with a write does. Ledger only.

---

## R-2495. No test reads the top veil's pixels, so a weaker band across the controls or an unmasked sheet veil would pass

**Found:** at the review of #1340, U1057, 2026-12-02.

**The mechanism.** `floating_glass` in `tests/browser/swipe_app.cjs` reads the veil's geometry and its mask's first stop, not what it draws. The round one reviewer reverted the sheets' veil height to U1044's, removed the sheets' mask, and put a half alpha band across the controls ahead of the solid stop (the look Phillip reported after U1044); each passed every scenario.

**Measured cost.** None on the branch, whose mask is solid to the controls' foot. A later change bringing back Phillip's band would pass the suite.

**Closes when:** the scenario samples the screenshot at a fixed column from the top edge to the controls' foot and finds no step, and reads where each sheet's veil ends. Ledger only.

---

## R-2496. crate swipe clips status prints no summary in its human form, only the verb's ok line

**Found:** at sitting 117, A250, 2026-12-02.

**The mechanism.** `crate swipe clips status` on the Mac printed `swipe.clips: ok` and the run line and nothing else, while `crate --output json swipe clips status` carried the summary (`held_clips` 11109, `held_short` 11089, covers, bytes) with an empty `checks` list. The human renderer draws checks, and the status path puts its counts only in `summary`, so a person reading the terminal sees no counts.

**Measured cost.** At sitting 117 the count of short clips A250 asks for was read from the JSON form instead; a person following A250's step 3 or U1049's instructions at a terminal sees nothing to read.

**Closes when:** the human form of `swipe clips status` prints the held, short and no cover counts and the bytes, with a test that reads them. Ledger only.

---

## R-2497. A row analyze adopt gives the vox My Tag is not in its genre folder's with vox until crate route resort runs

**Found:** at the build of #1102, U973, 2026-12-02.

**The mechanism.** `crate analyze adopt` adds the `vox` My Tag inside its one
guarded commit (`analysis/head_adopt.apply_adopt`), and that commit holds no
tree writer: the landing files its new rows through adoption's own
`file_plan` in a second commit (`intake/filing.py`), which adopt has no plan
for. The card's Approach allowed stopping short, so the row is tagged and the
answer names `crate route resort` under `adopt-vox-to-file`.

**Measured cost.** Driven in `tests/test_adopt_vocal_reading.py`: a row over
rekordbox's cut carries `vox` after the apply and holds no `with vox`
membership until a resort. A DJ who skips the named step sees the track tagged
in rekordbox and missing from the vocal sub until the next resort or rebuild.

**Closes when:** adopt files a gained row into its genre folder's `with vox`
through adoption's own writer, behind the same gate, or the sync pass runs the
resort after the visit. Ledger only: the step is named on every answer that
owes it, and the next resort files it.

---

## R-2498. A library with no vocal calibration routes no vocal sub, even for a level rekordbox scored and its own cut

**Found:** at the build of #1102, U973, 2026-12-02.

**The mechanism.** Every routing reader takes the cut from
`metadata_cli.load_vocal_threshold`, which answers None with no calibration
file (R-276), and a None cut routes nothing. Since U973 a level rekordbox
scored has its own cut in the settings, `analysis.rekordbox_vocal_cut`, which
needs no calibration, yet it is carried only on a model cut that exists. The
tagger (`vocal_cut`) and `analyze adopt` use the default, so such a row is
tagged `vox` and the rebuild still leaves the vocal dimension uncompared.
`analyze run`, which writes the model's level on intake files, also leaves a
`voxdetector` it finds, where `analyze vocals` takes it off.

**Measured cost.** Not driven on a library: every library in use is
calibrated, and no intake file carries a `voxdetector`. Read from the source.

**Closes when:** a library with rekordbox levels and no model calibration
routes them by rekordbox's cut, and `analyze run`'s write takes a found
`voxdetector` off as `analyze vocals` does. Ledger only.

---

## R-2499. Three places that hand a file's vocal detector to the one cut answer kill no test

**Found:** at the reviews of #1102, U973, 2026-12-02.

**The mechanism.** U973 threads `voxdetector` to `clears_vocal_cut` from every
reader. Three of those hand offs are covered by no test: the set builder's
command line wrapping `--vox-threshold` in rekordbox's cut
(`setbuilder/cli.py`, `_emit`), the band moves' two `rebuild.Truth`
constructions in `organize/mirror_edits.py`, and the vocals audit's call site
passing the detector to `classify` (`vocals/audit.py`). Each was reverted
alone by the reviews and every test still passed; the functions they call are
tested directly.

**Measured cost.** None driven: a revert would hold a level rekordbox scored to
the model's cut in a set ranking, a band move's vocal sub, or an audit line.
Read only paths, or a refile behind its own gate.

**Closes when:** a test drives `crate set build`, a band move and `crate vocals
audit` over a file rekordbox scored between the two cuts. Ledger only.

---

## R-2500. A dislike another phone's later answer replaced stays waiting, counted among that phone's answers waiting

**Found:** at the build of #1342, U1058, 2026-12-02.

**The mechanism.** Latest swipe wins across phones (`answers.latest`), so a dislike from phone B made before phone A's Keep of the same track never stands and no pass plans or settles it; it stays `waiting`, as a like does, and `swipe/status.py` counts it in B's answers waiting. It is left waiting on purpose: an undo of A's later answer lets it stand again.

**Measured cost.** Not driven past the store: B's Stats and the menu's Phones line show one answer waiting that only a change on another phone would apply. No row is removed or kept wrongly.

**Closes when:** a pass settles a replaced dislike with a reason naming the answer that replaced it, or the counts leave out answers that do not stand. Ledger only.

---

## R-2501. A phone paired again with its old id left unrevoked still splits that one person's deal

**Found:** at the review of #1342, U1058, 2026-12-02.

**The mechanism.** Pairing again mints a new phone id and leaves the old one live until `crate swipe phones --revoke` names it. `deck.order` regroups rows by every phone not revoked, so the old id's standing answers inside their waits and its unanswered deals are dealt after the rest to the new id (`src/cratekit/swipe/deck.py`, `_groups`).

**Measured cost.** Driven by the round one review: with an unrevoked old id in the history, 500 of 500 random deals to the new id differed from the one phone order; with it revoked, none did. Nothing is hidden, only dealt later, and the guide now says to revoke the old id.

**Closes when:** a pairing can name the phone it replaces and revokes it, or the regrouping reads only phones synced within some window. Ledger only.

---

## R-2502. Which phone applied a digest is remembered only while the swipe service runs, and only for a full apply

**Found:** at the build of #1342, U1058, 2026-12-02.

**The mechanism.** `service.App` keeps each digest a phone's Approve applied in memory (`_applied`), so after a restart of `crate swipe serve`, or after an Approve that ended partly applied, a second phone's Approve of that digest gets the plain stale or nothing waits refusal with no `applied_by`, which the phone says as Not approved.

**Measured cost.** Not driven: it needs a service restart, or a partly applied run, between two phones' Approves of one digest. Nothing is written twice either way; only the second phone's line is the older wording.

**Closes when:** the store records the digest beside each applied run (a schema change), or Phillip says the in memory record is enough. Ledger only.

---

## R-2503. A genre folder no word naming it reaches is never offered to the phone

**Found:** at the build and review of #1354, U1065, 2026-12-03.

**The mechanism.** Sift's genre list (`swipe.genres.folders`) is read from the
active taxonomy, the tree organize and adoption file into, and offers a folder
only by a word that names it. Two kinds of folder are left out. A folder made
by hand inside the genre tree that the taxonomy does not declare: routing
places a word by the taxonomy alone, so no answer could file a track there. And
a declared style sub whose only words name another genre (review round one
drove one: with Caribbean's own row, alias and tag rows taken out of a copy,
only Bollywood, Latin and the like reach it): offering it would write a genre
nobody chose.

**Measured cost.** Not driven against a real library: the container has none,
and whether Phillip's tree or active taxonomy holds either shape is unread. On
the shipped taxonomy every declared genre folder but the catch all is offered.
A DJ with such a folder files the track into it on the Mac, as before.

**Closes when:** the folder is declared with its own word (a bucket, or a
style sub with its name in the source map), which lists it on the phone with
no code change, or a card decides how the phone should offer a folder no
naming word reaches. Ledger only.

---

## R-2504. A mirror edit's target genre may be a word that does not name the folder it moves into

**Found:** at review round two of #1354, U1065, 2026-12-03, one file over from the branch.

**The mechanism.** `organize/mirror_edits.target_tags`, asked for the genre a
move into a NonElectronic style sub writes, answers with the first source word
the map files there or the bucket's bare name: a move into NonElectronic /
Caribbean returns `Bollywood` whatever the file's genre, and a move into
NonElectronic / Rock returns `NonElectronic`, a word the tagger's own check
refuses. U1065's genre list met the same shape and offers a folder only by a
word naming it.

**Measured cost.** The function was driven on the shipped taxonomy by the
review; an account mirror edit end to end was not, so whether that word
reaches a file's genre tag is unmeasured. If it does, a track gets a genre
nobody gave it.

**Closes when:** a card drives a mirror edit into a NonElectronic style sub on
a disposable library and either shows the word never reaches the file or makes
`target_tags` choose a word naming the folder, as `swipe.genres.folders` does.
Ledger only until driven; it earns an issue if the drive shows a file written.

---

## R-2505. Sift's genre sheet marks the track's genre word, not the folder it files into

**Found:** at review round one of #1354, U1065, 2026-12-03.

**The mechanism.** `loadGenres` in `swipe/web/app.js` marks a folder current
when its word equals the track's genre word, as it did before U1065. A track
whose genre is Indie Rock files into NonElectronic / Rock, yet no folder is
marked. After a folder is chosen the card's label shows the word sent, so
NonElectronic's Pop reads `NonElectronic / Pop` while Rock reads `Rock`.

**Measured cost.** Driven in the browser harness by review round one: the
person cannot see on the sheet which folder a track with an alias genre sits
in, and the label's wording differs between folders. Nothing is written
wrongly; the word sent files the track where the person chose.

**Closes when:** the deal item or the genres reply says which folder a track's
genre files into, and the sheet marks that folder and labels the card with the
folder's name. Ledger only.

---

## R-2506. Sift holds the heart on a favourite that a swipe up still fills in, a Pink row outside All Favorites or one with no month

**Found:** at the review of #1351, U1063, 2026-12-03.

**The mechanism.** The deal's `favorite` reads a favourite as `sync favorites`
does, Pink or a live member of All Favorites (`swipe/deal_cli.py`
`favourites`), while a swipe up plans nothing only for a row already in All
Favorites and filed in a dated playlist beside it (`favorites/add.py`
`plan_dated`). A Pink row outside All Favorites, or a row in All Favorites
with no month, shows the held heart and a swipe up still places it, add only,
at the gated apply.

**Measured cost.** Driven by the review on the swipe apply fixture: row 3, in
All Favorites with no month, deals held and plans a new month; a row made Pink
by hand deals held and plans All Favorites, its month and its genre's
Favorites. The write is the ordinary favourite placement the next `sync
favorites` would make anyway; GUIDE says so. The producer, a hand drag or a
Pink colour set in rekordbox, was not driven.

**Closes when:** the phone is told the difference, or Phillip decides the held
heart means fully placed. Ledger only: nothing is lost or written that a
person did not ask for.

---

## R-2507. The repair rows test of an id above the inode bound fails on a container whose temporary files take inodes under two million

**Found:** at the battery of #1351, U1063, 2026-12-03.

**The mechanism.** `tests/test_repair_rows.py::test_an_id_above_the_bound_that_is_the_files_inode_is_not_random`
stores a fresh temporary file's own inode as the row's id and expects it to
read as above the fixture's bound of 2,000,000. On ext4 an inode is whatever
the filesystem hands out, so the test passes only while fresh files take
inodes over that number.

**Measured cost.** On this cloud container every temporary location gave
inodes near 650,000 to 690,000 by 02:00 UTC, and the test failed alone at
main's 718164c1e and on the branch; it passed in the baselines at 3eed2a8d0
and 951b84387, measured when the inodes ran higher. So `cloud_battery.py
compare` can name it newly failing on a branch that touches nothing it reads.
No user pays.

**Closes when:** the test builds its file's inode into the fixture's bound,
or sets the bound under the inode it reads. Ledger only, maintainer facing.

---

## R-2508. A favourite given by Sift's swipe up gesture never shows the held heart, only a press of the button does

**Found:** at the review of #1351, U1063, 2026-12-03.

**The mechanism.** `app.js` holds the heart at once only in the button's
click handler, where the card flies off after; a swipe up answers as the card
leaves and the next track is drawn, so the held state is never shown for it.
The brief left the stamp and the gesture unchanged.

**Measured cost.** Driven by the review with an observer on the button: a
swipe up leaves it plain while the favourite reaches the outbox. Nothing is
lost; the card's own stamp names the answer before it is let go.

**Closes when:** a later Sift card wants the heart to flash on the gesture
too. Ledger only.

---

## R-2509. A retired source's vocabulary table is skipped before its shape is checked, so a malformed one loads with no word

**Found:** at the review of #1363, U1070, 2026-12-03.

**The mechanism.** `_build_vocabularies` in `src/cratekit/core/taxonomy_build.py` skips a source in `RETIRED_VOCABULARY_SOURCES` before it reads the table, so `[vocabulary.cyanite] words = 3`, or `[vocabulary] cyanite = 5`, loads with nothing said.

**Measured cost.** Driven by the review through `load_taxonomy` on the shipped text plus each: both load. Nothing reads the table and the card allows a silent skip, so no person pays.

**Closes when:** a later card gives the loader a note channel and names a skipped retired table there, or never. Ledger only.

---

## R-2510. U1070's rewording of the default template's vocabulary comment makes doctor show a template changed INFO on every copy made from the template before it

**Found:** at the review of #1363, U1070, 2026-12-03.

**The mechanism.** U1070 rewrote the comment in `src/cratekit/templates/taxonomy.default.toml` that named the Cyanite table. The template's digest moves with any byte, so `doctor_library._origin_verdict` reads a copy whose origin record names the old digest as made from a template that has changed since.

**Measured cost.** Driven by the review through `_origin_verdict` with an origin record and an active copy at the base's template text: an INFO, "that template has changed since: the difference is inside sections both declare", pointing at `crate taxonomy upgrade`, which has nothing to add. A line of noise, no failure; every template edit does the same.

**Closes when:** the origin verdict compares the template without its comments, or the INFO says a change in comments alone needs nothing. Ledger only.

---

## R-2511. A continued run's progress handoff kills no test since U974 took the one gate its test continued

**Found:** at the review of #1103, U974, 2026-12-03.

**The mechanism.** `cli.dispatch` hands a continued run its caller's progress writer (`if progress is not None and progress.events: writer = progress.beside(entry.name)`). Its one killing test continued `sync land` across its own gate, `sync.land.without-vocals`, with `run decide --continue` under `--progress json`. U974 deleted that gate, and `sync land` now has no gate of its own, so the test went with it.

**Measured cost.** Review round one prefixed the guard with `False and`. On the base `tests/test_progress_json.py` fails the deleted test. On the branch 219 tests pass across `test_progress_json`, `test_run_decide_continue`, `test_app_fixtures`, `test_label_sync_go` and `test_app_answers_a_gate`. The full suite was not run against the mutation. The cost if the handoff broke: the menu bar app continuing a gate under JSON progress loses its event stream. Nothing breaks it today.

**Closes when:** a test continues a verb that streams progress across a gate that still exists, such as the landing's `intake.land.native` under `label sync --go`, and kills the guard. Ledger only: a maintainer facing gap in coverage.

---

## R-2512. sync night's branch for a step's gate other than the landing's kills no test since U974

**Found:** at the review of #1103, U974, 2026-12-03.

**The mechanism.** `cli/sync_night.py` records `WAITING` when the pass ends refused at a gate code that is not the landing's. Its one killing test was the night pass stopping at `sync.land.without-vocals`, which U974 deleted with its gate.

**Measured cost.** Review round one changed `WAITING` to `STOPPED`. On the base `tests/test_sync_night.py` gives 1 failed; on the branch 76 pass. No producer of such a refusal inside a night pass was driven. One candidate is a gate a tail step asks, such as `analyze restamp`'s cloud sync gate. Unmeasured.

**Closes when:** a test drives a night pass to a step's own gate other than the landing's and asserts `WAITING`, or that branch is shown unreachable and removed. Ledger only.

---

## R-2513. analyze vocals --unscored leaves out a file analyze run never measured, the very file the hand verb is now for

**Found:** at the review of #1103, U974, 2026-12-03.

**The mechanism.** `vocals/cli.py` `_unscored` queues only files `analyze run` measured (its mark, or a head on the name) that carry no `voxlevel`. Since U974 the run scores no vocals, and the card keeps `analyze vocals` for a file that will never be analysed in rekordbox. Such a file may never have been through `analyze run` at all, and `--unscored` then leaves it out.

**Measured cost.** Review round one drove `--unscored` over two files no run had measured: `no_op`, `none-unscored`, both levels still None. The flag's help says "already measured" truthfully. The plain verb, with no flag, scores those files, so nothing is lost. The cost is a person reading `--unscored` as "every file with no level".

**Closes when:** Phillip decides whether `--unscored` should select every file with no `voxlevel`, measured or not. The recommended option is yes, since the run no longer scores any file. Ledger only: a selection question with a working alternative.

---

## R-2514. A landing whose vox My Tag is blocked reads no level, so its vocal levels total cannot tell a hand scored row from the rest

**Found:** at the review of #1103, U974, 2026-12-03.

**The mechanism.** `intake/native_plan.py` `_vox_plan` reads no file's level when the vox My Tag is blocked: no calibration, an unreadable calibration, or no My Tag category. So `NativePlan.vox_unscored()` answers nothing on such a library. Since U974's two fix rounds, `with_vocal_levels` says instead that every added row gets no vox My Tag at this landing, as `vox-not-written` says, and that a level a file does not carry yet comes from rekordbox through adopt after the visit.

**Measured cost.** Driven in `tests/test_intake_land_vox_native.py` over each of the three blocked states, and in `tests/test_intake_land_native.py` and `tests/test_intake_writers_native.py`. Nothing false is said, and review round two's probe of a hand level of 60 on a blocked library reads true under this wording. The count does not separate the rows whose file carries a level from the rest.

**Closes when:** the blocked plan reads each added row's level, as an unblocked plan does, and the total separates the two. Ledger only: a wording refinement.

---

## R-2515. A Restart that worked can read the swipe service down until the menu opens again, since the read comes before the port answers

**Found:** at the review of #1347, R-2297, 2026-12-03.

**The mechanism.** `SwipePanel.restart()` reads `crate swipe serve --installed`
as soon as `--install` returns, and `--install` waits only for launchd to read
the item loaded, not for the new process to answer its port. A read that finds
it loaded and not yet answering sets `serviceDown`, so the row says Swipe
service is down with Install offered; the next menu open reads it up and clears
the line. `testARestartReadLoadedButSilentIsDown` holds the behaviour, which
the card's "not answering" asks for.

**Measured cost.** Not driven: the container has no launchd and cannot time
the service's start. At worst a false down line for one menu opening, never a
service left down.

**Closes when:** the attended Restart check reads three Restarts loaded and
answering with no down line, or the install's read waits briefly for the port.
Ledger only.

---

## R-2516. A first keychain add with nobody at a terminal is not told it may not ask

**Found:** at the review of #1349, U1061, 2026-12-03.

**The mechanism.** `MacSecurity.add` sets neither the authentication UI attribute nor the legacy interaction switch, unlike `read` and `update`, so a first add on a locked login keychain with nobody at the Mac may raise the unlock dialog and wait. Unchanged by U1061, which reads first and adds only an absent item.

**Measured cost.** Not driven; a first add happens at `crate login` or setup, at a terminal, in every flow seen so far.

**Closes when:** `add` runs under `_asking(False)` when unattended, with a test through the bindings double. Ledger only.

---

## R-2517. A crate login held with nobody at a terminal says store the credential and retry, which is held again

**Found:** at the review of #1349, U1061, 2026-12-03.

**The mechanism.** `crate login` run with no controlling terminal over an item another recorded interpreter reads is held (`KeychainSaveHeld`, remedy `set-credential`), and the login verb renders "store the credential named below, then retry". A retry with nobody at a terminal is held again; what works is running it at a terminal.

**Measured cost.** Driven at review round two through the login verb. No flow seen runs login without a terminal.

**Closes when:** the held save carries a remedy that says to run it at a terminal. Ledger only.

---

## R-2518. A refresh is held whenever another interpreter is recorded, even after the item already trusts its writer alone

**Found:** at the review of #1349, U1061, 2026-12-03.

**The mechanism.** `_mac_save` counts the recorded interpreters on disk, not those on the item's access list (which it cannot read without asking). After a value recorded at a terminal has left the writer alone on the list, every later refresh is still held, so nothing is gained and the others stay locked out until `crate keychain allow` runs from each, which the `keychain-access-not-kept` warning on that recording already says.

**Measured cost.** Not driven to a cost; the warning names the step.

**Closes when:** a sitting reads whether a refresh ever needs storing (the refresh token residual), or the save learns the item's list. Ledger only.

---

## R-2519. A held refresh assumes the provider keeps accepting the stored refresh token

**Found:** at the build of #1349, U1061, 2026-12-03.

**The mechanism.** With more than one recorded interpreter on disk, a refreshed provider session is never written back to the keychain (`secrets.set_json(..., refresh=True)` raises `KeychainSaveHeld`), so every run logs in from the session stored by the last `crate login`, refreshing again. That holds only while the provider keeps accepting the stored refresh token. If it rotates refresh tokens, the stored one dies at the first refresh and the next run fails `reauthenticate`, loudly, not silently.

**Measured cost.** Not driven against the provider. Sittings 114 and 115 are the evidence it holds: for days no refreshed session could be saved (U1052's -50) and every account verb worked. Each run now also carries `provider-session-not-stored (KeychainSaveHeld)`.

**Closes when:** a pass after this lands reads its account verbs working across a night, or a rotation is seen and the session moves to an item per interpreter. Ledger only; the next sitting reads it.

---

## R-2520. The keychain access probe adds and changes its item with calls Cratekit does not make

**Found:** at the review of #1349, U1061, 2026-12-03.

**The mechanism.** `scripts/keychain_access_probe.py` adds its throwaway item with `security add-generic-password -T` and changes it with `SecKeychainItemModifyAttributesAndData` from the first named program; Cratekit adds with `SecItemAdd` carrying an access object and changes with `SecItemUpdate`. The partition list the probe prints is therefore the security tool's, which may make every Python's read answer `would ask` straight after the add.

**Measured cost.** Unmeasured; no container has a keychain. The design U1061 chose does not depend on it, since it changes no shared item.

**Closes when:** the probe runs at a sitting and its three lists are read; if the add's partition hides the effect, the helper makes the add and the update through the same calls Cratekit makes. Ledger only.

---

## R-2521. Whether Sift's top controls draw sharp on the iPhone with their glass on a layer behind them is unmeasured, and the edge ring sits outside the blur

**Found:** at the review of #1348, U1060, 2026-12-03.

**The mechanism.** U1060 moved each glass control's fill and backdrop filter from the element that draws its text and icon onto a `::before` behind it, in `src/cratekit/swipe/web/app.css`, so nothing filtered, masked or translucent holds the content. Linux cannot drive WebKit's compositing, so whether the phone now draws the controls as sharp as the status bar is unread. Two levers remain if it does not: the deck veil, `.topbar::before`, is still a masked backdrop blur beneath the controls (a sibling, not an ancestor), which could be split so no masked layer sits under them; and the brief's fallback, a flat translucent fill with no backdrop filter on the controls. Separately, the layer sits inside each control's 1 px border, so the edge ring shows the backdrop unblurred: round two measured a hairline brighter at the controls' foot while a card is dragged under them in dark mode.

**Measured cost.** Unmeasured on the phone. The edge ring is cosmetic, a hairline while dragging.

**Closes when:** Phillip's next look at the Home Screen app, from a screenshot taken on the phone itself, reads the controls sharp, or the fallback above is built and recorded. Ledger only: it closes at an attended look.

---

## R-2522. The gate window's view only requirements, Apply in view, Details closed and capital labels, are held by reading alone

**Found:** at the review of #1352, U1064, 2026-12-03.

**The mechanism.** U1064 keeps the answer buttons in `AnswerBar` below the `ScrollView` in `app/Sources/CratekitBar/GateView.swift`, opens Details with `@State detailsShown = false`, and labels each button `option.capitalized`. The `CratekitBar` target has no test target and SwiftUI is never rendered in the App workflow, so moving the bar back inside the scroll, opening Details by default or dropping the capitals fails no test. What the bar offers and what Return answers are in `CrateEngine` (`offeredOptions`, `defaultOption`) and are tested.

**Measured cost.** Not driven; the round one review named it from the code. Nothing on screen has regressed, and the attended reading the card's verification asks for is where a person sees it.

**Closes when:** the app grows a view test (a rendered snapshot or an accessibility read of the gate window on the macOS runner), or the window's layout moves into a tested type. Ledger only.

---

## R-2523. crate audit vocals tells a no-level row whose ID is stored as bytes that adopt --library gives it rekordbox's level, and the library scope never plans that row

**Found:** at the review of #1269, U1031, 2026-12-03.

**The mechanism.** `crate audit vocals` (U1031) reads every active row through `db.get_content()` and names a `no-level` row with a reading `read`, saying `crate analyze adopt --library` gives it that level. The library scope adopt plans over, `rekordbox_check.library_scope`, leaves out a row whose ID is stored as bytes and counts it in what the scope passed over (`adopt-rows-unread`), so such a row is promised a level the adopt never plans, and stays `no-level` after every run.

**Measured cost.** Not driven on a real database: the reviewer saw the producer only in a fake `_Db`, and whether any live row with a bytes ID is analysed with Vocal on and carries no level is unmeasured. Where it occurs, the audit's sentence is false for that row, and the adopt's own warning names it as unread.

**Closes when:** the audit reads the same bytes ID rule as the library scope, naming such a row apart from `read`, or the library scope reads bytes IDs. Ledger only.

---

## R-2524. A missing keep folder reads on the phone as the plan refused, without naming the folder

**Found:** at the build of #1344, U1059, 2026-12-03.

**The mechanism.** `swipe.auto_apply.classify` has no entry for `keep-folder-unresolved`, so an unattended pass that a missing or doubled keep folder refused shows the waiting answers as "waits: the plan refused, so nothing was written". The refusal's own message names the folder and the fix; the phone's line does not.

**Measured cost.** Read from the code, not driven on a phone. Nothing is written either way; the person learns which folder only by running `crate swipe plan`.

**Closes when:** the classifier gives the reason its own line naming the folder. Ledger only.

---

## R-2525. A NULL removal marker on any playlist row now refuses both removal planners

**Found:** at the review of #1344, U1059, 2026-12-03.

**The mechanism.** `sync.removed.keep_nodes` reads every row of the playlist table through `rb_writer.node_removed`, which refuses a row whose `rb_local_deleted` is NULL (`soft-delete-marker-unreadable`). So one such row anywhere in the tree refuses `crate swipe plan`, `crate swipe apply` and `crate sync removed`, where `sync removed` on main read NULL as live through its SQL `COALESCE`.

**Measured cost.** Driven by the round one review on a disposable copy with one playlist row's marker set to NULL: both planners refused with nothing written. A blocked verb, the conservative side. Reachability unmeasured: `swipe deal`'s tree read already reads every node the same way and works on the live library, so no producer is known.

**Closes when:** a library with such a row is seen, and the marker is read as removed or as live by a decision recorded in rb_writer. Ledger only.

---

## R-2526. An empty library.keep_folders is refused at load, a call made without Phillip

**Found:** at the build of #1344, U1059, 2026-12-03.

**The mechanism.** `config_validate._validate_keep_folders` refuses an empty list, since a list naming no folder would let every playlist keep nothing and every disliked or removed track leave. The card did not say; the session took the side that removes less.

**Measured cost.** None today: the shipped list names four folders. A DJ who wants no playlist to protect a track cannot say so, and keeps one empty folder named in the list instead.

**Closes when:** Phillip says whether an empty list should mean that no playlist keeps a track. Ledger only.

---

## R-2527. The favourites placement record is written by four writers and read by none since U1059

**Found:** at the review of #1344, U1059, 2026-12-03.

**The mechanism.** `favorites_placed` (`placement.PLACED_KEY`) was written so `swipe plan` could tell a dated playlist Cratekit made beside All Favorites from one a person named alike (R-2239). U1059 made every playlist outside the keep folders keep nothing, so `swipe.plan.recorded_months`, its one reader, went. `organize/mirror_edits.py`, `favorites/split.py`, `favorites/backfill.py` and `intake/native.py` still write it on their session records.

**Measured cost.** None to a person: a few keys on each session record. The two tests that read it through the removed reader went with it.

**Closes when:** a later unit either reads it again or removes the four writes, by METHOD's Retired code goes. Ledger only.

---

## R-2528. The menu bar mark's badge is tested to draw, not to draw clear of the disc

**Found:** at the review of #1360, U1067, 2026-12-03.

**The mechanism.** `MenuBarMark.image(badge:in:)` cuts a clear ring with `destinationOut` and draws the tone's symbol over the disc's bottom right corner. `MenuBarMarkTests` asserts each tone gives a template image of the right size that draws, but reads none of its pixels, so a composition that drew the badge in the wrong corner, or left the ring uncut, would pass. The container has no Swift toolchain to read the drawn image.

**Measured cost.** Not driven. The reviewer read the drawing handler as correct; the card's attended check on the Mac reads the icon in both appearances, which would show a wrong badge at once.

**Closes when:** a Swift test reads the composed image's bitmap and finds the ring clear and the badge's pixels in the corner, or the attended check reads it right. Ledger only.

---

## R-2529. The night pass's connection check does not bound a name lookup, so an offline refusal can come a round past its two minutes

**Found:** at the review of #1361, U1069, 2026-12-03.

**The mechanism.** `preflight.connects` gives `socket.create_connection` a three second timeout, which bounds the connect but not the resolver's lookup before it. A round probes three hosts in turn, so a resolver that stalls after wake makes a round slower than the five second pause, and a round begun just before the deadline finishes after it.

**Measured cost.** Driven with a stand in `getaddrinfo` that sleeps two seconds and then fails: `connects` returned False after 2.0 s against a 0.5 s timeout. Time only: an offline firing holds no lock and opens no budget while it waits. A slow macOS resolver after a real wake was not driven.

**Closes when:** each round's lookups are bounded by a deadline of their own (a lookup on a worker thread joined with a timeout), or the guide names the bound as about two minutes plus one round. Ledger only: maintainer facing, no data, no false report.

---

## R-2530. A refusal kept over a stopped pass is shown by the menu bar as the reason that pass stopped

**Found:** at the review of #1361, U1069, 2026-12-03.

**The mechanism.** `_refused` keeps an owed record whole and puts the refused firing's words in front of its line. The record's `outcome` stays `stopped`, so `MenuSummary.nightAction` titles it `Night pass stopped:` with the first clause's cause, which is now the refusal's. A pass stopped on the night's budget, then refused offline, reads `Night pass stopped: no internet at 03:00, no calls`.

**Measured cost.** Driven in a scratch test at the review: the record's line and outcome as above; the Swift app was not run. The pass still continues at the next firing, and `--last` and doctor say both the refusal and `still owed`. The shape predates U1069 for every refusal kept over an owed record (U982); U1069 adds one instance.

**Closes when:** the menu reads `firing.outcome` for the verb when the top outcome is owed, or the line keeps the owed pass's cause first. Ledger only: the words are true of the latest firing and nothing is lost.

---

## R-2531. A phone offline for days counts New downloads from the first day the Mac gave when it last answered

**Found:** at the review of #1362, U1068, 2026-12-03.

**The mechanism.** Offline, the phone holds a track in New downloads when its `added` is on or after the `since` the last playlists reply gave (U1068), never moving it on, since the window is the Mac's setting read by the Mac. A phone away for a week counts tracks up to 37 days old.

**Measured cost.** Not driven past the browser scenario: the source shows a few tracks older than its words say until the Mac answers again. Nothing is answered or lost by it.

**Closes when:** the phone moves `since` by its own days elapsed, if Phillip wants it. Ledger only.

---

## R-2532. Choosing New downloads sets the phone's one order to Newest added, so Whole library keeps it after

**Found:** at the review of #1362, U1068, 2026-12-03.

**The mechanism.** The phone keeps one order for every source (`swipe.order`, U1046). The brief asks New downloads to be newest first by default while the phone's order still applies if changed, so choosing it writes Newest added to that one setting (`app.js`, `#new-choice`). Choosing Whole library or a playlist after keeps Newest added, and choosing New downloads again resets an order chosen since.

**Measured cost.** Driven on a copy of the browser harness at review: Shuffle, then New downloads, then Whole library deals with `order=newest` and the Order row shows Newest pressed. Nothing is lost and the row shows the order in force; the person changes it back with one tap.

**Closes when:** the phone keeps an order per source, or Phillip says the shared order is what he wants. The conservative reading of the brief was taken; ledger only.

---

## R-2533. The New downloads count leaves out a track whose wait has lapsed, which its deal still gives

**Found:** at the review of #1362, U1068, 2026-12-03.

**The mechanism.** `deal_cli.new_downloads` counts live rows in the window with a clip and no standing swipe from any phone, the brief's "unanswered tracks". The deal itself follows `deck.order` as every source does, so it also deals a row this phone skipped whose wait has lapsed, and with several phones a row another phone answered, regrouped last.

**Measured cost.** Driven at review: a row added 3 days ago and skipped with a phone time 32 days back read `count: 0` while `source=new` dealt it. The count is what CONTRACT.md says it is; the sheet undercounts by the lapsed rows, never promises a track it cannot deal.

**Closes when:** the count is the deck's own (`deck.order` over the window for the asking phone), if Phillip wants lapsed waits counted. Ledger only.

---

## R-2534. The playlists route now copies the database twice and reads every answer on each opening of the source sheet

**Found:** at the review of #1362, U1068, 2026-12-03.

**The mechanism.** `service._playlists` calls `deal_cli.tree` and `deal_cli.new_downloads`, each taking its own `rb_writer.read_only_copy`, and the second also reads the whole answer history to count.

**Measured cost.** Not measured: a fixture's size says nothing of the real library's. The cost is time before the source sheet shows its tree.

**Closes when:** the two read one copy, measured against the real library at a sitting. Ledger only.

---

## R-2535. Two New downloads checks on the phone are reached by no browser scenario

**Found:** at the review of #1362, U1068, 2026-12-03.

**The mechanism.** In `app.js`'s `showLoaded`, the line that disables New downloads offline when the phone holds none of its tracks, and the check that a playlists reply's `new.since` is a string, can each be removed with `new_downloads` still passing.

**Measured cost.** Small: offline with no new track held, the choice stays live and an empty deck says "Nothing new in the last 30 days", which is true. No Mac sends `new` without `since`.

**Closes when:** the scenario chooses New downloads offline with none held, and serves a reply with `new` and no `since`. Ledger only.

---

## R-2536. Four walk tests rewritten off the scraped walk claim more than the shipped walk drives

**Found:** at the review of #1366, U1072, 2026-12-03.

**The mechanism.** With Traxsource and Bandcamp gone, three tests in
`tests/test_tag_workers.py` and `tests/test_catalogue_searcher.py` that named a
blocked fallback were moved onto a Beatport first walk, `(BEATPORT, DISCOGS)`,
which no shipped caller passes:
`test_a_fallback_blocked_on_every_file_it_was_asked_about_is_named_by_the_warning`,
`test_a_sweep_beatport_matched_whole_names_no_fallback_as_blocked` and
`test_a_match_records_the_sources_it_never_reached_as_not_asked`. Their names
still read as claims about the shipped sweep. And
`test_the_count_is_per_catalogue_so_a_refusing_one_never_stops_an_answering_one`
in `tests/test_beatport_refusal.py` now has one counted catalogue, Beatport,
Discogs never being counted, so it cannot prove the keying its name claims; a
mutation counting refusals across every source is killed only by
`test_discogs_is_never_under_the_count`.

**Measured cost.** None to a person: every case passes on the base's source
and the branch's alike, and with one counted shop the per catalogue keying is
not reachable in shipped use. Maintainer facing, a name that overclaims.

**Closes when:** the four are renamed for what they drive, or a second counted
shop returns. Ledger only.

---

## R-2537. favorites add and the backfill colour a person's favourite whose colour was cleared as general, Pink

**Found:** at the review of #1359, U1066, 2026-12-07.

**The mechanism.** Only `crate swipe apply` reads the answers store's record of whose favourite a row is (`favourite_people`). `crate favorites add`, the backfill and a landing plan a general favourite: an uncoloured row takes Pink. A row the record says is Phil's alone, whose Blue a person then cleared by hand in rekordbox, is coloured Pink by the next general favourite of it.

**Measured cost.** Driven on a disposable library with the colour cleared by SQL, standing in for a person clearing it in rekordbox, which this container cannot drive: the gate showed `rows to colour Pink: 1` for a row recorded as Phil's alone. The row stays a favourite and is placed; only its colour says general where Phil's was meant.

**Closes when:** the general writers read the record too, or a decision says a cleared colour makes a favourite general again. Ledger only: no row is lost and nothing false is said beyond the colour.

---

## R-2538. Every row already Blue or Purple in the library reads as a favourite from U1066 on

**Found:** at the review of #1359, U1066, 2026-12-07.

**The mechanism.** `colour.favourite_content_ids` reads every live row coloured Pink, Blue or Purple as a favourite, so `crate sync favorites` hearts each on the account, Sift highlights each, and a dislike of one takes its heart off. A row painted Blue or Purple before U1066, for another meaning, is read the same as one painted for Phil or Lisa. The brief makes a hand painted Blue or Purple row a favourite and draws no line at a date.

**Measured cost.** Not measured: no live library is reachable from a cloud container, so how many rows carry Blue or Purple today is unknown. Each such row would be hearted on the account at the next sync.

**Closes when:** the attended check of U1066 counts the library's Blue and Purple rows before the first `crate sync favorites` after this landing, and Phillip either repaints those that are not favourites or asks for a cut off. Ledger only until that count says it costs anything.

---

## R-2539. The menu bar app cannot pair a phone for a person or assign one

**Found:** at the build of #1359, U1066, 2026-12-07.

**The mechanism.** U1066 gives a phone a person through `crate swipe pair --person` and `crate swipe phones --person`, and the listing carries `person`. The menu bar app's Pair a phone and its phone submenus run `swipe pair --cap` and `swipe phones --cap` only, so a phone paired from the app has no person and makes Pink favourites until it is assigned with the verb. The brief allows either the app or the verb; Swift cannot be built in a cloud container, so the app was left as it was, its fixtures regenerated with the new key it ignores.

**Measured cost.** A phone paired from the app needs one `crate swipe phones --person PHONE phil|lisa` in a terminal before its favourites are Blue or Purple. Nothing is lost; until then its favourites are Pink, as before U1066.

**Closes when:** the app's Pair a phone asks whose phone it is and passes `--person`, and each phone's submenu offers Phil, Lisa and General. Ledger only.

---

## R-2540. Six small guards of U1066 killed nothing on the review's subset of sixteen test files

**Found:** at the review of #1359, U1066, 2026-12-07.

**The mechanism.** Round one mutated each guard alone on sixteen related test files: settle_pass's `arrival not in moved` on the record's insert, `people` in the favourites plan's digest identity (the moves already cover a colour change), the person filter in `store.read_context` and in `phones.listed`, the `pink and moves` gate in `placement.place`, and the two `KINDS` filters on the record. None killed a test.

**Measured cost.** No producer was found for any of them: an answer an undo settles mid pass, a person column holding a value the verbs refuse, and a placement with moves and no Pink row each need a hand edit of a store or a library. A person pays nothing while every writer goes through the verbs.

**Closes when:** a test drives each through a reachable input, or the guard is folded into one that is tested. Ledger only, maintainer facing.

---

## R-2541. The menu bar app's other verbs read the installation the app's bare environment finds, not the one the night's agent carries

**Found:** at the review of #1384, U1074, 2026-12-07.

**The mechanism.** Every `CrateRunner` but the schedule's starts crate with
HOME, the locale, TMPDIR and PATH alone (`CrateEnvironment.minimal`), so
`status`, the gates, `sync land` and the swipe verbs resolve the
configuration and state directories from those. The night's agent carries
the directories its install found, which an XDG variable or a
`CRATEKIT_*_DIR` in the shell may have moved. U1074 runs the schedule's own
verbs under the agent's carried directories; the rest still do not. It is on
`main` before this unit.

**Measured cost.** Argued, not driven: with an installation found only
through XDG in a shell, the menu's night stop (read by `status`) would read
another state's night record than `schedule show` reads, and the app's
`sync land` would take a staging lock in another state directory than the
night's. The round two review drove only the Python half, a reinstall under
the bare environment moving all three directories. Also argued: the app's
kept crate is the last agent it read, so one installed and removed from a
terminal while the app never read it is not the one On uses.

**Closes when:** the app runs every verb under the directories the
installed agent carries (or a setting naming them), under a test per runner.
Ledger only, since it is unmeasured on a real installation.

---

## R-2542. The next run's instant and the budget window's start are an hour off across a daylight saving change

**Found:** at the review of #1384, U1074, 2026-12-07.

**The mechanism.** `schedule.next_run` replaces the hour and minute on the
current local instant, and `night_budget.window` subtracts a day from the
next noon, each keeping the offset of the moment it started from. Across a
daylight saving change the offset differs, so `schedule show`'s `next_run`
and the night record's `budget_window.from` name an instant an hour from the
one launchd fires at or the window began at. Driven by the round one review
with `TZ=America/Los_Angeles` at 2027-03-13 and 2027-03-14.

**Measured cost.** JSON only: the words (`today at 03:17`), the night named
by the record and the budget itself are right, and the app reads `next_run`
only for whether a run is coming.

**Closes when:** both build the local wall time naive and resolve it with
`.astimezone()` for the target date, under a test at each change. Ledger only.

---

## R-2543. Doctor reads a playlist row whose removal marker cannot be read as a copy that could not be opened, and sends the person to run doctor

**Found:** at the review of #1385, U1075, 2026-12-07.

**The mechanism.** `cli/doctor_library.py` turns every `CratekitError` the copy survey raises into `_copy_unopened`, which says "a copy of the database could not be opened" and passes on the cause's remedy. When one playlist row's `rb_local_deleted` is NULL, the keep folder survey (U1075) raises `soft-delete-marker-unreadable`, whose remedy is `run-doctor`, so `library.keep_folders_found` FAILs saying the copy would not open, though it opened and one row's marker could not be read, and tells a person reading doctor to run doctor. `library.playlist_numbers` (U958) sends every refusal of its survey through the same `_copy_unopened`; whether its survey raises on this row was not driven.

**Measured cost.** Driven at the review on a fixture database with WIP's marker set to NULL: FAIL, reason `soft-delete-marker-unreadable`, remedy `run-doctor`, detail "a copy of the database could not be opened". The status is right, since the plans refuse on the same row; the words and the act are wrong. Whether rekordbox ever stores a NULL marker on a playlist row was not driven; R-2525 covers the planners refusing on it.

**Closes when:** `_copy_unopened` tells an open that failed from a read that refused after it, and a refusal whose remedy is `run-doctor` is shown inside doctor with the act the cause's steps name. Ledger only: a wording fix behind a FAIL that is already right.

---

## R-2544. A swipe review's Apply in the app writes over backups that turned five days old after the click

**Found:** at the review of #1396, U1078, 2026-12-08.

**The mechanism.** `crate swipe serve --review-waiting` mints the backup acknowledgment as
`app` by the ages rule when the person clicks Review, then leaves the run at
`swipe.apply.confirm`. The person answers in the gate window later; `swipe apply` checks
only that the acknowledgment is still valid (`apply_cli._preconditions`), for up to its
twelve hours (`session_ack.DEFAULT_ACK_VALIDITY`), and reads no age again. A backup four
days and some hours old at the click can be past five days at the Apply.

**Measured cost.** Driven at the review: a review brought to its gate over backups four days
old, both ages then recorded as five days two hours, and the app's own answer (`run decide
--actor app --expect-digest --continue`) exited 0 and removed the row, its file moved to the
Trash. The write is the one the person approved on the screen, nothing is lost, and every gate
the app answers already rests on the same twelve hour window.

**Closes when:** the gate window mints the acknowledgment again before answering a gate that
writes the database, or the ages rule's acknowledgment records the ages it read and
`_preconditions` refuses once they plus the time since reach five days. Ledger only.

---

## R-2545. The menu bar app cannot tell which paired phone a Tailscale device is, so it names every iPhone or iPad offline

**Found:** at the build of #1397, U1079, 2026-12-08.

**The mechanism.** The swipe service listens on loopback behind `tailscale
serve` and records nothing of the tailnet about a phone: a paired phone has an
id, a label and its last sync, never a tailnet address or device name. So
`PhoneReach` (`app/Sources/CrateEngine/Tailscale.swift`) cannot match a phone
away over a day to the Tailscale peer that is offline. It names every iOS peer
Tailscale shows offline, as the brief's fallback asks, and guesses none. Whether
`tailscale serve` forwards the client's tailnet address to the service (an
`X-Forwarded-For` header, or Tailscale's own identity headers) could not be
checked in a container with no Tailscale.

**Measured cost.** Not driven live. With one phone and one iPhone on the
tailnet the sentence names the right device. With an iPad or a second phone
offline as well, the person reads every offline device's name and the one
step, which still brings the right phone back, at the cost of a longer
sentence.

**Closes when:** a live sitting reads what `tailscale serve` forwards to the
service, and if it carries the client's address, the service records it at
each sync, `crate swipe phones` lists it and the menu matches by it. Ledger
only: the fallback is truthful and the brief allows it.

---

## R-2546. Sift asks the Mac nothing before Start is tapped, so the start screen shows the unreachable banner only after a read from the deck

**Found:** at the build of #1397, U1079, 2026-12-08.

**The mechanism.** The banner (`#reach-banner`) shows when a request to the Mac
gets no answer. Sift's first request after opening is Start's status read and
deal (or a send of answers already waiting, once their hold has passed), so a
phone off the tailnet opened to the start screen with nothing waiting shows no
banner until Start is tapped. The banner then shows over the deck and stays
over the start screen until an answer comes. U1079 added no read at opening,
since a status read there would also run the automatic Approve (U1053) before
the person has started Sift.

**Measured cost.** Driven in Chromium (`reach_nothing_unsent` began as a start
screen check and saw no banner there): the person sees the banner one tap
later, on the deck, with the step.

**Closes when:** Sift reads the Mac once at opening without the automatic
Approve, or Phillip says the tap is fine. Ledger only.

---

## R-2547. Under hi_res the vendored adapter downloads one track at a time, whatever acquisition.concurrency says

**Found:** at review round one of #1393, U1077, 2026-12-08.

**The mechanism.** `_VendoredSource` holds `_tier_lock` across the probe of the master's rate and the download, since the tool's per call `quality_audio` writes the quality of the one session every fetch shares (`acquire/vendored.py`, `_item_at_chosen_tier`). Under `hi_res`, the default, the paced pool's workers therefore download one at a time.

**Measured cost.** The round one review drove `acquire_concurrently` with concurrency 3 over six fake tracks of 0.3 s each: `lossless` peaked at 3 at once (0.70 s), `hi_res` at 1 (1.81 s). Throughput only; a download job claims one item at a time today, so the product's own path was already serial. `docs/GUIDE.md` and `docs/adapters.md` say so.

**Closes when:** the stream is chosen without writing the shared session (a session per worker, or the tool asked for the stream at a quality passed to the call alone), and a test drives three hi res downloads at once to three distinct qualities. Ledger only.

---

## R-2548. A stream answer naming no sample rate reads as 44.1 kHz, so the hi res master is taken and recorded as hi res

**Found:** at review round one of #1393, U1077, 2026-12-08.

**The mechanism.** tidalapi's `Stream.parse` fills `sample_rate` with 44100 when the provider's `playbackinfopostpaywall` answer has no `sampleRate` (its own comment says the field is absent for some quality modes). `_VendoredSource._master_rate` cannot tell that default from a real 44.1 kHz, so `choose_tier` takes HI_RES_LOSSLESS and the record says `hi res`.

**Measured cost.** Driven with the installed client's own parser and no `sampleRate` in the answer: the choice was `hi_res` at 44100. If the master was 192 kHz it lands at 192 kHz and `intake land` converts it to 96 kHz as the last resort, so the library stays exportable, but a conversion happened where CD quality was there to take, and the run's report counted it hi res. Whether the live provider omits the field for HI_RES_LOSSLESS is unmeasured (it needs the live API).

**Closes when:** the probe reads the rate off the stream's manifest (`get_stream_manifest().sample_rate`, from the DASH answer) or the raw JSON, treats an absent rate as unread and takes CD quality, with a test over the real parser. Ledger only; the attended sitting that proves U1077 reads the answer once.

---

## R-2549. A landing conversion keeps the file's container rather than writing 24 bit FLAC, and an ALAC file is held rather than converted

**Found:** in the build of #1393, U1077, 2026-12-08.

**The mechanism.** The brief says a file with no other copy is resampled "to 24 bit FLAC". `intake/convert.py` keeps the container instead (FLAC stays FLAC, WAV stays WAV, AIFF stays AIFF, each 24 bit), so the tag block, a WAV's RIFF INFO list and an AIFF's text chunks are carried whole and read back; moving a WAV's ID3 frames or INFO list into Vorbis comments would translate tags, which the brief's "keeps every tag" forbids losing. An ALAC `.m4a` is not converted at all and is held with "convert it to 44.1, 48 or 96 kHz by hand".

**Measured cost.** A converted WAV or AIFF is larger than the same audio in FLAC would be. A hand dropped hi res ALAC file does not land until converted by hand; Bandcamp downloads take FLAC first, so the only producer measured is a hand drop.

**Closes when:** Phillip rules: keep the container (the conservative call taken here), or write FLAC with a tag translation tested over every frame and atom kind, and convert ALAC the same way. Ledger only.

---

## R-2550. intake land --rehearse converts a staged file in live staging, before its witness

**Found:** at review round two of #1393, U1077, 2026-12-08.

**The mechanism.** The conversion runs in `intake land` before the plan, in every mode, so the rehearsal and the live landing plan the same converted file and their digests agree. A `--rehearse` run therefore resamples the staged file in place and moves its original to `converted originals`, before `_rehearse_native` takes its witness of the staging folder, which sees the folder as converted.

**Measured cost.** None to the library or the database, which the rehearsal still does not write. A person reading "a rehearsal changes nothing live" from an older note would be told something false; the `--rehearse` help and `docs/GUIDE.md` now say the conversion happens. The tail already rewrites staged files (tags, names) before a landing, so this is the same class of write.

**Closes when:** the conversion becomes a tail step of its own before the rehearsal (its own verb, record and report line), if Phillip wants a rehearsal that touches nothing in staging. Ledger only.

---

## R-2551. A lossless file whose rate mutagen cannot read, an RF64 WAV among them, is held at landing as unread

**Found:** at review round two of #1393, U1077, 2026-12-08.

**The mechanism.** `export_rates.held_rate` holds a FLAC, WAV, AIFF or ALAC file whose sample rate mutagen cannot read, as the brief says ("a file that cannot be probed ... refuses its landing"). mutagen raises on an RF64 WAV (`ffmpeg -rf64 always`), so such a file is held with "has a sample rate that could not be read" and is not converted.

**Measured cost.** Eight other candidates were driven and none was wrongly held (AIFF-C sowt and fl32, float WAV, six channel WAV, ALAC at 44.1 and 192, FLAC 96, AIFF 24). Whether rekordbox plays or exports RF64 is unmeasured; no source of RF64 in this workflow was found.

**Closes when:** the probe falls back to ffprobe for a file mutagen cannot read, with an RF64 fixture. Ledger only.

---

## R-2552. Guards of U1077 that killed nothing on the reviews' subsets or the table

**Found:** at the reviews and the mutation table of #1393, U1077, 2026-12-08.

**The mechanism.** These guards survived a mutation on a review's subset of touched test files, or are not exercised by any test, and were not measured by the table at its 25 row cap: the per source `_tier_lock` in `acquire/vendored.py` (single threaded tests cannot see it), `landing.conversion_lock` (a second holder in the same process is not refused by a per process lock), `_copy_withheld` in doctor's `library.sample_rates`, the `OSError` branch of `acquire/cli.read_quality`, `_tiers.pop` before a probe, the bridge gate's `shown_converted`, and the native applied run's conversion warnings (the first act converts, so the applied act has none to say). The table's C3 (`LENGTH_TOLERANCE_S` widened to a tenth of a second) read zero; a test added after the pass, a conversion fifty milliseconds short, kills it when applied by hand, not re-measured by the driver.

**Measured cost.** None driven: each guard sits beside a measured one or under a path the product reaches single threaded. A regression in one of them would pass the suite.

**Closes when:** each has a test that fails without it: two processes holding the conversion lock, two threads probing at two qualities, the bridge gate's screen read for its conversion warning, an unreadable record file. Ledger only.

---

## R-2553. doctor's library.sample_rates reads every .m4a row as ALAC, so an AAC row at an odd rate would be named

**Found:** at review round one of #1393, U1077, 2026-12-08.

**The mechanism.** A collection row records its path and `SampleRate` but not its codec, so `export_rates.survey` holds every `.m4a` row to the lossless list, while a landing reads the codec off the file and holds an `.m4a` only when it is ALAC.

**Measured cost.** An AAC `.m4a` row stored below 44.1 kHz (or at 88.2 kHz and above) would be named by doctor though rekordbox may export it. No such row was measured; AAC at those rates is rare. The line is INFO and stops nothing; `docs/GUIDE.md` says an `.m4a` row is read as ALAC.

**Closes when:** the survey reads the row's file codec where the file resolves, or rekordbox's own `FileType` and bit rate tell ALAC from AAC. Ledger only.

---

## R-2554. A phone's status reads a run refused by the Trash, the rehearsal or the plan as waiting on a person, since `reason` folds every wait it has no code for into `needs_person`

**Found:** at the review of #1398, U1080, 2026-12-08.

**The mechanism.** `swipe/status.py`'s `reason` has codes only for rekordbox open and a stale backup; a last unattended run that waited on a Trash the service cannot write, a rehearsal that failed or differed, or a plan that refused reads as `needs_person`, the same code as a setting turned off or a genre waiting. U1080's live `blockers` reads only the gate's rekordbox, backup age and volume checks, so it cannot tell these apart either. Sift says `N answers waiting on the Mac`, or `N answers waiting for your OK` beside the Approve, and the Approve then gets 409 `approval-waits` naming the real cause; History carries the run's own words beside each answer.

**Measured cost.** Driven at the U1080 review with the U1036 `trash sealed` plant and the rehearsal and plan refusals through real unattended runs: the status reads `needs_person` and an empty list, and the phone offers an Approve that refuses. This was the base behaviour before U1080; U1080 no longer claims nothing is in the way there. No data is at risk: every such run writes nothing.

**Closes when:** the status carries the last run's uncovered wait as its own code (or the run's message), and Sift and the menu say it. Ledger only: a wording and a tap that refuses with its reason.

---

## R-2555. The menu bar app's words for a sync refused on a backup too old answer a reason no sync land step raises today

**Found:** at the review of #1408, U1082, 2026-12-08.

**The mechanism.** The brief asks for plain words when a pass is refused for a backup too old, so `SyncWords.refusals` keys `backup-acknowledgment-backup-too-old`. That reason is raised only by `session_ack.record_acknowledgment`, which no `sync land` step calls; a pass with an old backup stops at the acknowledgment instead, said as waiting for your approval. `tests/test_app_sync_words.py` holds each key to a reason the engine declares, not to one `sync land` raises.

**Measured cost.** None to a person: the words are never shown wrongly, only never shown. The test claims more than it checks.

**Closes when:** a pass's own refusal for backup age is recorded as a fixture and the test reads its reason, or the key is dropped. Ledger only.

---

## R-2556. The U1082 review probe and Swift mutants branch is left on origin, since the cloud proxy refuses a branch delete

**Found:** at the review of #1408, U1082, 2026-12-08.

**The mechanism.** A Swift guard is read on the App workflow from a pushed commit, so the round one reviewer and the mutation table pushed to `cloud/1408-review-probe`. Neither `git push --delete` nor the REST delete of the ref is let through by the container's proxy, so the branch stays, holding a probe test or a mutant and no work of the unit.

**Measured cost.** A stale branch on origin; nothing builds from it.

**Closes when:** the branch is deleted from a session that may delete refs. Ledger only.

---

## R-2557. The menu bar app's sync notice can be posted and pulled at once when the status read after a pass joins one begun before it ended

**Found:** at the review of #1408, U1082, 2026-12-08.

**The mechanism.** `SyncModel.start` reads status once a pass ends, and `StatusRefresher.refresh` joins a call already running. When a timed or menu open read began before the pass ended, the reading handed to `SyncWatch` predates the pass's landing gate, so a pass that ended at its landing posts its notice and, the gate absent from that reading, clears it in the same step list; the landing is then notified a minute later as `Landing approval is waiting`. On the first post from a `StuckNotices`, the post waits on the authorization callback, so a clear in the same list can run first and leave it up.

**Measured cost.** Driven at the watch with the two readings in that order by the round one reviewer; the join itself in the live app was not driven. A person sees the landing under the approval's title rather than the sync's, a minute late.

**Closes when:** the read after a pass is a fresh call rather than a join, or the watch holds the pass's landing until a reading taken after the pass ended. Ledger only.

---

## R-2558. The menu bar app keeps "the sync is waiting for your approval" up after a gate at another step is answered

**Found:** at the review of #1408, U1082, 2026-12-08.

**The mechanism.** `SyncWatch` clears the pass's notice when its landing gate leaves the glance, since the ending names that run. A pass stopped at another step's gate, `SyncEnding.waiting`, names no run, so its notice stays until the next pass starts.

**Measured cost.** Driven at the watch by the round one reviewer; no `sync_land_*` fixture produces a stop at another step's gate, so the live producer is unmeasured. A stale notification in Notification Center.

**Closes when:** the ending reads the waiting step's gate run from the summary and the watch clears on it. Ledger only.

---

## R-2559. An approval with no plain summary shows its plan only under Details, so its Approve is asked with nothing of the plan in view

**Found:** at the review of #1409, U1083, 2026-12-08.

**The mechanism.** A gate `GateSummary` has no mapping for (every gate but the
landing and the swipe apply) used to show its facts in view. U1083 moves them
under the Details disclosure, closed by default, with one line saying the
approval has no summary there, and its confirm says the plain name, then
`This changes the rekordbox library.` when the gate writes. Nothing is lost
and nothing false is said, but the person approves a write with its plan one
click away.

**Measured cost.** Driven by the review on `run_show_other_verb`. Every gate
but the landing and the swipe apply reaches the window this way, from Needs
you or Older approvals; the engine's own refusals stay the authority.

**Closes when:** each gate the app can open has a summary of its own, or the
window opens Details for a gate with none. Ledger only.

---

## R-2560. The Approve confirm on a run's second approval says the rekordbox library changes when the first was skipped and only the account is written

**Found:** at the review of #1409, U1083, 2026-12-08.

**The mechanism.** `GateScreen.confirmation` adds `This changes the rekordbox
library.` when the gate's `writes_database` is true, and the engine sets that
per verb, not per gate. On a run of two approvals, `sync.pair`'s or
`organize`'s, the account gate carries it although the account approval alone
writes the account, so after a Skip or a Dismiss of the rekordbox approval the
account's Approve still says the library changes. Base said the same in its
own words (`This writes the rekordbox database`).

**Measured cost.** Driven by the review on `sync.pair` with the app's exact
call: Skip on `sync.pair.rekordbox`, then Approve on `sync.pair.account`
said the library changes and the engine reported 0 added and 0 taken off in
rekordbox. The person is told of a write that does not happen; nothing is
lost.

**Closes when:** the engine says per gate whether the answer writes the
database, and the confirm reads that. Ledger only.

---

## R-2561. The backup check window still shows the sync ending's own lines in view, acknowledgment, pass and a terminal command among them

**Found:** at the review of #1409, U1083, 2026-12-08.

**The mechanism.** U1083 rewords the backup check in the approval window
(`GateView.acknowledgmentView`): its heading, its sentence, its button and the
check's result. Below them the window shows `sync.lines` in view, the
`SyncEnding.lines` of the stop, which read `Sync stopped at the backup
acknowledgment`, that the pass waits on the backup acknowledgment, and the
engine's steps naming `crate session ack`. The brief asks that window to stop
saying acknowledgment and pass. `SyncEnding.lines` is U1082's (#1408), whose
brief moves the ending's ids, exit status and the engine's steps under a
Details disclosure.

**Measured cost.** Driven by the review with the `sync_land_acknowledgment`
fixture: the words are shown, nothing false is said and nothing is lost. A
wording gap only.

**Closes when:** the ending's lines read in plain words with the engine's
steps under Details, which U1082 does; the backup check window then shows
them as they are. Ledger only.

---

## R-2562. The plain words walk reads the window's sections and the menu, not the lines the window appends from the app's own models

**Found:** at the review of #1409, U1083, 2026-12-08.

**The mechanism.** `PlainWordsTests.testEveryFixtureIsPlainOutsideDetailsAndKeepsEveryIdUnderIt`
walks `DetailSections.of` over every status fixture, with a good reading and
after a failed one, and every menu title. The Cratekit window also appends
lines the views build from the app's own models, the schedule's, the sync
pass's progress and ending, the swipe service's, the stuck apply's, the phone
reach sentences and the last Dismiss, and the approval window shows the sync
lines at the backup check; those are tested where they are made, not by this
walk, so a new string there is not held to the vocabulary.

**Measured cost.** None driven; a coverage gap in a test, maintainer facing.

**Closes when:** the window's appended lines are built in the engine as one
list per section and the walk reads that list. Ledger only.

---

## R-2563. A killed backup driver holds Back up now, the swipe review and Sync as a backup running, with no step from the app

**Found:** at the review of #1407, U1081, 2026-12-08.

**The mechanism.** The app reads a backup as running whenever the glance's
`jobs_running` names `backup.run` (`BackupAvailability.of`, `libraryLine`,
`SwipeReviewOutcome.held`). A `crate backup run --job` driver killed mid item
leaves its job `running`, and the glance reads it so until something
reconciles it (R-2083). Back up now then reads `Backing up...`, the menu's
Library line says a backup is running, and the review says `A backup is
running`, with no step named in the app. Sync and the app's own apply were
held the same way before this unit.

**Measured cost.** Driven by the review with a real `backup run --job` child
killed by SIGKILL over a sleeping rclone stand in: the job stayed `running`,
the glance listed it, and the app's queue call returned `running`, so the app
followed it as under way. A person is told a backup runs when none does, and
cannot start one from the app until `crate job show` or `crate backup run
--job` reconciles the job. The brief requires the button disabled while the
glance names a running backup, so the fix lies in R-2083's reconciliation.

**Closes when:** the glance reconciles a dead driver's job before naming it
running (R-2083), or the app offers the job's drive line, which the driver
lock makes safe, when a backup it reads as running has had no progress for a
set time. Ledger only: it widens R-2083, which owns the cause.

---

## R-2564. A swipe apply answered in the gate window and a backup running do not hold each other, in the app or at the verb

**Found:** at the review of #1407, U1081, 2026-12-08.

**The mechanism.** Back up now holds against the app's own apply and the
review (`BackupHolds`), but the gate window's Apply on a `swipe.apply` run,
which writes the live database, checks no running job and no backup, and
neither `crate swipe apply` nor `crate backup run` checks for the other the
way `sync_land.preflight` checks for a backup driver. A database snapshot
could be taken while an apply writes the live database, the kind of copy the
backup verb already refuses to take while rekordbox runs. A phone's Approve
starting an apply during a manual backup is the same gap.

**Measured cost.** Not driven: reachability and cost are unmeasured. It needs
both backups fresh, a review brought to its gate, and Apply clicked while a
backup started from the app or the terminal runs.

**Closes when:** the swipe apply refuses while a backup job is running and the
backup's database portion refuses while a database write holds its lock, or
the gate window holds Apply while a backup runs. Ledger only until driven.

---

## R-2565. Several phones Tailscale names only by localhost read "A phone, a phone and a phone are off Tailscale"

**Found:** at the review of #1415, U1084, 2026-12-08.

**The mechanism.** `TailscaleStatus.name` says a peer with no MagicDNS label and a host name of `localhost` as `a phone`, and `PhoneReach.sentences` lists every offline iOS peer by name, so two or more such peers repeat the words.

**Measured cost.** Driven on hand made status fixtures with three iOS peers offline and no `DNSName`, an empty one or a null one: the sentence reads `A phone, a phone and a phone are off Tailscale`. Awkward, not false. Whether Tailscale ever reports an iOS peer with no `DNSName` was not measured; the sitting 122 read had one.

**Closes when:** the list counts repeated unnamed phones (`2 phones`), or a status read at a sitting shows every iOS peer carries a `DNSName`. Ledger only.

---

## R-2566. A track the account may not stream at either quality still stops every hi res pass with the sign in step

**Found:** at the review of #1416, U1085, 2026-12-08.

**The mechanism.** U1085 reads one 401 on a track's stream as the track's own
refusal (R-927), but keeps a second refusal on the same track a dead session,
as the card and the build thread's instruction ask. Under `hi_res`, the
default, the probe's refusal is that one: the track is taken at CD quality,
and when the provider refuses the CD quality stream too, `AdapterAuthFailed`
blocks the job as `auth-failed` with the sign in step. Track 176357803, the
one A260 measured at sitting 122, was refused at both HI_RES_LOSSLESS and
LOSSLESS, so it is this case. Driven by the review on the suite's own fakes
(`playbackinfopostpaywall` and `playbackinfo` both refused for one track):
three drives with a fresh session between each all exit 40 `auth-failed`, the
job stays blocked. The same input before U1085 behaves the same; the branch did
not cause it, it does not close it.

**Measured cost.** Every hi res pass over a playlist holding such a track stops
before its gate with a sign in nobody needs, R-927's own cost, until the job is
cancelled and the pass requeued at `lossless`, where the one refusal is the
track's and it is skipped. The card's live verification with 176357803 will not
reach its gate.

**Closes when:** a second refusal on the same track is judged by the same
confirming lookup U1085 asks before the first (one more lookup of the track
succeeding means the session is alive), so a track refused at both qualities is
declined and named, while a dead session still fails that lookup and stops the
run. It earns an issue: a pass a DJ runs daily cannot finish (board bar c).

---

## R-2567. The confirming lookup reads a 503 or a 404 as a dead session, and four of its five guards kill no test

**Found:** at the review of #1416, U1085, 2026-12-08.

**The mechanism.** Before a refused stream is read as the track's own (R-927),
`_VendoredSource._answers_now` looks the track up once more. A park, a rate
limit, a refusal of the product's own and a defect propagate; any other failure
returns False, so the stream's 401 is raised as `AdapterAuthFailed`. A 503 or a
404 on that one lookup therefore stops the pass as `auth-failed` with the sign
in step, though the provider was down or the track had gone. And of its five
guards only the confirm itself kills a test: removing the rate limit re raise
turns a 429 on the confirm into `auth-failed`, driven by the review, with no
suite test failing; the two park checks cover each other.

**Measured cost.** Driven on the suite's fakes by review round two. The same
input on `main` stops the pass the same way, since the 401 alone did, so U1085
did not cause it. How often a 5xx or 404 lands on exactly that lookup is
unmeasured without a live provider.

**Closes when:** only an authentication shaped confirm failure reads as the
session's, a transient one propagates so the track is retried, and a 404 is
read through `classify_unavailable`; and a drive test pins a 429 on the
confirm to a finished job. Ledger only: the remedy is wrong in a rare case the
branch did not make worse.

---

## R-2568. A repair test asserts a fresh file's inode is above the two million bound, and fails on a Linux container whenever new files take low inodes

**Found:** at the build of #1416, U1085, 2026-12-08.

**The mechanism.** `tests/test_repair_rows.py::test_an_id_above_the_bound_that_is_the_files_inode_is_not_random`
writes a file and stores its real inode as the row's file id, then expects the
plan to read it as above the volume's bound of 2,000,000. On the cloud
container's disk, new temporary files take whatever inodes the allocator hands
out: about 712 thousand at the time of this build, so the id is within the
bound and the test fails. It passed in the baseline and in two full battery
runs of the same session, and failed alone, in the mutation driver's null
control and in the final battery, on this branch's tree and on `origin/main`'s
alike; nothing the branch touches is imported by it.

**Measured cost.** Maintainer facing: a cloud battery or a mutation batch
reports it newly failing, or refuses the batch, for a reason that is the
machine's. The `cloud_battery.py` calibration cannot list it, since it passes
when it was measured.

**Closes when:** the test makes its file's inode stand above the bound by
construction (a patched `stat` or an inode chosen for the check) rather than
reading what the disk allocated. Ledger only.

---

## R-2569. An account whose every stream is refused while its lookups answer declines every track of a hi res pass

**Found:** at the review of #1420, R-2566, 2026-12-08.

**The mechanism.** R-2566 lets each refusal of a track's stream ask its own
confirming lookup (`_VendoredSource._judge_stream`), so under `hi_res`, the
default, a track refused at both qualities is declined as
`unavailable-permanent` while `tracks/{id}` answers. Before it, the second
refusal stopped the job with the sign in step, which incidentally stopped a
pass whose every stream was refused. The review drove that case on the suite's
own fakes through `crate acquire download` and a job resume, every
`playbackinfo` and `playbackinfopostpaywall` refused with a 401 and every
lookup answering: the branch ends the job succeeded with all three tracks
skipped and "no sign in is needed"; the base exits 40 `auth-failed`. Under
`lossless` both skip all three, as R-927 already did.

**Measured cost.** None measured: whether the provider ever refuses every
stream with a 401 while lookups answer (a lapsed subscription, say) has not
been driven, since no container may call it. If it does, a whole pass marks
every track refused for good, never requeued (`docs/adapters.md`), and says no
sign in is needed.

**Closes when:** a source that has served no stream, or that sees several
refusals in a row on different tracks, reads the next refusal as the
session's, so an account that lost streaming stops the pass while one track
the account may not stream is still declined.

---

## R-2570. a pairing playlist whose move into Pairings failed is never filed there, and the failure names nothing written

**Found:** at the review of #1423, U1087, 2026-12-09.

**The mechanism.** `from_sets.apply` moves a playlist into the `Pairings` folder only on the run that made it. If the move raises, the playlist is recorded and stays at the account root; a rerun reuses it and never moves it, and `crate organize` may then file it in `Mine`. The raise reaches the person as `internal-error`, naming nothing that was written, where `export set` says what a failed run wrote part way.

**Measured cost.** Driven at the review through the fake account: the rerun placed only the related playlist. The provider refusing a move (`tidal_account.move_to_folder`) was not driven live.

**Closes when:** a reused pairing playlist the record says was made by this verb and that no folder holds is moved on the next run, and a failure part way says what was written.

---

## R-2571. setbuild --from-sets fails all of MixesDB as a layout change when its search passes 200 hits, and asks for a retry that cannot help

**Found:** at the review of #1423, U1087, 2026-12-09.

**The mechanism.** `mixesdb.searched` reads at most four result pages of 50 and raises `LayoutChanged` past them, so the whole source is a `layout` failure; with set79 holding no set the verb refuses `setbuild-sources-unread` with a retry later remedy, which the same hit count never cures, and with set79 holding sets every MixesDB set is dropped behind a warning. A search whose every hit is a page with no Tracklist section fails the same way, as it did before the bound.

**Measured cost.** Driven at the review with fixture answers through the verb. Whether a live anchor's full text search passes 200 hits is unmeasured, since no live page is fetched in the cloud.

**Closes when:** the reader keeps the sets it read up to the bound and the report names what was cut, with its own failure word rather than `layout`.

---

## R-2572. setbuild --from-sets reads any refusal of the Extended Mix ask as no Extended Mix, and takes the original

**Found:** at the review of #1423, U1087, 2026-12-09.

**The mechanism.** `from_sets.matched` asks for a neighbour with no named version as the Extended Mix first and, when that row is unmatched, as the original. An unmatched row is any of `export set`'s refusals: no hit, several exact candidates, a full page, an ambiguous title, an unreadable row. So two exact Extended Mix tracks (an album and a compilation copy) make the playlist take the original.

**Measured cost.** Driven at the review with two exact Extended Mix hits: the close playlist got the original, with nothing left out and no warning; the item's `asked_as` now says `original`. A live provider answer with duplicates was not driven, though `docs/cutover.md` records the same track on an album and a compilation.

**Closes when:** the fallback runs only when the Extended Mix search found no exact candidate at all, and any other refusal is named on the gate.

---

## R-2573. setbuild --from-sets drops a set79 set it read but could not place the anchor in, without a word

**Found:** at the review of #1423, U1087, 2026-12-09.

**The mechanism.** set79's track page lists every set that played the anchor, so each of those sets played it. `pairings.found_in` keeps only a set whose tracklist names the anchor by `is_anchor`; a set crediting it differently ("R. Vale"), or whose tracklist block holds no rows, is dropped and set79 still reads as answered. A search link that does not read as `Artist - Title` gives no track page, and `setbuild-no-sets` then says neither source lists a set.

**Measured cost.** Driven at the review on the fixture pages: each case drops the set with set79's failure empty, and the third refuses with a message that is false for that page. The live layout is assumed by design (U1087's record), so whether a live page produces it is unmeasured.

**Closes when:** a set a track page lists and the reader cannot place the anchor in is named in the report, and the attended run that records the live pages settles the search link's shape.

---

## R-2574. doctor names setbuild among the verbs a missing provider credential stops, though only --from-sets needs it

**Found:** at the review of #1423, U1087, 2026-12-09.

**The mechanism.** A verb that writes must declare a doctor check (`tests/test_cli_contract.py` conformance 8), and checks are declared per verb, so `setbuild` declares `credential.provider` for `--from-sets` and doctor lists plain `setbuild` under that row.

**Measured cost.** Driven at the review: under the full profile, `setbuild` is in the row's `verbs_requiring`. No run is stopped: doctor checks feed the report only.

**Closes when:** a check can be declared for one mode of a verb, or doctor's wording says which mode needs it.

---

## R-2575. setbuild --from-sets identifies tracks by artist and title alone, so a remix is its original, and reads the anchor's artist by substring

**Found:** at the review of #1423, U1087, 2026-12-09.

**The mechanism.** `pairings.track_key` folds artist and title with the version dropped, as the brief's "merged by artist and title" says, so a remix anchor shares its original's record and playlists, and a remix and its original played near an anchor merge into one neighbour under the first version named. The folded key also joins `A` + `B C` and `A B` + `C`. `is_anchor` accepts an entry whose artist contains the anchor's or is contained in it, character by character, so `Vale` reads as `Rowan Vale`. One performance listed on both sources counts as two sets, and two anchors sharing a title make two playlists of the same name.

**Measured cost.** Each driven at the review on hand built sets; none on live tracklists, so how often a live anchor meets one is unmeasured.

**Closes when:** the merge keeps versions apart where a tracklist names two, the artist test compares whole names, a set listed on both sources is counted once, and a playlist name carries the artist when a title is shared.

---

## R-2576. setbuild --from-sets warns about a taken pairing playlist only from the mark record, not sync's cursor or an open job

**Found:** at the review of #1423, U1087, 2026-12-09.

**The mechanism.** `from_sets._taken_warnings` warns that tracks a rerun adds to a reused pairing playlist will not download only when `sync.playlists.taken_ids` holds the playlist. Sync also leaves a playlist out when its cursor records a succeeded job for it (`recorded`), or while a job is open (`in-flight`), and the gap between a job's success and its mark is the same shape.

**Measured cost.** Driven at the review: a succeeded playlist job reconciled into the cursor, then a rerun adding one track; the gate showed `add 1` with no warning while `exclusion()` answered `recorded`. Whether that track is then lost, or reaches the library through `sync pair`'s twin hold, was not driven.

**Closes when:** the warning reads every reason sync's `exclusion` would give for the playlist, or a rerun's additions are proven to download by another path. Ledger only: the write is made and named; what is unmeasured is whether a later pass downloads it.

---

## R-2577. A review question answered for the other version after its playlist is marked has no path to a download, so the leftovers log names the track for good

**Found:** at the build of #1426, U1088, 2026-12-09.

**The mechanism.** Since U1088 `sync mark` settles a track whose version
question is still open as asked, and takes its playlist. The existing review
path that downloads the other version is `intake missing` on the next pass,
which lists an offered row answered rejected; but a taken playlist is never
swept again (and `sync unmark` does not make `sync all` offer it), so no pass
lists that track. `crate sync leftovers` keeps the entry and says it was
answered for the other version and that no pass downloads it while the
playlist stays marked (`src/cratekit/sync/leftovers_cli.py`, `OTHER_SAID`).

**Measured cost.** Driven in `tests/test_sync_leftovers.py`
(`test_a_question_answered_for_the_other_version_after_the_mark_says_so`): the
answer is recorded and the track stays in the log; nothing queues it. A DJ who
answers a question after the marks gets the other version only by downloading
it by hand. The crate-sync skill answers every question before the marks, so
an attended pass does not reach it.

**Closes when:** a rejected answer to a question the leftovers log holds queues
the wanted version for download (for example `sync leftovers` offering the
tracks as a list `acquire download` takes, or the mark planning them), and the
entry leaves once it lands.

---

## R-2578. A mark writes a playlist's leftovers before its taken entry, so a record write that fails between them leaves entries for a playlist not taken

**Found:** at the review of #1426, U1088, 2026-12-09.

**The mechanism.** `apply_pass` in `src/cratekit/sync/mark_cli.py` writes each
playlist's leftovers (`log.settle`) inside `take`, before `record.take`, so a
playlist is never taken over tracks the log does not name. If `record.take`
then fails, the failure names what was taken, and the log holds entries for a
playlist that was not.

**Measured cost.** Not driven: no producer of a `record.take` failure after a
successful log write under the same lock directory was found. The stray
entries show in `crate sync leftovers` until the playlist's next mark, which
replaces them, or an unmark.

**Closes when:** the two writes are one, or a failed take drops the entries it
just wrote. Ledger only.

---

## R-2579. A pair joins a queued track to the one row landed since its job, unaware of an older copy whose ISRC is in its file alone

**Found:** at the review of #1428, U1090, 2026-12-09.

**The mechanism.** `pair_plan._owned`'s last step (U1090) reads only the rows standing intake landings made since the job holding the track was queued. A library row from before the job that carries the same ISRC in its file alone, with an empty ISRC column and in no INBOX playlist, is read by no step, so one landed row answers alone and joins the twin rather than reading `ambiguous`.

**Measured cost.** Driven with a fixture at review: row 7 predating the job and row 8 landed since, both with the ISRC in the file only, gave `['1', '8']` and no ambiguous warning. No producer was driven: the job's own route runs `intake missing`, which likely calls such a track owned, so a second copy needs a landing run by hand. The cost is a duplicate nobody named, not a lost track.

**Closes when:** the step, or the library's ISRC index, reads file ISRCs of rows outside the landing window for a code it finds once, or a test shows `intake missing` always calls the older copy owned. Ledger only.

---

## R-2580. The pair's read of rows landed since a job has no end while the job's track never lands

**Found:** at the review of #1428, U1090, 2026-12-09.

**The mechanism.** `_Reader.landed_since` reads the file of every live row standing landings made since the earliest pair job holding a lacking track was queued. A succeeded job whose track no store sells stays in `pair_jobs`, so each later `sync pair` reads the files of every row landed since that job, a set that only grows, since the native landing leaves the ISRC column empty.

**Measured cost.** Driven at review: six landings after one held job meant six file reads in one plan. Each file is read once per plan. The time on the real library, a few hundred files after months, is unmeasured.

**Closes when:** the native landing writes the ISRC it read into the row's column (and a backfill), so `by_isrc` answers and no file is read, or the window ends at a bound such as the job's own final state. Ledger only.

---

## R-2581. A pair job cancelled after its track landed by another route lets sync pair queue the track again

**Found:** at the review of #1428, U1090, 2026-12-09.

**The mechanism.** The new step (U1090) is asked only for a track some pair job still holds, a job that has not failed or been cancelled. A track landed by a route other than its job's, whose job is then cancelled before the next `sync pair`, is held by no job, read by no step if its landing named no INBOX playlist, and queued again. `sync land`'s left open check recommends cancelling stale jobs.

**Measured cost.** Driven at review: cancelling the job after such a landing gave `queued ['t40']`, the same on `main` before U1090. Whether the new job downloads the track again, or `intake missing` calls it owned, is unmeasured. The left open line now says to leave the job open until the next `sync pair`.

**Closes when:** the step also reads tracks a cancelled pair job held, or a cancel names the tracks a landing since already brought in. Ledger only.

---

## R-2582. The intake aging report bands a name dated by month word alone from the month's first day

**Found:** at the review of #1430, U1091, 2026-12-09.

**The mechanism.** An INBOX account playlist named `Melodic and Deep nov 26`
says only its month, so `report intake-aging` dates it 2026-11-01 and says
"at most 38 days old, its name giving the month only". One landed on the 30th
is banded stale up to a month early. Before U1091 the name carried the day.
A front date on or after that first day wins and is claimed exact, as a set's
posted day should, so an account playlist named `12_05_26 lisa` landed on the
9th reads 4 days old, not 0. A lower case `mar 22` at the end of a name typed
by hand is now read as a date too; no such name was driven.

**Measured cost.** A playlist can show as stale or expired before it is, said
as a bound and never as its age. Nothing is moved or removed by this report;
`inbox rotate` ages by the landing record.

**Closes when:** the report reads the landing record's day for a playlist a
landing named, as rotation does, or Phillip accepts the bound. Ledger only.

---

## R-2583. A label's new releases playlist still ends in its ISO day, 2026 new 2026-10-03

**Found:** at the review of #1430, U1091, 2026-12-09.

**The mechanism.** `label/dated.py` names a label's dated playlist
`<Label> <year> new <YYYY-MM-DD>`, a date appended to a playlist name, which
Phillip's words for U1091 cover. The brief named only the INBOX and set names,
and `label dated` ages these playlists by the day in the name
(`labels.new_playlist_age_days`), which a month word cannot give.

**Measured cost.** None from the change: the label playlists keep the form
they had. Taken conservatively, unchanged, since a month word would cost the
age check its day.

**Closes when:** Phillip says whether label playlists take the month word too,
which needs the age read from somewhere other than the name. Ledger only.

---

## R-2584. The set name form before U1091, ending 2-26, is still tried by every reader

**Found:** at the build of #1430, U1091, 2026-12-09.

**The mechanism.** `batch_name.old_set_month_word` and `old_set_playlist_form`
write nothing; `set_playlist.playlist_names` returns the old form after the new
one, so `set_common._names_for_job`, `set_playlist.name_found` and through them
`export set`, `export set --rename`, a set landing's INBOX playlist and its
account archive still find a set playlist named before U1091.

**Measured cost.** None to a person: two extra candidate names per lookup. The
code is kept only while a playlist made in the old form can still be looked up
by a set job with no frozen name.

**Closes when:** no frozen name and no open set job holds the old form, then
the two functions and the second element of `playlist_names` are removed
(METHOD's Retired code goes). Ledger only.

---

## R-2585. An adds only landing into a gapped playlist renumbers rows already there, unrehearsed and counted as no change

**Found:** at the review of #1429, U1092, 2026-12-09.

**The mechanism.** `commit_guarded` runs the adds only check
(`rb_adds_only.assert_adds_only`) before `close_gaps`, which renumbers the
`TrackNo` of every membership in a playlist the commit touched so it reads 1
to N (U958). When a landing adds to a playlist that already holds a gap (an
INBOX playlist or Analyze, after a removal made before U958 or a hand removal
in rekordbox), the gap closing rewrites positions of rows that existed before
the run. `land_native.classify` cannot see the gap, so the gate reads
`adds only, not rehearsed` and 0 changes, and the backstop, which ran first,
does not refuse it.

**Measured cost.** Driven by the round one review on a disposable copy: a gap
made with SQL in Analyze, then an adds only landing applied with no rehearsal;
both existing memberships' `TrackNo` moved (1 to 0 on the marked row, 2 to 1
on the live one). Order is kept, and `gap_violations` proves the result from
SQL, so no row or order was lost; the cost is a gate that says no change while
existing positions are rewritten unrehearsed. The real producers (45 of 737
live playlists were gapped on 2026-11-24) cannot be driven in a container.

**Closes when:** the classifier counts the planned gap closing in each
playlist the landing adds to as changes (read from SQL with the plan, so the
rule requires a rehearsal), or the gap closing is declared order preserving
and exempt in the rule, CLAUDE.md and the gate's words. It earns an issue as a
write to existing rows the product reports as none (METHOD's board bar, b).

**Closed 2026-12-09, R-2585 (issue #1441).** The plan reads each playlist
there the landing adds to and counts every held row the closing up would move
as a change, so the rule requires a rehearsal; under an adds only mark the
writer refuses a closing up that moves a row the run did not make.

---

## R-2586. label sync --go lands with no rehearse step, so a native landing the rule requires a rehearsal for stops at its apply

**Found:** at the round two review of #1429, U1092, 2026-12-09.

**The mechanism.** `crate label sync --go` (`cli/label_sync.py`) takes a
label's purchases to `intake land` and prints the decide and apply that answer
its gate, with no rehearse step. Under the rehearsal rule (U1092) an apply of
a native landing the rule requires a rehearsal for (a change, a large plan, an
unproven landing, or write code changed since its last equal rehearsal, which
the whole package fingerprint makes true after most merges) is refused
`rehearsal-required` until the landing is rehearsed.

**Measured cost.** Read, not driven natively, since no native label sync
fixture exists. Nothing is written: the refusal names its remedy, rehearse
with `--rehearse` and answer again, so the cost is a step the printed commands
do not name.

**Closes when:** `label sync --go` runs `tail.rehearse` before the landing as
`sync land` and `sync bandcamp` do, or prints the rehearse step. Ledger only:
the refusal blocks nothing a named step does not clear.

**Closed 2026-12-09, U1093 (issue #1439).** `label sync --go` rehearses its
landing with `intake land --rehearse --if-required` before planning it, on a
native intake tree, and its printed tail names the step there.

---

## R-2587. The filing after a landing and the owned hearts alone are written outside the rehearsal rule and its adds only mark

**Found:** at the review of #1429, U1092, 2026-12-09.

**The mechanism.** U1092 puts the native landing's own commit on the
rehearsal rule and marks its handle adds only. Two writes answered by the same
gate are not on it: the filing after the commit (`filing.file_landed`, adopt's
`file_plan` on its own handle, scoped to the rows the landing made) and the
pass's owned hearts placed with nothing downloaded (`land_native._place_owned`),
which `--rehearse` refuses as not built. Both run as they did before U1092,
unrehearsed and unmarked.

**Measured cost.** None measured: neither was rehearsed on the base either,
the filing touches only rows the landing made, and the owned hearts' Pink on
an existing row was never rehearsed. Read, not driven, by the round one
review.

**Closes when:** both writes classify their plans and carry the adds only
mark, with the rest of the verbs on the follow on card. Ledger only: not a
regression and no cost was measured.

**Half closed 2026-12-09, U1093 (issue #1439).** The owned hearts alone are
on the rule as their own verb, classified, rehearsed on a copy by `intake land
--rehearse` and marked adds only. The filing after a landing is on #1443
(U1094).

---

## R-2588. An Approve of the rekordbox pair gate in the menu bar app writes the twin playlists with no rehearsal on a copy, which a landing approved there needs

**Found:** at the build of U1089, #1427, 2026-12-09.

**The mechanism.** The app records Phillip's Approve on `sync.pair.rekordbox`
as `app`, bound to the digest it showed, under that gate's own rules: the
backup acknowledgment under five days, rekordbox closed, and the plan's lists
read again before anything is written (`pair_check.check`). A landing
approved in the app is also refused unless a rehearsal on a disposable copy
matched (U964); `sync pair` has no rehearsal mode, and the attended
crate-sync step rehearses it by hand on a copy. The write adds and removes
rows in the twin playlists only, never in the collection.

**Measured cost.** None driven; a design choice, put to Phillip on the card
as a question with this option recommended and taken.

**Closes when:** Phillip confirms it, or asks for `sync pair --rehearse` and
an app refusal without a matching one, a card of its own.

---

## R-2589. The app's Sync plans the paired playlists under the pass's one default call ceiling, so a large set of pairs may go unplanned on every Sync

**Found:** at the review of the U1089 branch, #1427, 2026-12-09.

**The mechanism.** `crate sync land --pairs` dispatches `sync pair` inside
the pass's own command scope (a nested scope yields the outer one), and the
menu bar app's Sync gives no `--calls`, so the pass and the pair plan share
`[provider] calls_per_command` (500 by default). A pass that spends its
ceiling on its own steps, or a plan of many pairs, parks the pair step: the
pass ends as it would, with a `warn` row and `summary.pairs.state`
`not-planned`, and nothing is planned for the pairs.

**Measured cost.** Not driven. The cutover record (A88, 2026-11-07) counted
773 calls for a quiet plan of 183 pairs, above the default ceiling; Phillip's
configured ceiling and pair count today are unmeasured here. The night pass
is held to its own line the same way. The report is honest (the row names the
stop), so the cost is a pair sync that waits for an attended `crate sync
pair`, never a false report or a write.

**Closes when:** the pass gives the pair step a ceiling of its own sized to
the pairs (as `pair_calls` already estimates), or the app passes one, and a
pass over a few hundred pairs is shown to plan them.

---

## R-2590. A leftover answered for the other version that a pass's download refuses for good is listed and downloaded again at every pass

**Found:** at the review of #1436, R-2577, 2026-12-09.

**The mechanism.** `to_download` in `src/cratekit/sync/leftovers.py` joins
every asked entry whose question a person answered for the other version to
the next pass's `intake missing --run` list. When that pass's download
refuses the track for good (lossy only, not found), the entry stays asked
and answered, so the following pass joins it again, and `crate sync
leftovers` still says a pass downloads it.

**Measured cost.** Driven by the review through `intake missing --run`: pass
one listed the track, its download declined it `lossy-refused`, and pass two
listed it again. One futile download per pass and a land warning that counts
it, with nothing lost; `sync land` itself was not driven.

**Closes when:** a joined entry whose track a later pass's download refused
for good (`acquire.cli.settled_for_good` over that pass's download jobs) is
left out of the join and said so in `sync leftovers`, or turned into a
refused entry. Ledger only: the cost is a repeated refusal, never a lost or
wrong track.

---

## R-2591. A continued pass's listing is refused once a leftover question is answered between its two listings

**Found:** at the review of #1436, R-2577, 2026-12-09.

**The mechanism.** `intake missing --run` writes a run's list and refuses
rather than replaces one that holds anything else (`_written_or_refuse` in
`src/cratekit/intake/missing_cli.py`). Since R-2577 a run's list also holds
the leftovers log's entries answered for the other version, read afresh at
each listing, so answering such a question between a pass's first listing
and `sync land --pass-run`'s relisting changes the list and the relist is
refused `intake-list-unusable`. The class predates R-2577: answering one of
the run's own questions between two listings refuses the same way.

**Measured cost.** Driven by the review through `intake missing --run`
twice over one run with a rejection between. The continued pass stops at
its listing naming the changed list; moving the old list aside and running
again lists both. Rare: the crate-sync skill answers the pass's questions
before the marks, and a continuation follows a stop.

**Closes when:** a relist takes the rows an earlier list of the same run
already holds as fixed (for a joined row, its `playlist` provenance) and
joins only what is new to a list of its own, or refuses naming the answer
that changed it. Ledger only.

---

## R-2592. A favorites add whose genre half cannot be predicted keys its rehearsal on no genre gap, so a gap made after the rehearsal is closed live under an equal verdict

**Found:** at the review of #1443, U1094, 2026-12-09.

**The mechanism.** `favorites/add_cli.py` keys a rehearsal on the plan's
digest and the gaps its commits would close (`rehearsal_digest`). The genre
half's gaps are read on the Favorites playlists `add.predict_genre` names in
`into`, which is empty when the genre half cannot be predicted (All Favorites
holds no live track until the placement fills it). Such a plan is counted a
change and rehearsed, but a gap made in a genre Favorites by hand between the
rehearsal and the apply leaves the key unchanged, so the verdict reads
`equal` and the live commit closes that gap with no rehearsal of the move.

**Measured cost.** Driven by the round one review with a gap made by SQL
(its `test_h16`): one held membership moved from place 3 to 1, unrehearsed.
Track order is kept and nothing is lost. The producer needs the library's
first favourite ever and a change in rekordbox between the two commands;
neither was driven against rekordbox.

**Closes when:** an unpredicted genre half keys on `write.numbers.held_moves`
over every live genre Favorites playlist under the tree root. Ledger only: no
row is lost and the order holds.

---

## R-2593. The landing hands its hearted rows to the filing's reading, and the reading's root filter and namesake rule are untested

**Found:** at the review of #1448, U1096, 2026-12-10.

**The mechanism.** `land_native.native_planner` passes `hearted`, `hearted_targets` and `source_fills` to `filing.read`; the reading's genre branches are tested by `_genre_into` directly, so passing none of them through the planner kills no test. In `adopt.filing_rule._found` the filter on the tree's root, and in `_inserted` the rule that a membership is held only when every namesake playlist holds it (`not all` read as `not any`), each survive a mutation, since no fixture holds two folders or playlists of one name.

**Measured cost.** None to a library: a reading that misses a genre Favorites reads adds only, and the guarded writer's adds only mark then refuses and rolls back the genre half's commit, said as `landing-favorites-not-filed` (tested). The review drove an owned heart through the planner at `ff03a72f6` and it was counted; no suite holds that drive.

**Closes when:** a test lands a pass whose owned heart joins a gapped genre Favorites, and one files into a tree holding two namesake playlists. Ledger only.

---

## R-2594. The guards on a landing rehearsal's filing on its copy, and on adopt apply's rehearsed write, kill no test

**Found:** at the review of #1448, U1096, 2026-12-10.

**The mechanism.** The review's round two removed each of these alone against 254 tests and none failed: `apply_cli._rehearsed_write`'s refusal of a genre half that read back otherwise, `_refuse_unplaced_rehearsed`, the `intake-rehearsal-not-filed` warning `land_cli._rehearse_native` carries for a filing the copy did not file and for a genre half it did not add, `filing.file_rehearsed` run unmarked, and its collection cache reset after the copy.

**Measured cost.** None driven: each guards the rehearsal's own report or its fidelity to the live run, and the live run keeps the adds only mark, its read back and the `landing-not-filed` and `landing-favorites-not-filed` warnings, which are tested. A rehearsal with one of them removed could read cleaner than its live run will.

**Closes when:** a test drives each: a copy whose tree cannot place a row, a genre half on the copy that reads back otherwise, a filing refused on the copy, and a collection read after a rehearsal. Ledger only, since the live path's own guards are tested.

---

## R-2595. The approval window offers Approve on the rekordbox pair gate whose verdict reads none, and the engine then refuses it

**Found:** at the build of #1447, U1095, 2026-12-10.

**The mechanism.** The menu bar app reads a gate's rehearsal verdict, and
disables Approve over one it may not apply, only on the landing's gate
(`app/Sources/CrateEngine/GateScreen.swift`, `name == landingGate`). The
rekordbox pair gate now carries `rehearsal_verdict` too (U1095), shown among
its facts, and the pass rehearses before it leaves the gate waiting, so the
window normally reads `equal` or `skipped`. When the pass could not rehearse
(`summary.pairs.rehearsal.verdict` `failed`), the window still offers
Approve, and the engine refuses it `rehearsal-required`, writing nothing.

**Measured cost.** Driven in `tests/test_sync_pair_rehearsal.py`: the
refusal, nothing written. A tap that cannot succeed, said after the tap
rather than before. No Swift change was made, as the card allows.

**Closes when:** the app reads the verdict on `sync.pair.rekordbox` as it
does on the landing's gate, a card of its own. Ledger only.

---

## R-2596. A pair run left waiting is planned and rehearsed again on every pass, a disposable copy of the database each time

**Found:** at the review of #1447, U1095, 2026-12-10.

**The mechanism.** `crate sync land --pairs` plans an unanswered pair run
again in place (U1089) and then rehearses its rekordbox half under that run
(`cli/sync_pair_step.rehearse`) whenever the rule requires one. A pair plan
that changes what a twin holds and waits unanswered across several passes is
therefore rehearsed on each, each rehearsal copying the database into a
scratch area and removing it. The verdict and the record are the same each
time.

**Measured cost.** Driven at the review: an extra copy and its integrity
check per pass, removed after; nothing written live, no wrong verdict. Not
timed on a real library.

**Closes when:** the pass reads an equal rehearsal of the same digest and
today's write code before it rehearses again, or Phillip says the copy is
cheap enough. Ledger only.

---

## R-2597. An INBOX playlist landed before U175 whose account name itself ends in an ISO date reads as Cratekit's dated form, and playlist redate rewrites the account's own date

**Found:** at the review of #1452, U1097, 2026-12-10.

**The mechanism.** Before U175 an account playlist's INBOX name was the
account's name exactly. `batch_name.old_inbox_form` reads `<name> YYYY-MM-DD`
by rebuilding the form, which cannot tell a date Cratekit appended from one the
account's own name ended in, so `Weekly 2026-10-27` landed before U175 would be
planned as `Weekly oct 26`. The landing record's date and the playlist's row do
not say which it was.

**Measured cost.** Not driven: no landing before U175 with such an account name
was produced. The rename is listed on the gate's screen, one line per playlist,
before anything is written, so a person sees it.

**Closes when:** the plan reads the landing record that named the playlist by
id and holds a name whose record predates U175, or an attended run (A266)
finds no such playlist on the library. Ledger only: the gate shows each rename.

---

## R-2598. A set renamed with a number whose rename playlist redate cut short is held by every rerun, its job left on the old name for a person

**Found:** at the review of round two of #1452, U1097, 2026-12-10.

**The mechanism.** A set whose new name another playlist already held is
renamed `... may 26 2`. If the run stops part way (the account refuses that set,
or the job store fails after the rekordbox commit), a rerun finds nothing
carrying the old name and the new name held both bare and numbered, and nothing
records which number this set took, so `redate._numbers` holds it `referenced`
rather than guess. Its job keeps the old frozen name, and its account playlist
its old title, until a person moves them.

**Measured cost.** Driven in `tests/test_playlist_redate.py`: the rerun lists the
job with the reason and writes nothing; no wrong rename is made. A later landing
of that set finds its INBOX and INSPIRATION playlists by the old frozen name,
which no playlist carries, and makes a new one.

**Closes when:** the run records each set's numbered name before it writes (the
session record or the job) and a rerun reads it. Ledger only: it needs a set
numbered past another playlist and a failure in the same run, and the run says so.

---

## R-2599. A rekordbox version first probed in a rehearsal is probed again by the live write, so swipe apply copies the database three times after an update

**Found:** at the review of #1456, U1099, 2026-12-10.

**The mechanism.** Since U1099 a rehearsal's write open reads and writes the
area's copy of the version record (`intake/rehearsal.py`, `open_copy` and
`_carry_installation_state`), so a probe that accepts a new rekordbox version
inside the area records the acceptance there, and the area goes with it. The
live write that follows finds the version unaccepted and probes again. `crate
swipe apply` rehearses at its gate and again at its apply, so after an update
the first pass probes three times (gate rehearsal, apply rehearsal, live)
where the base probed once, and wrote the live record from the rehearsal.

**Measured cost.** Driven by the review in a container: three calls to
`rb_versions.probe` against one. Each is a full database copy and an
integrity check; the time on Phillip's library is unmeasured. Once per
rekordbox update; no write is refused or wrong. Until the live write probes,
doctor's `rekordbox.pins` reads the version as not accepted.

**Closes when:** a rehearsal's acceptance is carried back only when it is
proven equal to what a live probe would record, or the cost is measured on the
Mac and judged acceptable. Ledger only: the card's requirement that nothing in
the area reaches the live record is what makes it.

---

## R-2600. A rehearsal refusing over a version record live cannot read names the area's copy, or says no record is kept

**Found:** at the review of #1456, U1099, 2026-12-10.

**The mechanism.** With rekordbox off the pin, a live write open over a
version record it cannot read refuses `app-version-pin-drift` naming the live
file. Inside a rehearsal area the same refusal names the area's carried copy
when the record is readable as a file but not as a record, and says "no
database fingerprint is recorded" when the file cannot be read at all, since
`_carry_installation_state` carries nothing then (so the area does not refuse
a rehearsal that live, under the pin, lets through).

**Measured cost.** Driven by the review with a record of garbage bytes and with
the record's path a directory: the reason slug and the remedy, `crate
rekordbox accept`, are the same as live; the message sends a person to a file
in the kept area, or names no file. No producer of an unreadable record on a
real Mac was driven.

**Closes when:** a refusal inside an area names the live record it was carried
from, and an unreadable one is named as unreadable. Ledger only.

---

## R-2601. CI installs ruff unpinned, so a ruff release reddens every pull request at once

**Found:** at the merge of #1459, U1099, 2026-12-10.

**The mechanism.** `.github/workflows/ci.yml` runs `pip install ruff` with no
version, while the battery runs the ruff the local venv holds (`ruff>=0.6` in
`pyproject.toml`'s dev extra). Ruff 0.17.7, released on 2026-12-10, added F402
findings at two loops (`acquire/provider_session.py`, `label/cli.py`), so the
pull request of U1099 read red at Lint on code it did not touch, while `main`'s
last run, an hour earlier, was green and the local battery was clean.

**Measured cost.** Every open pull request fails Lint until one branch fixes
the new findings and the rest merge it; U1099 carried the two renames. No
product cost; a builder's merge waits.

**Closes when:** CI and the dev extra pin the same ruff version, moved on
purpose. Ledger only: it touches `.github/`, which a card about CI changes.
