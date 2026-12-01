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
