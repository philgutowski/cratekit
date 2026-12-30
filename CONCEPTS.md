# Concepts

The project's vocabulary: one short definition per term. Grep it for a term;
do not read it whole. A spec belongs in the code or `docs/`, a history in
`docs/history/`.

## The build

### Unit
A numbered increment of the build: one issue (its full brief), one branch, one
merge. A unit's number and its issue number can differ, so look the issue up.
Its declared dependencies are the only input to whether it is ready.

### Board
The queue of work, `scripts/board.py` over the GitHub project. Ready and blocked
are derived from declared dependencies and issue closure, never set by hand.
Ready units rank by how many open issues they release, counted transitively. It
carries units and attended chores, not residual findings. Derived ready cannot
see a blocker missing from the declaration, nor a unit only a person can run
unless it carries the attended label. Drift (a stale derived value) is
recomputed; a contradiction (board and repository disagree on whether work
landed) is never repaired automatically.

### Coordination note
A comment written into source on one branch to warn whoever merges about a
collision no tool reports. Unlike a pending register entry, nothing enforces it:
the reader obeys the warning, re-measures the fact it rests on, and deletes the
note once its merge is done. Each side of a collision may carry one.

### Held plan
The plan a verb's first command made, kept under its run (`sync/held_plan.py`)
so the commands that answer its explicit gates use the plan the person saw. It
is used only when it digests to every offer the run recorded; otherwise the verb
plans again. Before writing, it checks the lists it read have not moved and
refuses stale if they have.

### Write steps
The steps of each item a run's write recorded as landed, kept beside its held
plan and bound to its digest (`held_plan.Steps`). A continue skips finished
items and starts each other at its first unfinished step; unreadable steps count
as none, so nothing is written twice.

### Board bar
The test a residual finding passes to earn an issue: it is open and a person
using the shipped verbs pays for it by lost data, a false statement, a workflow
that cannot finish, or a missing guard on a write or delete path. The session
that files the residual applies it and files the card.

### Feeder
The loop that kept a native Relay run going by appending ready board cards to
its manifest, running it and repeating. Part of native Relay, which is retired;
it never lived in this repository.

### Name claim
How `tests/test_cli_contract.py` decides a source script is ported: a registry
entry names it in `source_scripts`. Evidence that a verb exists, not that the
whole workflow was ported.

### Restart fragment
One unit's record of verified state, `docs/restart/<unit>.md`: what it built,
its battery, its mutation summary and what it left owed. Only that unit writes
it. `RESTART-cratekit.md` holds the state no unit owns.

## Acquisition

### Adapter
A component wrapping one download tool or streaming provider behind a typed
contract, so another can be swapped in by configuration. Per track it answers
exactly one of acquired, permanently unavailable, transiently unavailable or
refused by policy; per invocation one of ok, authentication failed or broken.
Lifecycle: authenticate once, then per track offer, apply policy, fetch, pace.

### Exportable rate
A sample rate rekordbox exports FLAC, ALAC, WAV and AIFF at: 44.1, 48 or 96
kHz, judged by the `SampleRate` stored on the row (U1077). A download under
`hi_res` takes the **hi res master** only at an exportable rate and **CD
quality** (16 bit, 44.1 kHz) otherwise. A staged file with no other copy at
another rate is **converted** by `intake land` as the last resort, 24 bit, its
container and tags kept and its original moved to `converted originals`; one
that cannot be is held in staging, and `doctor`'s `library.sample_rates` names
a row stored at such a rate. The rule is `acquire/export_rates.py`, the
conversion `intake/convert.py`.

*Avoid:* converting a file that had a lower tier to take.

### Declined track
A track a download job settles without landing because its frozen policy
refuses it for good: lossy only under the strict policy, or no longer offered.
Its item is `skipped` (settled) with the cause; the job still succeeds and names
it in an `acquire-refused` warning. Raised by a worker as `jobs.Declined`.
`job resume` re-arms failed items, never skipped ones.

*Avoid:* calling it a failure, or reading `settled` as all landed.

### Leftover
A track a marked sync playlist was settled without (U1088): refused for good by
the pass's own download (a declined track, or any refusal the policy made
permanent), or asked about in a review question still open. It no longer holds
its playlist from being marked, and it is an entry in the leftovers log,
`sync_leftovers.json`, which `crate sync leftovers` lists. A refusal waiting
mends, or a track missing with no refusal and no question, is no leftover: it
still holds the playlist. A question a person answers for the other version
after the mark is listed by the `intake missing --run` of the next pass that
queues new music, and downloaded with that pass (R-2577).

*Avoid:* calling an outstanding track a leftover, or reading the log as every
track the library lacks.

### Searcher
The injected component that asks the record catalogues for a track's genre,
`tagging/searchers.py`, which reads Discogs in `tagging/discogs.py` and the
shops in `tagging/shops.py` (U306): Discogs through its API with a person's token, then
Beatport when Discogs gives no genre (U282; U244 asked Beatport first). A
Discogs decline gives way to Beatport, and a file Discogs tagged with no
picture asks Beatport for its cover only. Every source is asked the same
question about a file, the artist and the title read past the naming verb's head and marker
(`titles.question`, U289), and matches its rows against the file's own text,
for a file with no title tag its name past the older naming's `_PN` tail
(`titles.name_title`, R-1724); Discogs also takes a release only when it
writes a mix the file's title names by its maker (`titles.named_versions`,
U318), a maker being the mix's words that are neither version words nor
`titles.MIX_DESCRIPTIONS`, folded as a name is, accents off and "ø", "æ",
"œ", "ß", "đ", "ł" and "þ" spelled plain (U324). Discogs alone is asked a second
question, after a miss: the first credited artist, with a feature credit left
out (`titles.first_credited`, `titles.without_feature_credit`, U1197). Its word
is a style, or, for a release with none, a lone genre Hip Hop or Jazz (U1210).
Traxsource and Bandcamp, which answered a bot check, are no longer searched
(their searchers removed, U1072) and are still counted in old records. Each source answers one of
`matched`, `miss`, `unreachable`, `blocked` (bot check, block page, spent rate
limit, never got past) or a parse break; Beatport's 403 is `blocked` too since
U281, and Beatport blocked three times in a
row is not asked again in that sweep, recorded `blocked` with a note saying so;
Discogs is not asked again in a run once it refuses. Only a miss can make a decline. With no
source answered it refuses, failing that item and leaving the job resumable;
when every source asked refused, the refusal says so, names them with the date
each began refusing (kept by a sweep in `catalogue_refusals.json`, U284), and
names the Discogs token when Discogs went unasked, rather than sending a person
to their network.
A decline is `no-hit` only when every source asked missed (or the general
catalogue knew the track and gave no genre); a miss beside an unread source is
`sources-unread`; a word answered and declined by the taxonomy is
`unmapped-genre`. A source never reached is `not-asked`. A match's cover URL
comes from the same row as its genre.

### General catalogue
The source `crate tag folder` asks after the searcher: Deezer, keyless, by the
file's ISRC only (`tagging/published.py`). Asked only when the file needs a
genre and Beatport, asked, answered without a usable match, and, since U244, not while
Discogs was asked and went unread. `tag suggest --catalogue` and `tag backlog
--catalogue` also ask it about a row Beatport refused once Discogs answered
(U322). Its **published genre** is
the album's genre word, written only when it maps to a folder that is not too
coarse (first mapping word wins); it is never off taxonomy and carries no
inferred mark. Answers are the searcher's five or `no-isrc`. After one
`blocked` the run asks it nothing more. No art is read from it.

### Vocabulary
A source's own word table in the taxonomy, `[vocabulary.NAME]` with
`words = [{ word, tag }]`; `deezer` (the general catalogue) and, since U244,
`discogs` are accepted, and a table left from a retired source is skipped
(U1070). It is asked first; a word with no row falls through to the buckets' aliases. Every
`tag` must name a folder (exact declaration, routing alias or bucket name, not
too coarse, and a row of its own in a source genre bucket), so a bare bucket
name is never written from it. A copy with no table files as before.

*Avoid:* reading it as a tagging alias (any source, says what a bucket answers
to) or as a closed list.

### Remap
`crate tag remap`: rewrites genres the general catalogue wrote under an older
mapping. Reads committed tagging records, resolves each recorded word under the
current taxonomy, and rewrites a file only if it still carries what was written.
Outcomes: `agree`, `write`, `changed-since`, `word-declined`,
`ambiguous-record`, `set-by-hand` (a file it would write carries a hand mark),
`file-missing`, `file-unreadable`, `outside-library`. Gated,
writes files only, records each rewrite with a **generation** one past the
record it replaced; only the highest generation is in force, so a hand edit
after a rewrite reads `changed-since`. Rows follow with `crate tag rows`.

*Avoid:* the worker pool's generation (`core/pool.py`), or `crate tag retag`,
which re-asks a catalogue about a too coarse genre.

### Label kind
The kind of music a followed label is followed for, which the label genre gate
judges releases by: a name from the taxonomy's `[[label_gate.published]]` rules,
or `any`; unset means `default_kind` (dance). Set with
`crate label registry set NAME --kind KIND`. Verdict per release: **passed** (a
word is the kind), **held** (a known word, none the kind) or **not judged** (no
word, unread, or only unknown words), which is filed for review.

*Avoid:* the review store's item kind (`label-release`), or a folder.

### Label genre
The genre a followed label is registered with
(`crate label registry set NAME --genre WORD`, cleared with `--genre default`),
which also makes its group, the labels `label sync --genre WORD` asks and
`label registry list --genre WORD` lists (U341), and is written by
`crate tag folder` onto the label's files that have no genre, asking no
catalogue. A file's label is its label tag, else `--label`, else
the one registered label whose whole needle its copyright line carries
(U240). A tag is read as a name, as an id only when no label is called it,
and a name two labels share names neither; `--label` is held by its id
(R-1476). Source
`label-genre`, counted apart, never off taxonomy. The word must route to a
bucket other than the fallback unless `--accept-fallback`. Fills an empty genre
only; never replaces one. An unwritable file fails with `tag-folder-unwritten`.

*Avoid:* the label kind, or the label genre gate, which writes nothing.

### Kept listing
Every provider answer a label's roster was built from (name searches,
identifier reads, album searches, artist listings), kept seven days per label
beside the kept release reads. A listing stopped by the call ceiling resumes
from it; `label sync --next`, `label playlists` and the label sweep read it.
Failed reads are never kept.

*Avoid:* reading it as the catalogue now; the screen gives its age.

### Seller account
The Bandcamp account a followed label sells from
(`crate label registry set NAME --bandcamp ACCOUNT`, cleared with `default`).
One account, one label. `crate acquire bandcamp-fetch` writes that label into
the label tag of every file it stages from the account, and
`crate intake land --label-from-tags` files by that tag. An unregistered seller
is named with the command that registers it.

*Avoid:* Bandcamp's own `label` field, or the label genre.

### Held release
A label release the genre gate keeps out of review, a row in the review
database's `held_offers` (not an item, not a tombstone). `crate label judge`
**withholds** a pending item the gate would not file: deletes the item and writes
the hold in one transaction; a decided item is never withheld. A hold takes a
place in the offer window and is re-judged on every sweep. `crate label held`
lists them, each with the words it was held on; `crate label held return
RELEASE_ID` files one for good.

*Avoid:* **held** in the offer window's sense (already queued).

### Stale row
A library row whose genre differs from a non blank genre on its file.
`crate tag rows` writes the row's genre (only) from the file. Listed and left:
rows a person held, a too coarse file word over a specific row word, a file
with several genres, or a word with no genre lookup row. A row changed by hand
in rekordbox since the Row baseline (U1026) is not written: its genre is copied
to its file with the hand mark, the one file written from a row, or left when
it is blank or its file holds several genres. A row whose file is blank is not stale.

### Held row
A stale row named with `crate tag rows --leave CONTENT_ID`, kept as it is for one
run (it is in the plan and digest; nothing remembers it).

*Avoid:* a held release, or adoption's **withheld**.

### Suggestion band
How strongly the weighted votes for a `crate tag suggest` genre agree:
**high** at least 80 percent over six or more votes, **medium** 60 percent over
three or more, **low** otherwise, **split** a tie at the top, **none** no votes
(`tagging/suggest.py`). Votes come from the artist's other tracks, the folder's,
and with `--catalogue` the catalogue lookup. Only high is written unless `--band`
widens it; `--set` picks a genre for one row.

### Genre guess
What `crate tag guess` writes onto a file every catalogue left without a genre
(`tagging/guess.py`): votes from the same artist's tracks in the library and the
folder, plus one shared voice from each account playlist the file was downloaded
for. Banded like a suggestion but always written; a tie takes the artist's
heaviest genre, then the first by name, and reports **split**. Part of the tail.

### Needs genre backlog
Every row adoption's census reads as **needs-genre**, and every row whose
file is outside the library root, or that the genre tree leaves alone, that
would (adoption excludes it as `outside-root` or `left-alone`, and the tag
verbs' walk still reads it), as `crate tag backlog`
sorts it (`tagging/backlog.py`) into one **cause**: `row-lags-file` (the file
carries a genre the row lacks), `no-genre`, `too-coarse`, `off-taxonomy` (one
question per word, folded on case) or `file-unread`. The **floor** is the high
**suggestion band**; a row below it is the **remainder**, left by hand with its
reason. A word already saved as an alias has one answer and is **settled**. A
row whose file is not here is in no cause and counted as **unread**; a routed
row `tag rows` would give a word no folder takes is **joining**. The report
writes nothing; `crate tag campaign` (U294) applies it under one gate, each
step through its own verb, writing only the rows the backlog showed, once its
own `--rehearse` covered the plan (U1195).

*Avoid:* adoption's **withheld**, which is a routed row the plan will not place.

### Account binding
The record tying a library to the streaming account its account state
describes, `provider_account` in the library's state (U976): the provider and
the account's own id. Bound by the first account session that opens, checked
where every account login completes (`acquire/account_binding`), and changed
only by `crate account rebind` at a terminal over a library holding no account
state, or only state its binding adopted, and with no open job that may open
the account, its closed and resumable account jobs retired (R-2140). SURVIVES rollback, since the account does not roll back.
- **Mismatch**: the stored session signed in as another account, or did not
  say which; refused `provider-account-mismatch` before any account call. A
  download, hearts sweep, export or label import job parks on it rather than
  failing its items (`account_binding.parks`, which the outbound and label
  workers ask through `account_binding.parking`, which also parks a session
  the provider rejects at the open, or none stored, R-2163, and one it rejects
  as dead, a 401, on a heart or an add after the open, R-2191, where a 403
  alone fails that item, R-2236, and a provider not reached at the open,
  R-2192).
- **Adopted**: the account state a library already held when it was bound,
  named in the record. Nothing proved it was that account's, so rebind may
  release an adopted binding over it, the way back from a wrong first login.

### Provider gate
The one seam every streaming provider call passes, `core/provider_gate`, on the
transport of every client, except the `streamrip` adapter's, which asks it only
whether it is cooling (a residual). It paces calls machine wide, honours `Retry-After`,
counts calls and rate limits, and allows one call in flight. Settings are
`[provider]`.
- **Trip**: six consecutive rate limit answers, or a `Retry-After` at or above
  the cooldown; parks the job like an interrupt.
- **Silence**: a call that cannot connect within `connect_timeout_s` (10) or
  hears nothing for `read_timeout_s` (60) ends as `ProviderNoAnswer` and lets the
  lock go (U1223). Never a limit on how long an answer takes, and after a write
  never said as refused: it may have landed.
- **Cooldown**: the window after a trip, in the gate's state file; every opener
  refuses until it lifts.
- **Call ceiling**: most calls per `crate` invocation,
  `[provider] calls_per_command` (500), raised for one run with `--calls N`; a
  command at it parks and prints the command that continues. A verb another
  dispatches spends the outer's ceiling, except the account mirror a sync pass
  plans last, which runs under a ceiling of its own (`provider_gate.own_scope`,
  R-2813), `[provider] mirror_calls` (1,000), or `calls_per_command` where that
  is configured higher, held to the hour's budget, or the pass's `--calls`
  (R-2817); a plan that ceiling stopped is not planned again
  at a ceiling no higher (`mirror_stop`). Under a night pass the mirror's own
  scope runs under what is left of the night's budget as the firing began,
  not the one ceiling cap the pass's own work keeps, and a night remainder
  below the last whole plan's calls (`mirror_whole`) plans nothing (R-2826).
- **Identity**: `account`, the person's session, the only one; Cratekit's own
  app credentials were retired with U1071.
- **One gate per account**: the state file and its lock live under
  `config.provider_gate_dir`, which `CRATEKIT_STATE_DIR` never moves
  (`CRATEKIT_PROVIDER_GATE_DIR` does), so a copy run and the live run read one
  gate (U278).
- **Hour's budget**: most calls on the account in any sixty minutes, across every
  command and process, `[provider] calls_per_hour` (1,500), raised for one run
  with `--calls-per-hour N`; a call past it parks as `provider-budget`.
- **Reserve**: the share of the hour a command that only reads never spends,
  `[provider] reserve_share` (0.25), kept for verbs that declare a `remote` or
  `files` write, outside a `--report` run and `label sync`'s asking (its `--go`
  and the go a walk ends at spend it). The line holds whatever `--calls` says;
  a `--calls` above the whole hour is refused.

### Active taxonomy
The library's copy of the taxonomy, `.cratekit/coupled/taxonomy.toml` on the
library volume, which every verb reads through `core.active_taxonomy.load`. The
shipped template `taxonomy.template` names is only its starting point and the
fallback when no copy exists. `taxonomy.origin.toml` records the template
name and the hash of what setup copied, so doctor tells a copy that fell behind
(INFO) from one a person edited (OK). `crate taxonomy upgrade` adds the shipped
buckets and sub classes the copy lacks, and the vocabulary rows shipped after a
table it holds, and raises `schema_version`, gated, with a dated backup; an entry it cannot add cleanly is **held** and names the edit.

### Genre Favorites
The `Favorites` playlist inside each genre folder: the folder's tracks that are
also in All Favorites. A derived, additive sub class (`favorites`,
`signal = "playlist"`). `crate favorites refresh` adds and removes it behind its
own gate; adoption and `crate favorites add` add only; `crate adopt move` takes a row a tag verb moved out
of a genre folder out of that folder's Favorites too, unless another playlist
there still holds it (R-1965).

*Avoid:* reading it as a second favourites signal; All Favorites is the one.

### Second genre
A genre word in a file's own `SecondGenre` tag that files the track into a
second genre folder beside the one its genre names, each in its own energy
band (U340). It names a folder only beside a genre that names one, and only a
different one (`routing.second_bucket`). Set and cleared by `crate tag second`;
adoption gives such a track a second plan entry.

*Avoid:* reading it as a second value of the genre tag, which rekordbox would
join into one word.

### Off taxonomy
A genre written onto a file that the taxonomy has no place for: the catalogue's
own word passed through by the last tier of `routing.suggest_tag`. A third
disposition beside a clean tag and an `unmapped-genre` decline;
`crate tag folder` warns with the words. It describes the word, not where the
track lands (keyword routing may still place it). Answered in one command:
`crate taxonomy alias` (add it to a bucket's `tag_aliases` and retag) or
`crate taxonomy folder` (add a bucket named for it). A folder's own name in
another case takes only `taxonomy alias` to that same folder, and only where
that name files a track by itself; otherwise neither verb takes it.

*Avoid:* answering it with a sub.

### Art fetch
What `crate tag folder` did about a file's picture: `present` (any picture,
never replaced), `embedded`, `unavailable` (none found or fetchable, including a
catalogue refusal), `error` (the file would not take it), `unchecked`.

### Landing
Moving a batch out of download staging into the library (`crate intake land`).
On the xml bridge it files into `Music/<batch>/` and splices one intake file
(`intake/landing.py`); on a cut over tree it adds content rows and a batch
playlist under INBOX through the guarded writer (`intake/native.py`), the
batch holding only what no account playlist or home took and made only when
something is left for it (U1121), with
nothing to import and analysis left to rekordbox. `ingest.intake_medium` chooses
for both `intake land` and `intake file`. Staged files read as missing until
landed.

### Rehearsal verdict
What a live native landing's gate says of the newest rehearsal of the same
folder and batch (`intake land --rehearse`), as `rehearsal_verdict` on its
screen and `summary.rehearsal` of `crate sync land` (U964,
`land_cli.rehearsal_verdict`): `equal` when the digests are,
`differs-in-paths` when every differing line is in the **path set**
(`REHEARSAL_PATH_FIELDS`, the fields a scratch path is mapped back in) with its
other side present, `differs-in-writes` for any other difference, `none` when
no rehearsal was kept, and in a pass's summary `failed` for a rehearsal that
ended it. An answer recorded as `app` applies only over `equal` or
`differs-in-paths`.

### Drift
How far a track's tempo moves over its length, as a percent, written by
`analyze run` as the `driftlevel` and `drift` tags. Never a tempo. Verdict `steady`,
`variable` (against `analysis.drift_cut`) or `unknown`. A native landing gives a
variable row the `dyn` My Tag, so the rekordbox visit analyses it Dynamic and
`analyze check` accepts a variable grid. "Unscored" means a file with no drift.

### Analysed mark
The tag `analyze run` writes on every file it measured, `analyzed`
(`TXXX:CratekitAnalyzed`), in the same write as its measures, and its resume
marker since U343, when the run stopped writing a head (`analysis/run.py`). A
file is **measured** when it carries the mark or a name carrying a head, what
a run before U343 left; `analyze vocals --unscored`, run by hand, picks the
measured files with no `voxlevel`. The run writes no vocal tag (U974).

*Avoid:* reading the mark as a key or a tempo: it says only that the run
measured the file. The head comes from rekordbox through `analyze adopt`.

### The tail
The verbs run over staged files before a landing, in order: `tag folder`,
`tag guess`, `analyze run`, `analyze restamp`, `name apply`
(`cratekit.cli.tail`). No step runs the vocal model (U974): a new track's vocal
level and `vox` My Tag come from rekordbox after the visit, through `analyze adopt`.
`crate sync land`, `label sync --go` and `sync bandcamp` run it; no landing is
planned unless every step succeeded, and a stale tail job is replaced, not
resumed. Its restamp leaves out the files its `analyze run` just scored
(`--scored-by`, U344).

### Shelve
`crate intake shelve` (`intake/shelve.py`): moves a landed batch folder from
`Music/<batch>/` to `Music/<processed_dir>/<year>/<MM_DD_YY subject>/` and
repoints its rows' `FolderPath`, in one gated commit; a failed commit renames
back. `library.processed_dir` defaults to `Processed_Tracks`. A batch with a file
the collection lacks is left. A native landing files there from the start
(`shelve.landing_target`), so shelving is for older and bridge batches.

### File id
`rb_file_id`, the inode of the file when rekordbox imported it. A row with a
random id never loads to a deck. The native landing sets the real inode;
`crate repair rows` replaces a random one, told from a stale one by the volume's
inode bound (APFS only), rehearsed on a copy first (U1180).

### Account playlist
A playlist made on the streaming account (not hearts, a set or a label year). A
landing of its pass gives it its own INBOX playlist named as on the account plus
the landing's month and year, lower case (`Melodic and Deep dec 26`), mirroring it: every track the library holds, in account order.
A later landing joins that playlist, found by identifier and never by name, and
takes nothing off it (U1217), and one a person deleted is not made again. One whose
rekordbox side lives in a **working folder**, a top level folder of the person's own
such as `TOOLBOX`, gets none (U1239, `twins.Shut`). A track neither owned nor landed is LEFT and warned. Files still land in the one
batch folder.

### Removed track
A track a pass downloaded for an account playlist that the account no longer
lists there (U287): no row of it by its id, ISRC, or artist and title folded as
a recording. `crate sync removed` answers each one's row **offered** for
removal from the collection or **kept** (held before the pass, not this pass's
file, on another synced playlist, in a playlist of yours, named by a table
rekordbox's removal was never measured on, which a live My Tag link is not,
or the service's edit, as U1112 reads a pair: relinked by its row's ISRC,
withdrawn by the catalogue, or a catalogue that could not say, R-2650, and kept so
on every later run, unasked, until a playlist it was taken off lists it again, R-2653), or **left** when no
single row holds it. Nothing is offered while a synced playlist is not read
whole, save two shapes read whole for this question (U320): the hearts short
only by what the provider withholds, a tenth of their count and 49 hearts at
most, and a **retired** playlist, one the account no longer lists whose id
answered not found a day apart, or that a person retired behind
`sync.removed.retire`, which holds nothing and stops nothing. Behind the explicit gate `sync.removed.confirm`, the offered rows leave
the collection as rekordbox's Remove from Collection takes them out (U288): the
row and every row naming it deleted, but a My Tag link already marked removed, the lists left, the live members after it
in each playlist moved up one place per removed track before them, as rekordbox
numbers them (R-1830), each moved row stamped with the removal's update count
and time as rekordbox stamps it (U955); the session record names
each one, and `crate delete review` then offers its file.

*Avoid:* a pair removal, which takes a membership and never a track.

### Playlist pair
An account playlist and a plain rekordbox playlist kept the same list, marked
with `crate sync pair ACCOUNT_ID --rekordbox PLAYLIST_ID`, by identifier, one to
one. Each sync merges both sides against the pair snapshot: additions kept,
removals applied, a conflict won by the later side (addition when unknown). A
removal takes a membership, never a track. Unmatched account tracks are queued
once through `intake.playlist`. Not allowed for hearts, label, set or Cratekit
tree playlists, folders or smart playlists. A pair `sync pair` made itself is
released when one side is gone, or its rekordbox playlist is moved where no
pair is kept: the side left stays as it was, its partner is
never made again, and an account playlist left so is never new to a sync pass
(U1211). One whose rekordbox playlist an older database put back never held is
unpaired instead, and a later sync makes it in rekordbox again (U1220). A twin
or a pair made by hand is left out and stays paired.

*Avoid:* an export or an intake, which go one way.

### Pairing playlist
One of the two private account playlists `crate setbuild --from-sets` keeps for
an anchor in the account's `Pairings` folder (U1087): the close one, named for
the anchor's title, holding the anchor and every track played one position
from it in a set, and the related one, holding the tracks played two away and
the anchor's release. Recorded in setbuild's own record, never the outbound
ledger's set map, so sync queues it like a playlist a person made. Add only.

*Avoid:* a playlist pair, which `sync pair` keeps with rekordbox; a set
playlist, which `export set` makes of one set and sync leaves out.

### On hold
An account track a custom playlist twin was made without; `crate sync pair` names
it and does not queue it until `crate sync release ACCOUNT_ID` (or `--all`).

*Avoid:* held release, held row, held plan.

### Pair snapshot
Each side of a playlist pair as its last whole sync left it (account tracks
with dates, rekordbox memberships, links). It moves only when both gates
applied, every write landed and the account listed whole. No snapshot means a
first sync, which only adds. Its rekordbox half is let go of when an older
database is put back (U1220), by `restore run`, by `restore bare-metal` on the
new drive's record (R-3307) or by the sync that reads the database's update
count below the one the pair keeps, or a row stamped with one of the last
numbers the sync before kept that was not there then (R-3308), so nothing is
then read as taken out of rekordbox; its account half stays.

*Avoid:* a database backup snapshot.

### Mirror snapshot
The account tracks a mirrored playlist held when `crate organize`'s account
mirror last finished it, less what the mirror has taken off since (R-3004), in the
outbound ledger under `agreed`, beside `unconfirmed`, each track it asked for and has not agreed yet, written before the
add is sent (R-2992) and left by one it could not say had landed (R-2986), each
read as in the snapshot once the account lists it, and `removing`, each track it was
taking off when the removal's call raised (R-3004), read as out of the snapshot once a
whole listing lacks it. It tells an
account edit (taken into rekordbox by the `mirror-edits` step) from a rekordbox
change; a new account track the library lacks goes to `mirror-downloads`, whose
job the next new sync pass takes. An edit to a WIP playlist is held as the
account has it and neither taken nor queued (U959). Its landing's own filing by tags is not a
rekordbox change: the edit is carried once (U227), reading a queuing
playlist never agreed as it stood at the queue (U230). Nor is the month a
favourite put in `All Favorites` was placed in: kept beside it under `placed`,
by the membership the write made, until the account's month holds it (U236).
Nor is a release the service replaced an edit of anyone's: see Release swap.

*Avoid:* a pair snapshot.

### Release swap
A track the streaming service moved to a new release of the same recording: the
old one gone from a mirrored playlist read whole, and one added there with the
ISRC of the old one's library row (U1242). `crate organize` follows it, the
row's link and the mirror snapshot naming the new release, and clears nothing. One
not certain, with no ISRC or a release the catalogue no longer offers, is kept
and named for a person, and remembered on that mirrored playlist in the outbound
ledger, under `kept`, until it lists the track again or rekordbox drops it too.

*Avoid:* a relink, which is the mirror matching a row again itself (U1161).

### Rotation
`crate inbox rotate`: moves INBOX batches older than
`reports.intake_stale_days` into the `[intake_old]` node, `INBOX / Archive`,
inside the folder of the batch's `created_at` year, made when absent. An
archived playlist a landing made is **removed** (U1232) once one playlist
elsewhere holds every track of it, a **duplicate**, or
`reports.intake_expired_days` after its newest landing; INBOX, the genre and
label trees and the Favorites never count as elsewhere, and any doubt keeps it,
listed. The session records each removal as Cratekit's own, so the account
playlist's next landing makes a new INBOX playlist. A batch is a playlist
a landing record names, or one ending `_inboxed`, or a default dated name with
a batch folder; others are listed and left. Tracks are never removed. Native
intake trees only. It migrates the tree itself: a playlist loose in Archive
is filed into its year, a folder named `Old` is renamed Archive when there is
none, and beside one its playlists are filed and the emptied Old is listed,
never removed. It also leaves INBOX, Archive and each year **newest first**
(U1119): in INBOX, every playlist newest first by when it was created (a tie
to the higher ID), then Archive, then Analyze last (U1248), a folder of the
person's own keeping its place; Archive newest year first; each year newest
first with no pins. Every write is rehearsed on a copy
first. A sync pass with `--pairs` that ends with no landing waiting leaves it
at its gate, and a landing and `inbox split` each put INBOX in the same order
in their own commit.
A landing whose every row went to its own home (a placed heart, a filed label
year) or an account playlist makes no batch (U1121), so it has nothing to rotate.

### Organize
`crate organize`: a composer with two areas, rekordbox and the account, each one
explicit digest gate over its **steps** (each one plan by the verb that owns it).
A step is planned, nothing, refused or listed. Every step has a **kind**, which
`--only` selects. **Yours** is what the person made (unmanaged nodes, account
playlists the product did not make), listed with a suggested home and never
written. The `root` kind removes label debris, empty root playlists and empty
legacy `<year> Custom Playlists` folders.

### Working custom playlist
A playlist at the account root the product did not make, no ledger claims, that
holds tracks and is not taken. It stays at the root and is
never deleted; `yours` lists it. A listing with no track count counts as one.

### Fresh Export
A rekordbox XML collection export that reflects the database now, read by the
export medium verbs. Written by rekordbox's File menu or by
`crate export collection` from a disposable copy (no tempo or cues; paths mapped
through `library.location_prefix_map`). Stale once the database is written.

### Import proof
What ends a landing's `awaiting-import` wait: `crate intake imported` finds
every file of the run in a Fresh Export taken after the import. After cutover, a
routing pass reaching the run's rows is proof too. An intake file is never its
own proof.

### Retired
An intake file whose import is proven, renamed `NAME_inboxed.xml.imported` so the
cutover precheck no longer scans it. Never deleted.

### List document
The one input `acquire download` reads: a versioned, closed document of provider
track ids, read by `match_cli.read_list`, written by `acquire/listdoc.py`. Where
each id came from rides a sidecar manifest. A row with no provider id comes back
as unlisted.

### Provider candidate
A provider search result for a missing row nothing names exactly: a proposal,
never a pick. Listed without a person only on one distinct exact candidate in a
complete answer, or the earliest of several exact releases proven one recording
(one ISRC, or the same artists, title and version and lengths within 2
seconds); otherwise a review item of kind `provider-candidate` on the
`version-match` queue. Its score only orders the screen. Exact is the fold's
test or one normal form (`candidates.normal_form`, U1164): credits as a set
over every joiner, a featured credit counted and a remixer the version names
taken out, the version token with `Extended Version` read as `Extended Mix`.

### Fallback candidate
A SoundCloud or YouTube upload `crate acquire fallback` found for a missing row
the provider cannot route; a review item of kind `fallback-candidate` on the
`fallback-source` queue. Never picked automatically.

### Fallback fetch
`crate acquire fallback-fetch PATH`: downloads the accepted fallback candidates
as MP3 into staging, marked lossy, tags stripped and replaced with the row's
artist and title. A strict lossless policy refuses each with `lossy-refused`.

### Hearts reference
The reserved word `favorites` in `crate intake playlist favorites`: lists every
hearted account track as owned, offered or missing, freezing each heart's date
under `hearted`. Inbound; `crate sync favorites` is outbound.

### Landed heart
A downloaded heart a native landing given `--pass` places in the same commit:
into All Favorites and its **month playlist** under the Favorites folder (the
UTC month hearted, `2026-10`; `Undated` with no date), coloured Pink if
uncoloured. Add only, never moved between months. A placed heart is kept out
of the landing's INBOX batch (U1121), so it shows only in All Favorites and its
month; it still joins Analyze. With no single live All Favorites the placement
is skipped with a warning and the heart stays in the batch; bridge landings
place nothing.
`crate favorites backfill` places, gated, every reported heart the library holds
that has no dated playlist yet, skipping hearts the person took back, and
colours uncoloured All Favorites members. `crate favorites add` places, gated, rows
named by id the same way, dated by the day given, then runs the genre
Favorites' additive half. `crate favorites split` turned the old quarter
playlists into months.

### Month playlist
See **Landed heart**: the playlist under the Favorites folder for the UTC month
a track was hearted (`2026-10`, or `Undated`).

### Pink favourite
A track coloured Pink in rekordbox, the general favourite signal. Outbound,
`crate sync favorites` sends rows coloured with any **favourite colour** and
All Favorites members as hearts. Inbound, landings, `crate favorites backfill`
and `crate favorites add` colour placed hearts Pink, fill only, through the
`track-color` policy (`favorites/colour.py`, looked up by name in
`djmdColor`). No live Pink row means nothing is coloured and a warning.

### Favourite colour
Whose a favourite is, said by its rekordbox colour (U1066): Pink is general (the
account's, made before U1066, or both people's), Blue is Phil's, Purple is
Lisa's. A paired phone's person decides its favourites' colour in `crate swipe
apply`, and the answers store's `favourite_people` keeps whose each favourite
is, so a second person's favourite turns the row Pink and a repeat leaves it
there. `colour.colour_for` is the one rule; only an uncoloured row or one of
the three is ever coloured, and any other colour is held.

### Owned heart
A heart on a track the library already held, reported `owned`. A native landing
given `--pass` places it into All Favorites and its month like a landed heart.
Both sides only add: dropping a favourite is un-hearting on the account and
removing from All Favorites by hand. The one exception is a favourite a
dislike takes out of the collection, whose heart `swipe unheart` takes off
(U1002).

### Withheld
A track the provider counts in a collection but leaves off every page (usually
unplayable). Listings report "N declared, M listed, K withheld by the provider"
and carry the shortfall beside the rows; which tracks is never known. A listing
short because its read is **stale** is not withheld: every reader of an account
playlist that names a shortfall asks again from where it ended, and from inside each
full page (R-2943), and tracks it had not listed, or listed in another place, mean
the read is from before a recent change, so nothing is taken from it (R-2926,
R-2939). A stale read can also be as long as the count, after a change that
adds as many as it removes: `sync pair` asks once more where
the pair was synced in the last six hours and the list is not the one that sync
left (R-2942), and leaves the pair out for those hours where only the first track
differs, which no second read tells from a change made by hand (R-2964). A run
continued after its own stopped write asks the same of what that write left
(R-2995). A prune
about to call a track already off, and every removal before it takes its first track,
ask once more and refuse (R-2979, R-2990). So does a reader about to remove a
playlist on the list or on another's word for its tracks, or to say a person took a
track off it (R-2991, R-2998), or that it holds nothing else: a row offered because no
other synced playlist has its track, a set proven, a batch said to have had a track
put in it (R-3008). An old list short only by a withheld track at the playlist's end
looks right past its end, so each of these but a removal, which refuses any short list,
reads such a one on from its second place to its end, allowing for the places withheld
tracks hold (R-3007).

*Avoid:* the review store's withhold (see Held release), or adoption's withheld
(see Held elsewhere).

### Recognition cache
The identification service's answers per recording, under the `identify_cache`
state entry, so `intake identify` then `intake set` pay once. Only answers
(match or miss) are kept, per chunk; `--refresh` pays again.

### Chunk plan
The recognition cache's key: the recording's sha256, chunk offsets, length,
interval, sample rate and service host. Never a path, size or mtime.

### Part
One run's slice of a recording longer than the per run recognition bound: at
most three even slices of the chunk grid, queued as one job and visible only as
spend and the `recognition-in-parts` note.

### Companion
The second deletion record beside the tombstone of a row whose title carried a
featured credit: the same version with credit groups removed, kind
`version-uncredited`, for providers that never spell the guest. Matched only
against a real listing that credits nobody. Written and lifted with its
tombstone.

### Bare title
A title's own text when it folds to nothing, emoji or marks alone
(`match.bare_title`): NFKC, with spacing, variation selectors and
invisible format characters taken out; empty for every other title. A title's
identity (`match.title_identity`) is its fold, or for such a title the bare
text behind a unit separator, and a recording's identity
(`match.recording_identity`) is the token with the title read that way. Every
comparison of two titles and every identifier hashed from a recording (the
review item, the match identifier, the candidate, the search question) reads
the identity, which equals the token for every title that folds to something.
The index and the approximate pass still read the token.

*Avoid:* folding it into `fold` or the token, which would change discovery and
the tombstone identity.

### Credited list rule
The second rule of `LibraryIndex.held` (`acquire/match_library.py`): a file whose title
matches by `same_title` and whose comma separated artist tag has the row's
primary artist as a whole member. Reason `credited-exact`. Asked after the ISRC
and the recording token.

*Avoid:* reading the split as identity; a provider artist is never split.

### Spelled out reading
A title read with each word of a short curated list of slang and numeral
spellings (`match_library._SPELLED_OUT`: `luv` love, `u` you, `4` for, `2` to, `n`
and, and the like) spelled out, read only by the approximate pass: `_agree`
takes two titles one string that way, and `LibraryIndex.spelled_alike` finds
such a recording by the same artist that the discovery score misses. So `Luv
U` beside a held `Love You` is offered for review (card 833).

*Avoid:* spelling a title out anywhere else; it is never in a token, an
identity or a candidate, so a pair it joins is offered and never owned.

## Backup and restore

### Snapshot marker
The empty file `library-volume.<identity>` a backup writes beside `db/` in a
dated snapshot, after the database set. Only a snapshot marked for this library
can be a restore's default; others restore only when **named**, typed by a
person.

### Destination marker
The same empty file `library-volume.<identity>` in the top folder of a files
mirror (`backup.dest`) and its archive root (`backup.archive_root`), naming the
library they belong to (U977). Written as the first act of the first files
backup to them, before anything is sent, kept out of the sync by an anchored
exclude, and read by one rule
(`modules/tools/backup_owner.py`) that the backup, setup, doctor and the
restore of the mirror share. Two libraries may share a snapshot root, never a
marked destination.

### Bare metal recovery
Recovery onto a replacement drive when the library volume is gone, unlike a
**restore** to an earlier state. It passes substitute gates (library truly
unreachable, a target that is a real filesystem and holds no database where
this library's lands, a person at a terminal, an installation scoped lock) and runs in two **halves**, mirror then database. A target that is
the empty folder a lost volume leaves is a **stub**.

### Fork
`crate fork` (U975): a second person's own library, made on a drive of its own
from this one while this one is present, with none of the first person's
account state. The music and rekordbox's folder come off the live drive, the
database from a snapshot of this library, and the state entry by entry by its
**fork answer**. A fork is **unfinished** until its fork record says finished,
which is written last; setup and the gates refuse an unfinished one. Its
**drive name** (U981) is one of three, `source` (the first drive's name),
`new` or `keep`, asked or given by `--drive-name`, recorded on the fork record
and read from it on a resume; the drive's **lasting root** is where it mounts
once the first drive is not attached, the plain name for a suffixed mount.

### Fork answer
What a fork does with one state entry, declared on `StateFile.fork` with no
default and its reason on `fork_why`: it **travels** (copied, its paths moved
onto the fork), **starts empty** (its records name the first person's account,
or would act on it) or is **left behind** (this machine, this drive's history,
this library's backups). Installation entries are always left behind.

### Database answer
What a state entry a restore leaves in place says of the database it replaces,
declared on `StateFile.describes_database` with the reason on `describes_why`
(U1220): **nothing**, **past** (what was done at a time it names), **checked**
(held against the database before anything acts on it), **cleared** (let go of by
the restore, as the playlist pairs' rekordbox half is) or **kept** (still read as
it was, the reason saying what that costs). A coupled entry has none, since it
goes back with the database; a test refuses any other without one.

### Volume record
The `volume_record` state entry: which volume this library's state belongs to.
State on a volume of another identity is a **copy made without the fork**,
refused by setup and every gated session. A library with none gains one at its
next gated session; a recovery records the replacement drive's.

### Kept record
The session record the gates hold open for a body declared `keep=Keep.RECORD`,
handed over as `Gates.record` (`core/session.py`). A body that takes a capture
must keep one, attach the capture when it exists and record the commit when it
lands; `restore list` reads only the session log.

### Commit witness
`rb_writer.commit_witness`: says whether a database commit landed when an
exception follows it, since the binding can raise after rows are durable.

### Rotation floor
The stamp of the last completed files backup to a destination, a skip
included. Archive folders newer
than it are **held** (one keep slot); ones at or before it are **settled** and
rotate out. No floor holds everything.

### Twin
An open backup job that already is the backup asked for (same verb, library,
rehearsal flag, mirror or archive root). `backup run` warns
`backup-already-queued` and files nothing. Fast, full and `--check` asks are twins.

### Full comparison
`backup run --full`, which lists the remote folder by folder, against the
**fast** mirror's one recursive listing; both compare size and mtime. Doctor
reports its age as `backup.full_comparison`.

### Full check, quick run, skip
The three kinds of files backup (U317). A **full check** lists the remote and
compares every file, in either listing mode; it is due weekly and on
`--check`. A **quick run** compares the library with the **backup record**
(installation state: what the last completed mirror left, path, size, mtime,
and a hash where the time is racy) and sends only the difference with no
remote listing. A **skip** found no difference. The database's counterpart is
a **snapshot** or **unchanged**, by a fingerprint of the database set's content
and the settings and share folders' sizes and times. A record is removed
before a transfer and written only after it completes, from two walks that
agree; an entry they disagree on is a **doubt** that matches nothing. A store
Cratekit keeps in the state folder is in neither walk: its entry is the size and
hash of the copy last sent, with no time (U1231).

### Census
How many files outside the library's own state folder the last completed
files backup walked, for this library root and mirror (installation state,
never removed before a transfer, unlike the backup record). A backup, once its
destinations are read as this library's, refuses
`library-root-unproven` when the root holds none of the library's files while
the census, or failing it the record or the library's files fact, says a
backup held some, or under a tenth of the census; `library-root-foreign` when
the recorded volume identity is read and is not the root's. A root with
only its state folder, a new library or one emptied before, is mirrored with
rclone told to delete nothing from the remote. `--library-emptied` passes the
first only at a root still carrying the library's own files fact, and never
the second.

### Journal ledger
A state file kept as a header line and one record per line: each write appends
one record and syncs it under the file's lock (`config.append_durable_bytes`),
and the file is rewritten whole only to create it, to turn an older whole
document into a journal, or to cut a torn last line away. Only the last line
can be torn, and a torn last line reads as the write that did not finish. The
applied adoption ledger is one since U254.

## Verification

### Guard
A test that enforces a standing constraint rather than a feature. Every guard is
a test; not every test is a guard. A guard can hold nothing when:

- it reimplements its subject instead of calling the real one, and drifts;
- its assertion observes a value several paths produce (an absence most of all),
  so assert where the thing was stopped;
- its fixture never reaches the state the claim is about;
- it was never in a position to fail: its subject is unbuilt (use the pending
  register), the state is already warm in the process (measure in a fresh one),
  or an earlier guard on the same path decides the same condition (measure
  below it).

A guard whose remedies only make it report more is a design finding, never a
reason to widen it.

### Schema fingerprint
A digest of every table in the rekordbox database and each column's name,
declared type, primary key and not null, read through the binding and never a
row, in any table order (U978). Recorded once as the **baseline** in the
installation's `rekordbox_versions` state, by setup, by the first committed
write under the pinned version of a verb that opens the database to write, or
by `rekordbox accept`; never in `config.toml`.

### Accepted version
A rekordbox version that is not the pin, let through because a probe of a
disposable copy read the key, `DBVersion`, the integrity check, the canary and
the fingerprint all as the baseline's (U978). Probed once, **unconfirmed**
until the first committed write under it records its date. A version whose
probe failed, or whose database no longer matches after it was accepted, is
**refused**: write intent opens refuse and probe it again each time, and a
person may accept only a changed fingerprint, never a changed key, schema
version, integrity check or canary. A rehearsal reads and records on its own
copy of the record (U1099), so a version first probed there is probed once
more by the live write, the first that records it.

### Layer
A module's rank, enforced by `tests/test_layering.py`: foundation, domain,
infrastructure, write, modules, cli. An import may point only to its own layer or
lower, and separately a lower layer may not name a higher layer's verb or package
as a string. Two independent checks. A module placed by name has its own line in
the ladder, so a part split from it is placed by adding one line.

### Package
For every measure of the refactor, the first directory under `src/cratekit`,
with `modules` read one level deeper (`modules.outbound`, `modules.reports`,
`modules.tools`) and `root` for the files beside them. A feature package is any
package but `core`, `write`, `cli` and `root`. One definition, in
`scripts/refactor_measure.py`.

### Logical line
One statement's tokens up to its NEWLINE token, joined by single spaces, with
comments, blank lines, statements that are one string and import statements
dropped. Indentation is not part of it, so a copy that was indented, commented
or wrapped differently is still a copy.

### Copied block
Six or more consecutive logical lines that stand in two or more places, exactly.
`tests/test_duplication.py` fails on a new one. The renamed reading, with
identifiers, numbers and strings normalised, also matches tables and is a
reading only, never a rule.

### Window
Exactly six consecutive logical lines, the unit a copied block is held in. A
whole block's edges move when a partner copy is removed elsewhere; a window
either still stands twice or it does not, so removing a place of a copy can
only shrink what the check finds. An edit that brings two stretches of lines
together can form a window that was never there, which is a new copy.

### Allowance
A file of lines, one per place a package may still hold something a rule
forbids, under `tests/ratchets/`: one file per package for copied blocks and one
for seam crossings. Every one of those is empty, the copied block allowances since
U329 and the seam crossing ones since U331, and any line in one fails.
`scripts/refactor_measure.py prune` removes lines and can add none.

### Feature order
The feature packages from bottom to top, `PACKAGE_ORDER` in
`tests/test_import_rules.py` (U1227): a feature may import only from one below
it. The imports that already pointed up are listed by module pair and name
under `tests/ratchets/direction/`, a list that only shrinks and, unlike the
other allowances, fails on a line whose import is gone.

### Largest circle
The largest set of modules that each reach every other by the imports that run,
those inside functions included. Its size is held in
`tests/ratchets/direction/largest_circle.limit`, which only goes down (U1227).

### Named interface
The core modules a feature package may import, `CORE_INTERFACE` in
`tests/test_import_rules.py`, at most 25. A reach into any other core module is
a seam crossing. A listed module may re-export names of a core module off the
list, each a counted core name. A module it imports at its top level is not one
of them: reached as an attribute of the listed module, or imported from it, it
is a reach of that module itself (U331). A module bound some other way is not
followed.

### Seam crossing
One of four things the import rules forbid: a private name used from another
package, a core module off the named interface reached by a feature package, a
toggleable package imported at module top level by an always on one, and an
import that stops a verb building when a toggle is off. Held per importing
package, one line per crossing however many files hold it.

### Toggle home
The packages and modules a toggle of `core.profiles.MODULES` owns, `TOGGLE_HOMES`
in `tests/test_import_rules.py`: what cannot be imported once it is off. A home
is a package, or the one module of a package that also builds verbs the toggle
does not gate (U331); it never holds what builds such a verb. The table is kept
by hand beside the registry, which no test holds it to. A package holding a
home is toggleable; every other package is always on.

### Dangling verb
A verb that no longer builds when a toggle that does not gate it is off, because
importing its module, or running its builder, loads a module in that toggle's
home.

### Beat grid
rekordbox's timing map for a track. Never written, in any form or container. A
mapping keyed by a tempo tag spelling (`bpm`) counts as a write even if it never
reaches a file; the quantity may live on an attribute.

### Analysis share
The `share` directory beside the rekordbox database (`PIONEER/Master/share` on an
external volume) holding analysis files and grids; `AnalysisDataPath` is relative
to it and `core.analysis_store` joins them. Not `PIONEER/USBANLZ`. When the
database sits outside the library root, the backup mirrors it to
`analysis-share/<volume identity>/current`; a restore onto the live library
leaves it.

### rekordbox vocal reading
What rekordbox's own Vocal analysis heard on an analysed row (U971), read by
`crate analyze check` from the `PVDI` section of the row's `.2EX` analysis file:
the frame count, the seconds it covers, and the percent of frames at or above
each strength 1 to 4. It reads `read`, `absent` (analysed with Vocal off),
`missing` (no `.2EX`) or `unreadable` (off the layout measured on 7.2.x in a field
whose value was measured). The check's json items carry it beside the file's
`voxlevel` and its `vox` My Tag; its default output counts the rows in one line.
It never moves the check's verdict. `crate analyze adopt` takes a `read` row's
reading into its file (U973): see vocal detector. Over `--library` it takes it
only for a file carrying no level (U1031), and `crate audit vocals` names each
`no-level` row's reading, or why there is none.

### Vocal detector
What scored a file's `voxlevel`, in its `voxdetector` tag (U973): `rekordbox`
for the percent of frames at or above `analysis.rekordbox_vocal_strength` that
`analyze adopt` writes from the rekordbox vocal reading, `panns-cnn14` for a
level `analyze vocals` scored with Cratekit's model (U974), and absent on one the
model scored before U974, which reads as the model's. A level is held to its detector's cut, `analysis.rekordbox_vocal_cut` for
rekordbox's and the calibrated cut for the model's, by one answer every reader
asks (`metadata_cli.clears_vocal_cut`).

### Pending register
`tests/_pending.py`: the one declaration of guards whose subject does not exist
yet, each naming the missing thing, its unit and the assertion. When the subject
lands a meta test fails on purpose; discharging takes three edits (the entry, its
copy in the meta suite's expected set, the gating decorator). It only covers what
was registered.

### Planned verb
A registry entry with `planned_in` set, named before its module exists. A
countdown fails when the module string on the verb becomes importable, signalling
the marker's removal. A planned verb whose first word is already a one word
command must be renamed first.

### Battery
The three checks that must be clean before a merge: ruff, pytest and
`scripts/scan_repo.py`. It checks code, not whether prose is true. CI is not the
battery: it installs, imports, lints and scans, and does not run the suite. A
residual whose account the battery is red on still stops a merge.

### Mutation table
Per guard: revert it, run the tests, count failures (its death count). A zero
row has one of six causes, read off different evidence:

1. a real gap: no test notices (write the test);
2. **inert**: the mutation changed no behaviour (write a better mutation);
3. the assertion observes a value both trees reach (strengthen it);
4. the fixture never reaches the state (move it, then mutate the fixture);
5. a fixture edited only to satisfy a new guard, with no assertion for it
   anywhere (write the assertion);
6. the guard was never in a position to fail (see Guard).

A dismissal is a claim to drive. Every batch has a **null control** row, which
must kill nothing. A zero on a subset is promoted to a full run before reporting.
`scripts/mutate.py` is the driver.

### Composite
The second mutation a zero on a user facing guard owes, aimed at what the guard
protects and reported beside it. A maintainer facing zero owes none.

### Kill set
Every row under `docs/mutation/` that recorded a death, the same substitution
counted once, as `scripts/killset.py` reads it. A row is **live** when its
file exists and its `old` text stands in it exactly once, **stale** when the
text is gone, **ambiguous** when it stands more than once, and **gone** when
the file is. The live rows are what "every guard a test kills today" means
for a card that restructures code (U290).

### Replay pass
The driver's third pass kind, `replay`: recorded kills measured again, each
row naming the table and id it came from, with no row cap because it chooses
no rows. A row whose file or text is no longer its source's carries a
**moved** reason, and a kill with no row left is **mapped**, with a reason, to
a row that is killed. The same text in another file is not the same guard, so
`killset.py check` holds a moved row to a test in common with its source, by
name, or to a reason a person wrote.

*Avoid:* a replay as a unit's own table, whose cap of 25 stands.

### Scenario
One function in a file under `tests/behaviour/`, one file per package, that
runs verbs through the `stage` fixture on a disposable library with the clock
and every generated id pinned. The suite does not collect it. A package whose
scenarios borrow two suites' fixtures of one name keeps the second suite's in
a file named for the package and the verb.

### Capture
What one run of the scenarios left, written by `scripts/behaviour_compare.py
capture`: per command its arguments, both streams and its exit code, then
every file by bytes and permission bits and every SQLite database as its
schema, settings and rows. A base's capture is compared with a branch's. A
process id, a process start and a file's inode are a capture's **own words**,
read past only where each side holds its own at the same place.

### Pinned population
A count the suite recomputes from the tree and asserts exactly. When a merge
moves it, look, re-measure and re-pin by naming members, never widen. A whole
total pin is a merge hotspot; pin per module and derive the total.

### Pinned fact
A fact a gate's answer binds to outside its digest, recorded on the run as
`RunState.pins`. A continuation that reads a different value refuses
`decision-stale`. Native intake writes pin the database file.

*Avoid:* a pinned population, or putting it in the digest.

## Queued work

### Job
Long running work that outlives the process that queued it: a handler key, a
frozen payload, the configuration's bytes and its state, never a function.
Queueing does nothing; only the driver does the work.

### Item
One claimable piece of a job with an id unique per job (`job_items` key
`(job_id, item_id)`), walked in a stable order. Handlers read their target from
the item, not the job payload. A job with no items succeeds over nothing.

### Frozen walk
What a queued recursive verb (`analyze restamp --recursive`,
`analyze vocals --recursive`) records about its walk: recursive or not,
symlinks declined, folders unreadable. A resume reports these instead of
re-walking.

### Frozen name
`playlist_name` on a set job's payload: the INSPIRATION playlist's name, and
with slashes as dashes the account playlist's. `export set --rename` refreezes
it on a succeeded job.

### Library wide walk
The walk `analyze calibrate` accepts as the whole library: the root or music
folder, recursive, nothing declined or unreadable. Anything else is **partial**
and fails `calibrate.sample` unless `--accept-partial`
(`calibration-partial-sample`). Library wide names what the energy half's
stride sample (500 by default) is drawn from, not that every track was measured.

### Rename intent
A record a worker wrote before renaming its item's file, naming the target
(`analysis/artifacts.py`). On resume a missing source with an existing target is
the finished item; otherwise the source is missing. Never recovered by scanning.
Only a run before U343 renamed, so only a job such a run left half done holds one.

### Run ahead
How `analyze run` uses a pool without changing the job's order
(`analysis/ahead.py`, U241). Worker processes measure the waiting files' heads
(tempo, drift, energy, and no key since U343) through the pool's **work stream**
(`core/pool.py`, results read one position at a time), and the driver reads
each head when it reaches that item, then writes, with no vocal score since U974. A head
measured ahead is used only if the file's identity and the settings it was
measured under still stand; otherwise the item is measured in the driver.

*Avoid:* reading "ahead" as writing ahead: no worker writes a tag, a name, a
report or a row. The pool a run had is its **`analyze.pool`** check line.

### Headless title
A collection row's title with the leading `KEY - BPM` head the landing stamps
read off, by the library's declared naming shape, its lossy marker included
(`deletion.stores.headless`, U1050). A tombstone's identity is composed from
it, since no listing carries the head. A title the shape reads no head from,
or one the head is all of, stays whole. A tombstone written with the head
before U1050 is **folded on read**: the acquisition view
(`acquire.match_cli.suppression_view`) answers for its headless spelling under
the record's own identifier, and nothing on record is rewritten.

*Avoid:* the **Bare title**, a title that folds to nothing; and reading a head
at the end of a title, which is a title (`Area 51 - 9B - 140`).

### Head adopt
`crate analyze adopt` (U327): after the rekordbox visit, a landed title whose
head names another key than rekordbox's Key column, or a tempo more than one
beat from its BPM column rounded half up to a whole beat, takes rekordbox's, spliced into the head's own two
spans of the row's `Title`, the file's title tag and its `initialkey`. The file
name keeps its old head, so every reader that would put it back (`name apply`,
the library index) reads the title tag's head first. Never writes `KeyID`, the
BPM column, a grid or a tempo tag. A title with no head is **stamped** (U342):
given the naming engine's head of rekordbox's key and tempo before the whole
title, both halves or none. Its scope is a landing by default; `--library`
(U1018) takes every active row of the collection, for a title audit of the
whole library, and gives rekordbox's vocal level to a row whose file, inside
the library root, carries none (U1031).

*Avoid:* adoption, `crate adopt`, which takes a library's playlists over; and
re-stamping, which is `analyze restamp`'s energy tag alone.

### Handler key
The string a job stores instead of a function, the verb's dotted name
(`profile.show`). A declared key is not a runnable one: `cli/handlers.py`
`HANDLERS` maps the few that are.

### Handler
The `"module:function"` that does one item's work, resolved lazily, run against
the job's frozen configuration (never a fresh load).

### Item report
The one file a handler may return, staged by `jobs.Artifacts` and committed
before the item's row flips to done; durable across kills and refusals.

### Left behind
A membership in a governed playlist the declaration does not place, as a resort
names it; the engine calls it **unexpected**. A sub the run did not derive is
unexpected but not left behind, and an **untagged** vocal membership is not
unexpected. The removal is offered, never instructed.

### Untagged
A membership in a bucket's vocal sub whose file clears the vocal cut and whose
row carries no `vox` My Tag (R-2056). The tag files the vocal sub (U127), so
the declaration does not place it, yet it is not left behind: `converge` names
it `untagged:` and counts it a difference. Tagging it settles it, by `metadata
mytags-vocals`, which also tags a row whose tag reads marked removed unless a
hand No stands for it (R-2277), a tag taken off by hand in rekordbox since the
Row baseline being one (U1026), or in rekordbox, as taking it out of the
playlist does.

### Driver
The job driver: claims items, runs the handler, takes the driver lock, releases
an orphaned claim once, checks for interrupts, makes artifacts durable before
done, records total failure as failed. Not the mutation driver
(`scripts/mutate.py`).

### Drive
One pass of the driver over one job, from taking its lock to its last item,
park or interrupt. A worker may hold something for the whole drive by naming it
as its **`per_drive`** (`cli/handlers.py`, U274), entered around the drive and
closed on every way out of it. The download worker holds the vendored
adapter's session: one token file and one login for every track the drive
acquires. A resume is a new drive.

### Status glance
`crate status`'s `data.summary.glance` (`cli/status_glance.py`, U960): one
object a menu bar app reads, the two backup ages, `rekordbox` as `closed`,
`open` or `unknown`, the running jobs, every run at a gate with `old` as
`crate run retire` would read it, and the last night pass as `sync night
--last` reads it, and `swipe`, the phones' answers waiting that a review can act on
(U1230), the last apply and why answers wait (`swipe/status.py`, U1009, the facts a phone's status
line reads), each from the reader the verb that owns it uses. Its
**attention** is one word, the first of `fail` (a source unreadable, or a
backup recorded ahead of now), `gate`, `running`, `backup-due` (a portion five
days old or with no age), `swipes-waiting` (answers waiting because the last
unattended apply found rekordbox open or a backup stale) and `ok`. A source that cannot be read is
`{"unreadable": ...}` in its own key, never empty, none or closed;
`tests/schemas/status_glance.v1.json` is its shape.

## Sync

### Night pass
`crate sync night` (`cli/sync_night.py`, U293): `crate sync land` run with
nobody watching, for a schedule at any hour, stopping at the landing's gate. It
answers no gate, refuses first when the library root or the staging folder is
on a drive that is not mounted (`library-volume-not-mounted`, U982) or another
drive is in the library's place (`library-volume-mismatch`, U1199), a drive away
or no internet scheduling its hourly **retry** (`cli/night_retry.py`), then beside
rekordbox, a live job driver, the staging lock and a staging folder holding
what a landing takes, holds the **night's
budget** (`[provider] night_calls`, 1,200, noon to noon across every firing,
read off the gate's running total and charged before the first call; one
firing's line is the lower of what is left and one command's ceiling, but the
account mirror the pass plans last runs under what is left with its own
ceiling (R-2826), and its
hour is lowered to `[provider] night_calls_per_hour`, 1,000, room for a whole
mirror plan (R-2828); a call past it parks
as `provider-night-budget`), continues its own pass a wait would mend, and
leaves one line, doctor's `sync.night`, that `--last` prints with its fields;
its record carries `on_battery` where `pmset` answered, which `--last` prints as
the latest firing's power at the start. A
refused firing keeps a pass still owed; a wait whose pass has landed since, by
its native landing's record, reads `settled`. The record is written as the pass
begins and again as it ends (U1226), so a killed night reads `started` and never
ended, told from a running one by the staging lock.

### Fault
An exception nothing expected, as a run's cause (`cli/faults.py`, U1226): reason
`internal-error`, or the access it was refused, with its traceback in one
private file under the installation's `faults`, credentials cut, that the cause
names. The dispatcher and the sync pass both make one through `faults.cause_of`.
A refusal is not a fault and keeps no file.

### Night schedule
`crate schedule install`, `show` and `remove` (`cli/schedule.py`, U295): the
night pass on launchd, one user agent, `cratekit.sync-night`, in the person's
own LaunchAgents, loaded into `gui/<uid>`, running the absolute `crate` with
`sync night` and nothing else at `--at` (03:17 local by default), its output
in the state entry `schedule_log`, carrying the configuration, state and gate
directories as the install resolved them. launchctl is reached through one
seam the suite replaces in every test; a failed load removes its plist once
launchd reads it gone, all three refuse as root, and install and remove refuse
beside a pass holding the staging lock.

### Staging lock
`core/staging_lock.py` (U293): one advisory lock, held by `sync land`,
`label sync --go`, `intake land-set` (U1135) and `sync night` for a whole run, and by `schedule install`
and `schedule remove` around their bootout (U295), so two passes never
download into the one staging folder; a second refuses `staging-held`. The
driver lock's rules, and reentrant within one process.

### Sync watermark
An audit record of how far one source got on a clean increment that processed
items. It never decides scope. Exception: the playlists source's `swept` set of
playlist ids, excluded from the next pass.

*Avoid:* the deletion watermark, or a date floor.

### Swept playlist
An account playlist the playlists source will not queue again: taken, or its
id in `swept` because its job succeeded. Swept means resolved, not acquired
(`swept_means: resolved-not-acquired`).

### Tools folder
The folder under the library root, `library.tools_dir` (`Music/Tools` unless
set), where silent separators and other tools live (U1169). A track whose file
is under it, or whose genre is punctuation alone as a separator's row of hyphens
is, is **left alone** by the genre tree: `cratekit.core.routing.left_alone` is
the one question every filer asks before it chooses a bucket, so `route resort`,
`route inbox`, `rebuild`, adoption and the filing after a landing place it
nowhere and name it (adoption's census category `left-alone`). A blank genre is
not punctuation, so a track with no genre still lands in Electronica / Other.
Nothing already filed is taken out.

### Taken playlist
An account playlist Cratekit has finished with (U242): its id is held in the
mark record's taken ledger, by a pass's `sync mark`, `label mark` or the set
archive, or by `sync taken` for one found with the old `DOWNLOADED ` prefix; or
its title still carries that prefix, until `sync strip` takes it off.
`playlists.is_taken` is the one test. The prefix itself is retired: no verb
writes it, save `sync unmark --pass prefix-strip`, which puts back the old
titles the strip took it off.

*Avoid:* reading a title for it; the record is what says so.

### Mark record
The library's `sync_marks.json`: the taken ledger (id, title, who took it, how,
when, released when `sync unmark` lets it go), and every title a pass's mark or
`sync strip` rewrote (pass, id, old and new title), stamped when `sync unmark`
puts it back, or lets the playlist go with no title of the mark's left to put
back. The only proof Cratekit wrote a title.

### Label folder
A followed label on the account: a root folder named for the label with one
private `<Label> <year>` playlist per release year, built add only by
`crate label playlists` and recorded in the ledger's `labels` map. Excluded from
sync as `label-folder`. `crate label mark` records landed years as taken;
`crate label prune` takes tracks off.

### Appended tree
A tree the database writer adds to and never rebuilds: the Record Labels tree.
A native landing files a label batch into `<Label> <year>` under it, making
missing nodes last among siblings; nothing is renamed, moved or removed. A filed
row is kept out of the landing's INBOX batch (U1121) and still joins Analyze. A
file with no year is named, filed nowhere, and lands in the batch.

*Avoid:* a cutover, or the account's label folder.

### Set playlist
The private account playlist an identified set becomes (`crate export set`, or
`intake set` on its own gate), recorded in the ledger's `sets` map by name,
with the tracks the verb added; `export set --prune` takes off those a
corrected list no longer names, and forgets them.
Excluded from sync as `set-playlist`. Once its download is proven (an intake
file named for it, an INSPIRATION playlist of its name, or the library holding
its tracks, the set not in a folder of a person's own), filed under `Downloaded Sets <year>` and recorded as taken, by a
set landing, `crate export archive` or `crate organize --only sets`, which a
sync pass plans.

### Inspiration playlist
An identified set's permanent rekordbox playlist under the taxonomy's
`[inspiration]` folder, named `{M_DD_YY posted} {DJ} {set name} {mon YY of the set}` (`feb 26`, U1091),
the day the set went up read from its page (`--posted` overrides it, and the
landing day stands in when the page names none), holding every owned
identified track in set order. Written by a landing given
`--set` or `crate intake inspiration --job`. Never rotated. Native trees only.

### Product made
A playlist the outbound ledger records as created here (`ledger.product_made`).
An adopted label year is recorded but not product made. `remove_tracks` and
`order_tracks` refuse any playlist that is neither product made nor half of a
playlist pair, except that `remove_tracks` also takes off tracks a dislike's
removal holds reserved in the ledger for that playlist (U1001, `swipe unlist`).

### Prune
`crate label prune` or `crate export prune`: takes ledger-added tracks off a
product made playlist on evidence (a hold, another label's release, a row that
left, a tombstone over the track), behind an explicit gate. Moves them to `pruned`. Never removes a
playlist, folder or heart.

### Heard
A label release the person listened to, recorded by `crate label heard` under
`labels.<id>.heard` in `label_sync.json`. Left out of the dated playlist planned
beside its year playlist; hearing its last release merges that dated playlist
into the year and removes it, unless it holds a **withheld** track.

### Label debris
An account playlist named `<label> LIBRARY` (case sensitive suffix), excluded
from sync as `label-debris`.

### Owned dedup
The sync scope rule: take the newest N items, drop identities the library holds.

### Offer window
How many of a label's newest releases a sweep keeps in review,
`labels.offer_per_sweep` (10) or the label's `--offer`. Queued, filed and held
releases take places; owned or tombstoned ones do not. What it never reached is
counted as `beyond`, less each release whose copyright line names another label,
and the part with no line is `beyond_unchecked`, said as "up to" (U238). Each
item carries `sweep_run`.

### Last asked marker
What `crate label sync` keeps per label in `label_sync.json`: the release ids a
question already covered and when. A release outside it is new; it takes offer
window places. Every answer, `not-now` included, moves it.

### Composer
A verb that queues only through other verbs' queueing paths and keys, declaring
no `long_running`: `crate sync all`.

### Guided source
A source `crate sync all` declares but leaves to another verb, `guided_by` on
its spec: labels, guided by `crate label sync`. Reported in `summary.guided`,
never in `not_queued`.

### Inbound half
A source's read only half, `inbound_key` on its spec. Favourites' inbound half
lists the account's hearts as an `intake.playlist` job and is queued whatever the
outbound confirmation says (`summary.favorites.inbound`).

### Hand mark
A tag beside a field a person set, named for the field with `hand` after it
(`genrehand`, `TXXX:CratekitGenreHand`), holding the day it was set (U1025).
Written by `tag set`, a `tag suggest --set` pick and a phone genre through
`swipe apply`; the energy level's (`energyhand`, `TXXX:CratekitEnergyHand`) by
a phone's energy band through `swipe apply` (U1024) and `tag energy` (U1244), which `analyze run` and
`analyze restamp` then leave; every automatic writer of the field asks
`write.hand_marks.is_hand_set` and leaves a marked file as `set-by-hand`. A
mark that cannot be read counts as a mark. The field `peak` is nothing but its
mark (`peakhand`, `TXXX:CratekitPeakHand`, U1125): see Peak band.

### Peak band
The band above the last energy band in every bucket that splits by energy
(U1125), declared in the taxonomy's own `[energy.peak]` table and never a row
of `[energy] bands`: A HAND BAND, with no `max`, so no energy level files a
track into it. A track is Peak when its file carries the peak hand mark, which
`crate tag peak` and Sift's Peak answer at `crate swipe apply` set (U1126),
`crate tag peak --clear`, `crate tag energy` and a Sift Low, Med or High answer clear, and no
automatic pass writes;
`routing.energy_sub(..., peak=True)` then answers the Peak sub whatever the
level, which the mark never changes. It competes with the bands
(`routing.competing_subs`), its playlist is made the first time a track in its
folder is marked, and its name in a bucket that labels its bands is the
table's `display_labelled`.

### Row baseline
`write.row_baseline`, the COUPLED state file `row_baseline.json` (U1026): each
row's genre word and the vocal My Tags it carries, by content id, as Cratekit last
left or saw them, with rekordbox's local update count. A row that now differs
from it, with no Cratekit write since, was changed by hand in rekordbox:
`tag rows` keeps it (`changed-by-hand`) and `metadata mytags-vocals` reads it
as a hand vocals answer. No entry, or a count gone backward, is `unjudged`; an
unreadable file refuses.

### Hand off
`Gates.hand_off`: copies a digest compared decision from one run to a run of
another verb that declares the same gate option, so its queued job can resume.
Copies an answer; never supplies one.

### Held back
A file a plan lists and declines, with its own action, out of `totals.count`.
`name apply` holds back `referenced` (for ever), `collides` and `unnamed`
(outstanding work). Referenced wins.

### Dark row
A collection row no prefix rule resolves whose file is not here under that
spelling. `name apply` refuses only when its file name matches a file the pass
would rename.

### Carried out in part
A run that did some of its plan: no `partial` outcome exists, so it fails with a
cause naming what is outstanding through `output.from_cause` and its own payload
(`rename-incomplete`).

*Avoid:* answering ok with warnings.

### Playlist adoption
In the outbound ledger, taking over a remote playlist recorded under another
display path when `ledger.recognise` recognises the crate; `reserve_playlist`
moves the record (`tracks`, `formerly`).

*Avoid:* `crate adopt`.

### Competing sub
A bucket sub a track may hold only one of (`routing.competing_subs`): the energy
bands and no reading sub, or the style subs where there is no energy split, plus
former places. Sub classes never compete.

### Former place
The playlist a bucket's tracks sat in before the bucket had its own folder,
`[[bucket.formerly]]` (`Soul / R&B` for R&B). A competing sub of the declaring
bucket and of the one whose folder holds it; only ever left, never filed into.

*Avoid:* the outbound ledger's `formerly`.

### Split place
`[[bucket.split_from]]`: a place another bucket still files into that this
bucket's tracks sit in (Soul in R&B's bands). Competes in the declaring bucket
only; `crate adopt move` moves its tracks to their own band, except a track
whose second genre names the holder, for which that band is its own (U340).

### Genre sub
`[[bucket.genre_sub]]` (`id`, `display`, `sources`): an additive playlist under an
energy split bucket for tracks whose genre is one of its exact sources
(`Rominimal` under Minimal / Deep Tech). Never competing. Filed by the tree
rebuild and `route resort`, not by the native landing or adoption.

*Avoid:* `sub_by_source`, or a sub class.

### Held elsewhere
An adoption plan entry withheld because its track already holds a competing sub
in the bucket, or holds the planned sub through a renamed playlist; listed on the
gate, settled by `crate adopt move`. `withheld_by` says which.

### Vocal membership
A track's place in its bucket's vocal sub, from the `vox` My Tag, as the
adoption plan holds it: `add`, `present`, `under-another-name`, `no-sub`,
`no-bucket` or `withheld`. Only `add` is written.

### Move
`crate adopt move`: one track leaving the competing subs its reading does not
name for the one it does, within one bucket, or, for a row `tag set`, `tag rows`
or `tag suggest` gave a new genre (U339, U1117), or `adopt backfill` offered,
leaving every sub of the bucket its old genre filed it in (Electronica / Other
for a row that had none or one too coarse), and
every place beside its band there, `with vox`, Favorites and a genre sub
(R-1965, Favorites kept while another playlist of that folder holds the row),
for the one its new genre names in another. The addition commits before the
removal (a soft delete of the membership, the only removal the guarded writer
admits, which closes its playlist up to 1 to N at the commit, U958). With no
reading it is Left.

### Left
A track the move plan found holding a stale competing sub and did not move, with
a reason (`no-reading`, `genre-names-no-style`, `held-under-another-name`,
`reading-names-neither-held`, `withheld-by-verdict`, `one-sub-held-by-two-rows`,
`former-place-not-named-by-genre`). Listed on the gate and digested.

### Closing up
What the guarded commit does to every playlist a membership removal marked a
row in or an add inserted a row into (U958): its live rows numbered 1 to N in the order rekordbox shows them
(stored number, ties by row id), its removed rows put at 0 with their own
removal time kept, each moved live row stamped with the commit's update count
and time (a row the same commit also added or marked keeps the count the
binding gives it), proven from SQL before the commit. rekordbox's Remove from
Playlist takes the row whose number equals the shown position, so a gap makes
a removal by hand take the wrong track. `crate repair numbers` closes up the
playlists older versions left gapped, rehearsed on a copy first (U1180).

### Account mirror
The `mirror` step of `crate organize`: an account root folder copying one
rekordbox routing folder, the Favorites folder, INBOX or the top level WIP folder,
one private playlist per rekordbox playlist (`<Folder> <Playlist>`, a WIP
subfolder's as `<Subfolder> <Playlist>`), kept equal each run. Unmatched rows
are named, never substituted. A batch leaving INBOX has its mirrored playlist
removed, unless it may hold an edit no organize took, when it is left and named
(R-2917). An edit on the account to a WIP playlist is held, never carried. An ISRC tie is matched to the lowest provider id after narrowing.
A `--pairs` sync pass leaves it planned at its gate, last (U1159).

*Avoid:* an export (one way, add only) or a pair (both ways).

### Remembered miss
A library row the account mirror could not match, in the ledger's
`mirror_misses` with what it was asked under; not asked again until that changes
or `crate organize --rematch`.

### Frozen mirror plan
The library and matches the mirror plan read on the run that showed its gate,
kept under `mirror_plans`, so the answering run applies the approved plan.

### Custom playlist twin
The rekordbox copy of a downloaded custom playlist (`sync/twins.py`,
`crate sync twins`): named as on the account less any old `DOWNLOADED `, and
renamed with it unless a person named it in rekordbox (U1238), a name an older
database brought back being Cratekit's where the row is as it was (R-3336), in
`Custom Playlists <year>` beside INBOX, paired with the account playlist, or in
its **home**, the rekordbox top level folder named as the account folder that
lists the playlist (U1133, `twins.home_of`), or, for an account folder
`outbound.twin_homes` maps, the folder of its name inside the rekordbox top
folder it is mapped to, `GUEST / Guest Inbox` (a **mapped home**, U1204), or,
for a playlist whose account name starts with a word `outbound.twin_name_homes`
maps, directly in the top folder that word names, `GUEST / guest_12` (a **name
home**, U1219), a mapped folder winning over the word and the word over the
account folder's own name;
`sync twins` also moves one already landed there, and from a mapped or a name
home to another mapped home when its account playlist changed folder. Never rotated. A playlist taken with every track already owned lands nothing, so its
twin is made by its job, `crate sync twins --job` (U1116), which a night pass
and the menu bar app's Sync plan at its gate for the app to answer (R-2667),
unless a landing of the same pass claims it and makes its twin (U1139). A
playlist taken by hand gets its twin by its job too, once the tracks it lacked
have landed, read against the library as it stands (U1168). Its rows are found
by the job's own reading of the music files when the database names none
(U1206, `sync/track_rows.py`), since a landing leaves a row's ISRC empty.

*Avoid:* the INBOX playlist, or a mirror.

## Review

### Review item
A persisted question for a person, addressable across sessions, never a file to
edit.

### Verdict
The stored decision on a review item: one candidate, or none. `superseded` is a
third value no person gives: a rule (ISRC, credited, exact hold) settled the row
first; `clear` revokes it like any verdict.

### Confirm gate
A recorded permission for this invocation to proceed; not a verdict. Ordinary
gates are answered in the invocation that met them; explicit ones are not.

### Explicit gate
A gate answered only by a separate recorded act against the run,
`crate run decide RUN_ID GATE OPTION`, never by a flag, config key or
environment variable. So the verb refuses, the answer is recorded, and the verb
continues with `--run RUN_ID` (or `run decide --continue`). A queued child
inherits the run.

### Run
The persisted record of one invocation: which verb made it, decisions by gate
with their actor, the digest each gate offered (recorded where the gate was
reached), and the screen each waiting gate refused with, which `crate run show`
prints (U961). Continued with `--run`; owned by one verb.

### Bound answer
An answer recorded only over the plan its screen showed: `crate run decide`
given `--expect-digest`, refused and nothing recorded unless the run offers
that digest for the gate now (U962). The menu bar app answers as the actor
`app`, always bound on a gate that shows a plan, and mints the backup
acknowledgment only by the ages rule a session's answer takes, which every
live write over it judges again (U1177). A paired
phone's Approve does the same as its own id (see Phone actor).

### Phone actor
The actor a paired phone's Approve is recorded as (U1010): the phone's own id,
`phone-` and twelve hex digits, on the gate, the backup acknowledgment and
each applied answer's `applied_by`, so an audit tells a phone's Approve, tapped
or sent by Approve automatically (U1053), from a session or the app. Like `session` and `app` it mints only by the ages rule,
never the terminal rule, and its answer is always bound to the digest the
phone's counts were read from. Since U1187 it also answers a landing's gate,
`intake.land.native`, for a phone landing approval is on for, and an answer
recorded as any id spelled `phone-` takes the menu bar app's verdict rule
there (`Gates.answered_by_app`), whatever route recorded it.

### Playlist of yours
A live playlist membership that keeps a row from removal (U1059): one in a
playlist that sits in a keep folder, `library.keep_folders` (WIP, GIG READY,
ARCHIVE and Bandcamp Purchases as shipped, each found by name at the
playlist tree's root, case and inner spaces counting and the spaces around it
not, U1075), or anywhere beneath one. `swipe plan`, `sync
removed` and `intake unland` read it through one shared test. Every other playlist keeps nothing,
Cratekit's own and a person's alike. Every doubt keeps: a keep folder at the
root never or twice refuses the plan, a membership whose playlist row is
missing keeps, named by its id, and so does a playlist whose parents do not
reach the root.

### Swipe answer
What one paired phone said about one row (U985): a like, dislike, skip,
favorite or undo, a vocals answer, a genre answer or an energy answer (U1023,
`low`, `medium` or `high`, applied by a person's `swipe apply`, U1024), with the phone's own time
and an id the phone made. For the four swipes the latest phone time stands per
row across every phone, a tie to the later arrival; vocals, genre and energy
each keep their own latest. Its state is `waiting` until an applier settles it as
`applied`, `kept` or `no effect`, or an undo from its phone takes it back to
`no effect`; an undo itself is recorded settled, and so is a swipe that
arrives after an undo its phone made later. History is never rewritten.

### Swipe apply
The one gated pass that acts on a phone's dislike (U991), on its vocals
answer (U999, see Hand vocals answer), on its favorite (U992) and on its genre
chosen (U1000): each row `swipe plan`
offers leaves the collection through `sync removed`'s own removal, its file
goes to its volume's Trash through `delete review`'s own checks, its version is
tombstoned, and its answer reads `applied` beside a record that the version is
to come off the account's playlists. Rehearsed on a copy first. A row a
stopped pass removed is shown as `finish` and completed by the next, unless
its dislike was undone since; that row is named with the session to restore. A dislike its settings or its phone's cap only
let mark removes nothing (U1003, see Phone cap).
In the same plan, digest and gate (U992), each row's standing favorite is
placed as `favorites add` places one, dated by the month of its swipe, before
any row is removed; a favourite that cannot be placed refuses the whole pass.
Each genre chosen on the phone (U1000) is written there too, by `tag set`'s own
planner and writer, after the favourites and before any row leaves; a
`verified` genre answer is a record only. With `swipe.auto_apply` on (U994),
`swipe serve` runs it `--unattended` once a phone's answers stop coming, and
the menu bar app runs that same run when rekordbox quits (U1012, `swipe serve
--apply-waiting`), the dislikes and favourites only, answering its gate as
`app`; see Unattended apply. Any paired phone may also approve the whole plan, seeing its counts
only, answering as the phone (U1010, see Phone actor).

### Unattended apply
The one write to the live database with no person at its gate (U994):
`crate swipe apply --unattended`, started by `swipe serve` after a phone's
batch when `swipe.auto_apply` is on, once no new answer has come for a minute
and at most five minutes after the first (U1229), or by the menu bar app through `swipe
serve --apply-waiting` when rekordbox quits with answers waiting on it alone
(U1012), under the same rule. It mints the backup acknowledgment as
`app` by the ages rule, answers `swipe.apply.confirm` as `app` bound to the
digest its run offered, and waits, writing nothing, on any refusal before
the write, or when its plan would remove more tracks than
`swipe.auto_apply_max_removals` (U1235, 50), the run then left at its gate for
a person; the reason is said on the phone's History. The same limit holds a
session's yes to an `organize` that would unfile more tracks (U1242). Each applied answer
keeps its run, actor and time (`applied_by`).

### Phone cap
What one paired phone's dislikes may do (U1003): `remove` or `mark`, set on the
Mac by `swipe pair --cap` and changed by `swipe phones --cap`, never by the
phone. A dislike removes only when both `swipe.dislike` and its phone's cap say
`remove`; the weaker decides, read when the pass plans. A marked dislike
removes nothing, puts the track in Disliked and reads `kept`. Liked and
Disliked are Cratekit's own playlists, found by recorded row, mirroring the
standing answers, and protect nothing.

### Hand vocals answer
A phone's Vocals or No vocals for a row (U999), the latest standing across
phones. It outranks the model's score everywhere the vocal My Tags are
derived: `metadata mytags-vocals` reads it first, and `swipe apply` adds `vox`
for a Vocals answer, with the model's gender, and takes all three vocal values
off for a No (R-2277), each association marked removed through the guard's one
untagging admission. The score in the file stays the model's. A `vox` taken off
or put on by hand in rekordbox since the Row baseline was recorded is a No or a
Vocals answer too (U1026), outranking an older phone answer in `metadata
mytags-vocals`, and no value taken off by hand is added back, by that verb or
by `swipe apply`, where a Vocals answer on a row whose `vox` was taken off reads `no effect` (R-3366).

### Swipe deal
The tracks one phone is given next (U986): rows it never swiped first,
shuffled, or by the day added under Newest or Oldest added (U1046), then rows
whose wait has lapsed, the longest lapsed first. A deal draws from the whole
library, one playlist, or New downloads, the rows added in the last
`swipe.new_days` days, newest first by default (U1068). A wait is
read from that phone's own standing swipe; a track dealt and not swiped there
is held back for `swipe.unanswered_days`, unless the phone names it as
released, let go to make room for another source or by a switch mid deal
(U1027, U1045), which ends that hold at
once. What was dealt is kept beside the answers.

### Paired phone
A phone that exchanged a pairing code from `crate swipe pair` for its own id
and token (U993). The code is eight digits, lives five minutes and is spent
once; the token is kept only as a digest, and every route of `crate swipe
serve` but pairing and the app's own files needs it. A revoked phone is
refused on every route; each answer a phone sends carries its id. When it
last synced is its latest answer recorded or card dealt (U1011).

## Findings

### Residual finding
A real defect recorded rather than fixed, in `docs/residuals/` until it lands
and numbered on `main` in `docs/residual-findings.md`. Numbers never move. Not on
the board unless it passes the board bar. Residual answers whether a finding
blocks on its own merits only; a red battery still stops a merge.

### Blocking finding
A finding that holds a merge: driven end to end, with a named cost to a person,
over an input a driven producer reaches. It blocks the branch that made it
reachable.

## Flagged ambiguities

- **Watermark**: deletion's is a sequence floor; sync's is an audit record and
  never a scope filter.
- **Landed**: a unit lands when it merges; a planned verb lands when its marker
  clears.
- **Reachable**: whether a producer can be driven to an input, versus when it
  became reachable (which decides whose finding it is).
- **Foreign**: a convergence check's `foreign` nodes are undeclared nodes under a
  governed root, reported (one bearing a name a genre files into and holding a
  filed track that the check could not tie to one destination, under a
  renamed folder or beside a folder a write made again, is `unidentified`, not
  compared, instead); the foreign folder `DEADCA7` at the playlist root is another
  app's, and no commit may touch it (`core/foreign_tree.py`).
- **Relay**: native Relay is the retired local pipeline; the relay thread carries
  decisions page answers to cards.
- **Held**: held release, held row, held plan, held back, held elsewhere and on
  hold are different things; see each.
