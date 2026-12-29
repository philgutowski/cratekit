# The swipe routes, version 1

Written by U995 (the phone screen) for U993 (`crate swipe serve`) to implement
exactly. `contract.json` beside this file is the same contract as data, and
`tests/test_swipe_web.py` holds the phone's client to it.

- Every path is under `/api/v1/`. The app's own files are served from the
  root, `index.html` at `/`, from this directory inside the package.
- Every reply is JSON carrying `"version": 1`, except a clip and a cover. A
  reply with any other version is refused by the phone, never guessed at.
- Every route but `POST /api/v1/pair` and the app's own files needs
  `Authorization: Bearer <token>`. A missing, wrong or revoked token gets 401
  and the error shape, the same for each; the phone then shows pairing again.
- An error is `{"version": 1, "error": {"code": ..., "message": ...}}`. The
  phone shows the message.
- A clip and a cover are fetched with the token into memory, never by an
  `<audio>` or `<img>` address, which could not carry the header. Their
  addresses come from the deal and must be paths under the prefix; the phone
  refuses any other.
- Every reply carries `X-Content-Type-Options: nosniff`, and the app's own
  files `Content-Security-Policy: frame-ancestors 'none'`, which the page's
  own meta element cannot set.

| route | what |
|---|---|
| `POST /api/v1/pair` | `{code, name}` gives `{phone, token}`; 403 for a wrong, used or expired code, 429 for too many tries |
| `GET /api/v1/playlists` | `{items, new}`, the tree `crate swipe playlists` gives, each `playlist` node also naming its live rows as `members` (U1045); only a `playlist` node is dealt from; `new` is New downloads' window and count (U1068), below |
| `GET /api/v1/deal?count=N[&playlist=ID][&source=new][&released=ID,ID][&order=O]` | `source=new` deals New downloads (U1068), below; `order` is `shuffle` (the default), `newest` or `oldest` (U1046): never judged rows still come first and lapsed waits after, each group by the day the track was added to the library, a row with no day last, and anything else is refused with 400. `released` names the rows this phone let go unanswered, to make room for another source or from a deal stopped by a switch, at most 1000, and ends their unanswered hold on this phone before the deal (U1027); a row it answered keeps its wait, and a row never dealt to it changes nothing. `{left, tracks, swipes}`, each track `crate swipe deal`'s item plus `clip` and `cover` (a path, or null for no cover), and `swipes` what this phone's like and dislike do now (U1003): `like` is `keep` or `playlist`, `dislike` is `remove` or `mark`, the weaker of the library's setting and the phone's cap; no route changes either; 404 for an unknown playlist; 503 `swipe-deal-busy` when two deals are under way and none ends in a few seconds (U1229), with nothing dealt or let go, so the phone asks again |
| `GET /api/v1/clip/{content_id}` | the clip's bytes |
| `GET /api/v1/cover/{content_id}` | the cover's bytes |
| `GET /api/v1/genres` | `{taxonomy, genres, folders}`: `genres` the names the phone offers, each passing `suggest.suggestable` over the active taxonomy, the test `parse_batch` is given, so an offered genre is never refused (an answer may carry any name that passes, more than are offered). Since U1065 they are one word for every genre folder a word files into (`swipe/genres.py`'s `folders`): each bucket's own folder in the taxonomy's order, then a source filed bucket's style subs, NonElectronic's among them, and every genre sub, alphabetical; never the catch all, a parent folder of style subs, a working folder, or a folder only a word that does not name it reaches (a style sub is offered by its own name or a source word ending in it). `folders` gives each as `{genre, folder, parent}`, `parent` null for a bucket's own; the phone shows the folder, its parent beside it, and sends its `genre`, which differs only where the folder's name would file elsewhere (NonElectronic's Pop sends `NonElectronic / Pop`). The version stays 1: `genres` keeps its shape, so an older phone offers the same folders by their words |
| `POST /api/v1/answers` | the body is exactly the batch `cratekit.swipe.answers.parse_batch` reads, every answer's `phone` the token's phone; the reply is `{results}`, one `store.Reply.to_json()`, `{phone, id, outcome, detail}`, per answer; 400 refuses the whole batch |
| `GET /api/v1/history?limit=N` | `{answers}`, this phone's, newest first, each with its `state` (`waiting`, `applied`, `kept` or `no effect`) and `reason`: for a waiting answer why it waits, for an applied one who applied it, on which run and when (U994) |
| `GET /api/v1/status` | `{reason, last_apply, waiting, applying}` (U1009): `reason` why answers wait, one of `none`, `rekordbox_open`, `backup_stale` or `needs_person`; `last_apply` null or `{at, run_id, actor, removed, favourited, genres, vocals, energy}` (the last two since U1225); `waiting` how many of this phone's answers wait that a review can act on (U1230: not one a later answer replaced, a genre only confirmed, or one the last plan left, kept or found of no effect while what that rests on is unchanged, each named by the history's `reason`); `applying` true while an unattended run is under way or asked for, the phone reading again until it is false; a run waits for the answers to stop for a minute (U1229), and while it waits this is true only with `none` and no blockers, so the phone still says what holds the answers, and offers its Approve where the reason is not `none` and `approval` answers. `starts_in` is then the whole seconds until that run starts, null when none waits, and the phone reads the status once more at that time, sending no automatic Approve from that read. Read only, from `swipe/status.py`'s `facts`, which `crate status`'s glance reads too; since U1010 `applying` is also true while an approval runs. Since U1080 it also carries `blockers`, what holds answers right now: while answers wait, each of the apply gate's rekordbox, backup age and volume checks that would refuse now, read live by the gate's own checks (not the rehearsal, the plan or a Trash, which only a run finds), each `{code, known}`, `code` one of `rekordbox_open`, `backup_stale` or `volume_away` in that order and `known` false where the Mac could not read the check, never read as clear; empty when nothing waits. Since U1235 it also carries `over_limit`, null, or `{remove, limit}` when the last run with nobody at the gate would have removed more tracks than its limit, `remove` null where they could not be counted. Additive: the version stays 1, and a phone that reads only `reason` is unchanged |
| `GET /api/v1/approval` | `{waiting, digest, counts}` (U1010): whether anything waits at the swipe apply gate, the digest of the plan `crate swipe apply` would offer now, and `counts` `{remove, favourite, genres, vocals, energy}` (energy since U1024), nothing else of the plan; read on a read only copy, changing nothing of the library or an answer, and keeping on the Mac which waiting answers the plan writes nothing for, for the count of them (U1230); 503 while rekordbox is open. Since U1235 also `over_limit`, `{remove, limit}` when the plan removes more than an Approve nobody tapped may, else null |
| `POST /api/v1/approve` | `{digest}` gives `{outcome, run_id}` (U1010): the plan applied as this phone, under the Mac's rules with no override. 409 `approval-stale` when the plan changed since the counts were read, 409 `approval-nothing-waits`, 403 `approval-not-allowed` for a phone paired as never removes while the plan removes, 409 `approval-waits` when rekordbox, a backup (its age, or since U1237 one copying the database), the volume or the rehearsal refused, nothing written (or, refused after rows had left, kept as partly applied, the rest finished by the next apply), its reply carrying `reason`, the status code that says why (`rekordbox_open`, `backup_stale` or `needs_person`). Since U1058 a refusal as stale or nothing waits of a digest another phone's Approve already applied also carries `applied_by`, that phone's paired name, and the phone says it as already applied. Since U1235 the body carries `by_hand` true when a person tapped Approve; without it a plan that removes more than `swipe.auto_apply_max_removals` is refused 409 `approval-over-limit`, nothing written, and waits for a tap, which has no limit |
| `GET /api/v1/shares` | `{phone, phones}` (U1058): this phone's share and every phone's together, each `{waiting, applied, held}`, answers waiting, as the status counts them, and applied of the kinds an applier settles and tracks dealt and not yet answered, a track two phones hold counted once; a revoked phone holds nothing. Read only, from `swipe/status.py`'s `shares`; Stats shows both once all phones' counts differ from this phone's, and a 404 from an older Mac leaves this phone's own tally alone |
| `GET /api/v1/landing` | `{enabled, waiting, run_id, digest, counts, playlists, note}` (U1187, decided by Phillip on 2026-12-22, "Yes with app rules"): `enabled` false for a phone the Mac has not turned landing approval on for (`crate swipe phones --landing-on`), every phone until then, and then nothing of a landing is shown; otherwise the one landing waiting at `intake.land.native`, its run, the digest its gate offers, `counts` `{land, set_aside, present}` and the INBOX `playlists` in the gate screen's words, read off the screen kept with its run, and nothing else of the plan; never a pair gate or the vocals gate; two landings at once, a run record unread or counts unread show nothing, `note` saying why. Read only |
| `POST /api/v1/land` | `{run_id, digest}` gives `{outcome, run_id}` (U1187): the landing's gate answered as this phone with the menu bar app's own command, `crate run decide RUN intake.land.native apply --actor PHONE --expect-digest DIGEST --continue`, under the app's verdict rule (a rehearsal `equal`, `differs-in-paths` or `skipped`). 403 `landing-not-allowed` while landing approval is off for this phone, 409 `landing-stale` when the run no longer offers that digest or the plan moved, 409 `landing-nothing-waits`, 409 `landing-waits` when rekordbox or its agent runs, a backup is five days old, the volume is away or, since U1237, a backup is copying the database (each refused before anything is recorded) or the landing refused, nothing written, carrying `reason` (`rekordbox_open`, `backup_stale`, `volume_away` or the landing's own refusal reason); a refusal as stale or nothing waits of a landing another phone landed carries `applied_by`. Never sent automatically |

Energy (U1023): an answer's `kind` may be `energy`, its `value` `low`,
`medium` or `high`, and a deal item carries `energy_band`, `energy_split` and
`hand_energy`. The version stays 1: an older phone ignores the fields and never
sends the kind. An energy answer is kept, the latest standing per row, and
waits for a person to run `crate swipe apply`, or a phone's Approve, which
moves the track to that band (U1024); the unattended run leaves it waiting.

Peak (U1126): an energy answer's `value` may also be `peak`, a fourth button
after High on any track whose bucket splits by energy. `swipe apply` gives the
file the Peak mark (U1125) and files it into its genre's Peak playlist, the
energy level left as it is; a Low, Med or High answer on a marked track takes
the mark off. `hand_energy` reads `peak` where the Peak playlist holds the track,
or the file carries the mark and no band playlist holds it, and no
answer waits, and `energy_band` is never `peak`. The version stays 1: a page
from before U1126 never sends `peak` and keeps working, and a Mac from before
it refuses the value with a 400 rather than guess.

Where the track is now (R-3329): `energy_band` is the band playlist of its genre
folder that holds the track, and `vocals` its `vox` My Tag, each by the file's own
level where the library does not say. `hand_energy` and `hand_vocals` name an
answer a person set anywhere, on a phone, by `crate tag energy` or in rekordbox,
as long as the track is still filed under it. No field was added, so an older
page draws them.

What the phone does with them: it deals six at a time and keeps at least three
loaded behind the card shown; it holds each answer ten seconds, the window its
undo has, then sends it, and keeps it until a result for its id comes back,
sending it again with the same id until one does. A batch refused with a 400
is sent again one answer at a time, and an answer refused
alone is parked, shown in the history with the Mac's message, and never sent
again. An undo on the phone takes
back only an answer not yet sent, so it is never sent as an `undo` kind; the
quick Undo a Delete offers for five seconds (U1021) is the same undo, inside
the hold. The phone's words Keep and Delete are its labels for `like` and
`dislike`; the kinds sent are unchanged.

New downloads (U1068): the `playlists` reply also carries `new`, `{days,
since, count}`: `days` is `swipe.new_days` (30 as shipped), `since` the first
day the window holds, the Mac's date less `days`, and `count` how many live
tracks added on or after it have a clip, as the deal needs, and no standing
swipe from any phone. A deal with
`source=new` (never with `playlist`) draws only from live tracks whose `added`
is on or after `since`, newest first unless `order` names another order, and
by the same rules as every source otherwise; any other `source` is refused
with 400. The phone offers New downloads above Whole library only when the
reply carries `new`, sends `source=new` with its order always, chooses Newest
added when the source is chosen, and offline counts a held track as New
downloads' when its `added` is on or after the `since` it kept. The version
stays 1: an older phone never sends `source`, and an older Mac's reply has no
`new`, so the phone offers nothing it could not deal.

Favourite (U1063): each deal item's `favorite` is true when the track is a
favourite now, Pink or a live member of All Favorites as `sync favorites` reads
one, read on the Mac's read only copy when the track is dealt; a colour or a
home that cannot be read names no favourite. The phone shows the heart button
held, labelled "Favourite, already a favourite", for true, and at once while a
favourite it was just given leaves the screen; false or an absent field, a
pack from before the phone read it, shows the usual heart. Pressing it still
sends one `favorite` answer, never an unfavourite. The version stays 1: the
field was already in every deal.

Order (U1046): each deal item carries `added`, the day the track joined the
library (rekordbox's Date Added) or null. The phone keeps its chosen order,
Shuffle, Newest added or Oldest added, set on the source sheet, sends it on each
deal, and takes the deck from its pack in that order: by `added` for a date
order, a day's tracks as they arrived and a track with no day last, so a change
reorders the tracks already on the phone at once, with no connection.

One pack serves every source (U1045). The `playlists` reply names each plain
playlist's live rows as `members`; the phone keeps that reply, so offline it
shows the tree and, under each playlist, how many of its tracks the phone
holds. A held track belongs to Whole library always, and to a playlist when it
was dealt from it or that playlist's `members` name it. Choosing another
source lets nothing go, online or offline; a deal still in flight for the old
source stops, and what it brings is let go. When a deal for the chosen source
reaches a full pack, or a pack at the margin it leaves the answers while the
source holds fewer than the size, or than 100 for as many as fit (U1047), the oldest unanswered tracks outside that source leave it
to make room, never a card the deck holds; once the browser refused space,
every stored track counts against what it allowed, and a refusal after room
was made stops further room making until the app opens again. The next deal names every track let go as `released`, once, so
the Mac may deal them again at once from any source (U1027). The list is kept
in memory only, and sent again until a deal reply comes: a release lost to a
reload leaves those rows held fourteen days, as before.

No answer (U1079): a request that gets no answer at all, status 0, shows the
phone a banner saying it cannot reach the Mac, with its answers waiting to send
and the step to reconnect Tailscale; any reply, a refusal included, takes it
away. A refusal keeps its own words.

Offline (U996): nothing is sent while the browser says it is offline, so an
answer given then stays unsent and undoable. The phone carries a pack of
dealt tracks with their clip and cover bytes, 100 unless the phone's setting
says 300, 600, 1000 (U1022), 2000, 5000 or as many as fit (U1047), never
past the browser's estimate less the greater of 500 MB and a tenth of its
quota, filled on demand by deals of up to the
contract's 50, keeps the last `genres` reply for a time it cannot reach the
Mac, sends its answers at most 200 to a batch, well under the body limit, and deletes a track's only when
an `answers` reply names that track's swipe `recorded` or `already recorded`.
`sw.js`, the service worker, keeps the app's own files and never answers or
keeps a route under `/api/`. The app's files, `sw.js` among them, are served
from the root with `Cache-Control: no-store`, so a new worker or shell
reaches the phone the next time it is online; `.webmanifest` and `.png` are
served as `application/manifest+json` and `image/png`.

Approve (U1010): while the status's `reason` is anything but `none` and no run
is under way, the phone reads `approval` and shows its counts and one Approve
under the status line, and nothing else of the plan. Approve posts the digest
the counts came with; after any reply the phone reads the status and the counts
again, so a plan changed since shows its new counts. A refusal by the Mac's
rules puts its `reason` on the status line instead, until the next status read
(after a sync, at Start or back online), since with `swipe.auto_apply` off nothing lifts it on the
Mac. A reply of `nothing to apply` is said as such, never as applied.

Approve landing (U1187): the phone reads `landing` at each status read and, for a phone the
Mac turned landing approval on for, shows the waiting landing's counts and one Approve landing
in the Approvals card, never sent automatically. After any reply it reads `landing` again;
a refusal's message stays in the card until then. A 404 from an older Mac shows nothing.
