# Residual findings

Findings that are accepted but not yet fixed. The Definition of Done requires
this file to be current before each merge, so a known problem is a recorded
decision rather than something a future reader has to rediscover.

Each entry says what was found, why it was not fixed here, and what closes it.

The older findings are archived by number range in `docs/ledger/`, every entry
byte for byte as filed, and `board.py residuals --search WORDS` searches them
all. An amendment to an archived entry is made in its archive file.

---

## R-2021. A with vox playlist adopt apply recorded reads unexpected once the library has no vocal calibration

**Found:** at the review of #1022, R-1991, 2026-11-23.

**The mechanism.** `adopt apply` now records its vocal additions' playlists.
A recorded destination is compared on every check whatever this run derived,
and the check's own filter takes only the playlist signal dimension out of
`unexpected`, so with no calibration the recorded `with vox` playlist's tracks
read `unexpected`. A rebuild's record has the same shape for a vocal
destination it recorded while calibrated.

**Measured cost.** Driven at round one at the check: with a threshold the
tree converges, without one `unexpected:deep_house/with_vox:1`, where the
base said matching. Losing the calibration after an adoption filed a vocal
membership was not driven through a verb.

**Closes when:** the check leaves a recorded destination in a dimension this
run did not compare out of `unexpected`, as `left_behind` already does.
Ledger only, the reachability unmeasured.

---

## R-2022. The title analyze run gives a file with no title tag misses five shapes, each as main missed it

**Found:** at review round two of #995, U343, 2026-11-23.

**The mechanism.** Since review round one of U343, `analyze run` writes the
naming engine's headless title (the stem, a lossy marker set first) on a file
with no title tag, so `analyze adopt` can stamp the landed row
(`analysis/cli.py` `_untitled`). Round two drove five shapes it does not settle,
each behaving as origin/main does with its headed title:

1. A file the run does not measure, a name already carrying a head
   (`skipped-prefixed`) or one the detector cannot read (`skipped-undecodable`,
   a FLAC or M4A cut short), keeps no title tag; adopt leaves its row
   `title-tag-differs` on every pass, and the check counts it among the bare
   titles (the line says adopt names any it leaves).
2. A title the reader cannot read is overwritten by the stem: a FLAC whose
   first TITLE value is empty, an M4A whose title atom holds Latin 1 bytes.
3. An identifier stem (`92654769`) is titled with the identifier, so `name
   apply` composes `Artist - 92654769`, or holds a file with no artist as "not
   renamed to its title alone".
4. The library matcher misses a file with an artist tag and a title spelled
   `Artist - Title`, the title the stem gives (`acquire/match_library.py`).
5. `analyze run` pointed at a landed folder writes the stem as title onto a
   file the collection references, so its tag and its row disagree (main
   renamed such a file).

**Measured cost.** Driven on fixtures by the round two reviewer, every shape
identical on main but the fifth, where main's cost was larger. Whether a real
download or rekordbox produces the first four was not measured; nobody was
shown to point the run at a landed folder.

**Closes when:** each shape is given a title the landing lands (or is refused
by name), or recorded as accepted. Ledger only: no shape is new with U343.

---

## R-2023. analysis/separation.py's harmonic function has no shipped caller since the run stopped reading a key

**Found:** at the build of #995, U343, 2026-11-23.

**The mechanism.** `separation.harmonic` separated the harmonic part the key's
chroma was read from under the `whole` and `windows` key methods. U343 took
the key out of the run, so nothing under `src` calls it; only
`tests/test_analysis_separation.py` does. `separation.harmonic_percussive`,
which the energy measure calls, shares its module and stays used. Left in
place because the brief named the detector, the agreement and the check, not
the separation module, and its pins guard the energy's sibling.

**Measured cost.** None to a person: a function and its tests a maintainer
reads and keeps green for nothing. Its five tests that fail under librosa
1.0.1 on main and the branch alike are R-1633's, not this one.

**Closes when:** `separation.harmonic` and its tests are removed, or a later
unit names a caller for it. Ledger only, maintainer facing.

---

## R-2024. analyze run's answer still words a skip and a no answer by the head and the key it no longer writes

**Found:** at review round one of #995, U343, 2026-11-23.

**The mechanism.** Since U343 `analyze run` resumes on the `analyzed` mark and
measures no key, but its words are the old ones. A file skipped because it
carries the mark is reported `skipped-prefixed`, though its name carries no
prefix (`analysis/cli.py` `handle_run`, and `analysis/run.py` `run_batch`). A
detector that answers nothing settles a file `skipped-no-key`
(`analysis/light.py` `analyse`), a name from when None meant a keyless track;
the shipped detector answers None only without the analysis extra, which the
run refuses first. The answer's summary key is still `head_agreement` though it
carries the tempo's agreement alone. Kept on purpose: each is a word a reader
of the JSON answer, the reserved causes ratchet and the restamp's
`--scored-by` (which reads any status but `analyzed` as not scored) key on.

**Measured cost.** Driven by the reviewer: a second real run over seven marked
files answered `by_status: {"skipped-prefixed": 7, "skipped-undecodable": 1}`
over files with no prefix. A reader is told a prefix that is not there; no file
is written or skipped wrongly.

**Closes when:** the statuses are renamed (`skipped-measured` for a mark or a
head, a no answer word for `skipped-no-key`) and the summary key renamed, with
every reader of each moved in the same change, or a decision records keeping
them. Ledger only: a wording in a report, no file or row at risk.

---

## R-2025. A machine named by a plain word is caught only in the host forms the scan lists, not a tailnet name, an unlisted suffix or a host typed in a shell prompt

**Found:** at the review of #1025, U957, 2026-11-23.

**The mechanism.** `_host_forms` in `scripts/scan_repo.py` lists the shapes
in which a detected ordinary word names the machine: `<t>.local`, `.lan`,
`.localdomain`, `.home.arpa`, `user@<t>`, `//<t>/` or `//<t>:port`, a UNC
`\\<t>\`, and `<t>:/path` or `<t>:~`. The base matched the bare word anywhere,
so every other form it used to catch now passes: a tailnet or router suffix
(`.ts.net`, `.fritz.box`), `.home` and `.internal`, which were tried and
removed because `Path.home()` and attribute access read as hosts, a default
shell prompt (`<user>@<t> ~ %` is caught by the `@` form, `<t>:~ <user>$` by
the scp form, but `[<t> ~]` is not), and a UNC path inside a source literal
with doubled backslashes.

**Measured cost.** Round one drove thirteen such forms: the base flagged all,
the first head none; the fix round restored the listed ones. The tree writes
none of the remaining forms today (grepped), so no producer was driven. The
other way, the `user@<t>` form reads `someone@somewhere` and `line@hours`
in two test files as hosts, so a machine named `somewhere` or `hours` is red
there (round two, through `scan_tree`); a URL host such as `https://host/x`
is red by design.

**Closes when:** a form that names the machine and not ordinary prose is
added to `_host_forms` with a test, after driving it over the tree for the
words the tree writes. Ledger only: maintainer facing.

---

## R-2026. A detected login or home name that is also a common word, such as a given name, passes the scan in prose

**Found:** at the review of #1025, U957, 2026-11-23.

**The mechanism.** `machine_identity_tokens` relaxes every detected token
whose lower case form is on `scripts/scan_ordinary_words.txt` to the path and
host shapes, the login and the home directory name as well as the hostname
and the volumes. SCOWL size 35 carries many given names in lower case as
common nouns or verbs (mark, frank, grace, rose, amber, heather among the
thirteen the review probed), so a contributor whose login is one of them is
caught at `/Users/<name>` and `<name>.local` but no longer in prose such as
"curated by <Name>".

**Measured cost.** Driven with the login and home patched to a probed given
name: the base flagged the bare name once, the branch not at all. No real
producer was driven; it is the price the brief sets on purpose, since the
same rule is what lets a machine named by a plain word pass.

A login or home name that is both on the list and a stand in segment
(account, example, library, music, name, somebody, someone, volume) is not
caught in its own home path either, since a stand in segment does not count
as naming the machine; round two drove `USER=music` over `/Users/music/...`:
round one's head reported it, the fix round's does not. The home directory
class already treats those segments as anonymous, so the cost is marginal,
the trade for `/Volumes/Music` in the docs.

**Closes when:** the login and home tiers are kept bare unless declared
otherwise, or the contributor declares the name in `.scan-identity`, which
the docs already advise. Ledger only: maintainer facing, nothing a DJ pays.

---

## R-2027. A Python attribute named local reads as a host form, so a machine named by a word the code uses as a variable stays red

**Found:** at U957, #1025, 2026-11-23, driving the words the brief's ten files share.

**The mechanism.** The `<t>.local` host form cannot tell `first.local !=
second.local` or `str(self.local / "config")` in code from a host name in
prose. A machine named by one of the words the tree writes as a variable
with a `local` attribute (first, second, other, self, area, among the words
driven) still fails the scan on those files.

**Measured cost.** Driven with the hostname patched to each word: the files
`tests/test_intake_land_rehearse.py` and `src/cratekit/core/rehearsal.py`,
and three mutation records quoting the latter, are red for those words. The
base was red for them too, bare, so nothing regressed; the brief's goal is
unmet for a machine named by one of them.

**Closes when:** the `.local` form refuses an attribute shape it can tell
apart (a following operator, method or path join) without missing a host in
prose, or the variables are renamed. Ledger only: maintainer facing.

---

## R-2028. a resort or rebuild resume refused because another driver holds the job carries the holder's findings so far as its own steps

**Found:** at the review of #1036, R-2020, 2026-11-24.

**The mechanism.** Each resume drives inside `ReportedDrive.owing()`, which
adds the after check's sentences, read from the committed item reports, to any
refusal raised there. `job-driver-held` is raised inside it, before this run
claims anything, so the refusal names what the other driver's finished trees
left and did not compare, counted so far while it keeps going. That is
against the rule `test_a_refusal_raised_before_the_drive_carries_no_leftover_step`
states for the resort's calibration refusal (a run that drove nothing answers
for no tree). The resort did this on the base; the rebuild does it from
R-2020. `rebuilt` also turns `DriverHeld` into a plain `CratekitError`, keeping
its reason and exit code; no reader in the process tells them apart for these
verbs.

**Measured cost.** Driven with the driver lock held in process: exit 20,
`job-driver-held`, with the leftover and the not compared sentences of the one
committed tree as steps. True of that tree, and partial. Not driven with two
processes.

**Closes when:** `owing()` adds the steps only when this run claimed an item,
or the driver held refusal is raised before it. Ledger only.

---

## R-2029. a resort job an older build queued is told at its gate that the drive names the playlists not compared, and a drive over an older build's item reports names none

**Found:** at the review of #1036, R-2020, round two, 2026-11-24.

**The mechanism.** `routing_cli.UNRECORDED_UNREAD`, the gate's line over
facts frozen before R-2020, says "the drive names any it finds". A job the
older build already finished, or that this build finished, has no drive left,
and `--job` answers `ok succeeded` with no warning. And `rebuild.after_messages`
reads an item report with no `unidentified` key, which an older build's resort
worker wrote, as nothing unread, so a job left open with one tree done by the
older build names no unread playlist for that tree on either exit.

**Measured cost.** Driven: the base queued a job, this branch drove it (named
the playlist), and a second `--job` showed the gate's promise over a job no
drive was left for. A job the base itself finished was not produced (its
worker refused on volume identity in the harness). The second shape was
driven only with a stand in report; its producer needs two routed trees or a
crash window, and the shipped taxonomy derives one tree. The gate's line
already says the count may leave some out, so neither is a clean report.

**Closes when:** the line says a drive still to run names them, and a report
without the key is named as one that did not record them. Ledger only; it
closes by itself once no job queued before R-2020 is open.

---

## R-2030. the favorites step skipped warning reads every item the drive did not find done, and counting a done one too kills no test

**Found:** at the review of #1036, R-2020, 2026-11-24.

**The mechanism.** `rebuild.ReportedDrive.of` reads `driven`, the trees this
run drives, as every item not yet done, and only the favorites step skipped
warning (U132) reads it. The round one review changed the filter to keep every
item, done or not, and no test died; the base's two resumes read the same
filter and had the same gap.

**Measured cost.** None measured: a job continued with a tree already done and
a taxonomy whose favorites class is missing would name that done tree's skipped
step again, which is true of the tree and only says it twice. Not driven.

**Closes when:** a resume over a job with one tree done and one pending, under a
taxonomy with no favorites class, asserts the warning names only the pending
tree. Ledger only.

---

## R-2031. the rebuild and resort workers build and stage their item report after the write landed, so a failure there fails an item whose write is done

**Found:** at the review of #1036, R-2020, 2026-11-24.

**The mechanism.** `cli/rebuild.handle` and `routing_cli.handle_resort` call
`rebuild.after_report`, which loads the taxonomy again, and stage the report
under the queue store, after `rebuild_governed_tree` committed the membership
and cleared the flag. A raise there (an unreadable taxonomy, a queue store
that cannot be written) fails the item over a write that landed, and a resume
drives the tree again, which adds nothing the second time. The resort had this
shape on the base; the rebuild has it from R-2020.

**Measured cost.** Not driven: the producer, a queue store that refuses a write
between the commit and the staging, was not built.

**Closes when:** the report's inputs are read before the write, or a failure
staging it is said rather than failing the item. Ledger only.

---

## R-2032. the playlists a resort or rebuild did not compare are named without their tree, so two trees' same named playlists read as one name twice

**Found:** at the review of #1036, R-2020, 2026-11-24.

**The mechanism.** `rebuild.unidentified_message` names each playlist as
`FOLDER/PLAYLIST`, the way `crate converge` names it inside one tree's line.
The resort's gate facts and `rebuild.after_messages` gather every tree's
playlists into one list, so over two routed trees holding a playlist of the
same folder and name the sentence says that name twice, "under the tree", and
a person cannot tell which tree each is under.

**Measured cost.** Driven only with a stand in: a second process continuing a
rebuild over the same tree twice named `Loud! Room/Unsorted` twice. A library
whose taxonomy derives two routing trees, each with such a playlist, was not
driven; the shipped taxonomy derives one.

**Closes when:** each entry carries its tree where more than one tree is named,
or the day a taxonomy derives two trees. Ledger only.

---

## R-2033. A mutation row on a part of the verb table derives the full suite as its subset

**Found:** at the review of #977, U328, round one, 2026-11-23.

**The mechanism.** A row with no `tests` of its own is given the test files
that import the mutated module (`mutate_table.derive_subset`). 91 test files
import `cratekit.cli.registry`; no test imports a part, since a verb is read
through the registry, so a row on `cli/registry_*.py` falls back to the full
suite.

**Measured cost.** Driven by the reviewer through `derive_subset`:
`cli/registry.py` gives 91 test files and each of the five parts the full
suite. The fallback is the safe direction, so no kill is missed; the cost is
a full run, about seven minutes on the cloud container, for each row a later
card writes on a verb's entry without naming its tests. Not timed on a real
row. The 35 replayed rows carry the tests their recorded kills name.

**Closes when:** `derive_subset` reads a part of a split module as its
module, the registry's parts by `cli/registry.py`'s own imports, or the rule
for a row on a part is written where rows are written. Ledger only.

---

## R-2034. No battery check holds the 1,500 line bar on a source file, and two files sit within eight lines of passing it

**Found:** at the build of #977, U328, 2026-11-23.

**The mechanism.** Point 2 of #847, U290, asks that no source file under
`src/cratekit` outside `_vendor` pass 1,500 lines. The measure,
`scripts/refactor_measure.py lines --files`, prints the files over it, and
nothing in the battery runs that reading: `cli/registry.py` stood at 2,459
lines and then 2,544 under a green suite until an audit measured it. U328
split the registry and added a test that holds the registry and its parts to
the bar (`tests/test_cli_contract.py`), and holds no other file, since a check
over every source file would redden cards building beside it.

**Measured cost.** None to a person using a verb. On the head U328 merged,
`core/review.py` is 1,495 lines and `cli/setup.py` 1,493, so six more lines
on the first or eight on the second pass the bar with the suite green, and
the next audit of #847 finds point 2 short again. The next four are `intake/native.py` 1,438,
`modules/tools/backup.py` 1,429, `core/cause.py` 1,419 and
`label/sync_cli.py` 1,409.

**Closes when:** a battery test fails on any file under `src/cratekit`
outside `_vendor` over `LARGE_FILE`, landed when no card that grows one of
the two files is building, or the audit card of #847 decides the bar is read
at audits only. Ledger only: a maintainer facing count.

---

## R-2035. The two text readers of the verb table pool tuple and constant names across its files, and the board's reads every registry file on disk

**Found:** at the review of #977, U328, round one, 2026-11-23.

**The mechanism.** `scripts/refactor_measure.py` `verbs_from` and
`scripts/board.py` `planned_units` read the verb table as text, the registry
and its `registry_*.py` parts together since U328. Both keep one mapping of
names for all the files, the last file read winning, where Python binds a
name per module. And `planned_units` reads every `registry*.py` under
`src/cratekit/cli` whether `cli/registry.py` assembles it or not.

**Measured cost.** None on the tree: no part binds a string constant, each
part holds one tuple under its own name, and a test holds each reading to the
live registry. Driven by the reviewer on fixtures: a constant bound in two
parts gave `{2: ['m.a', 'm.b']}` where Python gives units 1 and 2; a second
`ENTRIES` tuple in a `registry_tools.py` replaced the table with no refusal;
a tuple that stars itself ends in `RecursionError` where the base raised
`ValueError` (Python cannot import that source either); a `registry_old.py`
nobody imports, holding a marker, was read as owing a unit; and a half
written `registry_wip.py` ended `planned_units` in an uncaught `SyntaxError`,
as a half written `registry.py` did at the base. The producer of each is a
file nobody has written.

One file over, and the same at the base: `planned_units` has no refusal for
a tree with no `cli/registry.py` and returns no unit owed, so `board.py
closing` would pass a trailer over a register it could not read. The live
table holds no `planned_in` marker today, so the test that holds that reader
to the live registry compares empty with empty; U328's fixture test is what
reads a marker.

**Closes when:** both readers resolve a name in the file that uses it and
refuse a name two files bind, and `planned_units` reads the parts
`registry.py` stars and no other file and refuses a tree with no registry.
`refactor_measure.py` has three lines left under its 1,500 and the seventeen
scripts of #979's bar thirteen under 7,374 (`board.py` 26 under its own
1,500), so it waits on room there. Ledger only.

---

## R-2036. The seventeen scripts of U330 passed 7,374 lines on main, by the privacy scan's host forms

**Found:** at the last merge of main into #977, U328, 2026-11-24.

**The mechanism.** Point 6 of #847, U290, holds `scripts/` to the standard
U330 (#979) set: the seventeen scripts its brief names total at most 7,374
lines. U330 left them at 7,360. U957 (#1025) landed `scripts/scan_repo.py`'s
host and path forms for an ordinary word, 164 lines, and nothing in the
battery holds the total, so it passed the bar under a green suite.

**Measured cost.** `wc -l` over the seventeen files the brief of #979 lists:
7,327 at `e0573a66` and 7,443 at `c5fb1015`, both on 2026-11-24, 69 over.
U328 adds 1, in `scripts/board.py`, so its merged head reads 7,444. No file
in `scripts/` is over 1,500 lines. None to a person using a verb.

**Closes when:** the audit card of #847, #987 (U338), measures point 6 again
and files a further card for the total, or Phillip moves the bar for the
scan's new forms. Ledger only: a maintainer facing count.

---

## R-2037. The source total passed 193,000 lines on main while the further cards of U290 built, by feature cards

**Found:** at the build of #977, U328, 2026-11-23.

**The mechanism.** Point 2 of #847, U290, asks that `src/cratekit` outside
`_vendor` end at or under 193,000 lines. The final audit (#872, U315) read
188,904 on `d289f61` and held that half of the point. Feature cards kept
landing while the further cards built, and nothing in the battery holds the
total, so it grew past the bar under a green suite.

**Measured cost.** `scripts/refactor_measure.py lines`, and `wc` over the
tracked files for the earlier commits: 188,904 at `d289f61`, 190,196 at
`392a2d1`, 191,607 at `4d1ff8b9`, 191,899 at `c84dc4ac`, 192,016 at
`99e0cbc0` and 193,136 at `2e8681d1`, all on 2026-11-23, then 193,253 at
`e0573a66` and 193,382 at `c5fb1015`, the base U328 merged on. U328's
split of the verb table adds 107 more, the five parts' heads and the
assembly, so the head it merged reads 193,489, 489 over. None to a person using a verb.

**Closes when:** the audit card of #847, #987 (U338), measures point 2 again
and files a further card for the total, or Phillip moves the bar for the
features added since. Ledger only: a maintainer facing count.

---

## R-2038. A name a listed module re-exports is bound twice, so a test that patches its origin does not reach a caller reading the listed module

**Found:** at review round one of #980, U331, 2026-11-23.

**The mechanism.** U331 routes each feature package's reach into an unlisted core module through a listed module that re-exports the names, `from cratekit.core.snapshot import assert_room_for_check as assert_room_for_check` in `core/session.py` among them (`session` for `preflight`, `processes` and `snapshot`, `config` for `profiles`, `jobs` for `discovery`, `pool` for the cores' ceiling, `active_taxonomy` for `foreign_tree`). Each is a second binding of the same object. A caller in a feature package now reads `session.assert_room_for_check`, so a test that monkeypatches `snapshot.assert_room_for_check` changes nothing that caller sees.

**Measured cost.** Maintainer facing. Round one found the room test patched the name it was meant to hold, and it now takes the room away below both bindings. `tests/test_import_rules.py` asserts every re-exported name is its origin's object, which holds the bindings equal at import and not under a patch. No user facing cost was driven.

**Closes when:** a test of a re-exported guard patches what both bindings call, or the rules name each re-export a patch must reach. Ledger only.

---

## R-2039. The doctor's help sits two modules under its ceiling, and a top level import of active_taxonomy on its path costs both

**Found:** at the merge of main into #980, U331, 2026-11-24.

**The mechanism.** `tests/test_cli_lazy.py` holds `crate doctor --help` under a ceiling of cratekit modules, 90 when this card measured it and 95 since U328 put the registry's table in five parts that load at every start. Round one put the foreign tree's names on `core.active_taxonomy`, so every module importing `active_taxonomy` at its top loads `core.foreign_tree` too. With U343 merged the help reached 90 and the test failed. `cli/doctor_state.py` and `core/taxonomy_upgrade.py` now import the loader in the one function that reads it, and the help loaded 88; with U328 merged it loads 93 of 95.

**Measured cost.** Maintainer facing. Two more modules on the doctor's import path, or a top level import of `active_taxonomy` put back in either file, which costs two, fail the test again. The mutation table holds both imports (rows S13 and S14).

**Closes when:** the doctor's help is measured with a margin a unit can spend, or its imports are cut further. Ledger only.

---

## R-2040. modules.outbound is no toggle's home, so the rules for a toggleable package no longer read it

**Found:** at the build of #980, U331, decided by 980-toggle-homes-1 on 2026-11-24.

**The mechanism.** `TOGGLE_HOMES` in `tests/test_import_rules.py` named `cratekit.modules.outbound` as one of `export`'s homes, and the whole `cratekit.favorites` package as `favorites`'. The registry gates one verb with `favorites`, `sync favorites` in `favorites/cli.py`, and the four export verbs with `export`. The rest of the favorites package builds four verbs no toggle gates and part of the landing, and `modules.outbound` is called by organize, sync, label, intake and the favourites sweep. With either toggle off, five ungated verbs could not build: five of the seven dangling lines main allowed. Phillip's decision, option 1, narrowed the table to what the registry gates: `favorites` owns `cratekit.favorites.cli` and `export` owns `cratekit.export`. No source file moved.

**Measured cost.** Maintainer facing. An always on package could import `modules.outbound` at its top level and no test of the import rules would fail, since it is no toggle's package any more. No verb's output changes.

**Closes when:** `modules.outbound` is split into what `export` owns and what every caller uses, and the ungated parts of `cratekit.favorites` move out of it, so each package belongs to one toggle (the decision's option 2, a restructuring card of its own with its own replay). Ledger only.

---

## R-2041. Three refusal origins name the package their module left

**Found:** at review round one of #980, U331, 2026-11-23.

**The mechanism.** U331 moved `analysis/check_cli.py` and `analysis/rekordbox_check.py` to `intake/`, and `core/rehearsal.py` to `intake/`. Their `_ORIGIN` tuples were kept as they were, `("analysis.check_cli",)`, `("analysis.rekordbox_check",)` and `("core", "rehearsal")`, since the card freezes what every verb prints, and the envelope prints the origin. Tests pin each one.

**Measured cost.** A refusal from `analyze check` or `intake land`'s rehearsal names a module path that no longer exists. A maintainer reading `cause.origin` looks in the wrong package. No user facing cost: the origin is a diagnostic field, and its text is what it always was.

**Closes when:** a card allowed to change printed output renames the three origins with their pinning tests. Ledger only.

---

## R-2042. analyze check and analyze vocals build without the analysis package and cannot run without it

**Found:** at review round one of #980, U331, 2026-11-23.

**The mechanism.** U331 made both verbs build with the `analysis` toggle's homes blocked by importing their analysis helpers at call time: `intake/rekordbox_check.py` takes `cratekit.analysis.agreement` inside the two functions that read it, and `vocals/cli.py` takes `cratekit.analysis.cli` and the loader's module inside the functions that call them. So rule four and the drive of each toggle off read both verbs as built. A run that reaches those functions still imports the package.

**Measured cost.** Not driven against a real install: no profile removes the analysis package's source, which every install ships, so no producer of a missing package was found. A toggle off hides the package from the import rules' drive, not from the interpreter.

**Closes when:** the helpers both verbs borrow move to a package no toggle owns, or the rules read a call time import of a toggle's home as a dependency of the verb. Ledger only.

---

## R-2043. A module handed over other than by a top level import is not followed by the import measure

**Found:** at review round one of #980, U331, 2026-11-23.

**The mechanism.** `scripts/refactor_measure.py` follows a name that is a module into that module, so `tags.art.read` and `from cratekit.core.tags import art` read as uses of `cratekit.core.art`. It follows only what a top level import hands over, through as many modules as pass it on by import. A module bound by an assignment, a star import, `getattr`, a function that returns it, a conditional import or an import inside a `try` is not followed, so a feature package could reach an unlisted module through a listed one under a single counted name.

**Measured cost.** Maintainer facing. Round two scanned the 25 listed modules at runtime and found none holding a module bound any way other than a top level import, so nothing in the tree uses an unfollowed spelling today.

**Closes when:** the measure reads the listed modules' runtime bindings beside their source, or the rules refuse a module attribute on a listed module that is not a top level import. Ledger only.

---

## R-2044. The toggle drive test drives four hand listed toggles of sixteen

**Found:** at review round two of #980, U331, 2026-11-24.

**The mechanism.** `tests/test_import_rules.py::test_with_a_toggle_off_every_remaining_verb_builds_and_formats_its_help` blocks the homes of four toggles it lists by hand, builds every remaining verb and formats its help, in a fresh interpreter. The other twelve toggles are read by the static rule alone, which follows top level imports. An import only a run makes, `importlib.import_module("cratekit.label.cli")` at the top of `sync/cli.py`, leaves the test green with `labels` off; the same line naming `cratekit.vocals.cli` fails it.

**Measured cost.** Maintainer facing. A verb left dangling by a dynamic import under one of the twelve toggles passes the suite. Round two found no producer in the tree: the static reading and a drive of every toggle both read 0. Driving all sixteen takes 25.8 s against about 8 s for the four, over METHOD's ten second bar for a test.

**Closes when:** every toggle is driven in a time under that bar, or `refactor_measure.py imports --drive` runs in the battery. Ledger only.

---

## R-2045. Three guards of the import measure kill nothing, a plain import inside a function, a chain past a second handed module, and the drive formatting help

**Found:** at the mutation table of #980, U331, 2026-11-24.

**The mechanism.** Three rows of `docs/mutation/u331.md`, each on `scripts/refactor_measure.py` and each promoted to the full suite, read zero. M02 lets a plain `import cratekit.x` inside a function hand its module over, as if it were a top level import; the tests hold the same rule for a `from` import inside a function (M03, killed) and not for this spelling. M08 stops `Tree._reached` at the first module handed on, so a chain read past it is not followed further; no fixture reaches a module through two handed modules in one chain. M09 drops `parser.format_help()` from the script's `imports --drive`, which no test runs: the battery's own drive test in `tests/test_import_rules.py` formats help itself.

**Measured cost.** Maintainer facing. A regression in any of the three would let the measure read a reach off the list, or a dangling verb, as clean, while the battery's own rules, which share the reading, stay green over the same fixtures. Not driven against the tree: the measure reads 0 reaches off the list and 0 dangling verbs on the branch either way.

**Closes when:** a fixture test in `tests/test_refactor_measure.py` holds each reading, a lazy plain import, a chain through two handed modules, and a drive whose builder succeeds and whose help fails. Ledger only.

---

## R-2046. A replay row names a test a later unit renamed away, and its batch then measures nothing

**Found:** at the kill set replay of #984, U335, 2026-11-24.

**The mechanism.** `killset.py`'s `tests_of` keeps a subset entry whose file exists, without asking whether its test does. Rows u135 A8 and A12 name `test_a_set_landed_once_keeps_one_inbox_playlist_named_for_the_set` and `test_inspiration_join_stays_pinned_beside_the_inbox_join` in `tests/test_u135_set_inbox_join.py`, which no longer define them, so the subset collects nothing and `mutate.py` refuses the whole batch with NOTHING MEASURED. The load calls (`load_spec`, `load_mapped`, `refuse_unrecorded_sources`) and a collect of the union of a batch's subsets both pass over it.

**Measured cost.** One helper container's run of before batch five, about twenty minutes, before the two rows were pointed at their file and the batch restarted.

**Closes when:** `killset.py rows` drops or widens to its file a subset entry whose node id does not collect, or the driver's load check collects each row's subset. Ledger only: maintainer facing.

---

## R-2047. One case of the sync pair merge fold runs the same merge as another

**Found:** at the review of #984, U335, 2026-11-24.

**The mechanism.** `test_the_side_that_leads_the_order` in `tests/test_sync_pair_merge.py` holds the cases `with_no_change..._leads_again-rekordbox` and `the_stopped_writes_order_is_not_read_against_the_base-stopped` with identical parameters. The base ran the same merge in the two tests they were folded from, so the fold kept every assertion and one case is redundant.

**Measured cost.** One merge run twice, under a millisecond; no guard lost.

**Closes when:** one of the two cases is given the input its base test's name describes, or the two are named as one. Ledger only.

---

## R-2048. Test slice four is 7.95 percent smaller, short of its 59,053 line bar and of the 13.97 percent share

**Found:** at the build of #984, U335, 2026-11-24.

**The mechanism.** The brief fixed the slice at 95 files and 68,640 lines on `d289f61` and its bar at 59,053. By the card's start eleven new test files had landed inside the same path range (U339, U340, R-1716, R-1950, R-1991, R-2020) and the old files had grown, so the range held 106 files and 74,245 lines. Eight builders trimmed it to U312's rules, folds through parametrize, shared helpers and builders, prose cut to the rule and its reason, with no blank line removed inside a test body and no statement packed, and reached 68,342: 5,903 fewer, 7.95 percent (per run of files 3.2, 4.9, 11.0, 9.0, 9.0, 9.3, 7.0 and 10.2 percent). Each stopped for the reason R-1941 gave: docstrings were already one line (3,276 docstring and 1,611 comment lines of 74,245), and the tests are distinct scenarios whose setup differs, so a fold needs a branch per row, and every helper pays its own def, docstring and two blank lines.

**Measured cost.** The slice is 9,289 lines over the brief's bar and 4,469 over the share floor of 63,873. No person using a verb pays for it; the epic's point 5 line bar stays missed by this slice's share.

**Closes when:** the audit card of U290 (#987, U338) settles point 5's line bar against the suite as it now stands, by a measure that does not count the separating blank lines PEP 8 requires, or by a card that removes whole tests a stronger test covers. Ledger only: maintainer facing.

---

## R-2049. The title differential's corpus is the tagging tests' string constants, so a test trim moves it

**Found:** at the review of #984, U335, 2026-11-24.

**The mechanism.** `scripts/title_differential.py` builds its corpus from every short string constant of fifteen tagging test files. A trim that folds tests or renames a fixture's file names changes that corpus: on this branch `corpus()` read 2,248 strings on the base and 2,318 on the head, 8 lost (among them the file names "a dance record" and "a disco record" of the remap fold) and 78 gained, mostly parametrize ids.

**Measured cost.** None measured: the script is a differential research tool run by hand, exits 0 always, and is not a verb. A later run compares a slightly different corpus than an earlier one.

**Closes when:** the corpus is a fixed data file the script owns, or the record of any run names the commit its corpus was read at. Ledger only: maintainer facing.

---

## R-2050. A replay row widened to the full suite can record an unrelated death as its kill

**Found:** at the kill set replay of #981, U332, 2026-11-24.

**The mechanism.** `scripts/mutate.py` promotes a row whose subset kills
nothing to the full suite, and counts any death there as the row's kill.
`u317.Q10_token_not_struck` (`_strike_token(cfg)` to `pass` in
`src/cratekit/modules/tools/backup.py`) names `tests/test_backup_quick.py` as
its subset, which errors at setup on a container without rclone, so the
driver widened it. In U332's before batch 1, on `324cafa`, the full suite
recorded one death,
`tests/test_jobs.py::test_everything_the_queue_writes_is_owner_only_under_any_umask`,
a test that drives only the job queue and never reaches the backup. The after
batch, whose row named that file, widened too and recorded none, so
`killset.py check` reads the row as lost. Two later full suite runs of the same
mutation on the base killed nothing, so the death did not reproduce: one
intermittent failure became a recorded kill.

**Measured cost.** None to a person using the verbs. The row's own killers,
`test_a_failed_run_by_another_installation_makes_the_next_run_full` and
`test_a_run_that_fails_strikes_the_token_from_the_library_fact`, kill it on
both sides once rclone is present (`docs/mutation/u332-replay-q10-rclone-before.json`
and `-after.json`, `check` exits 0 on the pair). The cost is a maintainer
reading a lost kill that is not one, and the reverse: a kill recorded on an
intermittent death stands for a guard no test holds.

**Closes when:** a promoted row's death is confirmed by running the dying
tests again under the mutation, or a death in a test that never imports the
mutated module is reported apart from the kill. Ledger only: maintainer facing.

---

## R-2051. Test slice 1 ends 3.5 percent smaller, not 14, because structure alone gives no more

**Found:** at the build of #981, U332, 2026-11-24.

**The mechanism.** #981 asked slice 1 of the test tree (the 200 files from
`tests/__init__.py` to `tests/test_catalogue_app.py` in path order, 73,259
lines at `55e958b`) to end at or under 62,155 lines, so the four slices
together bring `tests/` under point 5's bar of 249,132. Eight builders cut it
by Phillip's answer A on #847: parametrize folds, shared setup within a file
or a support file of the slice, deleting a test only where another checks all
it checks, and prose cut to the rule and its reason. They reached 70,702 by `scripts/refactor_measure.py lines`, 2,557
lines fewer. Every builder stopped short and measured why (1.6 to 7.0 percent
per group): the tests left are distinct end to end scenarios whose setup
differs test to test; a table of strings is as long as the tests it would
replace; the prose left is almost all one line reasons, residual titles and
decisions; and 5,189 lines are not the card's to cut (`tests/conftest.py`,
`tests/_pending.py`, the reserved cause pins). About 13,600 of the slice's lines
are blank, mostly the two between top level definitions. The cuts that would
reach the number are formatting (dropping those blank lines, joining calls
already split over lines) or deleting tests that still guard something, and the
card took neither. R-1941 measured the same wall across the whole suite.

**Measured cost.** None to a person using the verbs. Point 5 of #847 stays
unmet by about 8,547 lines in this slice; the question on #981 asked Phillip
how to treat the miss, and the card took the recommended option, land with
the miss named.

**Closes when:** the audit card after the four slices (#987) settles point 5,
by a decision to accept what structure gives, to lower the bar, or to count
lines another way. Ledger only: maintainer facing.

---

## R-2052. Slice three of the test trimming is cut by a third of its share, since what is left is layout

**Found:** at the build of #983, U334, 2026-11-24.

**The mechanism.** #983 owed the 104 test files from `tests/test_label_playlists_kept.py` to `tests/test_restore_cli.py` a cut to at most 62,948 lines (16.4 percent of the 75,260 the range held at `55e958b`, four files having joined it since the brief's `d289f61`). Eight builders cut it from structure and prose to 71,656, 4.8 percent, with every test still running and every assertion kept: the groups reached 0.9, 5.95, 1.54, 1.28, 7.7 (7.6 after a three line fix to one of its files), 2.95, 6.0 and 14.09 percent. Each measured why it stopped: docstrings were already one line, exact repetition inside a file is a few percent of logical lines, and a parametrize case costs two to four lines against the five to eight of the test it replaces, so folds of short tests break even. Of the 71,656 lines left, 14,219 are blank, 5,759 of them the second of PEP 8's two between top level definitions, and several hundred are test signatures wrapped because the test's name is a sentence.

**Measured cost.** Point 5 of #847's definition of done stays unmet by 8,708 lines in this slice. No person using the verbs pays anything; the suite is as strong as before.

**Closes when:** the epic's audit decides what point 5's line bar should be measured against, or a card the audit files reaches it some other way. The question on #983 offered a blank line cut and a test rename card as options and took the recommended one, landing the gap named. Ledger only: maintainer facing.

---

## R-2053. The mutation driver writes killing node ids as pytest names them, so a table quoting the portability guard's planted values fails the scan

**Found:** at the kill set replay of #983, U334, 2026-11-24.

**The mechanism.** `tests/test_portability.py::test_guard_covers_every_shipped_surface` is parametrized over planted offences, a home directory and access tokens among them, and pytest writes each case's values into its node id. `scripts/mutate.py` records the killing node ids whole in the table's `.json` and `.md`, so a replay row that test kills, `u28-skills-independent.X1_placeholder_exemption`, carried the planted home path and token into `docs/mutation/`, and `scripts/scan_repo.py` and `test_portability.py::test_the_repository_itself_is_clean` refused the tree. U334 wrote those values as placeholders by hand, as the u313 tables had done.

**Measured cost.** One red battery on the branch, caught before the merge; a maintainer hand edits a measured table. Nobody using the verbs pays.

**Closes when:** the driver writes a killing node id through the scan's own placeholder rule before recording it, or the guard's case ids are given by `ids=` naming the offence rather than its text, with a test that a replay of that row passes the scan. Ledger only: maintainer facing.

---

## R-2054. The mutation driver runs under an inherited SIGINT ignore and says nothing, so an interrupt guard's kill reads zero

**Found:** at the kill set replay of #983, U334, 2026-11-24.

**The mechanism.** `scripts/mutate.py` and `scripts/cloud_battery.py` measure in whatever signal dispositions their process inherited. Started under `nohup` and a shell's `&`, SIGINT is ignored, every pytest child and every pool worker inherits that, and a mutant that removes `src/cratekit/core/pool.py`'s own `signal.signal(signal.SIGINT, signal.SIG_IGN)` in the stream worker survives `tests/test_pool_stream.py::test_the_terminals_interrupt_does_not_kill_a_stream_worker`. Neither the table nor its markdown records the disposition, so the zero reads as a lost kill.

**Measured cost.** One row of 2,592 in U334's replay, `u241.M01_worker_takes_the_interrupt`, read zero in after batch 4 and was measured again as a one row batch, killed on both sides. Maintainer facing: a false loss costs a re-measure, and a false zero on a new row would read as a guard nothing kills.

**Closes when:** the driver records the SIGINT disposition it measured under and refuses, or resets SIGINT to the default before its first run, when the inherited one is ignored, with a test that starts it so. Ledger only: maintainer facing.

---

## R-2055. The restore suites' tests that fail on Linux were moved onto shared fixtures and checked only by reading

**Found:** at the review of #983, U334, 2026-11-24.

**The mechanism.** 26 tests in `tests/test_restore_cli.py` (no `rclone` on the container) and 8 in `tests/test_restore.py` (root ignores a directory's mode, and one backup restore) fail on every Linux container and are on the base's known failures. #983 moved them onto the fixtures and helpers it added in those files (`acked`, `record`, `remote_log`, `scratch`, `target`, `seams`, `decided`, `_refusal`, `_one_session`, `_recover`, `_two_acts`, `_refused_as`). The review compared each against `main` and found the same calls in the same order with the same arguments, but none of them could be run to a pass here, and a kill whose only killer is one of them cannot be seen by the Linux replay either.

**Measured cost.** Not driven: on Linux they fail before and after for the machine's reasons, the same 34 ids. If a rewrite were wrong, a macOS battery would show it as newly failing there.

**Closes when:** the macOS battery runs these two files on the merged tree and reports the 34 tests passing as they did on `main` at `55e958b`. Ledger only: the check is owed at a local sitting, already in the record's OWED paragraph.

---

## R-2056. converge and the rebuild derive the vocal sub from the file's score though U127 gave it to the vox My Tag, so a track adopt apply files by its tag reads as a leftover

**Found:** at sitting 107, 2026-11-24, A226's live converge read on a copy of the live database.

**The mechanism.** R-841 closed on 2026-10-10 with the author's decision that the `vox` My Tag owns the vocal sub (U127). `adopt apply` files the vocal sub from that tag (`adopt.placements.vox_tagged`, `adopt.plan.vocal_sub`). The derivation the convergence check, `tree rebuild` and `route resort` share still files it from the file's `voxlevel` against the calibrated cut (`rebuild.derive_from_taxonomy`, `routing.routes_with_vox`). So a track tagged `vox` whose file reads under the cut is placed by adoption and named `unexpected` by the check, and `route resort`'s left behind list names it for a person to take out by hand. In reverse, a file over the cut with no tag is placed by the derivation and never by adoption.

**Measured cost.** On a copy of the live database (sha256 head 2b7393041132680c) with every file's `voxlevel` read, cut 3.0: 1,759 rows tagged `vox`; **2 tagged rows read under the cut**, one of them Sworn Virgins, Fifty Dollar Bills, which A229's live `adopt apply` put into Nu Disco / Indie Dance / with vox on 2026-11-23 and which `crate converge` on 2026-11-24 lists as `unexpected:nu_disco_indie_dance/with_vox`; **607 rows read over the cut with no tag**, every one already in a with vox playlist, which converge reads as correct and the tag's rule does not place. So the product's own check calls a membership its own adoption wrote, by the rule the author chose, a leftover. Driven end to end on live data.

**Closes when:** one signal places the vocal sub on every path: the derivation reads the tag as U127 decided, or the check accepts a with vox membership the tag places, and the 607 untagged rows are either tagged or named. Earns an issue under the board bar's (b): a report says something false about a membership the product itself wrote.

---

## R-2057. A playlist whose live rows read 1 to N while a row marked removed holds one of those places is never planned by the repair

**Found:** at the review of #1058, U958, round two, 2026-11-24.

**The mechanism.** `crate repair numbers` plans only a playlist whose live rows
are not 1 to N, as the card asks ("a contiguous playlist is never written").
A row marked removed that shares a live place (rekordbox's own renumbering
after a hand removal leaves one, sitting 107: a marked row at 55 under live
rows renumbered 1 to 555) is moved to 0 only when a product add or removal
next touches the playlist; until then the doctor row reads OK. `read_back` and
`gap_violations` would call the same state a failure, since they judge a
playlist the repair or a removal wrote.

**Measured cost.** Driven on the repair suite's fixture: a playlist 1, 2, 3 with
a marked row at 3 plans nothing and the doctor reads OK. Whether rekordbox's
Remove from Playlist can take a marked row that shares the shown position's
number is unmeasured.

**Closes when:** the attended card's hand removal reads such a playlist, or the
repair plans a playlist with a marked row on a place. Ledger only.

---

## R-2058. The closing up counts a live membership of a track marked removed from the collection as a place, and whether rekordbox shows that row is unmeasured

**Found:** at the review of #1058, U958, round one, 2026-11-24.

**The mechanism.** `rb_positions.contiguous_positions` and `numbering` read a
membership row as live from its own `rb_local_deleted` alone. A live membership
whose content row is marked removed (a cloud sync tombstone, R-675's shape) is
numbered as a place. `playlist_pair.members` leaves such a row out of what it
says rekordbox shows. If rekordbox does not show it, the shown positions skip
it, and the closing up leaves the numbers one off from the positions after it,
the defect U958 closes.

**Measured cost.** Driven by the round one review on a disposable library with
member 2's content row marked removed: the numbering read the playlist 1 to 4
as contiguous and the doctor row read OK, while `playlist_pair.members` showed
three rows. What rekordbox shows for such a row was not measured; no product
code marks a content row removed while keeping its memberships.

**Closes when:** an attended sitting reads whether rekordbox shows a live
membership of a track marked removed from the collection, and the rule counts
or skips it to match. Ledger only.

---

## R-2059. A membership row this product marks removed is put at TrackNo 0, and what rekordbox does with a marked row at 0 is unmeasured

**Found:** at the build of #1058, U958, 2026-11-24.

**The mechanism.** `rb_positions.close_gaps`, run by `commit_guarded`, numbers
the live rows of every playlist a membership removal touched 1 to N and moves
every row marked `rb_local_deleted` 1 in that playlist to `TrackNo` 0, its
`TrackNo` alone, so no marked row shares a place with a live one. `crate
repair numbers` does the same over the playlists it plans. Sitting 107 (A218)
showed rekordbox leaving a marked row at 55 out of the shown positions, so a
marked row is not counted as a place; nothing measured rekordbox reading,
syncing or removing around a marked row at 0. A row at 0 was chosen because
rekordbox's Remove from Playlist takes the row numbered as the shown position,
which is never 0, and a marked row left on its old number would share a place
with the live row closed up onto it.

**Measured cost.** Not driven against rekordbox, which no cloud session may
open. On fixtures every reader in src skips a marked row, and `add_memberships`
appends past the highest number over every row, so 0 changes no append.

**Closes when:** the attended card's hand removal reads a playlist the repair
closed up, holding a marked row at 0, before and after, and rekordbox removes
the selected track and leaves the marked row as it was. Ledger only: it closes
only at an attended sitting.

---

## R-2060. With two live playlists of the favourites source's name, the repair and the doctor row leave the Favorites folder out and still read clean

**Found:** at the review of #1058, U958, round two, 2026-11-24.

**The mechanism.** `write/numbers.scope` takes the folder holding the
favourites class's source playlist into scope only when exactly one live
ordinary playlist outside another app's folder carries the name, as the
favourites verbs require (U119), so a namesake in a person's own folder never
pulls that folder in. With two, neither folder is read, and the doctor's
`library.playlist_numbers` line counts only what is left: round two drove a
gapped `Favorites / 2026-10` reading INFO with one `All Favorites` and OK,
"all 0 playlists", after a second was made under another folder.

**Measured cost.** Driven on the repair suite's fixture. The producer, a
person making a second playlist of the source's name in rekordbox, was not
driven; the favourites verbs refuse loudly in that state, so the person is
told there, not here.

**Closes when:** the scope holds both candidate folders back and the plan and
the doctor line name them, as a playlist whose marker cannot be read is held.
Ledger only.

---

## R-2061. A flagged routing tree whose only differences are untagged keeps its flag, and its refusal still says to run the rebuild

**Found:** at the review of #1061, R-2056, 2026-11-24.

**The mechanism.** A rebuild clears a tree's unconverged flag only when its after check converges, and an `untagged` vocal membership is a difference the additive rebuild cannot remove. `assert_converged`'s refusal (`tree-unconverged`) gives the step "run the rebuild for this tree", and `accept_as_it_stands` refuses a derivable tree. So a tree flagged by a restore whose remaining differences are untagged vocal memberships stays flagged until each is tagged or taken out, and the refusal does not say so.

**Measured cost.** Driven by the review on a disposable database: tagged, rebuilt, the association marked removed, the tree marked unconverged; the rebuild job exits 0 with the `vocal-membership-untagged` warning, the flag stays, and `route inbox` refuses with the rebuild step. The same holds before this branch for any `unexpected` leftover, the 484 on the live library among them, so R-2056 does not change whether the live tree clears today. The out of band restore detection that sets the flag was not driven.

**Closes when:** the unconverged refusal names, beside the rebuild, what a rebuild cannot settle (the leftovers and the untagged, taken out or tagged) when the last check found them. Ledger only: maintainer wording over a state that already existed.

---

## R-2062. The mirror edits, route inbox and the export bridge still file the vocal sub by the file's score, so a tagged track the account moves leaves its with vox and the resort puts it back

**Found:** at the review of #1061, R-2056, 2026-11-24.

**The mechanism.** R-2056 made the convergence check, `tree rebuild` and `route resort` file the vocal sub by the `vox` My Tag (U127), through `rebuild.derive_from_taxonomy`'s `carries_vox`. Three callers pass none and keep the score: `organize.mirror_edits._plan_genre`, which holds the database handle and the row's content id and REMOVES the held routed playlists its derivation does not want; `route inbox`'s plan, `routing_cli.plan_inbox`, which reads no database before its gate; and the export bridge, `routing_export._decide`. `mirror_edits.py` was left alone because #1058 (U958) was editing its removal path beside this card.

**Measured cost.** Driven by the review on the organize harness: a track tagged `vox` with no score, held in `Deep House / with vox`, moved on the account from Low to High; the mirror's change leaves `Deep House / with vox` and the track ends in High alone. After R-2056 the next `route resort` or `rebuild` adds it back, so the membership flips between verbs. In reverse, an untagged track over the cut that the account moves joins the new folder's `with vox` by the score, and `converge` then names it `untagged`. On the live library 2 tagged rows read under the cut and 607 untagged rows over it (R-2056), so the population is small but every one of them flips. `route inbox` files rows a landing has just tagged from the same score, so it disagrees only where the tag write failed or a person changed it; not measured.

**Closes when:** `mirror_edits._plan_genre` passes the tag's answer for its one row (`decision.content_id` in `write.vox_tag.vox_tagged(db) or frozenset()`, since the reader answers None for a library with no vox tag), with a test that a tagged track under the cut keeps or joins its `with vox` and an untagged one over the cut does not; and `route inbox` reads the tag for the rows it routes, or the GUIDE keeps saying it files by the score. Earns an issue under the board bar's (a): a verb removes a membership the product's own adoption wrote.

---

## R-2063. metadata mytags-vocals counts a vox association marked removed as already present, so it never tags that row again

**Found:** at the review of #1061, R-2056, 2026-11-24.

**The mechanism.** `rb_nodes.add_my_tag` asks `get_my_tag_songs(MyTagID, ContentID).first()` and reads no soft delete marker, so an association marked `rb_local_deleted` counts as present and `apply_mytags` reports the row `already`. `write.vox_tag.vox_tagged`, the reader every vocal filing path now asks, reads the marker and calls that row untagged (R-758). So a row whose file clears the cut and whose association is marked removed is named `untagged` by `converge` and is never tagged by the write that settles the rest.

**Measured cost.** Driven by the review on a disposable database: a row tagged, its association marked removed, then `apply_mytags` over it wrote 0, already 1, and the next rebuild still read `untagged`. R-2056's remedy text was reworded to send such a row to rekordbox. Whether rekordbox itself leaves a removed association as a soft delete is unmeasured (as R-843 says for the category), so whether a live row reaches this is not known.

**Closes when:** an attended read says whether rekordbox soft deletes a My Tag association it takes off; if it does, the writer reads the marker as the reader does. Ledger only: it closes at an attended sitting, and the product's text no longer claims the write settles it.

---

## R-2064. A frozen mirror plan answered after a bare sync pair paired the same WIP set copies it a second time

**Found:** at the review of #1062, U959, 2026-11-24.

**The mechanism.** `account_mirror._wip` reads the pair record at the plan
(`_paired`), and the run that answers the mirror's gate rebuilds from the
frozen library (R-1031, U222), reading no pair again. A bare `sync pair`
applied between the mirror's gate and its answer pairs a WIP set into `WIP `,
and the answer still creates the mirror's copy in `WIP`; the two titles
differ, so the plan's check for a person's playlist of the title does not
stop it.

**Measured cost.** Not driven end to end: the reviewer read the frozen
rebuild ignoring later rekordbox changes, which
`test_the_answering_run_applies_the_wip_plan_its_gate_showed` shows, and did
not run the interleave in one world. It needs a person to run a bare
`sync pair` between the two halves of a mirror run, which the sync pass never
does. Its reachability is unmeasured.

**Closes when:** the mirror's apply reads the pair record again and leaves a
WIP set a pair took since the gate, or the reverse rule makes the mirror's
copy the only one. Ledger only.

---

## R-2065. A sync pair answer stopped because the mirror copied a WIP set since the plan says the playlist was moved

**Found:** at the review of #1062, U959, 2026-11-24.

**The mechanism.** `sync/pair_check.py` discovers again before it writes,
now leaving out a WIP playlist the account mirror copies (U959). A set the
mirror copied between a bare `sync pair`'s plan and its answer is then no
longer found, and the check refuses `decision-stale` with "the rekordbox
playlist ... was moved since the plan, and is no longer one a sync of every
pair would make". Nothing moved: the mirror took it.

**Measured cost.** The stop and the replan are right and nothing is written,
driven by `test_a_wip_set_the_mirror_copies_after_the_plan_is_never_paired_at_the_answer`
with the ledger patched to the mirror's record; only the reason's words are
false. A real mirror apply between the two runs was not driven.

**Closes when:** the check names the mirror when the account mirror's ledger
holds the playlist's WIP title. Ledger only, a wording fix.

---

## R-2066. WIP playlists have two writers on the account, the mirror and a bare sync pair, and the choice between them is Phillip's

**Found:** at the review of #1062, U959, 2026-11-24.

**The mechanism.** A bare `crate sync pair` (U198) pairs every plain playlist
outside Cratekit's trees, WIP included, into an account root folder named as
the rekordbox top folder, `WIP ` with its trailing space; the 2026-11-05
sitting paired 9 WIP playlists that way, kept two ways. U959 adds the account
mirror's `WIP` folder, one way, its account edits held. Left alone the two
would copy one set twice. U959 takes the recommended option of the question
on the card: the mirror leaves a playlist a pair keeps, and a bare `sync pair`
leaves a WIP playlist the mirror already copies (`pair_discover.mirrored_wip`),
so each set has one copy, the 9 paired ones in `WIP ` and new ones in `WIP`.
The two other options were `sync pair` alone owning WIP, run by the sync pass,
or the mirror adopting the `WIP ` folder.

**Measured cost.** Two WIP folders on the phone, and a new set's edits on
Tidal are held, never taken back into rekordbox, where a paired set's are.
No copy is made twice, driven by `tests/test_sync_pair_discover_wip.py`.

**Closes when:** Phillip answers the card's question; option 1 needs nothing
more, options 2 and 3 are a card each. Ledger only.

---

## R-2067. A message catalogue made reachable after the suite configures is not read by argparse's stand in, which answers untranslated

**Found:** at the review of #985, U336, 2026-11-24.

**The mechanism.** `tests/conftest.py` asks `gettext.find` once, at `pytest_configure`, whether a catalogue exists for the default domain, and where none does it hands argparse `NullTranslations`' `gettext` and `ngettext` for the rest of the run. A catalogue that becomes reachable afterwards, by a test setting `LANGUAGE`, `LC_ALL`, `LC_MESSAGES` or `LANG`, or binding a domain, is read by `gettext.gettext` and not by the stand in: the review wrote a `messages.mo` mapping `usage: ` to `USO: `, bound it, set `LANGUAGE=xx` after configure, and `gettext.gettext` answered `USO: ` while argparse's stand in answered `usage: `.

**Measured cost.** None measured. Reachability is unmeasured: no test, source file, script or installed package sets a locale variable or calls `textdomain` or `bindtextdomain`, no `messages.mo` exists on the cloud container, and Phillip's Mac was not read. A test that did would read argparse's English where a person's machine would print the translation, which no test asserts today.

**Closes when:** a test that changes the locale or binds a domain runs with argparse on `gettext` itself (the conftest's `_give_argparse_its_lookups_back` and `_answer_argparse_untranslated` around it), or the conftest asks again where the environment changes. Ledger only.

---

## R-2068. The suite is 10 percent faster than at ff8e5ec on one container, not 30, since the rest of its time is product work and the mutation tables every whole tree read pays for

**Found:** at the build of #985, U336, 2026-11-24.

**The mechanism.** Point 5 of #847 (U290) asks the suite to run at least 30 percent faster than at `ff8e5ec`. Timed three times each, interleaved, on one four core container with nothing else running, `ff8e5ec` read 455.57, 444.50 and 447.93 seconds (median 447.93) and U336's branch at `6cfc857e` 410.04, 390.10 and 402.02 (median 402.02), a ratio of 0.898: 10.3 percent faster, where the bar is 313.55 seconds. A profile of the base `50022274` places the rest: the mutation tables under `docs/mutation` grew from 30 MB at `ff8e5ec` to 223 MB and every test reading every tracked file pays for them (the secret scan's reference proof, about 89 seconds, the repository scan in `tests/test_portability.py`, about 25); the crate parser is built 12,624 times a run, once per verb a test drives (about 86 core seconds after U336, 162 before); the collector takes 22 to 50 seconds a worker; and the workers wait on `fsync`, sqlite and subprocesses for about 15 percent of the cores' time. The suite also runs 2,000 more tests than at `ff8e5ec`. The test side levers that keep every guard are taken: U326's collector thresholds and walks, U312's parse sharing and walks, U336's argparse lookups and pin sweeps.

**Measured cost.** Maintainer facing: the epic's time bar is not met. No verb is affected.

**Closes when:** Phillip chooses one of the remaining levers, each a decision rather than a tuning, asked on #985: make a verb's subparser only when it is chosen (a change to `src/cratekit/cli`, about 25 seconds here), keep the battery's temporary files in memory or skip `fsync` (#702), keep the replay tables out of the tracked text the scans read, or rescope the bar. Ledger only.

---

## R-2069. On an uncalibrated library, an energy move taken from the account takes the track out of its folder's with vox, which the resort keeps and converge does not compare

**Found:** at the second review round of #1066, R-2062, 2026-11-24.

**The mechanism.** `organize/mirror_edits.py`, `_plan_genre`. With no vocal calibration the derivation places no vocal sub, so a held `with vox` of the moved track's own folder is not wanted, and being a routed playlist it is left. `_untagged_held` keeps an untagged vocal membership only where the tag is read, a calibrated library (R-2062), so nothing keeps it here. `tree rebuild` and `route resort` name the vocal dimension not compared and leave the membership, so the mirror is the one path that takes it out. The same on `main` before R-2062, the score placing nothing either.

**Measured cost.** Driven by the review on the organize harness: no calibration, a track tagged `vox` and held in `Deep House / with vox`, moved from Low to High on the account; the change leaves `Deep House / with vox`, and `converge` reports the tree converged before and after, the vocal sub not compared. Reachability unmeasured: no producer of a held `with vox` on an uncalibrated library was driven, since adoption and the resort file it only on a calibrated one; a library calibrated once and then uncalibrated would hold one.

**Closes when:** the mirror leaves a held vocal sub of the track's own folder alone wherever the vocal dimension is not compared, as the resort does, with a test on the uncalibrated harness. Ledger only: reachability is unmeasured and the behaviour is older than R-2062.

---

## R-2070. The CLI's portion narrowing in crate backup run is a second layer since U317, and kills no test

**Found:** at the replay of U290's survey kill set, U337, 2026-11-25.

**The mechanism.** u50-author W1 makes `if portion is not None:` in `src/cratekit/backup/cli.py` read `if False:`, so the CLI no longer narrows the plan to the named portion. Since U317 (`a94c7644`, a feature card outside U290) `plan_backup` plans only the named portion itself, so a backup asked for one portion still runs that portion alone, and the CLI's narrowing is a second layer covered by the first. Measured by the review on `tests/test_backup_cli.py`: at `a619edb0`, U317's parent, the mutant fails 14 tests against the unmutated control's 8, the six kills `docs/mutation/u337-replay/u337-survey-a.json` reads at the survey's commit; at `a94c7644`, 8 against 8. `u337-1.json` reads it zero on main.

**Measured cost.** None to a person: what a backup does is unchanged, and the refactor lost no kill here (`survey-before.json` names the row as changed by a feature card). A guard layer that kills nothing is maintainer facing (METHOD: remove each guard layer alone).

**Closes when:** the CLI's narrowing is removed as redundant with `plan_backup`'s, or a test drives the CLI with a plan that is not already narrowed and W1 is measured killed.

---

## R-2071. 38 guards the survey counted killed are killed by no Linux run, at the survey's commit or on main

**Found:** at the replay of U290's survey kill set, U337, 2026-11-25.

**The mechanism.** Each of these rows is recorded killed in its own unit's table, and so was counted in the 7,093 live killed rows of U290's survey, yet no test kills it on Linux: replayed on main (`docs/mutation/u337-replay/u337-1.json` to `u337-3.json`) and again at the survey's own commit `ff8e5ec` (`u337-survey-a`, `-b1`, `-b2a`, `-b2b`, `-r926.json`), every one read zero on the full suite, or died only of one of #702's inode tests, and at least one of its recorded killers runs on Linux (none is a known failure there). So the survey's own Linux tree did not kill them either: the kill its table recorded was taken on another machine, or on an earlier tree, or was a death of an unrelated test (several recorded killers are `tests/test_portability.py::test_the_repository_itself_is_clean` or the inode pair). The rows: `r1308.M10_count_unchecked` (modules/outbound/tidal_account.py), `r259.O1_no_tracks_guard` (label/sweep.py), `r259.O5_memo` (label/sweep.py), `r368-round-2.G6_ancestors_not_walked` (session/restore_cli.py), `r368-round-2.G14_the_destination_check_is_equality_only` (session/restore_cli.py), `r368.G5_paths_compared_as_strings` (session/restore_cli.py), `r424.B4_warning_copied` (favorites/cli.py), `r668-a.M11_no_frozen_list_skip` (acquire/cli.py), `r799-b.P6_one_file_is_one_group` (tagging/remap.py), `r923.N12_digest_drops_values` (write/row_defaults.py), `r926.G9_temporary_unresolved` (core/config.py), `u100-a.R1_slug_only_presence` (label/registry.py), `u112-b.A6_exported_not_product_made` (organize/account.py), `u113-a.A2_queue_order` (intake/account_playlists.py), `u116.M13_utc_year` (organize/filing.py), `u119.G16_read_back_blind_to_leftovers` (write/genre_favorites.py), `u125.D1_derive_test_tautology` (tests/test_reserved_causes.py), `u130-a.A1_removal_beats_addition` (sync/pair_merge.py), `u146-e.N3_owned_out_of_digest` (intake/native.py), `u165.F5_report_failed` (intake/filing.py), `u188.M5_repeat_kept` (intake/land_cli.py), `u190.G5_resume_one_job_only` (label/go.py), `u212.S2_download_refused_all` (cli/sync_land.py), `u212.S3_no_list_download` (cli/sync_land.py), `u214.M12_frozen_pairs` (organize/mirror_frozen.py), `u226.M18_waited_unformatted` (modules/outbound/tidal_account.py), `u227.R12_tree_filter` (organize/mirror_downloads.py), `u239.M07_beside_done` (label/go.py), `u28-skills-independent.S10_stamp_skill_name` (skills/cli.py), `u28-skills-independent.S13_expanduser` (skills/cli.py), `u28-skills-independent.S17_outcome_always_ok` (skills/cli.py), `u28-skills-independent.S20_packaged_root_via_file` (skills/cli.py), `u28-skills-independent.L9_command_comment_split` (tests/test_skills_lint.py), `u51-item-derivation.H1_export_item_not_payload` (export/cli.py), `u62.S7_naive_expiry_as_local` (acquire/provider_session.py), `u69-b.M16_next_command` (intake/missing_cli.py), `u71-b.B13_unlink_destination` (intake/landing.py), `u99-a.A13_by_name_unnormalized` (label/registry.py). Two more of the same kind, the gridless read back layer, have a residual of their own.

**Measured cost.** None of these is a kill U290 lost: each is named in `survey-before.json` as not killed at the survey on Linux. But each is a guard no test is shown to kill, and several sit on paths that write or delete (`session/restore_cli.py`, `write/row_defaults.py`, `write/genre_favorites.py`, `sync/pair_merge.py`, `intake/landing.py`, `intake/filing.py`, `organize/filing.py`), so the board bar (d) is met for those. Whether the macOS battery kills any of them is unmeasured.

**Closes when:** each row is measured on the macOS battery, and a row killed by no test anywhere gets a test that kills it, or is removed with the reason.

---

## R-2072. The read back layer of assert_created_rows_are_gridless kills no test, at the survey's commit or on main

**Found:** at the replay of U290's survey kill set, U337, 2026-11-25.

**The mechanism.** `assert_created_rows_are_gridless` in `src/cratekit/core/rb_writer.py` reads each row this session created back from SQL and refuses one carrying an analysis value. Two recorded guards of that read back are killed by no test: r746-a G7 (`if value not in EMPTY_ON_CREATE:` made `if False:`, so a value read from SQL is never a violation) and r746-d G5 (a content row held to the playlist tables' five columns, so a key or a rate rides in). Their recorded killers, `tests/test_intake_land_native.py::test_an_analysis_value_reaching_the_row_is_refused_from_sql_before_the_commit` and `::test_a_key_reaching_the_row_is_refused_from_sql_before_the_commit`, run and pass on Linux, and pass under either mutant: the taint they plant is refused by another layer first, so this layer, removed alone, is covered by nothing (METHOD: remove each guard layer alone).

**Measured cost.** Measured, not driven to a user: each mutant read zero on the full suite at `bd7fe681` (`docs/mutation/u337-replay/u337-1.json`) and at the survey's commit `ff8e5ec` (`u337-survey-a.json`); the one kill under U290, in U298's partial table, was all `tests/test_config_test_root.py`, the r926 folder. A guard on the guarded writer's path, the absolute rule against writing a beat grid, kills nothing (board bar d). Which layer refuses the taint first, and whether a planted value can reach SQL past it, is unmeasured.

**Closes when:** a test plants an analysis value that only the SQL read back can see (past the in memory judge and any later check) and both rows are measured killed, or the layer is shown redundant and removed with a composite naming what covers it.

---

## R-2073. The two inode tests of tests/test_repair_rows.py fail a full run at random on a cloud container, and read as kills

**Found:** at the replay of U290's survey kill set, U337, 2026-11-25.

**The mechanism.** `test_an_id_above_the_bound_that_is_the_files_inode_is_not_random` and `test_the_real_bound_is_a_fresh_files_inode_and_leaves_no_file_behind` fail when run alone on these containers (both of them in three runs of three with the suite's options cleared here, one of them under the suite's own options) and fail inside a full parallel run some of the time, whatever the tree; #702 (U273) is where the battery learned they need a real disk. `cloud_battery.py baseline` records them as passing when its own full run passes them, so the driver does not subtract them, and a full run that fails one reads as a death of whatever row it measured.

**Measured cost.** On this card alone: three null controls killed by one of them (u337-librosa-1-0-0-b's first run, u337-survey-b2 and u337-survey-b2b's first run), each batch invalid and run again; seven rows read killed only by one of them in a promoted full run (u264 M7 under librosa 1.0.1; at ff8e5ec u130-a A1, r923 N12 and u28 L9 in survey a, u165 F5 in survey b1, r259 O1 and u112-b A6 in survey b2a), which `survey.py` now refuses or reads as no kill; and one subset baseline refused red (u115 F17 and F8, u272 S13, u193 M25, whose only killers they are, so those four rows are unmeasured on Linux). Helpers that added the two ids to a scratch copy of their known failures, as U334 recorded, avoided the first two costs; a hand added id is what the cloud unit skill forbids. Maintainer facing.

**Closes when:** the two tests are made deterministic on a container (or skipped where the filesystem cannot give the inode they need, named by the battery), so a full run reads them the same every time.

---

## R-2074. The single item export worker is never called by the job driver since U270

**Found:** at the build of #1073, R-2071, 2026-11-25.

**The mechanism.** `export.cli.handle` is the worker registered for `export.playlist`, and it carries `handle.batched = (handle_batch, BATCH)`. The job driver reads that attribute (`cli/handlers.py`, `BATCH_ATTRIBUTE`) and, once it names a valid batch form, hands every queued track to `handle_batch`, so `handle`'s own body, which exports one item through `run_export_item`, is reached by no drive. u51-item-derivation H1 mutated that body (the item's track taken from the payload instead of the item) and no test killed it; R-2071's card kills it with a test that calls `handle` directly on a queued job's item.

**Measured cost.** None to a user: the batch form is what runs. A maintainer reading `handle` sees a per item worker that production never calls, guarded by a test that drives it alone. Not driven past that: whether `handle` should be removed, leaving the batch form registered on its own, depends on whether the driver must keep a per item callable for a batch that fails whole, which was not measured.

**Closes when:** `handle` is shown needed by a path the driver takes and a test drives it through that path, or the registration names the batch form alone and `handle`'s body is removed with the test that drives it. Ledger only: maintainer facing.

---

## R-2075. Four layers beside the gridless read back kill no test, its pending source, its flush, its place inside the rollback, and the landing's after commit read back

**Found:** at the mutation table of #1074, R-2072, 2026-11-25.

**The mechanism.** `docs/mutation/r2072.md`, measured at `224eaf8d`, reads five rows at zero on the full suite, each confirmed by the driver's promotion. Of `assert_created_rows_are_gridless` in `src/cratekit/core/rb_writer.py`: S2, the read back takes only the binding's buffer and drops `session.new`; S3, the deliberate flush before the read back is skipped, so a still pending object has no identity and is passed over; S11, `commit_guarded` calls the read back after the block that rolls back on a refusal, so a refused session is left pending. Of `src/cratekit/intake/native.py`: L1, `assert_rows_gridless`, the read back after the commit, never refuses. And C11, S11's composite, the landing's own `trees.rollback_quietly` removed, also reads zero, alone and (review round two, on S11's subset) together with S11. The composites J1 and J2 (the whitelist's in memory judge disarmed) kill 22 each, but every kill is a literal `guard_violations` unit test, so they measure the judge and not what S2 and S3 protect.

**Measured cost.** Not driven to a user. S2 and S3: no producer was found; round one checked that the binding sets no default and no insert listener on any of the ten policy columns, and the rows a plain session add creates in production (my tags, lookup rows) carry no policy column, so a pending object's stored row is written by the guard's own flush from the values the whitelist has already judged. S11 and C11: no test catches the read back's refusal and commits again on the same handle, so "a refused write never lands later" is unmeasured for this refusal. L1: reached only when the guard before the commit has failed; under r2072 G7 it is what reports the committed row, but no test asserts its refusal. A guard on the writer's path that kills nothing is board bar (d).

**Closes when:** a test in `tests/test_rb_writer_db.py` plants a stored row violation on a disposable copy, catches the refusal from `commit_guarded`, commits again on the same handle and asserts nothing landed, killing S11; a test asserts `native.assert_rows_gridless`'s own refusal on a landed row, killing L1; and S2 and S3 are either killed by a pending creation carrying a stored value its object does not show, or named equivalent with that reasoning in a composite that is not a literal unit test.

---

## R-2076. U290's point 5 is short at its last measurement, test lines at 278,018 against 249,132 and the suite 11.4 percent faster than at ff8e5ec against 30, with 51 survey kills readable only on a Mac

**Found:** at the build of #987, U338, the last measurement of U290 (#847), 2026-11-25.

**The mechanism.** Point 5 of #847's definition of done: test lines at least 25 percent below the survey's 332,177, so at most 249,132; the full suite at least 30 percent faster on the cloud runner; every guard a test killed at the survey still killed. Measured on `main` at `147574d`:

- **Lines: 278,018** in 528 files by `scripts/refactor_measure.py table`, 28,886 over the bar, 16.3 percent below the survey. U315 read 289,090. By the numstat of the commits in `d289f61..147574d` over Python files, renames followed, grouped by the unit their subjects name (minus 11,096 in all, 24 more than the tree's 11,072, not traced further), the epic's further cards took 21,931 net off (U333 10,731, U335 5,903, U334 3,604, U332 2,557, against 864 added by U331, U336, U329 and U328), and feature cards outside the epic added 10,835 (U339 1,064, U340 973, R-1716 836, U958 825, U344 802 the largest). R-2048, R-2051 and R-2052 record why the four slices fell short of their shares.
- **Time: 11.4 percent faster, not 30.** `scripts/cloud_battery.py compare` three times a side on one four core container with nothing else running, `ff8e5ec` from its own clone and venv, interleaved: `main` 436.45, 422.78, 412.50 s, median **422.78**; `ff8e5ec` 476.91, 484.74, 432.59 s, median **476.91**; ratio 0.887 against the bar's 0.70 (333.84 s here). R-2068 records where the rest of the time goes.
- **Kill set: held on Linux, not whole.** U337's `survey.py join`, rebuilt at `147574d` against a clone of `ff8e5ec`, writes tables equal to the committed ones apart from their head and time, and `killset.py check` over them reads 6,883 owed, 5,302 killed as written, 1,576 at a new anchor, 5 mapped, **0 lost**; `check` over the 122 before and after pairs the records name exits 0 on 121, and the one exit 1, U332's batch 1 (u317 Q10), is its record's intermittent death, re-measured killed on both sides. Of the 210 rows left out, **51 cannot be read on Linux** (every killer fails here for the machine, or is one of the two inode tests R-2073 names), 40 were killed by no Linux run at the survey either (R-2071, R-2072; #1073, landed after `147574d` at `baafec32`, reads 37 of R-2071's 38 killed by new tests and one removed as an equivalent, and #1074 at `75c67934` R-2072's two killed by a new test), 82 had their text or guard changed by a feature card, and 37 were never killed under the epic.

**Measured cost.** Maintainer facing: the suite is larger and slower than the refactor was asked to leave it, and 51 survey kills are unproven until a Mac's test run reads them. No verb's behaviour is affected.

**Closes when:** the lines read at most 249,132 and the suite reads at most 0.70 of `ff8e5ec`'s time on one container, interleaved, and the 51 rows are read on a Mac, or Phillip retires the bars. By Phillip's decision of 2026-11-24 on #847, no further area card is filed for it, and by his rule of the same day no attended card for a mutation row. Ledger only.

---

## R-2077. U290's point 6 is short at its last measurement, the seventeen scripts at 7,444 lines against 7,374 and the three loaded documents at 1,001 against 975

**Found:** at the build of #987, U338, the last measurement of U290 (#847), 2026-11-25.

**The mechanism.** Point 6 of #847's definition of done, by U313's and U314's bars as U315 read them: the seventeen scripts the survey counted (`analyze_stages.py`, `board.py`, `calibrate_timing.py`, `ci_deps.py`, `cloud_battery.py`, `cloud_session.sh`, `cyanite_trial.py`, `dump_schemas.py`, `head_agreement.py`, `mutate.py`, `mutate_table.py`, `release.py`, `revendor_downloader.py`, `sample_name_shapes.py`, `scan_repo.py`, `title_differential.py`, `wait_ci.py`) at most 7,374 lines, `board.py` and `mutate.py` each under 1,500; the documents every build thread loads (`docs/METHOD.md`, `CLAUDE.md`, the cloud-unit skill) at most 975; the ledger in files of at most 5,000 lines, searchable. Measured by `wc -l` on `main` at `147574d`:

- the seventeen scripts **7,444**, 70 over. U330 left them at 7,360; U957 (`f9e0a663`, a feature card) added 116 to `scan_repo.py`, U343 took 33 off and U328 added 1. R-2036 recorded that crossing and closes on this measurement; this entry carries the shortfall from here.
- `board.py` 1,474 and `mutate.py` 1,191, both under 1,500, so that part holds. `scripts/refactor_measure.py`, outside the seventeen, is 1,591, over the 1,500 that U330's brief also read for every file in `scripts/`: U328 left it at 1,497 and U331 added 94.
- the three documents **1,001** (493, 141, 367), 26 over. U315 read 973 (487, 141, 345); the `merge(method)` of 2026-11-24 (`476696f9`, Phillip's rule that the macOS battery is owed by `main`) added 22 to the skill and 2 to METHOD, and U329, U336 and U331 together 4 to METHOD.
- the ledger: `docs/residual-findings.md` 1,006 lines and twelve archive files of at most 4,997, `board.py residuals --search` naming the archive file of each hit; this part holds.

**Measured cost.** Maintainer facing: every build thread loads 26 lines more than the bar, and the scripts stand 70 over theirs. No verb's behaviour is affected.

**Closes when:** the seventeen scripts read at most 7,374 lines, no file in `scripts/` is over 1,500 lines (`refactor_measure.py` included), and the three documents read at most 975, or Phillip retires the bars. By Phillip's decision of 2026-11-24 on #847, no further area card is filed for it. Ledger only.

---

## R-2078. U290's point 2 is short at its last measurement, src/cratekit at 195,379 lines against 193,000 and write/rebuild.py at 1,517 against 1,500

**Found:** at the build of #987, U338, the last measurement of U290 (#847), 2026-11-25.

**The mechanism.** Point 2 of #847's definition of done: `src/cratekit` outside `_vendor` at or under 193,000 lines, and no source file over 1,500. Measured by `scripts/refactor_measure.py table` and `lines --files` on `main` at `147574d`: **195,379 lines in 413 files**, 2,379 over the bar, and **one file over 1,500, `src/cratekit/write/rebuild.py` at 1,517**. U315 read 188,904 lines and `cli/registry.py` at 2,491 on `d289f61`; U328 took the registry under 1,500. Since `d289f61` the source grew by 6,475 lines. By the numstat of the commits in `d289f61..147574d` over Python files outside `_vendor`, renames followed, grouped by the unit their subjects name (6,479 in all, 4 more than the tree, not traced further), the epic's further cards added 156 net (U328 107, U331 84, U329 minus 35), and feature cards outside the epic 6,323, the largest U339 1,413, U958 1,229 and U340 1,109; `write/rebuild.py` crossed 1,500 by R-2056 and R-2062, a crossing R-2034 foresaw: no battery check holds the 1,500 line bar on a source file. R-2037 recorded the total passing 193,000 while the further cards built and closes on this measurement; this entry carries the shortfall from here.

**Measured cost.** Maintainer facing: the size the refactor was asked to reach is not where `main` stands. No verb's behaviour is affected.

**Closes when:** `refactor_measure.py table` reads at most 193,000 lines and 0 files over 1,500, or Phillip retires the bar. By Phillip's decision of 2026-11-24 on #847, no further area card is filed for it. Ledger only.

---

## R-2079. A failed writer rolls back the session and leaves the binding's update buffer and its playlist file, so a later commit on the handle bumps the update count and saves playlists that never landed

**Found:** at the review of #1077, R-2075, 2026-11-25.

**The mechanism.** `trees.rollback_quietly` in `src/cratekit/write/trees.py` calls `db.session.rollback()` and never the binding's own `db.rollback()`, which also clears pyrekordbox's process wide update buffer. After a failed native landing the buffer still holds the landing's creations and updates, and the binding's `commit` raises `agentRegistry.localUpdateCount` by one per buffered entry before it commits. Beside the buffer, the binding's `create_playlist` adds a node to its in memory `masterPlaylists6.xml`, which neither rollback removes, so the next commit saves nodes for playlists that have no row. Twenty one modules in `src/cratekit` unwind through `trees.rollback_quietly` (in `intake/`, `write/`, `tagging/`, `organize/`, `sync/`, `favorites/` and `analysis/`), and two private copies, `write/metadata_cli._rollback_quietly` and `sync/removed._rollback_quietly`, do the same.

**Measured cost.** Not driven to a user. The two reviews of #1077 drove the C11 test's shape on the disposable copy: after the landing failed, a later `db.commit()` on the same handle landed no row and no playlist row, but moved the update count from 100 to 137 (the binding's commit failing) and from 100 to 131 (the binding failing mid write); with `db.rollback()` in its place the buffer read 0 and the count did not move. With a minimal `masterPlaylists6.xml` planted beside the copy, the later commit wrote two nodes, the batch playlist and ANALYZE, under either rollback. No caller commits on a handle after a failed write: the two `native.apply_rows` callers (`intake/landing.py` and `intake/file_cli.py`) raise, seven other sites read raise too, and `open_db` clears the buffer for the next handle. Seven candidates were read and none commits after a failure.

**Closes when:** a failed write leaves neither the binding's buffer nor its playlist file holding what it rolled back (the binding's own `rollback` and the playlist file read again, or the handle closed), through the one helper and its two copies alike, and the C11 test in `tests/test_intake_land_native.py` also asserts the update count is unchanged after the later commit. Ledger only: no reachable producer.

---

## R-2080. An unreadable kept screen is dropped on load, so a gate it was the only sign of reads as nothing waiting

**Found:** at the review of #1080, U961, 2026-11-25.

**The mechanism.** `gates._screens_from` leaves out every entry
`Screen.from_json` refuses (not a mapping, a kind it does not know, a field
of the wrong type, `shown` that is not JSON), and the next save writes the
record without it. For most gates the run still says it waits, by its open
gate, an offer with no answer, or an answer bound to another plan, and `run
show` names the gate with `screen_missing`. One gate has no other sign: a gate
with no digest source refused for an option it does not offer leaves no
offer, no open gate and no answer, so with its screen unreadable
`gates.waiting` reads nothing waiting and `run show` carries `gate: null`.
Absence read as evidence of absence, METHOD's first pattern.

**Measured cost.** None observed. Reaching it needs a record whose screen was
damaged or written by a later shape; 0 candidates were driven to produce one,
so its reachability is unmeasured. Nothing is written by the run that reads
as clean; continuing it refuses at the gate again and keeps a fresh screen.

**Closes when:** an unreadable entry is kept as written and its gate named
with `screen_missing` saying the kept screen could not be read, with a test
over the unknown option case above. Ledger only.

---

## R-2081. Every reader that scans the run records parses each kept screen's plan, though only run show reads it

**Found:** at the review of #1080, U961, 2026-11-25.

**The mechanism.** `gates.RunState.from_json` turns every kept screen's
`shown`, JSON text of up to 64 KiB, into a mapping through `Screen.from_json`
on every load. The readers that scan every run record, `gates.siblings` on
each gated database verb and on `run decide`, `run retire`, the doctor's run
scan and `crate status`, load each record whole and never read a screen; only
`crate run show` does. U961 bounds which records hold one: `gates.record`
drops a gate's screen when it is answered or retired, and `Gates.require`
when it passes, so only a gate still waiting keeps one.

**Measured cost.** Driven at round one of the review: 300 records each
holding a cut screen of 70,026 bytes against the same 300 with none,
`gates.siblings` timed three times each, interleaved on one container: 0.118,
0.123 and 0.105 seconds against 0.013, 0.013 and 0.017, about 0.35 ms per kept
cut screen on every scan. How many unanswered gates with a large plan a real
state directory holds was not measured. Slowness only: nothing is lost or
misread.

**Closes when:** a screen's `shown` is parsed only when `run show` asks for
it, with a timing test holding a scan of records with cut screens to the
ratio of one without, or the count of kept screens in a real state directory
is read at an attended sitting and found small. Ledger only.

---

## R-2082. Doctor's backup age checks read an ejected library volume as never recorded

**Found:** at review round two of #1079, U960, 2026-11-25.

**The mechanism.** The backup facts file is library scoped (`state_files`
`_library("backup_facts")`), and `backup_facts._read` takes a missing file
for no fact. `doctor_backup._check_backup_portion` calls `backup_facts.ages`
with no mount gate, while `_check_backup_acknowledgment` beside it asks
`_library_state_unreadable` first. So with the library root absent, as
`/Volumes/<name>` is after an eject, `backup.age.files` and
`backup.age.database` read INFO "no completion has been recorded for this
portion here, which is the state of every library before a backup has run
once". U960's glance asks `core.preflight`'s rule first and reads the same
state unreadable, so doctor and the glance now disagree on that input.

**Measured cost.** Driven on the branch at `f10a9afb`: the root renamed
away, `crate --output json doctor` read both portions as never recorded. A
person is told no backup exists when the record is on the unplugged drive;
doctor reports the volume in its own rows, but these two rows say something
false (board bar b). On main before U960, unchanged by it.

**Closes when:** `_check_backup_portion` asks `_library_state_unreadable`
before reading and answers its note, as the acknowledgment check does, with
a test that renames the root and reads both rows. It earns an issue under
the board bar's (b), a clean report over state it could not read.

---

## R-2083. The status glance reads a running job whose driver died as running until something reconciles it

**Found:** at review round one of #1079, U960, 2026-11-25.

**The mechanism.** The glance lists jobs in state `running` off the queue,
as `crate job list --state running` does. A job whose driver was killed
keeps `running` in the queue until `crate job show` or a resume reconciles
it against its driver lock (`jobs.reconcile`), which a read only glance does
not do.

**Measured cost.** Driven with a job moved to `running` and no driver lock
held: the glance and `job list` both read `running`, and `attention` reads
`running`; after `crate job show` reconciled it to `queued`, the glance read
`ok`. A killed driver, the real producer, was not driven. The menu bar icon
would say running for work nothing is doing.

**Closes when:** the menu bar app's card (#1085) decides whether the glance
asks the driver lock read only (`jobs.assert_free` without the reconcile) so
a job with no live driver reads apart from one that runs. Ledger only.

---

## R-2084. crate status reads every run record twice, and each call of it adds one

**Found:** at review round one of #1079, U960, 2026-11-25.

**The mechanism.** `crate status` lists and loads every run record for its
own run lines (`doctor._run_report`) and again for the glance
(`status_glance.gate_runs`), and the dispatcher saves a run record for every
verb, `status` included, so an app that polls the verb grows the directory
it reads by one record a call.

**Measured cost.** At 20,000 records, three repeats on the cloud container:
the glance's scan 0.65 to 0.88 seconds, `_run_report` 0.66 to 0.73, the
whole verb 1.39 to 1.54. At 200 records the verb answered in 0.40 to 0.69.
An app polling once a minute adds 1,440 records a day; the count on
Phillip's machine is unmeasured.

**Closes when:** the status verb loads the records once and hands them to
both readers, and the menu bar app's card decides whether its polling verb
records a run at all. Ledger only.

---

## R-2085. A night pass waiting at the acknowledgment leaves the status glance's attention at ok

**Found:** at review round one of #1079, U960, 2026-11-25.

**The mechanism.** `attention` reads `gate` from the run records with an
open gate. A night pass that stopped at `waiting-at-acknowledgment`, or at
plain `waiting`, holds no open gate, so `attention` can read `ok` while
`night.outcome` says the pass waits on a person. The brief's precedence
names no night word, and the glance carries the outcome for the app.

**Measured cost.** Read, not driven: the producer, a night pass stopping at
the acknowledgment, was not driven. The icon would read `ok` while a pass
waits; the glance's `night` key says so to anything that reads it.

**Closes when:** the menu bar app's card (#1085) decides whether a waiting
night outcome raises the icon, and if so the glance's `attention` takes it.
Ledger only.

---

## R-2086. Runs waiting on a pending action with no open gate are not in the status glance

**Found:** at the plan of #1079, U960, 2026-11-25.

**The mechanism.** The glance's `gates` lists runs with an open gate, each
with the gate's options, as the brief's shape asks. A run that waits on a
pending human action and no gate has nothing to answer through
`crate run decide`, so it is left out; `crate status`'s own check lines still
list it as awaiting that action.

**Measured cost.** Driven only as a run saved with no gate, which reads
`gates` empty; a run carrying a pending action was read, not driven. An app
reading the glance alone does not see such a run.

**Closes when:** the menu bar app's card decides whether a pending action is
shown, and the glance gains a key for it with a schema version bump. Ledger
only.

---

## R-2087. An unplugged library drive reads the status glance's attention as fail for as long as it is unplugged

**Found:** at review round two of #1079, U960, 2026-11-25.

**The mechanism.** The backup record is on the library volume, so with the
drive unplugged the glance reads `backup` unreadable and `attention` `fail`,
as the brief's rule for an unreadable source asks; the human line reads
`attention: fail (backup unreadable)`.

**Measured cost.** Driven with the root renamed away. On a laptop that is
often away from its library drive, the icon would read `fail` for the
ordinary state of being unplugged.

**Closes when:** the menu bar app's card (#1085) decides whether an absent
volume earns a word of its own ahead of `fail`. Ledger only.

---

## R-2088. a job a chain drives in under a second never reports running under --progress json

**Found:** at the review of #1082, U963, 2026-11-25.

**The mechanism.** Under `--progress json` the job watch in
`src/cratekit/cli/progress.py` reads the job off the queue once as the drive
starts, then every `WATCH_SECONDS` (one second) and once after the drive. A
job whose whole drive is shorter than the interval goes from `queued` to its
settled state between two readings, so the stream says `queued` then
`succeeded` and never `running`. The brief asks for at least one event per
state change while a chain waits on a job.

**Measured cost.** Driven by the review at the shipped interval, two items of
0.2 seconds each: `queued`, then `succeeded`. No one is told anything false:
the job's last event is its settled state as the queue holds it, and a job
long enough for an app to show it running (a download, an analysis of a real
pass) is read while it runs. A shorter interval reads the queue more often
for every driven job.

**Closes when:** the engine announces each transition it makes, rather than
the watch sampling it, or the sampling is judged enough. Ledger only:
maintainer facing, nothing is lost or misreported.

---

## R-2089. crate sync night under --progress json writes only its end, none of its nested pass's steps or jobs

**Found:** at the review of #1082, U963, 2026-11-25.

**The mechanism.** `sync night` runs its nested `sync land` through
`tail.dispatch`, which calls the dispatcher with `--output json` and no
`--progress`, and keeps the child's standard error in memory. So under
`crate --output json --progress json sync night` the pass's fifteen or so
child commands write no event, and the stream is one `end`. Human output of
`sync night` shows none of the pass's steps either, so the flag matches it.

**Measured cost.** Driven by the review in process over the suite's fakes:
fifteen child commands ran and the only event was `end`. No producer asks
for it: the scheduled night's command, `schedule.py`'s `NIGHT_ARGV`, passes
no flag, and the menu bar app's Sync (U967) runs `sync land`, which streams.
The guide says to follow a pass with `sync land`.

**Closes when:** a card has the app follow a night pass, which hands the
night's writer to its nested pass as `run decide --continue` does, or the
night is judged to need no stream. Ledger only: nothing is misreported, and
no workflow is blocked.

---

## R-2090. The app's runner shows a verb that printed a whole envelope and then died of a signal as a signal death alone

**Found:** at the review round two of #1084, U965, 2026-11-25.

**The mechanism.** `CrateRunner.runBlocking` returns `.signalled` whenever `terminationReason` is an uncaught signal, before it reads standard output, so a verb that printed a complete envelope and then died of a signal (in interpreter shutdown, say) is shown only as a signal death, its envelope dropped. The fix round chose this so a signal's number is never read as one of crate's exit codes (a SIGBUS, 10, read as a gate).

**Measured cost.** Argued from reading only; no verb was driven to die of a signal after printing its envelope, and no shipped caller runs a verb yet.

**Closes when:** the card that first shows a verb's result in the app carries the envelope, when one decodes, beside the signal in the `.signalled` case, with a test over a fake that prints an envelope and then kills itself. Ledger only.

---

## R-2091. The app's runner signals a timed out verb's own process and not its children, reports a verb a SIGKILL has not yet ended as ended, and gives a job three seconds to stop cleanly

**Found:** at the reviews of #1084, U965, 2026-11-25.

**The mechanism.** `CrateRunner.runBlocking` in `app/Sources/CrateEngine/CrateRunner.swift` sends SIGTERM to crate's own pid at the timeout, then SIGKILL after `terminationGrace`, three seconds, and signals no other process. A child crate started (rclone, ffmpeg, a pool worker) is not signalled and keeps running after the app reports `timedOut`. swift-corelibs-foundation starts the child in a process group of its own (`POSIX_SPAWN_SETPGROUP`, its commit faef552, which says this matches Darwin), so signalling the group, `kill(-pid, ...)`, may be enough; whether Apple's Foundation does the same was not driven. After the SIGKILL the wait is bounded by the same grace, so a verb a SIGKILL has not ended within it (one held in uninterruptible I/O on a hung volume) is reported as `timedOut`, whose comment says ended. A job driver that stops cleanly on SIGTERM at an item boundary may need longer than three seconds, and every call defaults to a 60 second timeout whatever the verb.

**Measured cost.** On Linux the review killed only a fake shell's pid and its `sleep` child stayed in the group, holding the pipe 0.71 seconds; on the App workflow `testAVerbThatIgnoresTerminateIsKilled` takes about 4.2 seconds, 0.9 past its timeout and grace, the orphaned `sleep 1` holding the pipe. The unkillable case was not driven: no test environment holds a process SIGKILL cannot end. No shipped caller runs a long verb, since the app in U965 only shows the crate setup state, so nobody pays today; the cost lands when a later card runs `sync` or a job through the runner.

**Closes when:** the card that first runs a long verb through the runner (the Sync card) ends the whole group, reports a verb still running after the kill as still running, sets a timeout per verb, and gives a job driver the grace it needs to stop at an item boundary, each with a test over a fake that leaves a child. Ledger only: no shipped caller pays it.

---

## R-2092. No app fixture carries a pending human action, so a change to that shape passes the fixture guard

**Found:** at the review of #1084, U965, 2026-11-25.

**The mechanism.** `tests/test_app_fixtures.py` holds three envelopes to the real verbs (doctor, a gate refusal, a refusal with steps). None has a `pending_human_action`, and the Swift test of that shape decodes a dictionary built by hand. The review renamed `verify_verb` in `PendingHumanAction.to_json` and all six fixture tests passed.

**Measured cost.** Driven by the review on 13e3eee: the rename passes the battery. No shipped caller reads a pending action yet, so nobody pays today; a pending envelope from `sync land` would decode as undecodable in the app once a card reads one.

**Closes when:** the first card that reads a pending action in the app (the Sync card) adds a fixture from a real verb that leaves one, and its Swift test decodes that fixture. Ledger only.

---

## R-2093. crate started by the app inherits the app's controlling terminal when the app was started from one, so the session reads a person at a terminal

**Found:** at the review of #1084, U965, 2026-11-25.

**The mechanism.** `CrateRunner` sets standard input to the null device but cannot detach crate from the app's session, since Foundation's `Process` has no `setsid`. When the app is started from Terminal (as `swift run` does), crate's `has_controlling_terminal` in `cratekit.core.session` finds the terminal, so a gate answered through the app may be recorded as answered at the command line. The app started from Finder or as a login item has no terminal and is unaffected.

**Measured cost.** Argued from reading; not driven, since no container runs Swift and the app in U965 runs no gated verb.

**Closes when:** the gate card (the one gate view) starts crate in a new session, or passes the actor explicitly, and a test reads the recorded actor of a gate answered through the runner. Ledger only.

---

## R-2094. The app decodes every JSON number in a verb's data as a Double, so an integer above two to the fifty third loses precision

**Found:** at the review of #1084, U965, 2026-11-25.

**The mechanism.** `JSONValue` in `app/Sources/CrateEngine/JSONValue.swift` holds every number as `Double`. An integer above 2^53 in a verb's `data` or a cause's `detail`, such as a 64 bit database id, would read back rounded.

**Measured cost.** Not driven. The review found no verb that emits an integer above 2^53 into an envelope; the envelope's own integers (`envelope`, `exit_code`, `code`) are decoded as `Int`. No shipped caller reads such a field.

**Closes when:** a card that shows a large integer from a verb's data keeps integers whole (an integer case in `JSONValue`, decoded before the double), with a fixture carrying one. Ledger only.

---

## R-2095. Other readers of library scoped state read an absent volume as no state, unmeasured

**Found:** at review round one of #1093, R-2082, 2026-11-25.

**The mechanism.** The class of R-2082 one file over, named by the review
and not driven: `backup_facts.ages` is also read with no mount gate by
`backup/cli.py` and `modules/tools/backup.py`, and doctor reads two more
library scoped files the same way, the vocal calibration
(`doctor_model._vocals_scored`) and the taxonomy origin
(`doctor_library.py`). Off an ejected volume each would take a missing file
for none.

**Measured cost.** Not driven, so unmeasured: whether any of them says
something false to a person, or refuses first on the volume through a gate
of its own, was not established. The backup verb is known to refuse
`library-root-unproven` before it reads anything of the library.

**Closes when:** each is driven with the root renamed away and either gated
by `core.preflight.library_state_is_readable` with a test, or shown to
refuse on the volume first. Ledger only, until one is driven to a false
sentence.

---

## R-2096. The backup acknowledgment reads an ejected library volume's backup ages as never recorded, and the terminal rule mints over them

**Found:** at review round one of #1093, R-2082, 2026-11-25.

**The mechanism.** `session_ack._shown_ages` calls `backup_facts.ages` with
no mount gate, and the backup record is library scoped, so off an ejected
volume the missing file reads as no fact. The session rule then refuses with
`backup-acknowledgment-backup-too-old`, saying the files portion's age is not
known (never-recorded) and to run a backup first. The terminal rule mints
over the same never recorded ages and writes the acknowledgment under the
configured root, recreating the root's state folder where the volume should
mount. Doctor's backup rows ask `core.preflight`'s rule first since R-2082;
this reader does not.

**Measured cost.** Driven at `46830cb7`: both portions recorded a day ago,
the library root renamed away. `crate --output json session ack --as
session` exits 32 with the false advice; nothing is lost, since it refuses.
`session_ack.record_acknowledgment(cfg, terminal=lambda: True)` minted over
never recorded ages and recreated the root's state folder, driven through the
terminal seam, not through the gate a person answers. On a Mac that folder
would sit at the volume's mount point on the boot disk (board bar b, and d
for the write).

**Closes when:** `_shown_ages`, or `record_acknowledgment` before it, asks
`core.preflight.library_state_is_readable` for the mount and refuses with a
cause naming the absent volume, never reading the ages or writing; tests
rename the root and drive both rules through the CLI. Earns an issue under
the board bar's (b), the product saying something false, and (d), a write
with no guard against an absent volume.

---

## R-2097. The answer lines a gate refusal prints name no actor and no digest, so an app answer finished by one is recorded as cli or session and bound to no screen

**Found:** at the review of #1081, U962, 2026-11-25.

**The mechanism.** U962 binds an answer as `app` to the digest its screen
showed: `run decide --actor app` on a gate that binds a plan is refused
without `--expect-digest`, and `decision-digest-mismatch`'s answer step names
the refused answer's actor and the flag. The other lines that tell a reader
how to answer do not: `gate-not-reached`'s last step (`then, once the run
shows GATE, answer it: crate run decide RUN GATE <option>`), the open and
stale gate screens' `answer:` line, and `run show`'s `answer` field all print
the bare decide, as they did before U962, for every actor. A caller that
follows one literally is recorded as `cli` at a terminal or `session` without
one, and its answer binds whatever plan the run offers then, the unbound
answer U962 exists to keep the app from giving.

**Measured cost.** Driven at round two of #1081: a `profile set` run reset to
before its gate by the suite's `_unreached` helper, `run decide RUN
profile.set.apply apply --actor app` refused as `gate-not-reached`, the run
continued as its first step says, then its last step run literally: exit 0,
recorded as `cli` with the offer's digest, never a screen the app showed. The
state was authored by a test helper; no producer of the app answering a plan
gate its run has not shown was driven, since the app answers the gate `run
show` shows, and the app (#1087) is unbuilt, so reachability is unmeasured. A
person typing the line at a terminal is truthfully `cli`, so nothing is
recorded falsely for anyone but the app.

**Closes when:** the menu bar app's gate view (#1087) builds every answer
from the waiting gate's `digest` with `--actor app --expect-digest`, never
from an `answer` line, with a test that it does, or the answer lines carry
the actor and the digest flag when the refused answer was bound. Ledger only.

---

## R-2098. The vocal reader holds a .2EX to two parts of its layout nobody measured on one, and lets one measured field through

**Found:** at the review of #1099, U971, 2026-11-30.

**The mechanism.** `rekordbox_check.find_tag`, the walk both the grid and the
vocal reader take, refuses an analysis file whose `PMAI` header states a
length other than the file's size. That was measured on `.DAT` files; on the
`.2EX` the fixture builds it so and the 19 real files were not read for it.
`vocal_frames` reads bytes 18 to 19 of the `PVDI` section, which read 1 on all
19 and whose meaning is unknown, and holds them to nothing. A second `PVDI`
section in one file is ignored, the first winning.

**Measured cost.** None driven. If a real `.2EX` states another length, every
row reads `unreadable` in `crate analyze check`, which is visible and never a
false share. A later rekordbox that changes bytes 18 to 19 alone, or writes a
second section, is read as this one.

**Closes when:** the attended trial card, A243, reads the real `.2EX` files of
sitting 52 with the check and compares their counts to the card's, and
records the header length against the size and bytes 18 to 19. Ledger only:
it closes at an attended sitting.

---

## R-2099. When the vox My Tag cannot be read, analyze check's default output does not say so

**Found:** at the review of #1099, U971, 2026-11-30.

**The mechanism.** `rekordbox_check.vox_marked` answers a read the library
refuses, or a My Tag row the binding cannot load, as the tag not read: every
row's `vox_tag` is null and the summary carries `vox_tag_unread` with the
reason. Only the json output carries either; the default output's
`check.rekordbox_vocal` line counts the vocal readings and says nothing of the
tag.

**Measured cost.** None to the verdict or the exit status, which the reading
never moves (driven, round one and two). A person reading the default output
is not told the tag column of the json is unknown rather than false.

**Closes when:** the line, or a warning, names the tag not read; the card that
makes the check's vocal output something a person decides on (U972 or U973)
is the place. Ledger only: a wording finding.

---

## R-2100. A block level clone of the library drive carries its volume identity, so the volume record cannot tell it from the source

**Found:** at the review of #1105, U975, round one, 2026-11-30.

**The mechanism.** The volume record and the fork's target gate tell drives
apart by volume identity. A block level clone of a drive (a disk utility's
restore, `dd`) keeps the source's volume UUID, so a cloned drive reads as the
library's own: the record passes it and the fork refuses it as the source.

**Measured cost.** Read, not driven: no macOS volume in the container.
Preflight's identity is the only signal any gate here has.

**Closes when:** a second signal beside the identity, such as a token written
into the volume record and the configuration together, tells a clone apart,
or the guide says a clone needs a new identity before it is used.

---

## R-2101. A copy made without the fork is refused at the session gates and by setup, not by a verb that writes library state without passing the gates

**Found:** at the build of #1105, U975, 2026-11-30.

**The mechanism.** The brief asks that every writing verb refuse library state
found on a volume of another identity. U975 put the check in
`session.assert_gates`, the one entry every destructive operation passes
(KTD24), and in `crate setup`. A verb that writes only library state files,
through `config.atomic_write_bytes` or a store's own lock, without opening a
gated session (a sync record, a watermark, a review answer) is not refused on
such a copy. The conservative call was the gate rather than every state
writer, since a check in the write primitive would read the volume record on
every write of every file.

**Measured cost.** Not driven: which verbs write library state on a plain copy
without reaching the gates was not enumerated. On a plain copy every database
writer, restore and backup refuses.

**Closes when:** the verbs that write library state without the gates are
listed, and each either opens a gated session or reads the volume record
before its first write, with a test per verb.

---

## R-2102. A fork copies over a file the target already holds at the same path

**Found:** at the review of #1105, U975, round one, 2026-11-30.

**The mechanism.** `assert_fork_target` in `cli/fork.py` refuses a target
holding a library state folder or a database where this library's lands, as
the brief asks, and nothing else. The music half is an `rclone copy`, which
replaces a file of the same relative path that differs. Its own steps say
"name an empty drive", which the gate does not hold the target to.

**Measured cost.** Driven by the round one review with a hand made target
holding its own `Music/...flac` and `PIONEER/USBANLZ/...DAT`: both ended with
the source's bytes, nothing refused. The real producer, a drive that already
carries a rekordbox export or another person's music, was not driven.

**Closes when:** the gate refuses a target holding any file the music half
would write, or the copy is told to leave existing files alone and the check
names them, with a test.

---

## R-2103. A fork of a library whose rekordbox database sits outside the library root is not driven by a test

**Found:** at the build of #1105, U975, 2026-11-30.

**The mechanism.** The fork's database half is the restore's own plan,
`backup.plan_restore` with the target as its target, so a database outside
the root lands on the fork under its own name at the drive's top, and an
analysis share outside the root is pulled from the backup's share mirror
beside it. `tests/test_fork.py` builds a library whose database is under the
root only.

**Measured cost.** Not driven. The second person's `crate setup` asks where
the database is, so a database at the fork's top is found by its answer;
whether rekordbox on the second Mac opens it there is the attended check's.

**Closes when:** a fork of a library in the outside layout is driven in the
suite, the database and the share read back on the fork, or the attended
sitting proves it.

---

## R-2104. A fork finishes without an outside analysis share the remote does not hold and says nothing of it, and three wordings mislead

**Found:** at the review of #1105, U975, round one, 2026-11-30.

**The mechanism.** With the database outside the library root and no share
mirror on the remote, the restore plan reports `ShareRestore.ABSENT`, which
`fork_library` drops: the fork finishes and its payload does not say the
analysis files did not come. An unmarked snapshot named with `--snapshot`
is refused with the restore's sentence "It is pulled only when it is named"
followed by the fork's step to take a backup. A stamp in the same second as
the database's last change refuses. A finished fork prints its plan payload
and nothing of the target or of the second Mac's next step.

**Measured cost.** Driven by the round one review on fixtures; the share's
absence on a real backup's remote was not measured, since a real backup
carries an outside share.

**Closes when:** the fork's payload carries the share's answer and warns on
ABSENT, the unmarked snapshot refusal says the fork never takes one, and the
human output names the target and the next step.

---

## R-2105. A bare metal recovery stopped in its database half is refused by the gates as a copy made without the fork

**Found:** at the review of #1105, U975, round one, 2026-11-30.

**The mechanism.** A recovery records the replacement drive's identity only
when its session body completes (`records_target_volume` in
`core/restore_recovery.py`). One stopped in the database half leaves the lost
drive's volume record the mirror carried. A gated session on that drive then
refuses `library-copied-without-fork` and names the fork, from a drive that
is dead.

**Measured cost.** Driven by the round one review: the sentence is false and
its remedy cannot be followed. The recovery's own documented rerun completes
and records the new drive, which clears it.

**Closes when:** the recovery records the replacement drive's identity as
soon as the mirror half lands, or the gates name the recovery's rerun when a
recovery lock or record says one is in progress.

---

## R-2106. An owner who copies their own library to a new drive is refused as a copy made without the fork, and sent to a verb that drops their account state

**Found:** at the review of #1105, U975, round one, 2026-11-30.

**The mechanism.** The volume record names the drive the library's state
belongs to. An owner who copies their whole library onto a bigger drive by
hand, then records the new drive's identity in the configuration, is refused
by setup and every gated session with `library-copied-without-fork`, whose
remedy is the fork. A fork starts their pairs, watermarks, marks and backup
facts empty, which is right for a second person and wrong for the same one.
The brief puts repairing a copy in place out of scope, so the conservative
call was to refuse.

**Measured cost.** Driven by the round one review through setup. The owner's
way through today is bare metal recovery onto the new drive, which records
it; no verb moves a present library to a new drive and keeps its state.

**Closes when:** Phillip decides whether a move of one's own library is a
verb of its own, which rewrites the volume record after checking the source
drive is the recorded one; it is a product question, so it goes to the
decisions page by way of a card.

---

## R-2107. A path the fork moves comes out in composed form whatever form it was stored in

**Found:** at the review of #1105, U975, round two, 2026-11-30.

**The mechanism.** Round one made `_moved` and `_moved_prose` in
`cli/fork.py` compare a stored path with the source root in composed (NFC)
form, so a decomposed root matches. They also write the moved value back in
composed form, so a decline's `resolved` path stored decomposed and a
calibration note are rewritten composed on the fork.

**Measured cost.** Driven by a one line script in the round two review; no
reader of either value was driven. Every comparison in the product passes
through `locations.norm_for_compare`, which makes the two forms equal.

**Closes when:** the moved value keeps the stored form of its remainder, or a
reader is shown to compare it raw.

---

## R-2108. Setup at a fork leaves a kept location prefix rule that maps the rows onto the first person's drive

**Found:** at the review of #1105, U975, round two, 2026-11-30.

**The mechanism.** `_propose_prefix_map` in `cli/setup.py` leaves a recorded
`library.location_prefix_map` alone. On a Mac whose configuration was made
for the first library, setup pointed at a finished fork records the fork's
root and identity and keeps the first library's rule, so a row rekordbox
recorded under the base drive resolves under the first person's drive.

**Measured cost.** Driven in two halves by the round two review: setup kept
the rule ("already records 1 rule; left alone"), and a hand written rule of
that shape resolved a row onto the first drive. No verb was driven onto the
first drive's files. The guide now says to remove the rule before running
setup at the fork on such a Mac; the second person's own Mac has no rule to
keep.

**Closes when:** setup at a finished fork sets aside a kept rule whose target
is not under the fork's root and offers the fork's, with a test.

---

## R-2109. Setup neither compares nor records the volume where the platform reports no identity

**Found:** at the build of #1105, U975, 2026-11-30.

**The mechanism.** `crate setup` compares the library's volume record with
the identity it resolved, and writes the record only on a volume whose
identity it proved (`_record_library_volume`). On a platform with no identity
adapter, or a volume whose identity cannot be read, `library.volume_id` is
whatever was typed, so setup refuses nothing it cannot prove and writes no
record; the record is then gained at the first gated session, which needs the
identity at destructive strength anyway.

**Measured cost.** Not driven on such a platform; macOS reads every volume's
identity, so Phillip's library and a fork on a Mac are not reached.

**Closes when:** a platform without an adapter is supported, and setup says
in a note that the copy check could not run.

---

## R-2110. That a preserving copy cannot set a file's change time was measured on the container's filesystem only

**Found:** at the review of #1105, U975, round two, 2026-11-30.

**The mechanism.** `last_database_write` in `cli/fork.py` reads the later of
each database file's modification and change times, because a restore copies
the capture's modification time back and the change time it cannot set says
the file changed. That was measured on ext4 in the container. The library
drive's filesystem (APFS, or exFAT on a drive shared with another system) was
not measured, and exFAT keeps no inode change time of its own.

**Measured cost.** Unmeasured, the reachability of a rolled back database
reading as unchanged on the real drive. METHOD's fourth pattern: the
justifying number was taken on a fixture's filesystem.

**Closes when:** the modification and change time of `master.db` after a
restore are read on the real library drive at an attended sitting (named in
U975's OWED paragraph), and the check is held to what that shows.

---

## R-2111. The fork's copy compares by size and time, so a rerun leaves a damaged file the check keeps refusing

**Found:** at the review of #1105, U975, round one, 2026-11-30.

**The mechanism.** The music half's `rclone copy` in `cli/fork.py` compares
files by size and modification time, rclone's default; the `rclone check`
after it compares by hash. A file damaged on the target with its size and
time intact fails the check, and a rerun's copy skips it as unchanged, so
the fork stays unfinished on every rerun.

**Measured cost.** Not driven: no rclone in the container, and the stand in
copies every file. Read from rclone's documented defaults by the round one
review.

**Closes when:** the copy passes `--checksum`, or a failed check names the
files that differ and the rerun copies those, measured against real rclone.

---

## R-2112. The fork's own refusal of an unmarked snapshot kills no test, since the restore plan refuses one again under it

**Found:** at the mutation table of #1105, U975, row F7, 2026-11-30.

**The mechanism.** `snapshot_for_fork` in `cli/fork.py` resolves the snapshot
with `accept_unrecorded=False`, and `fork_library` plans the database half
through `backup.plan_restore` with `accept_unrecorded=False` again. Reverting
the first alone (row F7 of `docs/mutation/u975.md`) kills 0 of 23,654, since
the second refuses the same unmarked snapshot before the first write.

**Measured cost.** None while both layers stand. The composite, both reverted
together, was not measured: the driver's rows each edit one place and the
table is at its cap of 25.

**Closes when:** the composite row is measured, or one of the two layers is
removed and the other is the named guard.

---

## R-2113. U977 reads the brief's "check run" as the dry run rehearsal, so a backup run with --check claims an unmarked destination like any backup

**Found:** at the build of #1107, U977, 2026-11-30.

**The mechanism.** The brief says the check run and the plan report the same
verdict as the real run and write no marker. `crate backup run --dry-run` is
the rehearsal and writes none (`run_backup` runs the claims only when
`dry_run` is false). `crate backup run --check` is a real full check that
transfers, so it claims an empty or recorded destination,
as any real backup does, before it sends. Both report the same verdict, read by the same
plan. The conservative reading was taken since a `--check` run already sends
and archives.

**Measured cost.** None driven: a person who reads "check" as the full check
sees a marker written by it, which is what the next ordinary backup would
write anyway.

**Closes when:** Phillip says which he meant; ledger only.

---

## R-2114. A library made by copying another's drive carries its record of backups, which claims the first library's mirror while that mirror is still unmarked

**Found:** at the review of #1107, U977, round one, 2026-11-30.

**The mechanism.** An unmarked destination holding files is claimed by the
library whose files fact records a completed backup to it
(`backup_owner._vouched`). The fact lives in the library's state folder, so a
second library made by copying the first one's drive, then given its own
volume identity and left on the same `backup.dest`, carries the first
library's fact and claims its mirror at its first backup, if the first
library has not backed up since U977 and so not yet marked it. Once the first
library's mirror carries its marker, the copy is refused.

**Measured cost.** Driven at round one with a directory copy of the library,
not a product verb: the copy's backup rewrote the first library's mirror,
with what it replaced in the dated archive. `crate fork` (U975, #1105), merged
into this branch before it landed, leaves the fact file behind
(`ForkAnswer.LEFT_BEHIND` in `core/state_files.py`), so the fork is not a
producer; a copy made outside the product is.

**Closes when:** the first library's next backup marks its destinations,
which the attended sitting for the second library (#1108) runs first, or the
fact records the identity that wrote it and a copy's differing identity
vouches for nothing. Ledger only.

---

## R-2115. --snapshot-volume names the identity both the snapshot and the mirror of a restore are held to, so naming another library's mirror also names its snapshot

**Found:** at the build of #1107, U977, 2026-11-30.

**The mechanism.** `crate restore run --include-mirror` and `crate restore
bare-metal` refuse a mirror marked for another library unless
`--snapshot-volume` names it (`backup_owner.assert_mirror_restorable`). The
same flag is the identity the snapshot is held to, so a person cannot pull
library A's database with library B's mirror in one restore. That is the
conservative pairing: a recovery mixing two libraries is not a case the brief
asks for, and the flag was already the one place a person names an identity.

**Measured cost.** None driven; a mixed restore takes two restores.

**Closes when:** a person asks for a mixed restore; ledger only.

---

## R-2116. A restore of the mirror reads whose the mirror is only after its gate is answered, so a person approves a plan the run then refuses

**Found:** at the review of #1107, U977, round one, 2026-11-30.

**The mechanism.** `crate restore run --from-backup --include-mirror` offers
its gate with the mirror in the plan before `plan_restore` lists the mirror;
the listing runs in the second act, under the gate, through
`backup_owner.assert_mirror_restorable`, and refuses there
(`backup-destination-foreign`, or `backup-destination-unreadable`). A snapshot
mismatch, read by `resolve_snapshot` before the gate, refuses earlier.

**Measured cost.** Driven at round one: the first act exits 10 offering the
mirror, the second exits 30 (41 when unlistable). Nothing is pulled or
cleared, so the cost is one approval given over a plan that cannot run.

**Closes when:** the offer reads the mirror's marker before the gate, as it
reads the snapshot's. Ledger only.

---

## R-2117. Two libraries whose first backups to one empty destination list it before either writes its marker both claim it, and both are refused from then on

**Found:** at the review of #1107, U977, round one, 2026-11-30.

**The mechanism.** The plan lists a destination, and the run writes the
marker as its first act. Two libraries planning against the same empty folder
inside that window both find it empty and both write their markers; the
folder then carries two identities and both libraries are refused
`backup-destination-foreign`, which names both. Round one's fix moved the
marker ahead of the transfer, so the window is the time between the listing
and the marker, not the length of the sync.

**Measured cost.** Driven at round one by interleaving two plans and two runs
in one process, before the fix narrowed it; no two machines were driven. No
data is lost: both are refused before either sends again.

**Closes when:** two libraries are seen claiming one folder at once, then a
claim that reads the folder back after writing. Ledger only.

---

## R-2118. Doctor fails backup.destinations for a library whose drive is unplugged before its first marked backup, saying the record names no backup

**Found:** at the review of #1107, U977, round one, 2026-11-30.

**The mechanism.** `doctor_backup._check_backup_destinations` reads the files
fact from the library's state folder. With the drive unplugged the fact
cannot be found, so an unmarked mirror holding files reads as no record and
the check fails, telling the person to name an empty folder. The backup
itself refuses `library-root-absent` first, correctly.

**Measured cost.** Driven at the check function, not the verb: a false
instruction in doctor, for a library that has not backed up since U977 and
whose drive is unplugged. It ends at that library's first marked backup.

**Closes when:** the check says the record could not be read when the library
root is absent. Ledger only.

---

## R-2119. The listing doctor and setup make of each backup destination has no timeout, where doctor's other probes stop at ten seconds

**Found:** at the review of #1107, U977, round one, 2026-11-30.

**The mechanism.** `doctor_model.Probes.backup_runner` runs the backup's own
`subprocess_runner`, which sets no timeout, so a remote that hangs holds
`crate doctor` and `crate setup` as long as rclone waits. Setup lists both
destinations and then runs doctor, which lists them again.

**Measured cost.** Not driven: no hanging remote was available here.

**Closes when:** the probe runs with a timeout and a timed out listing reads
as unread. Ledger only.

---

## R-2120. A library recovered onto a replacement drive after only one backup cannot claim its own mirror, since the mirror never carried its record of backups

**Found:** at the review of #1107, U977, round two, 2026-11-30.

**The mechanism.** The mirror carries the files fact only from the second
transferring backup on, since the fact is written after each sync and rides
the next one. A library whose drive dies after its first backup is recovered
by `crate restore bare-metal` with no fact; `crate setup --volume-id` then
refuses the mirror marked for the lost drive's identity, and once the person
deletes the markers as the refusal says, the mirror is unmarked, holds files
and is vouched for by nothing, so setup, doctor and backup refuse it as
unmarked. The way on is an empty folder, which uploads the library again.
The refusal, the reserved steps and the guide now say so rather than promise
the claim. No product path moves a marker, the conservative call: a library
made by forking another and keeping its record could use one to take the
first library's mirror.

**Measured cost.** Driven at round two on the local remote fake: one full
backup, two skips, the restore's own mirror command onto a new drive, a new
identity, setup refused, markers deleted, setup refused again. A second
transferring backup before the drive died closed it in two histories driven.
The cost is one re-upload of the library, only for a drive lost after its
first backup since U977.

**Closes when:** a recovery from the mirror records which library it
recovered, so the recovered library's claim rests on the recovery rather than
on a fact the mirror may not carry; asked of Phillip on the card. Ledger only.

---

## R-2121. A library whose volume identity cannot be a marker and whose first backup to an empty folder is cut off part way is refused on every retry

**Found:** at the review of #1107, U977, round two, 2026-11-30.

**The mechanism.** The claim that lets an interrupted first backup be retried
is the marker, written before anything is sent. `identity_marker` returns
None for an identity that is not plainly a name (a typed `My Drive`), so such
a library writes none, its first sync leaves files and no marker and no
record, and the retry is refused `backup-destination-foreign` as unmarked.
The plan warns such a library that its destinations go unmarked and that
this retry is refused; the guide says the same.

**Measured cost.** Driven at round two through the setup verb with a typed
identity of `My Drive` (2 of 4 typed identities tried were unmarkable), a
first sync failed part way, and two retries refused. On macOS setup reads a
plain identity off the volume, so a person must type one. The way on is an
empty folder, one re-upload.

**Closes when:** setup refuses an identity a marker cannot name, or the files
portion keeps a local note of the destination it began, which vouches for
the retry. Ledger only.

---

## R-2122. A files fact written before the markers names no archive root, so it lets its mirror vouch for whatever unmarked archive root is configured beside it

**Found:** at the review of #1107, U977, round two, 2026-11-30.

**The mechanism.** `backup_owner._vouched` reads the archive root a files
fact records under `archive_root`. A fact from before U977 has none, and the
mirror it names vouches for the archive root configured beside it, which is
what lets every library backing up today carry on with no step. A library
with such a fact pointed at another library's unmarked archive root that
holds dated folders claims it, archives into it, and its rotation may purge
the other's folders.

**Measured cost.** Driven at round two with a fact built to predate U977:
the other library's archive gained this library's marker. Reachability
unmeasured: it needs a second library with a pre-U977 fact, and none exists
with one library predating the change. The window closes at each library's
first backup after upgrading, which records the archive root (a skip
included, driven).

**Closes when:** every library has backed up once since U977. Ledger only.

---

## R-2123. That rclone touch creates a marker in an archive root or mirror folder that does not exist yet was not measured on real rclone, and a first backup now stops on it

**Found:** at the review of #1107, U977, round two, 2026-11-30.

**The mechanism.** A first backup to an absent destination writes its marker
with `rclone touch REMOTE:PATH/library-volume.<id>` before anything is sent,
and a marker that cannot be written stops the files portion. The local
remote fake used by the suite makes the parent folders itself; rclone was not
installed in the container that built U977 and its download was refused, so
no test ran the listing or the claim through the real rclone fixture.

**Measured cost.** Not driven. If a remote's `touch` refused a missing
parent, every first backup to a new folder there would stop before sending,
said in its refusal.

**Closes when:** the attended sitting for the second library (#1108) watches
its first claim land on the real remote, or a real rclone test drives it.
Ledger only.

---

## R-2124. The sweep for Vocal off as the visit standard reads fixed phrases, so a reworded statement of the old standard passes it

**Found:** at the review of #1100, U972, 2026-11-30.

**The mechanism.** `test_no_sentence_in_the_tree_says_vocal_off_as_the_standard`
in `tests/test_rekordbox_visit_skill.py` matches `Vocal off`, `Vocal and CUE
off` and a `Vocal | off` table row, in any case on word boundaries, over the
source, every project and shipped skill, `README.md`, `CONCEPTS.md`,
`docs/GUIDE.md` and `docs/METHOD-local.md`. Three exemptions let the reading
and the dated history through: a match ending `analysed with Vocal off`, `the
dialog is expected to show Vocal off` or `while Vocal off`, in any file, and
anything inside the visit skill's history paragraph. So "Vocal is off in
Phillip's standard", an instruction written inside that paragraph, or "the
standard is that every row is analysed with Vocal off" each pass, as review
round one drove on a scratch copy.

**Measured cost.** None at the head: a grep of the tree outside the records
found no such sentence, so no producer exists today. The cost is a future
edit that restates the old standard in words the sweep does not read, which
the pinned table, `drift.NORMAL_SETTINGS` and the pinned sentences still
catch wherever they are the edit's target. Review round two drove the sweep
itself: dropping `README.md`, `docs/METHOD-local.md`, `docs/GUIDE.md` or
`CONCEPTS.md` from its sources, or its leading word boundary, kills no test,
since none of them holds a match today; its any case match against a case
sensitive exemption would read a later lowercase read back ("a row analysed
with vocal off") as an offender, a red test and no user cost; and the
negative pin "The one field a visit moves" forbids the last wording by its
words, so another wording of it passes.

**Closes when:** the sweep reads every statement of the standard by its
meaning rather than its words, for instance a single sentence each doc
quotes from `drift.NORMAL_SETTINGS`, or a maintainer judges the fixed
phrases enough. Ledger only: maintainer facing, no producer.

---

## R-2125. crate analyze check calls every absent vocal reading a row analysed with Vocal off, a cause it cannot know once Vocal is the standard

**Found:** at the review of #1100, U972, 2026-11-30.

**The mechanism.** U971's wording, outside this unit's diff:
`intake/check_cli.py` `vocal_line` says "analysed with Vocal off" for the
`absent` count, `intake/rekordbox_check.py` `read_vocal` gives the same as
its why, and `docs/GUIDE.md` and `CONCEPTS.md` say `absent` means analysed
with Vocal off. Under the standard of 2026-11-30 every run sets Vocal on, and
the visit skill's step 4 now says a row the wait counted may not yet carry
its vocal section, since whether rekordbox writes the `.2EX` section before
or after the `.DAT` is not known. A row read before the section lands would
read `absent` and be told it was analysed with Vocal off.

**Measured cost.** Not driven against rekordbox, which no cloud session
opens; review round one drove a `.2EX` with no vocal section to `absent` on
exit 0, 12 and 27, so the label shows whatever the verdict. If the wait does
end before the section lands, the sitting is told the settings were wrong.
It moves no verdict, exit status or write (U971 holds the reading apart).

**Closes when:** the attended trial card A243 (#1101) measures the order of
the `.DAT` and the `.2EX` vocal section; if the section can land after the
`.DAT`, `absent` is worded as "no vocal section", not a cause, in the check,
its why, the guide and CONCEPTS. The same sitting reads the skill's step 4
figure, roughly five seconds a track, which was measured with Vocal off
(review round two); the wait's stall rule is five quiet minutes, so no wrong
stop follows from it. Ledger only: it closes at an attended sitting.

---

## R-2126. With no volume identity to read, the backup acknowledgment cannot tell another volume, a folder on one, or a hand mount at the library root from the library, and mints over never recorded ages

**Found:** at the review of #1097, R-2096, 2026-11-30.

**The mechanism.** `core.session_ack.assert_backup_record_reachable` asks
`core.preflight`'s read and write rules, and the write rule's refusal stands
only on the disk the mount folders live on. Where the platform reads no
volume identity (`null_volume_identity`, every platform but macOS and
Windows), the mount state is `identity_unavailable`, readable whenever the
root exists, so three shapes pass both rules: another volume mounted in the
library's slot with a folder at the root; a folder left on another volume
mounted inside the mount folders; and a volume mounted by hand outside the
declared mount folders (`/mnt/NAME`), unmounted, leaving its folder on the
system disk. `preflight.identity_source` names the last as its residual.

**Measured cost.** Driven on Linux with real mounts at review round two:
the terminal rule minted over never recorded ages and wrote
`backup_ack.json` under the folder, and the session rule refused as
`backup-acknowledgment-backup-too-old` saying "run a backup first". Not
produced on a Mac, where the identity setup records is read and each shape
reads `foreign_volume` or `not_mounted` and refuses. On such a platform the
destructive gate refuses `identity_unavailable` whatever the root, so the
acknowledgment minted there is never spent on a write.

**Closes when:** the platform has an identity adapter, or a probe tells a
volume's own folder from one on another disk, which R-2096's brief ruled out.
Ledger only: no DJ on the shipped platform pays.

---

## R-2127. Doctor's backup rows and the status glance read a folder an ejected volume left behind as never recorded, since they ask only the read rule

**Found:** at the review of #1097, R-2096, 2026-11-30.

**The mechanism.** R-2082 gated doctor's backup rows (`cli/doctor_backup.py`)
and the glance's `backup` (`cli/status_glance.py`) on
`preflight.library_state_is_readable`. `crate session ack` now also asks the
write rule, whose refusal of a folder in an empty mount slot on the system's
own disk is the only signal for that folder where no identity is read. The
two report surfaces do not ask it, so they read the leftover folder as a
library with no backup record.

**Measured cost.** Driven at review round two on Linux, a real tmpfs at
`/media/NAME` unmounted to leave the folder: doctor and the glance say the
portions were never recorded while `session ack` refuses the same root as
the volume. Not produced on a Mac with the identity recorded, where the
leftover folder reads `foreign_volume` and both surfaces already say the
record could not be read.

**Closes when:** the two rules and the mount folder exception the
acknowledgment composes move into `core.preflight` as one question, and
doctor's backup rows and the glance ask it. Ledger only: a report on a
platform with no identity adapter.

---

## R-2128. The write rule setup asks refuses a library whose volume is mounted at the mount folder itself, deeper than a slot, or at a depth the table does not declare

**Found:** at the review of #1097, R-2096, 2026-11-30.

**The mechanism.** `preflight.identity_source` refuses a root whose mount
slots all read empty, and `root_can_be_created`, the write rule's
conditional row, asks it. A slot reads empty while the library's volume is
mounted beside it: at `/media` itself with the root `/media/music`, at
`/media/user/nas/music` below two empty slots, or at `/run/media/<label>` where
the table declares depth 2. `crate session ack` composes an exception for
these in `core.session_ack._on_a_volume_in_the_mount_folders`; setup's
identity recording and its taxonomy seed (`cli/setup.py`, `_seed_taxonomy`)
still refuse them.

**Measured cost.** Driven at review round two on Linux with real mounts:
`crate setup` on the `/media` layout refuses and names the volume id flag,
and with that flag saves the configuration. What the taxonomy seed then
notes was not driven.
Not produced on a Mac, where every volume mounts one level under `/Volumes`.

**Closes when:** `preflight.identity_source` accepts a root whose containing
mount is at or inside a declared mount folder, and the acknowledgment's
exception folds into it. Ledger only.

---

## R-2129. A library folder missing from its mounted volume refuses as library-volume-unmounted with mounting the volume as its remedy, though the volume is mounted

**Found:** at the review of #1097, R-2096, 2026-11-30.

**The mechanism.** `library_path_missing` means the recorded volume matched
and the configured root is not a folder on it. The destructive gate
(`core.session_volumes._MOUNT_REASONS`) and, following it, the backup
acknowledgment (`core.session_ack._REFUSED_AS`) refuse it as
`library-volume-unmounted` with `mount-library-volume`. The acknowledgment's
sentence says "the library volume is mounted, and ROOT is not a folder on
it", so its slug and remedy say the opposite of its sentence.

**Measured cost.** Simulated at review round two in a Mac shaped run on a
loop mount; not driven on a Mac. The refusal is right and writes nothing;
the advice cannot be followed, since the volume is already mounted, and the
act is to restore or reconfigure the folder.

**Closes when:** the shared mapping gives this verdict its own slug and a
remedy naming the folder, in both gates. Ledger only: a wording fix.

---

## R-2130. U978 keeps the baseline fingerprint in installation state rather than beside the pins, and probes a refused version again at every write open

**Found:** at the build of #1110, U978, 2026-11-30.

**The mechanism.** The brief says the fingerprint is recorded alongside the
pins. Recorded there, the pinned version's first write would have to rewrite
`config.toml`, which the brief also forbids for an accepted version and which
only a person edits. The conservative call put the baseline in the same
installation state file as the accepted versions, `rekordbox_versions.json`,
so no code path writes the configuration. The brief leaves open what a refused
version does at the next open; the conservative call probes it again each time
rather than remembering it refused forever, so a database put back as it was
is accepted with no one asked, at the cost of a copy per refused open.

**Measured cost.** None to a person: the GUIDE names where the record lives
(doctor names the file only when it cannot read it). A configuration copied to a second machine carries the pin and
not the fingerprint, so that machine records its own at its first write.

**Closes when:** Phillip says the fingerprint belongs in the configuration,
or that a refused version should stay refused until the accept verb runs.
Ledger only.

---

## R-2131. U978's probe and record leave eight edges, from an integrity refusal naming doctor to a withdrawal keyed by version over any file opened

**Found:** at the round one review of #1110, U978, 2026-11-30.

**The mechanism.** Four edges of `core/rb_versions.py`, each driven by the
review only through a seam or an injected failure:

- A failed integrity check or canary maps to `revalidate-pins`, rendered
  `crate doctor`, and doctor's failing `rekordbox.pins` line names the same
  command, so the remedy points at itself (`REMEDY_BY_CHECK`).
- A copy that cannot be made (no temporary folder, a full disk) or a record
  that cannot be written at the verb's apply leaves as a raw `OSError`,
  `internal-error` exit 1, not a refusal; the landing's integrity copy measures
  room first (`session.assert_room_for_check`, R-1677) and the probe's does not.
  An acceptance whose record cannot be written still lets the write through
  and probes again at the next open.
- `after_commit` runs after any landed `commit_guarded`, so a commit with
  nothing pending confirms an accepted version and records the pinned
  version's baseline as a first write.
- The record has no lock of its own: two processes accepting at once can lose
  one acceptance, which costs one more probe.
- The record is keyed by version, and a write intent open of ANOTHER file
  under an accepted version whose schema differs withdraws the live library's
  acceptance and its confirmation date (round two, driven with a second suite
  database; no shipped caller found that opens another file for a write, two
  read and not driven).
- Under the pin, doctor never reads the record, so an unreadable one is
  reported by nothing until the next update, and setup notes it as "already
  present" and leaves it (round two, a hand written file; no writer of the
  record was found to produce one).
- A refused entry whose `checks` is not a table loads as readable and breaks
  doctor's line with a report-defect (round two, a hand written record).
- A withdrawal whose record cannot be written leaves doctor reading ok while
  every write intent open refuses; one failed schema read on the live handle
  ("database is locked") withdraws an acceptance, and the next open accepts
  again unconfirmed (round two, injected).

**Measured cost.** Not driven through a shipped verb: the integrity failure is
the suite's torn index, the copy failures are injected, and no verb was found
that commits an empty session (`write/metadata_cli.py` was read, not driven).
A person told "a write confirmed it" over an empty commit is told something
false; nothing is written wrong.

**Closes when:** the integrity and canary refusals name an act (a restore
from a snapshot after a person looks, or an answer), the probe measures room
and wraps a failed copy or record write as a refusal, `after_commit` asks
whether the commit wrote a row, the record is written under a lock beside it
and keyed by the database as well as the version, doctor reads it under the
pin too, its entries are validated whole, and a read failure on the live
handle is retried before it withdraws. Ledger only.

---

## R-2132. The tree writes of route and rebuild open the database with no write intent, so neither the application pin nor U978's probe judges them

**Found:** at the round one review of #1110, U978, 2026-11-30.

**The mechanism.** `write/rebuild.py` and `write/routing_cli.py` (three sites)
open the live database with `rb_writer.open_db(cfg=cfg)`, leaving
`require_closed` at its default of False, so the two process refusal at the
open, the application pin and, since U978, the probe of a rekordbox update on
a copy are never asked. `commit_guarded` still refuses a running rekordbox at
the commit.

**Measured cost.** Driven by the round one review with the real `crate route
resort` on the suite's native fixture: under the pin it wrote four memberships
and recorded no baseline fingerprint; under an installed version off the pin
with no baseline it wrote the same rows; with a baseline recorded, a column
added and the version refused by the probe, a write intent open refused and
`route resort` still exited 0 and wrote the four memberships. The same on
origin/main before U978, with `app-version-pin-drift` in place of the probe's
refusal. A rekordbox update that migrated the schema reaches these writes
unjudged.

**Closes when:** every site in `src` that commits through `commit_guarded`
opens with `require_closed=True`, a guard in the suite walks the callers of
`commit_guarded` and refuses one that opened without write intent, and the
tree verbs' scenarios still pass. An issue: a guard on a path that writes is
absent (the board bar's d).

---

## R-2133. A continued sync pass measures energy again for every file its first tail scored, and the tail's own lines are kept by no record

**Found:** at attended sitting 109, 2026-11-30, reading sitting 108's pass for A224 (#1018).

**The mechanism.** `crate sync land` runs the tail of `tag folder`, `tag guess`, `analyze run`, `analyze restamp --scored-by` and `name apply` over the staging folder. When a pass stops after its tail (most often at the backup acknowledgment) and is continued with `crate sync land --pass-run`, the tail runs a second time. The second `analyze run` finds every file already marked analysed and scores none, so the restamp it queues with `--scored-by` that second job leaves out nothing and measures every file again. The first tail's run, which did score them, is not named. In `src/cratekit/cli/tail.py` the restamp step names only the run job the present tail drove (`chain.analyzed`). Separately, the tail's check lines go to the terminal only; the pass's tail record keeps no line per step, so a later sitting reads what a tail said only by inferring it from job payloads.

**Measured cost.** Time only. Sitting 108's pass on v0.19.0 was continued once: its second tail's restamp job carried `left_out` empty and measured all 23 files again in 32 seconds (about 1.4 seconds a file), 23 unchanged, nothing written. Sitting 109's pass, not continued, reported 3 of 3 left out. No tag changed and nothing false was said. Not driven on `main`; read there, the restamp step still names only its own tail's run.

**Closes when:** a continued tail leaves out every file an earlier tail of the same pass scored under the active calibration (the pass's tail record keeps the run job that scored each file, matched by the name the file has after `name apply`, or `--scored-by` takes every run job of the pass), with a test of a pass stopped after its tail and continued, which queues no restamp; and the tail record keeps one line per step. Ledger only: a time cost below the board bar.

---

## R-2134. A failed account question escapes the opener as a raw exception

**Found:** at the review of #1106, U976, 2026-11-30.

**The mechanism.** `account_binding.ask_account` asks the sessions endpoint
for a client whose login did not name the account. A transport failure of that
call is not translated, so it leaves `account.resolve` as itself, and the
refused open holds nothing, so each attempt logs in again.

**Measured cost.** Driven at the review with a fake whose question raised: a raw
`ConnectionError` and 2 logins for 2 attempts. tidalapi 0.8.11's login sets
`user` from the sessions answer, so the real client never asks; not driven
against it.

**Closes when:** the question's failure is translated as a failed login is,
with a test. Ledger only.

---

## R-2135. An adopted binding stays releasable over the state it adopted, for good

**Found:** at the review of #1106, U976, 2026-11-30.

**The mechanism.** A library bound over account state it already held records
that state as adopted, and `crate account rebind` may release such a binding
while the state is held: the way back from a first binding taken under the
wrong login, which round one of the review found blocking. Nothing ends that
allowance, so every library that existed before U976 can be rebound over its
pairs, at a terminal through an explicit gate that shows what is held, which
the brief's rule otherwise refuses. A root that is a directory but not the
library's volume (an empty mount point) is also read as present.

**Measured cost.** Not driven past the tests. A person who releases a correct
adopted binding and signs in as another account reads every pair as gone.

**Closes when:** Phillip decides how long the allowance lasts (asked on #1106),
or the binding confirms itself, for example once the adopted state has been
read whole under it. Ledger only.

---

## R-2136. Doctor answers an unreadable account record with the remedy report-defect

**Found:** at the review of #1106, U976, 2026-11-30.

**The mechanism.** `provider-account-record-unreadable` carries a step,
"repair or restore provider_account.json", and no remedy token. Doctor's
`account.binding` row falls back to `report-defect` and does not show the step.
No token fits: a snapshot restore leaves a record that survives rollback.

**Measured cost.** Not produced by the tool, whose writes are atomic; driven at
the review with a corrupt file written by hand. Doctor said "this is a defect;
report it".

**Closes when:** the row carries the refusal's step, or a remedy token for a
state file to repair. Ledger only.

---

## R-2137. U976 guards no test kills, and tests whose names claim more than they assert

**Found:** at the review of #1106, U976, 2026-11-30.

**The mechanism.** After round one's tests, these survive mutation, none on a
path that writes: doctor's provider compare, `ask_account`'s unreadable answer,
the seen note's provider, and the three string conditions of `_id`.
`test_every_login_in_the_product_is_followed_by_the_check` compares file names,
and `test_every_verb_that_opens_the_account_hands_its_library` that an argument
is present. `test_catalogue_lookups_under_the_app_are_not_checked` drives
`catalogue_client`, which never read the binding. The restore scenario asserts
the record's role and path; no restore is driven. Round two added: the re-raise
of a refusal that is not the binding's, in `acquire/cli.py::_acquire`, which no
test drives with such a refusal; and an unreadable record over held state
released by `assert_unheld`, which only a person at the rebind gate reaches.

**Measured cost.** None to a person; a later change can remove a guard with a
green suite.

**Closes when:** each has a test that fails without it. Ledger only.

---

## R-2138. An outbound or label import job under another account fails every item for good and says a resume cannot succeed

**Found:** at the review of #1106, U976, 2026-11-30.

**The mechanism.** A hearts sweep, an export or a label import job (`label.import`
and `sync.labels`, one worker) whose session signs in as an
account other than the library's is refused `provider-account-mismatch` per
item. The outbound handlers park only a rejected login, so each item fails, not
retryable, and the job ends FAILED. An open the binding refuses holds nothing,
so the sweep logs in once per item. A rejected session takes the same road
today, in code U976 did not write; U976 adds a common trigger for it. The
download handler parks on the binding (`account_binding.parks`).

**Measured cost.** Driven at the review: a hearts sweep made 2 logins for 2
items, an export 1 for 3; both ended FAILED, and `crate job resume` refused with
"resuming it cannot succeed" although it would succeed under the right login.
The queued work must be queued again.

Round two drove the label import: `crate label import`, then its resume under the
other login, failed the job, one login per item.

**Closes when:** the outbound and label handlers park on `account_binding.parks` as the
download handler does, a test drives a sweep under another account, then the
right account, and the resume lands it.

---

## R-2139. The rebind answer is not tied to the binding it was shown

**Found:** at the review of #1106, U976, 2026-11-30.

**The mechanism.** `crate account rebind` shows the record in its gate's
context and, on the continuing invocation, removes whatever record is there.
The answer binds the gate, not the account shown.

**Measured cost.** Driven at the review: the gate showed account 1, the record
was changed to account 2 between the answer and the continue, and the continued
run released account 2. It needs a write between the two acts on a library
whose rebind is allowed.

**Closes when:** the continue compares the record with the one shown and
refuses a change, with a test. Ledger only.

---

## R-2140. A rebind passes with account work still queued, which then runs on the next account

**Found:** at the review of #1106, U976, 2026-11-30.

**The mechanism.** `account_binding.held_state` reads the four documents the
brief names (pairs, marks, the outbound ledger, watermarks). A queued job
approved against the bound account, a favourites sweep or an export, is none of
them, so `crate account rebind` releases the library, and the queued job binds
the next login's account and runs on it.

**Measured cost.** Driven at the review: with a favourites sweep queued, the
rebind succeeded and the sweep bound account 2 and ran to done, writing on an
account nobody approved the work for.

**Closes when:** a rebind refuses while an open job that opens the account is
queued for the library, naming it, with a test.

---

## R-2141. The streamrip adapter cannot say its account, so it is refused on every library

**Found:** at the review of #1106, U976, 2026-11-30.

**The mechanism.** `streamrip.authenticate` holds its login to the library
with `account_binding.account_of(self._client)`, which reads `user.id`. A
client that does not carry one is a session that does not say whose it is, which
the brief says is never a match, so the alternative adapter is refused bound or
unbound. Whether the real streamrip client carries the account was not
measured: the package is not installed in the cloud.

**Measured cost.** Not driven against the real tool. With the branch's fake,
every download through streamrip refuses `provider-account-mismatch`, and
`test_the_alternative_adapter_is_checked_too` pins that. The documented
recovery adapter would be unusable when the vendored one is down.

**Closes when:** streamrip's login is read for its account (or asked once, as
`ask_account` does), measured against the real package, with a test.

---

## R-2142. crate sync all under another account logs in twice and still raises its favourites gate

**Found:** at the review of #1106, U976, 2026-11-30.

**The mechanism.** `sync all` reads the account twice in its plan, and a
refused open holds nothing, so each read logs in again. The plan honestly
carries `provider-account-mismatch` for both reads and still offers
`would_queue: favorites` at `sync.all.favorites.confirm`.

**Measured cost.** Driven at the review: exit 10 at the gate, 2 logins and 4
account calls. Nothing false is said; a person is asked a question over a sweep
that cannot run.

**Closes when:** a mismatch in the plan's reads ends the plan before the gate.
Ledger only.

---

## R-2143. The rebind's terminal rule is passed by a pseudo terminal with a session answer

**Found:** at the review of #1106, U976, 2026-11-30.

**The mechanism.** The rebind refuses without a controlling terminal through
the standing `session.has_controlling_terminal` probe. A gate answer recorded
as `session` (or `app`) with no terminal, then a continue under `script`,
satisfies it.

**Measured cost.** Driven on the real binary at the review: the library was
released with nobody present. It holds no account state by construction, since
a held library refuses first (an adopted binding aside).

**Closes when:** the probe, shared by every terminal rule, says a person rather
than a pseudo terminal, or the rebind gate refuses a non person actor. Ledger only.

---

## R-2144. On Linux a drive mounted one level in and left behind is named one level too deep

**Found:** at the second review of #1119, U982, 2026-11-30.

**The mechanism.** Linux's table reads `/media` at one level in and two. When
every slot on the way is there and holds no volume, `preflight.away_slot`
names the deepest, which is right for udisks (`/media/<user>/<drive>`) and
one level too deep for a drive an fstab line mounts at `/media/<drive>`,
named `/media/<drive>/Library`. With `/media/<user>` itself gone, the
shallowest absent slot is named, `/media/<user>`, where udisks would mount
`/media/<user>/<drive>`.

**Measured cost.** Driven by the review on real tmpfs mounts. The refusal is
right in every shape and nothing is made; only the named mount point is off,
in the message and the step. The macOS table, one level in, names the true
`/Volumes/<name>` in all 19 of its rows.

**Closes when:** the slot named is read off what the platform's mounter
makes, or the message names the path and the folder without guessing the
level. Ledger only.

---

## R-2145. A mount slot that is a symlink to a plain folder is read as a drive away

**Found:** at the review of #1119, U982, 2026-11-30.

**The mechanism.** `preflight.slot_holds_a_volume` reads a symlinked slot as
holding a volume only when its target is a mount point, as macOS's boot entry
is. A symlink made by hand under `/Volumes` to an ordinary folder, or to a
folder below another mount, holds none, so `mkdir_private` and the night pass
refuse a path through it as `library-volume-not-mounted`.

**Measured cost.** Driven by the review under a root owned stand in for the
mount folder: the mounted volume, the boot symlink, a symlink to another
mount's root and ordinary storage were all created into; the two symlink
cases were refused. No producer of such a symlink was driven: macOS makes no
such link, and a person would make it by hand. `identity_source` refuses the
same paths on `main` already.

**Closes when:** a slot that is a symlink is read through its target's own
slot rule, or a person reports one. Ledger only.

---

## R-2146. A staging folder or library root through a symlink loop makes the night pass an internal error

**Found:** at the second review of #1119, U982, 2026-11-30.

**The mechanism.** `preflight.mount_location_ancestors` resolves the path it
is asked about. On Python 3.12, `Path.resolve()` raises `RuntimeError` on a
symlink loop (3.13 resolves it), and `_drives_mounted` and `mkdir_private`'s
callers catch `OSError` only, so `crate sync night` answers `internal-error`,
"this is a defect; report it". `main` goes past it, to fail later.

**Measured cost.** Driven by the review through the CLI with the staging
folder configured through a loop made by hand with `ln -s`, outside the mount
folder and as the slot itself. Nothing loops and nothing is made; the person
is told it is a defect rather than that the path loops. No producer but a
hand made link.

**Closes when:** the resolve in `preflight` reads a loop as a path it cannot
answer (raising an `OSError` naming the path, or answering no slot), and the
night names it. Ledger only.

---

## R-2147. Doctor adds the attach the drive act to a night line that says nothing waits

**Found:** at the review of #1119, U982, 2026-11-30.

**The mechanism.** `_check_night_pass` appends the refused firing's act when
that firing was a drive away. A record kept whole over an owed pass, whose
pass has landed since, reads `settled` through `sync_night.settle`, and the
line then says nothing waits, with the act after it.

**Measured cost.** Driven by the review with a hand written waiting record, a
real refused firing after a real unmount, and the landing's proof stood in.
The act is still true for the next night (keep the Mac awake with the drive
attached at the night's hour), so nothing false is said; the line reads oddly.

**Closes when:** the act is worded as the next night's, or left off a settled
record. Ledger only, a wording.

---

## R-2148. A leftover mount slot is read through R-2096's exception, whose answer on a Mac's firmlinked mount folder is unmeasured

**Found:** at the review of #1119, U982, 2026-11-30.

**The mechanism.** `preflight.away_slot` refuses an absent slot always, and a
slot that is there but holds no volume only when the path's containing mount
is above every mount folder, the exception R-2096 drew for a volume mounted
at the mount folder itself (`session_ack._on_a_volume_in_the_mount_folders`).
On macOS `/Volumes` is a firmlink into the data volume, so
`os.path.ismount('/Volumes')` may answer True there; if it does, the
containing mount of every path under `/Volumes` is `/Volumes` itself and a
leftover `/Volumes/<name>` folder is never refused, by `mkdir_private` or by
the night pass, as it is never refused by R-2096's acknowledgment rule today.

**Measured cost.** On Linux with a tmpfs at the mount folder the review
drove it: a leftover slot was made into while `identity_source` answered
None for the same path. On a Mac it was not driven. macOS removes a slot when
a drive unmounts, which is the case the card measured (five nights, each an
absent slot), and an absent slot is refused there in every case.

**Closes when:** a sitting reads `os.path.ismount('/Volumes')` on the Mac; if
it is True, the exception asks a device or volume identity instead of the
containing mount, in `preflight` and in `session_ack` both.

---

## R-2149. A drive away that is not the library's carries no remedy token, only its step

**Found:** at the review of #1119, U982, 2026-11-30.

**The mechanism.** Round one found the library's remedy, `mount-library-volume`,
given to a folder on any drive. The fix gives it only to the night pass's
library root; `mkdir_private` and the staging folder carry no remedy token and
their act is the attach the drive step, which the human render prints as the
fix line. A machine reader of the envelope sees `remedy: null` there.

**Measured cost.** Nothing false is said. The human render prints the step twice, as the fix line and as the bullet under it, and the header reads `failed (LIBRARY_UNAVAILABLE)` for a folder on another drive, which the GUIDE row says. The menu bar app and any other
reader that branches on the token has no token to branch on for this cause.

**Closes when:** a remedy token for attaching a named drive is added and
rendered, or a reader asks for one. Ledger only.

---

## R-2150. Folders made by a raw recursive mkdir are not asked whether their drive is away

**Found:** at the review of #1119, U982, 2026-11-30.

**The mechanism.** U982 guards `config.mkdir_private` and the night pass. The
review counted 28 sites that make folders with a raw recursive `mkdir` or
`os.makedirs` and do not pass through `mkdir_private`, and 35 handlers that
catch only `OSError`. A path under the mount slot of a drive that is away,
reached through one of those sites, is answered by the operating system:
`EACCES` under a root owned `/Volumes`, read as `path-permission-denied` with
Full Disk Access advice, or, run as a user who may write the mount folder, a
folder made on the boot disk where the drive mounts.

**Measured cost.** The review ran 131 verbs bare with the library drive away,
base against head: no traceback, no internal error, none naming Full Disk
Access on the branch (seven on the base, each now the new cause).
`export collection` to an absent slot answers `path-permission-denied` in its
own words on both. Which of the 28 a person reaches with a drive away was not
driven one by one.

**Closes when:** every site that makes a folder outside `mkdir_private` either
goes through it or asks `config.refuse_unless_mounted` first, and a battery
test finds a recursive `mkdir` outside the two, as `tests/test_config.py`
finds a mode setting one today. It earns an issue under the board bar's (d):
the guard on a path that writes is absent there.

---

## R-2151. The mount folder exception is spelled twice, in preflight and in session_ack

**Found:** at the build of #1119, U982, 2026-11-30.

**The mechanism.** `preflight.away_slot` asks whether the path's containing
mount is at or inside a mount folder, the rule
`session_ack._on_a_volume_in_the_mount_folders` already asks for the
acknowledgment (R-2096). U982 kept `session_ack` out of its files, so the
rule has two spellings; a fix to one (the Mac's firmlink, another residual of
this unit) can miss the other.

**Measured cost.** None today: both answer alike on every layout the two
suites drive. A maintainer's cost.

**Closes when:** `session_ack` asks `preflight.away_slot`, or a shared
`preflight` predicate, and its own helper goes. Ledger only.

---

## R-2152. The finds that ask only whether a row is not a folder take a live kindless row as the playlist they want

**Found:** at the review of #1114, U979, round one, 2026-11-30.

**The mechanism.** `is_folder` now answers False on a row whose `Attribute` is
NULL, where it raised before, so a find that asks only "not a folder" takes a
live kindless row of the name it wants. Driven at round one on a disposable
database with such a row named as the batch under INBOX: `rb_writer.ensure_playlist`
returns it, `native._batch_playlist_row` returns it by name and by id,
`set_playlist._named_playlist_row` returns it as found, `native_plan.live_inbox_named`
and `native_plan._live_child` answer True, and `trees._live_playlists` lists it.
The same shape, not driven: `refill.py` 297 and 357, `set_playlist.py` 681 and
1100, `genre_favorites.py` 559, `export/set_cli.py` 395 and `tagging/second.py` 192;
and `write/tree_read.py` `read_tree`, lines 61 to 64, takes every child of a genre
folder as a sub with no kind asked at all, the reader behind `crate adopt move`.

**Measured cost.** None written, since U979's fix round two. Round two drove
`crate adopt move` over a library whose `Unsorted` sub was a live kindless row:
`trees._live_playlists` handed it to `rb_nodes.remove_memberships`, which soft
deleted a membership from it under a clean exit, where `main` stopped on the
TypeError. Both membership write seams, `add_memberships` and `remove_memberships`,
now refuse a kindless row by name before any read, and `move_playlist_node` and
`remove_playlist_node` refuse it as before, so a plan that took one stops at the
write with a named `whitelist-violation`. What is left is when the stop comes:
three of these are plan time checks, so a refusal that would belong before the
gate comes at the write. The reach is unmeasured: no producer of a live kindless
row was found among three driven, and rekordbox's own writes were not driven.

**Closes when:** each find asks `is_plain_playlist` where it wants a playlist,
or names a kindless row at plan time, each driven with a live kindless row.
Ledger only: both write seams refuse the row, so nothing is written, and the
reach is unmeasured.

---

## R-2153. Eleven spellings of a playlist row's kind in nine modules still read a NULL Attribute as an ordinary playlist

**Found:** at the build of #1114, U979, 2026-11-30, the count corrected at its review round one.

**The mechanism.** U979 gave a row's kind one reading, `rb_writer.playlist_kind`,
with `is_folder` and `is_plain_playlist` on it, so a row whose `Attribute` is
NULL is neither a folder nor a playlist, and moved the spellings that raised
(`rb_nodes` `is_folder` and `_plain_playlist`, `intake/native_plan.py`,
`intake/rotate.py`), the account mirror's own plain check and the mirror edit
rule's onto it. Eleven spellings in nine modules never raised, since each
falls back with `or 0` (or reads a raw column the same way), but that fallback
reads a NULL kind as 0, an ordinary playlist:

- `write/genre_favorites.py` 133, the genre's Favorites source, found by name.
- `write/playlist_pair.py` 94, `int(found[3] or 0)`.
- `favorites/placement.py` 76 and 414, the Favorites home's live playlists and its folder rank.
- `favorites/split.py` 423, `int(row[kind_at] or 0)`, after a write check.
- `sync/twins.py` 588 and 601, after a write check that passes the row as a live plain playlist.
- `sync/pair_discover.py` 190, `_attribute`, the pairing walk over the whole tree.
- `tagging/genre_set.py` 297, a named scope's kind.
- `intake/label_filing.py` 206 and `organize/rekordbox.py` 308, the kind said in words; the
  second is why one `organize` report lists a kindless top level row as a playlist under
  `yours` while the rotation leaves the same shape in INBOX as `no kind`, and a kindless
  top level row named WIP is listed as a playlist beside the fact that the library holds
  no WIP folder.

**Measured cost.** Not driven to a user facing cost. The five rows the live
library holds are soft deleted and nameless, so the finds by name never meet
them, and the whole table readers ask the removal marker first. A live row with
a NULL kind is the reach: at round one three producers were driven (the
binding's `create_playlist`, `create_playlist_folder` and `create_smart_playlist`
record 0, 1 and 4) and none produces it; rekordbox's own writes were not driven.

**Closes when:** each of the eleven reads `rb_writer.playlist_kind` or
`is_plain_playlist`, a NULL kind is named rather than taken as a playlist, and
each is driven with the row `tests/test_rb_writer_db.py` now seeds. Ledger only:
the reach is unmeasured, so it meets no part of the board bar.

---

## R-2154. A fork begun before U981 resumes as keep, whatever its drive was meant to be called

**Found:** at the build of #1117, U981, 2026-11-30.

**The mechanism.** A fork record written by U975 carries no `drive` block, so
`resumed_drive_name` reads it as `keep` and the drive's current name, never
asking, since a rename part way would move a mount the paths already written
name.

**Measured cost.** None known: no fork has run live (A245, #1108, is the
first). A person who wanted another name renames the drive after the fork
finishes and runs setup, which offers the prefix rule.

**Closes when:** A245 runs on U981's code. Ledger only.

---

## R-2155. A fork stopped after a rename by rekordbox opening or the database changing names no new mount, and the rerun at the old target is told to mount a mounted drive

**Found:** at the review of #1117, U981, round two, 2026-11-30.

**The mechanism.** After a rename the drive is mounted at a new path. A
failed transfer's refusal names it (the music half in its message, the
database half in its step, quoted for a shell). Two other stops do not:
`rekordbox-running`, a carried slug whose steps `_engine` replaces with the
reservation's remediation, and the database changed during the copy, whose
steps are the backup's. A rerun with the old `--target` then refuses as a
directory that does not exist, with the step to mount the drive.

**Measured cost.** Driven at review round two with `source`, each of five
stops: two name nothing. Each sentence is true alone; the person finds the
drive under its new name in Finder.

**Closes when:** every refusal after the rename carries the mount it was made
at. Ledger only.

---

## R-2156. A fork stopped between the drive's rename and its first record leaves a renamed empty drive, by any refusal of the checks made again after the rename

**Found:** at the build of #1117, U981, 2026-11-30, widened at review round one.

**The mechanism.** The rename is the fork's first write, before the fork
record, so every path the fork writes is under the final mount. Several refusals
can follow it before the record: the drive not found again by its identity, a name the
drive reads back other than as given (a FAT volume upper cases, for one,
which the name rule refuses beforehand), and every refusal of the checks made
again where the drive is mounted now (the target's gates, the restore plan,
which lists the snapshot on the remote, and the state). Each leaves the
drive renamed and empty, with no fork record, so a rerun is a new fork: it
asks again, and the name before the rename is no longer known to it.

**Measured cost.** Driven with injected seams: nothing is transferred and the
drive is empty. The cost is the lost "before" name in the report of the rerun.

**Closes when:** the live sitting (A245, #1108) shows the real `diskutil
rename` and remount never take these paths, or a pre rename note is written
to the drive. Ledger only.

---

## R-2157. The fork's refusals over the drive's name ride its one cause, with a refusal named in the detail, and no reserved cause of their own

**Found:** at the build of #1117, U981, 2026-11-30.

**The mechanism.** Every refusal U981 adds (`drive-name-unanswered`,
`drive-name-invalid`, `drive-rename-unsupported`, `drive-rename-failed`,
`drive-not-found-after-rename`, `drive-name-not-taken`, `drive-renamed-since`,
`drive-name-already-chosen`, `drive-name-conflict`, `drive-rename-refused`,
`drive-name-unreadable`) is U975's `fork-refused` cause, exit code
precondition, with the slug under `detail.refusal`, as U975 carries the backup
engine's slugs. The brief asked for a stable cause; a reserved cause per slug
would edit `core/cause.py` and the reserved cause ratchets, shared files two
cards building beside this one were changing, so the conservative call kept
to the fork's files.

**Measured cost.** None to a person: the message names the flag and the
remedy. A script that tells the refusals apart reads `detail.refusal` rather
than `reason`.

**Closes when:** a unit that touches the reserved causes gives these their
own, or the detail slug is accepted as the contract. Ledger only.

---

## R-2158. The fork's drive name, answer and lasting root show only in its JSON report, and text mode prints the verb's status alone

**Found:** at the review of #1117, U981, round one, 2026-11-30.

**The mechanism.** `crate fork` returns a `plan/1` envelope whose totals carry
`drive_answer`, `drive_name_before`, `drive_name_after`, `drive_rename`,
`drive_renamed`, `library_root` and `db_path`. Text mode renders a `plan/1`
envelope as `fork: ok` and the run id, so a person at the terminal who was
asked the question sees none of it unless they run `crate --output json fork`.
Rendering it is `cli/render.py`, a shared module, so the guide and the help
say where the report is read instead.

**Measured cost.** Driven at review: text mode printed two lines. The person
reads the drive's name in Finder, and the guide names the JSON form.

**Closes when:** a renderer for the fork's totals lands in `cli/render.py`.
Ledger only.

---

## R-2159. What diskutil answers for an unlabelled drive, a decomposed name and an exFAT name of 12 to 15 characters was not measured on a Mac

**Found:** at the review of #1117, U981, round one, 2026-11-30.

**The mechanism.** The fork reads a volume's name and filesystem with
`diskutil info -plist` and renames with `diskutil rename`, both behind seams
the suite drives. Three answers are taken from documentation, not measured: an
unlabelled drive is read as an empty name, so it can be named; a name read
back decomposed is the name typed composed (compared in NFC); and exFAT names
are held to 11 UTF-16 characters, `newfs_exfat(8)`'s limit, where Linux tools
take 15.

**Measured cost.** Not driven against a real volume. A wrong guess refuses
cleanly before the rename (a name kept from a drive that could take it) or
after it with `drive-name-not-taken`, which transfers nothing.

**Closes when:** the attended sitting A245 (#1108) runs the real rename.
Ledger only.

**Also left.** A drive whose name reads empty, or a fork begun before U981
resumed with a name that cannot be read, stores its lasting root as the
mount it was found at, suffixed or not, since there is no name to read the
suffix against (round two, driven with seams only).

---

## R-2160. The suite's Mac shaped volume identity reaches a test's own process and not a child it launches

**Found:** at the review of #1116, U980, 2026-11-30.

**The mechanism.** `tests/conftest.py` `_a_platform_with_no_adapter_answers_like_a_mac` replaces `preflight.default_identity_provider` with a monkeypatch, which lives in the test's own process. A test that saves a config recording the synthetic volume and drives `crate status` or `crate doctor` in a child process reads the null adapter there, so the child resolves `identity_unavailable` on Linux and reads the record at the root, where the Mac's real adapter resolves `foreign_volume` and withholds it. Such a test is green in the cloud and red on the Mac, the shape U980 was filed for.

**Measured cost.** None today. The review drove 19 test files that launch a child with a hook logging every mount state the child resolves; none of their children resolved one. A child launched with a rebuilt environment would escape the hook, which was not measured.

**Closes when:** the guard reaches a child, for instance through an environment variable the product's own adapter selection honours or a `sitecustomize` on the children's path, or a test that launches a child is held to injecting its own identity. Ledger only: maintainer facing.

---

## R-2161. The real rclone tests in the comparison suite ran under U980's platform fixture on no machine before it merged

**Found:** at the review of #1116, U980, 2026-11-30.

**The mechanism.** `tests/test_backup_comparison.py` gained an autouse fixture that makes the platform adapter answer a foreign identity on every platform. Its 24 tests that drive the real rclone error at setup in the cloud container, which has no rclone, so they have not run under the fixture anywhere.

**Measured cost.** Not driven. By reading, the backup reads the volume identity through `backup._not_the_recorded_volume`, which the suite's conftest disarms, so no change is expected; on the Mac the per file fixture replaces the real adapter, which already answered a foreign identity there.

**Closes when:** the next standing macOS battery reads the file green, which the record's OWED paragraph names. Ledger only: it closes at the Mac's standing battery.

---

## R-2162. A job blocked on the account binding never names the command that continues it

**Found:** at the review of R-2138, #1129, 2026-11-30.

**The mechanism.** The blocked envelope's only step is the binding's
`LOGIN_STEP`, sign in as the recorded account. The job id is in `detail`, and
neither it nor `crate job resume` is in the default output; `crate job show`
prints the job as blocked with no reason outside its JSON.

**Measured cost.** Driven at the review on the hearts sweep, the export and
both label keys: a person told only to sign in is not told to resume. The
download job's rendering was not driven. Not made by R-2138, which brought
three more job kinds to this rendering.

**Closes when:** a park on the binding names `crate job resume JOB_ID` after
the login step, as the provider gate's ceiling does. Ledger only.

---

## R-2163. A hearts sweep, an export or a label import under a rejected or missing session still fails each item

**Found:** at the build of R-2138, #1129, 2026-11-30.

**The mechanism.** R-2138 parks these jobs on the account binding's own
refusal (`account_binding.parking`). A session the provider rejects at the
open, or none stored, is refused `credential-missing` with run scope by
`modules/outbound/account.resolve` and `label/catalogue.resolve`, and the job
engine fails the item on it. On a rejected session each item tries the dead
login again, which `_acquire`'s own comment says can lock the account; with
no session stored each item fails with no login. Either way the job ends
FAILED. The download handler parks the rejected road (`_acquire`). The card
said that road "may share the change"; parking it changes what the outbound
refusals mean beyond the binding, so the build kept to the binding, the
conservative call.

**Measured cost.** Driven at the review on a two item hearts sweep. A
rejected login: 2 logins, both items failed, the job FAILED on `no-evidence`,
and `crate job resume` refused `job-not-retryable`, "resuming it cannot
succeed", spawning nothing. No session stored: both items failed
`credential-missing` with no login, the job FAILED.

**Closes when:** the outbound and label workers park on a run scoped
`credential-missing` from the account or catalogue open as `_acquire` parks an
adapter's rejected login, with a test driving a sweep on a rejected session,
then a renewed one. It earns an issue by the board bar (b), as R-2138 did: the
FAILED job says a resume cannot succeed, false once the session is renewed.

---

## R-2164. An export queued under another account plans no filing and lands unfiled once resumed

**Found:** at the review of R-2138, #1129, 2026-11-30.

**The mechanism.** `export.cli.planned_filing` swallows any refusal of the
account read, so `crate export playlist` queued under a session signed in as
another account freezes an empty `filing` and says nothing. Since R-2138 the
job parks rather than failing, and its resume under the bound account lands
the playlist with no filing.

**Measured cost.** Driven at the review: queued under account 222 on a library
bound to 111, parked, resumed under 111, the export landed with `unfiled: ["the
gate that queued this export planned no filing"]` and the
`export-playlist-unfiled` warning; the same export queued under 111 filed into
Exports. Three sign ins before the block, two at the queue and one at the
drive. Nothing is lost and the warning is true; the playlist waits at the
account root until the next `crate organize`.

**Closes when:** the queueing verb refuses or warns on a binding refusal of
the filing read, rather than freezing an empty filing. Ledger only.

---

## R-2165. The label worker makes its review store under an absent library root before the catalogue open parks

**Found:** at the review of R-2138, #1129, 2026-11-30.

**The mechanism.** `label.cli.handle` opens `review.open_store(cfg)` before
`catalogue.resolve`, so with the library root away the store is created
under the absent root and only then does the binding refuse
`library-volume-unmounted` and park the job.

**Measured cost.** Driven at the review: `sync labels --job` with the root
renamed away parked correctly, exit 22, after making the review queue
database under the absent root, a state file where the volume should mount.
The base was not driven; the order predates R-2138.

**Closes when:** the worker asks the library's presence, or opens the
catalogue, before it opens the review store. Ledger only.

---

## R-2166. Edges of crate master's refusals the U983 review found and left

**Found:** at the review of #1122, U983, 2026-11-30.

**The mechanism.** In `modules/tools/mastering.py`: the zero exit, no output
refusal (`_wrote_or_refuse`) does not name the ffmpeg version, though it is an
encode failure too; `encoder_version` runs outside the injected runner, so a
stand in runner's failed stage still reads the real binary's version, and its
timeout, its exception scope and its parse guards kill no test; the
16 bit dither method is asserted by name only (`rectangular` passes); a
source format other than `s16` and `s32` (`flt`, `u8`, `s64`) takes the
24 bit branch, correct when driven for `f32` and `u8` but untested.

**Measured cost.** None observed: each was driven by hand and behaves; the
cost is a later change passing the suite unseen.

**Closes when:** a later card in mastering pins them, or never. Ledger only.

---

## R-2167. The option ffmpeg 9 refused in crate master's encode was never measured, so U983's fix is argued, not proven

**Found:** at the build of #1122, U983, 2026-11-30.

**The mechanism.** On ffmpeg 9.0.2 the normalize and encode stage of
`modules/tools/mastering.py` failed with `Task finished with error code: -22
(Invalid argument)`. The cloud container has ffmpeg 6.1.1 only, and fetching
and running an ffmpeg 9 build there was refused by the session's permission
policy. U983 moved the rate and format conversion from the CLI's `-ar` and
`-sample_fmt` into the filter chain (an `aresample` naming rate, format and
dither, pinned by `aformat`), which removes the stage's dependence on how the
CLI fits those options onto a filter graph. On 6.1.1 the change writes a byte
identical FLAC for 33 source shapes at both depths. Other candidates are kept:
the `aresample` swr options themselves, loudnorm's measured arguments with
`linear=true`, `-compression_level 8`, and the FLAC muxer.

**Measured cost.** Not driven on ffmpeg 9. If the standing macOS battery on
ffmpeg 9 still errors in the mastering tests of `tests/modules/test_tools.py`,
`crate master` refuses every recording while #1122 reads closed. The refusal
now names the ffmpeg version and keeps the line naming the cause ahead of the
stderr tail, so that run's message says which option.

**Closes when:** the standing macOS battery on ffmpeg 9 reads the mastering
tests green, including `test_a_real_master_keeps_the_source_rate_and_depth`;
or, if it does not, a card fixes the option its refusal names. Ledger only:
the standing battery reads it with no card.

---

## R-2168. The streamrip adapter does not drive the streamrip 2 client, so it fails before any login

**Found:** at the build of #1131, R-2141, 2026-11-30.

**The mechanism.** `streamrip._StreamripSource.authenticate` resolves a
`Client` or `client` attribute on the `streamrip` module and calls it with
`config_path=`, then calls `login()` synchronously. Neither streamrip 2.1.0
nor 1.9.7, read from their wheels and never installed, exposes that entry
point. In 2.1.0 the clients are `streamrip.client.TidalClient` and siblings,
built from a `streamrip.Config`, and `login` is a coroutine; the module
attribute `client` is the subpackage, bound because `media/track.py` imports
it, so calling it raises. A client built some other way would hand back an
unawaited coroutine, leaving `logged_in` false, and R-2141's account read
refuses it as a session that does not say whose it is.

A working driver still has no account id to hand the client: the session file
Cratekit materialises for this adapter holds `access_token`, `expiry_time`,
`is_pkce`, `refresh_token` and `token_type`, and no `user_id`, so 2.1.0's
login would refuse it on the sessions path (`User id mismatch`) and leave it
empty on the refresh path.

**Measured cost.** Driven at the review of #1131 with a stand in module bound
to 2.1.0's top level names: every run through the streamrip adapter, bound or
unbound, ends `auth-failed` with `reauthenticate-provider` and the detail
`'module' object is not callable`, on `main` before and after #1131. The
recovery adapter AE9 names is unusable, and the remedy it names is false,
since signing in again cannot fix it. R-2141 earned #1131 for the same cost.

**Closes when:** the adapter builds the provider client from a
`streamrip.Config`, drives its coroutines, and supplies a `user_id` the
provider confirmed (never the binding record, which would make the check
circular), proven against the package's own classes with a stand in for the
network.

---

## R-2169. A streamrip client with no logged_in attribute at all is untested by the account read

**Found:** at the review of #1131, R-2141, 2026-11-30.

**The mechanism.** `account_binding.streamrip_account_of` reads the account
only when `logged_in is True`. A mutation that reads a missing `logged_in` as
logged in (`getattr(client, "logged_in", True)`) kills no test, since no stand
in carries `config.user_id` without the attribute.

**Measured cost.** None reachable: both streamrip releases read, 2.1.0 and
1.9.7, declare `logged_in` on their base client.

**Closes when:** a test hands a client with `config.user_id` and no
`logged_in` and sees it refused. Ledger only.

---

## R-2170. On streamrip's refresh path the account it carries is the configured one, never the provider's answer

**Found:** at the build of #1131, R-2141, 2026-11-30.

**The mechanism.** streamrip 2.1.0's `TidalClient.login` checks the sessions
answer's `userId` against the configured `user_id` only when the stored token
has more than a day to run. Within a day of expiry it refreshes the token
instead and leaves `config.user_id` as configured, so the account
`account_binding.streamrip_account_of` reads is one the provider never
confirmed. A configured id that disagrees with the token's account passes a
library bound to the configured id, and binds an unbound library to it.

**Measured cost.** Driven at the review of #1131 on a transcription of
2.1.0's login: configured 111, a token of account 222, one hour to expiry,
`authenticate` passed on a library bound to 111 and bound an unbound library
to 111; with six days to expiry both were refused. Not reachable today: the
one candidate producer, the session file Cratekit materialises, names no
`user_id` at all, and the adapter cannot drive streamrip 2 (its own residual).
No test pins the refresh path either way.

**Closes when:** the adapter that drives streamrip 2 asks the provider once on
the refresh path, as `ask_account` does for the vendored session, or refuses
a login that took it. Ledger only while unreachable.

---

## R-2171. The adopted binding's way back refuses over the download its own mismatch parked

**Found:** at the review of #1130, R-2140, 2026-11-30.

**The mechanism.** Over an adopted binding taken under the wrong login, a
download (and since R-2138, a hearts sweep, an export or a label import) parks
on `provider-account-mismatch`, whose step sends the person to
`crate account rebind`. The rebind now refuses over that blocked
`acquire.download` job as open account work, and its first step, resume, parks
again on the same mismatch. The person must cancel the download, and the rebind
then retires it for good, so those downloads are queued again by hand.

**Measured cost.** Driven at review round one with the real mismatch cause set
on a blocked download by hand: the rebind exited 30 naming the job. The
download handler parking it, and the resume parking again, were read, not
driven. The step in `account_binding`'s mismatch message does not say a parked
download must be cancelled first.

**Closes when:** the rebind over an adopted binding treats work parked on the
binding's own mismatch as the way back's to release (or the mismatch's step
names the cancel), decided as product behaviour, with a test.

---

## R-2172. Three rebind work guards kill no test, the read after retiring, the retire's order and the causeless arm

**Found:** at the review of #1130, R-2140, 2026-11-30.

**The mechanism.** In `cli/verbs/account.py`, dropping the second
`_refuse_open_work` after `_retire`, moving the retire after the unbind, and
requiring a cause in `resumable` (a closed job with no cause) each leave the
suite green. The first is a race guard for a job resumed while the answer runs;
the second matters only when the unbind refuses; the third covers a FAILED job
with no cause, which `jobs.retry` re-arms and `jobs.cancel` never makes.

**Measured cost.** The three mutations were run at review round two against
the rebind's test files, 103 passed each; the table under `docs/mutation/`
measures the first with a composite. No producer of a causeless closed job, or
of a resume racing the answer, was driven.

**Closes when:** each has a test that fails without it.

---

## R-2173. The rebind's work check lives in the verb, and a retired job carries the session mismatch reason

**Found:** at the build of #1130, R-2140, 2026-11-30.

**The mechanism.** Two conservative calls the build made. The brief put the
open work check in `account_binding.assert_unheld`; feature packages are at
`tests/test_import_rules.py`'s core names ceiling, which `jobs.read_jobs` and
`jobs.queue_path` would pass, so the check is in `cli/verbs/account.py`, and
`account_binding.unbind` called alone does not read the queue (its one caller is
the verb, which reruns whole on its answer). A retired job's cause reuses
`provider-account-mismatch` rather than a new reason in `core/cause.py`, which
sibling cards were editing; `docs/GUIDE.md` and `CONCEPTS.md` define that
reason as the session signed in as another account, whose remedy does not apply
to a retired job (the cause carries its own step). `OFF_ACCOUNT_JOBS` was
classified by each worker module's imports, so `acquire.bandcamp-fetch`,
`label.judge` and `tag.folder` count as account work without a drive showing
they open the account.

**Measured cost.** None to a person beyond a refusal that may name a job not
strictly account work, which the refusal names so it can be cancelled.

**Closes when:** the ceiling is raised by the coordinator's call and the check
moves into `assert_unheld`, a reason of its own is declared for a retired job,
and each worker's account use is measured.

---

## R-2174. The rebind finds a library's account work by its volume id, not by the binding's state path

**Found:** at the review of #1130, R-2140, 2026-11-30.

**The mechanism.** `cli/verbs/account.py` `_account_work` keeps a job when its
`library_id` equals `cfg.library.volume_id`, as `cli/sync_land.py` filters
backups. The binding record is found by the library's state path. A job frozen
under an earlier `volume_id` of the same library is neither refused over nor
retired by the rebind, and would run on the next account.

**Measured cost.** Driven at review: the same configuration with
`library.volume_id` replaced read no work while the record path was the same.
No producer of a `volume_id` change with account work queued was driven, so
reachability is unmeasured.

**Closes when:** the rebind and the job record agree on one identity of the
library, or a job under another volume id of the same library is counted, with
a test.

---

## R-2175. A download retired by a rebind may stop a continued sync land pass over the same list

**Found:** at the review of #1130, R-2140, 2026-11-30.

**The mechanism.** `sync_land._download_job` passes over a cancelled job but
returns a failed one. A retired failed download keeps retryable item causes
under a job cause that is not retryable, so `read_download` does not read it as
settled and a continued pass may stop on it. The way out is a fresh
`crate acquire download LIST`, which queues a newer job.

**Measured cost.** Read at review round two, not driven: no pass was run over
a retired download, so reachability and the exact stop are unmeasured.

**Closes when:** a continued pass reads a download retired by a rebind as
closed and queues the list again, or says so, with a test.

---

## R-2176. A rebind retires closed account work before its unbind, which may then refuse with the binding kept

**Found:** at the review of #1130, R-2140, 2026-11-30.

**The mechanism.** Once the gate is answered, `crate account rebind` retires
each cancelled or retryably failed account job of the library, reads the open
work again, and only then calls `account_binding.unbind`. An unbind that then
refuses (the record's lock held, the library gone) leaves the binding in place
and the jobs closed for good, so work that could have been resumed under the
same account must be queued again.

**Measured cost.** Driven at review round two with the record lock made to
refuse: the answer exited 30 and the record still named the account, the job
already retired. Real lock contention was not driven. The order is the fail
closed choice: a retire after the unbind that failed would leave a re-armable
job under no binding.

**Closes when:** a retire and the record's removal are undone or done
together, or the person is told which jobs to queue again, with a test.

---

## R-2177. A mirror plan with the library's drive away now refuses where its caller promises a not frozen note

**Found:** at the review of #1133, R-2150, 2026-12-01.

**The mechanism.** `mirror_frozen.freeze` makes its folder through `config.mkdir_mounted`, which refuses with `library-volume-not-mounted` when the drive is away. `account_mirror._record` catches only `OSError` around it and promises that neither failure refuses the plan. With fresh links the ledger's `mkdir_private` refuses first and is caught, as on the base. With nothing fresh and the plans folder absent, the refusal now leaves the plan.

**Measured cost.** Driven through `add_steps` with the test harness and a leftover slot: the base answers "frozen on run", the branch refuses the plan. No sync verb was driven to `_record` with the drive away, so whether a person meets it is unmeasured. The refusal it gives is true.

**Closes when:** `_record` catches the drive refusal as it catches `OSError`, or its promise is reworded and a test pins the choice. Ledger only.

---

## R-2178. A fetch whose staging folder's drive leaves mid run is told as a track unavailable

**Found:** at the review of #1133, R-2150, 2026-12-01.

**The mechanism.** `acquire.vendored` makes the fetch destination through `config.mkdir_mounted` before the downloader, and `acquire_one` turns the refusal into a per track `unavailable-transient`, `retry-later`. A slot whose name holds `404` reads as `unavailable-permanent`, since the classifier reads the path in the message.

**Measured cost.** Driven at `acquire_one`. The CLI makes the staging folder first through `mkdir_private`, which refuses the whole verb, so this is reached only if the drive leaves between the two. The classifier reading a path for a status code was not driven at the CLI.

**Closes when:** `acquire_one` lets `library-volume-not-mounted` through as the run's refusal, and the classifier never reads the path. Ledger only.

---

## R-2179. On Linux a folder under an ordinary folder in the media mount folder is refused as a drive that is away

**Found:** at the review of #1133, R-2150, 2026-12-01.

**The mechanism.** U982's absent slot rule, which `config.mkdir_mounted` now asks for every destination, reads Linux's two rows (`/media` at depths one and two). A new destination under an ordinary folder `nas` in the media mount folder, whose deeper slot is absent, refuses with `library-volume-not-mounted`. `export collection` asks even when its folder is already there, where the two helpers skip the question, so an existing `nas/exports` refuses too, exit 22 where the base wrote the file.

**Measured cost.** Driven through the real dispatcher with the two rows pointed at a temporary folder: `skills install` into `nas/agent/skills` exits 22 on the branch and 0 on the base. The real `/media` was not driven. macOS has one depth and does not meet it, and Cratekit's user is on macOS.

**Closes when:** a slot at depth two is asked only when depth one holds a volume or is absent, and the export skips the question for a folder that is there as the helpers do (or the helpers ask as the export does, a leftover slot on a Mac being the case for asking), each pinned by a test over the two row table. Ledger only.

---

## R-2180. A destination through a symlink loop is now an internal error where it was a permission refusal

**Found:** at the review of #1133, R-2150, 2026-12-01.

**The mechanism.** `preflight.away_slot` resolves the path, and Python raises `RuntimeError` on a symlink loop. Every site moved onto `config.mkdir_mounted` now asks it first, so U982's residual over state folders widens to destinations.

**Measured cost.** Driven with the real binary: `skills install` into a folder that links to itself exits 1, "internal-error ... this is a defect; report it", where the base exits 30 `path-permission-denied`. The loop was hand made; whether a real library holds one is unmeasured.

**Closes when:** `away_slot` reads a loop as a path it cannot judge and lets the mkdir answer, with a test. Ledger only.

---

## R-2181. The recursive mkdir lint knows two spellings and exempts any function by its name

**Found:** at the review of #1133, R-2150, 2026-12-01.

**The mechanism.** The battery test in `tests/test_config.py` finds `.mkdir(parents=...)` and `makedirs` by name. It does not see a positional `mkdir(0o755, True)`, a keyword splat, an aliased or `getattr` `makedirs`, a hand made loop of single level mkdirs, `os.renames`, `shutil.copytree`, `extractall` or a `mkdir -p` subprocess. It exempts any function named `mkdir_mounted` or `mkdir_private` in any module.

**Measured cost.** Thirteen probes came back unseen. One spelling was live, the hand made loop of `export collection`, which this unit guards and tests. The three `copytree` sites (rehearsal, snapshot, restore) were read, not driven.

**Closes when:** the lint finds the loop and `copytree` shapes, or each such site is listed with the guard that answers for it, and the exemption is confined to `core/config.py`. Ledger only.

---

## R-2182. Four choices at the moved mkdir sites kill nothing in their own test files

**Found:** at the review of #1133, R-2150, 2026-12-01.

**The mechanism.** `exist_ok=False` at `intake/fetch.py` and `intake/rehearsal.py`, the vendored fetch's `mkdir_mounted` over `refuse_unless_mounted`, and the umask mode (over owner only) at the skills target and the mastering archive are each unpinned. Every converted site also refuses as "the folder", and the one step speaks of the night pass inside any verb.

**Measured cost.** Each was reverted alone and its own test file stayed green (41, 27, 159, 301 and 245 passed). No user cost was driven. In `master`, the archive copy beside the source is made before the output's drive is asked.

**Closes when:** each choice has a test that fails without it, the sites name their folder, and the step is worded for the verb that refused. Ledger only.

---

## R-2183. The export asks whether its drive is away at the check only, and its write and the guard's place are unpinned

**Found:** at the review of #1133, R-2150, 2026-12-01.

**The mechanism.** `export collection` asks `config.refuse_unless_mounted` in `_refuse_destination`, before the database is copied. `_make_folders` and `_write_new` ask nothing, so a drive that leaves inside the read window has the export and its folders made under the absent slot. Moved below `_refuse_unwritable_folder`, the guard kills nothing in its test file, since the test's mount folder is writable, and a root owned mount folder then answers `path-permission-denied` again. `_refuse_destination`'s docstring does not name the drive refusal.

**Measured cost.** Simulated by unmounting inside `_read`: exit 0, the export made under the absent slot. The eject inside the read window was not driven on a real drive. The reorder was a mutation and has no user cost today.

**Closes when:** `_make_folders` asks too, and a test with the mount folder unwritable pins the guard ahead of the folder check. Ledger only.

---

## R-2184. A lost volume over a mirror a backup before the markers made refuses as another library's, with the wrong remedy

**Found:** at the review of #1123, U984, 2026-11-30.

**The mechanism.** `backup_owner._files_fact` reads the files fact from the state folder under the library root. On a root that is an emptied mount point that folder is gone, so a mirror written by a backup made before U977 (files, no marker) is read as one the record does not name, and `_plan_files` refuses `backup-destination-foreign` ("set backup.dest to an empty folder") before the walk that would refuse `library-root-unproven` ("mount the volume"). Mounted, the same mirror is claimed with no step.

**Measured cost.** Driven by the reviewer with a real first backup from the build before U977: the plan, the run and the verb refuse `backup-destination-foreign`, exit 30, sending and archiving nothing. A person with a lost volume is told to point `backup.dest` at an empty folder, not to mount the volume. Nothing is lost. A Mac that reads its volume identity refuses `library-root-foreign` first, so the input reaches this check where the identity is not read; a stray state file at the mount point was written by hand, and none of three candidate drivers produced it. Moving the root proof ahead of the ownership refusal returns the input to `library-root-unproven` and fails 1 of 166 tests, the new order test.

**Closes when:** the order, or the remedy text for an unreadable record on a root that proves nothing, is decided and pinned. Ledger only: the cost is the wrong sentence on a refusal that sends nothing.

---

## R-2185. The test of a completed backup on record with an empty root passes only because its own first backup marks the destinations

**Found:** at the review of #1123, U984, 2026-11-30.

**The mechanism.** `test_an_empty_root_with_a_completed_backup_on_record_refuses_and_moves_nothing` asserts `library-root-unproven`, and it passes because the first backup it makes also marks both destinations. A completed backup from before the markers, whose mirror is unmarked, gets `backup-destination-foreign` instead (the residual filed beside this one).

**Measured cost.** None directly: the case costing a person something has no pin of its own. The new test of U984 is the only test that holds the order of the ownership check ahead of the root proof, and none of U977's 35 tests does.

**Closes when:** the unmarked completed backup case is pinned with whichever order the other residual decides. Ledger only, a test that overclaims.

---

## R-2186. A files portion refused as an unproven root ran two destination listings and its outcome names none

**Found:** at the review of #1123, U984, 2026-11-30.

**The mechanism.** `_plan_files` lists the mirror and the archive root through `reading` before the root is proved, but a refusal by `_unproven` returns a plan with `destinations=()` and `read=()`, so the outcome carries `commands=()`. The comment at the listing says the outcome names every command rclone ran.

**Measured cost.** Driven with a counting runner: `list-destination` ran twice and the outcome of a `library-root-unproven` refusal reports no command. A job's outcome omits two read only listings; nothing is sent or changed.

**Closes when:** the refusal carries what was read, or the comment is narrowed. Ledger only.

---

## R-2187. route pending opens with write intent before it knows it has anything to place

**Found:** at the review of #1124, R-2132, 2026-12-01.

**The mechanism.** `route_pending` in `write/routing_cli.py` opens the
database once, with `require_closed=True`, ahead of its loop over sessions.
Since R-2132 that open asks the two process refusal, the application pin and
U978's probe, so a pass that only closes a settled run, or whose intents
reach no row yet, is refused while rekordbox runs (exit 21) or off the pin
with no baseline (exit 23), where before it ran and placed nothing. With no
session outstanding, or no native tree, it still opens nothing.

**Measured cost.** Driven by the review on the resort fixture, with the
states made by `routing_pass.record_intents` and an unknown session id, not
by a landing verb, so whether the live library reaches them is unmeasured.
Nothing is lost: the refusal says why and the pass runs again once
rekordbox is closed.

**Closes when:** `route_pending` opens with write intent only once a session
has an outstanding intent whose location reaches a row, reading the rest
first, with a test for each of the three states. Ledger only.

---

## R-2188. The write intent guard passes caller shapes src does not hold today, and checks its declared ends by name only

**Found:** at the review of #1124, R-2132, 2026-12-01.

**The mechanism.** `tests/_write_intent.py` traces each `commit_guarded`
handle back to its `open_db` from the source. The review planted 29 caller
shapes and found 17 where a read handle reaches the commit and the guard
stays green, among them a parameter also bound locally, an explicit
`__init__` built positionally, a commit through a local alias or a lazy
accessor, a caller held in a table, a flag reassigned before the open or
passed through double star options, and a dataclass field reassigned in a
method. Beside them: `_callers` reports an unfollowed end only when it finds
no caller at all, so `favorites.backfill:apply`, run as `engine.apply` by
`favorites.spine`, is followed to one caller in `land_native` and its spine
path is dropped without saying so; an open with `require_closed=True` and
`check_app_version=False` counts as write intent though it skips the pin and
the probe; `DECLARED_UNFOLLOWED` is keyed by where the trace stopped and
the commit, so a declared site changed to open to read keeps the guard
green; `test_every_commit_in_src_is_traced` compares the resolver's list of
commits with itself; a correct early return opener (`if write: return
open_db(..., require_closed=True)`) is blamed, the safe direction; and the
src assertions take about 8.6 seconds alone, under the ten second bar.

**Measured cost.** None today. The review's audit of the 28 commit calls in
`src` found none of the 17 shapes, no `check_app_version=False` beside
`require_closed=True`, and a runtime recorder over the full suite saw 1701
commits, every one on a handle opened with write intent. A later change in
one of these shapes would pass the static guard unjudged; the behaviour
tests in `tests/test_tree_write_intent.py` hold only the three tree writes.

**Closes when:** the guard is backed by a runtime check (every handle
`commit_guarded` takes was opened with write intent and the version check,
asserted in `rb_writer` itself or by a suite wide fixture), or the trace
says an end for every shape it cannot follow, reads `check_app_version`
beside `require_closed`, and checks each declared end's open at its site.
Ledger only.

---

## R-2189. rebuild does not declare rekordbox.pins though its write now enforces the application pin

**Found:** at the review of #1124, R-2132, 2026-12-01.

**The mechanism.** Since R-2132, `rebuild`'s write opens with write intent
and so checks the pinned rekordbox version, but `verbs_requiring("rekordbox.pins")`
omits `rebuild` in both profiles.

**Measured cost.** None found. The one consumer read, the missing binary row
in `doctor_keys.py`, names no verbs in its failing pins row, and the route
verbs already make the check required, so no line of doctor's output
changes. Not driven to any other output.

**Closes when:** `rebuild` declares `rekordbox.pins`, or a reading of every
consumer of the declaration shows none would change. Ledger only.

---

## R-2190. A resumed job's total failure refusal reads only its own run, while its recorded verdict reads every run

**Found:** at the review of R-2163, #1140, 2026-12-01.

**The mechanism.** Since R-2163 `jobs_drive.drive` records a resumed job's
verdict over the failed rows an earlier run left as well as its own. The
total failure refusal beside it (`evidence_or_raise`) still reads this run's
attempts, successes and retryability alone, and the cause's `failed` count is
this run's while `retryable_failed` and `permanent_failed` are every run's.

**Measured cost.** Driven at the review through `acquire download` on the
resume path with the fake adapter: an earlier track's 429 that never cleared,
a 403 block, then two tracks broken. The refusal printed `no-evidence`, not
retryable, "the failed items cannot succeed on resume", exit 1, while the job
record said `unavailable-transient`, retryable, `crate job resume`, and that
resume works. The refusal and exit are base's for the same input, where the
record was wrong too. A message can read "failed 0; the failures keep the job
from succeeding". A run that landed a track before the park is told "all 2
items failed, so there is no evidence of success" on base and branch alike.

**Closes when:** the refusal and the cause's counts read the same runs as the
recorded verdict, with an engine test of a resume over earlier failures. It
earns an issue by the board bar (b): the product says a resume cannot succeed
when the job's own record says it can.

---

## R-2191. A hearts sweep or an export whose session is rejected part way through is told resuming cannot succeed

**Found:** at the review of R-2163, #1140, 2026-12-01.

**The mechanism.** A write rejected after the open fails its item through
`account.provider_failure` with an item scoped, non retryable
`credential-missing`, and drops the session; the next item's open parks
(R-2163). Once the session is renewed, the resume runs the rest and, since
R-2163, ends FAILED counting the items an earlier run failed. The verdict reads
the failed item's cause as permanent, so the job says resuming it cannot
succeed and `crate job resume` refuses `job-not-retryable`, although on the
renewed session the failed item would now succeed.

**Measured cost.** Driven at the review over the outbound adapter's fake
client: a three heart sweep left one heart unwritten, an export of 150 left
100 tracks off the playlist. Before R-2163 the same input ended FAILED with
the same refusal, so the wording is base's; R-2163 stopped the resume
reporting success over it. Whether the live provider's login rejects after
a write's `Expired token` (R-888) is unmeasured.

**Closes when:** the item a session rejection fails is released for the
resume, or its cause is retryable once the session is renewed, with a test
driving the sweep and the export to every item done. It earns an issue by the
board bar (b) and (c): the product says resuming cannot succeed, and the
person must queue the whole sweep or export again.

---

## R-2192. A hearts sweep, an export or a label import whose app credentials are rejected, or whose provider is down at the open, still fails each item

**Found:** at the review of R-2163, #1140, 2026-12-01.

**The mechanism.** R-2163 parks these jobs on a run scoped
`credential-missing` raised at the account or catalogue open. Two run scoped
refusals reach the item boundary outside that open and still fail the item:
Cratekit's own app credentials rejected on a catalogue lookup after the open
(`credential-missing`, run scope), and the provider unreachable at the open
(`unavailable-transient`, run scope, out of R-2163's scope by its plan).

**Measured cost.** Driven at the review on a three item hearts sweep. App
credentials answered 401: every item failed, 12 app requests, the job FAILED
on `no-evidence`, and `crate job resume` refused `job-not-retryable`, saying
resuming cannot succeed. The login answered 503: 3 logins for 3 items, every
item failed, FAILED, and the resume refused with the provider back. Base
drives both identically.

**Closes when:** a run scoped refusal from the app credential lookup and from
an outage at the open parks these jobs as R-2163's session refusal does, with
a test driving each, then the fixed state. It earns an issue by the board bar
(b), as R-2163 did: the product says resuming cannot succeed when it can.

---

## R-2193. The job engine's verdict over an earlier run's failures has four guards no test kills

**Found:** at the review of R-2163, #1140, 2026-12-01.

**The mechanism.** R-2163's fix folds the failed rows an earlier run left
into `jobs_drive.drive`'s verdict. Its one test is a hearts sweep on the
single item path; `tests/test_jobs.py` holds nothing on earlier rows, a killed
driver, a resume of declines only, or a batch.

**Measured cost.** None today: the review drove a batched export, a generic
batch, a killed driver and a download, and none resumed to success. Reverted
alone over 79 job engine test files, four guards killed nothing: the verdict
built without the earlier causes, `inner` without the earlier fallback, the
filter of an earlier row with no cause, and `and result.failed` on the raise
(equivalent). Under the first, driven, an earlier failure for good reads as
retryable and a resume re-arms a track the adapter refused for good.

**Closes when:** engine tests pin what the verdict says over earlier rows,
retryable or not, batched and killed. Ledger only.

---

## R-2194. R-2163's item scoped rejection test passes on the base and reaches no line the change made

**Found:** at the review of R-2163, #1140, 2026-12-01.

**The mechanism.** `test_a_rejection_on_one_item_fails_only_that_item` raises
its refusal from the stubbed heart worker, outside `parking()`, and leaves the
session usable, which `account.provider_failure` never does. The mid run test
R-2163's fix round added drives the real road.

**Measured cost.** None to a person. It passes on the base and was killed by
none of the review's 12 mutation rows.

**Closes when:** the test raises through `parking()` or is folded into the mid
run test. Ledger only.

---

## R-2195. An outbound or label import job parks on an unreadable keychain, and no test kills its removal

**Found:** at the review of R-2163, #1140, 2026-12-01.

**The mechanism.** `account.resolve` and `catalogue.resolve` turn an
`AdapterBroken` (an unreadable keychain) into a run scoped
`credential-missing`, which R-2163's `parking()` parks. No test drives that
road.

**Measured cost.** None today: driven by hand at the review, the job blocked
with 0 logins and the `repair-credential-store` remedy, and finished once the
keychain read again. Removing the translation killed none of 74 files.

**Closes when:** a test drives a job over an unreadable keychain to blocked,
then done. Ledger only.

---

## R-2196. The streamrip 2 driver is proven on a stand in read from the 2.1.0 wheel, never on the installed package

**Found:** at the build of #1143, R-2168, 2026-12-01.

**The mechanism.** The card forbids installing a client that could sign in,
so the adapter's calls (`Config.defaults()`, `client.TidalClient(config)`, the
static `get_session`, `login`, `get_metadata`, `get_downloadable`, the
downloadable's `extension` and `download(path, callback)`) are checked against
a stand in transcribed from the 2.1.0 wheel's source, read unpacked. Two
shapes are inferred rather than read in use: that the module attribute
`client` is bound on `import streamrip` (it is, through `media`, as R-2168
records), and that the session `get_session` returns closes with
`await session.close()`, as aiohttp's does.

**Measured cost.** Driven at the review of #1143 on a stand in lacking
`get_session`: the run ends `auth-failed` with `reauthenticate-provider`,
the false remedy R-2168 was filed against, since only the two entry points
are checked by name and any other reshaping inside `authenticate` is read as
a refused session. The stand in also leaves out three things the wheel does,
each its own residual: the lyrics request in `get_metadata`, the refresh
post under streamrip's own client id, and status carrying aiohttp errors.
Driven at round two: on the refresh path a sessions answer with no usable
`countryCode` leaves the country empty for every track call, and a
downloadable with no `extension` would land as `x.`; 2.1.0 always answers
both, read from the wheel, never run.

**Closes when:** a run of the streamrip adapter on the installed package, at
an attended sitting that chooses it, downloads a track. Ledger only.

---

## R-2197. The streamrip adapter's provider calls are not counted in the gate

**Found:** at the review of #1143, R-2168, 2026-12-01.

**The mechanism.** The streamrip adapter asks `provider_gate.Gate.assert_open`
before it opens anything, so a cooling gate parks it, but its calls go out
through streamrip's own aiohttp session, which the gate cannot attach to as
it does the vendored client's requests session. The sessions ask, the login
and each track's metadata, stream lookup and download are neither counted
nor paced by the gate.

**Measured cost.** Driven at the review of #1143 through `acquire.cli.handle`:
five provider calls a track, none counted, so the hour's count is short by
that much and a rate limit answer met inside streamrip never trips the gate.
Reached only when a user chooses `acquisition.adapter = "streamrip"`.

**Closes when:** the adapter counts each call, by wrapping the client's
aiohttp session or its request methods, and reads a 429 or 403 into the gate.
Ledger only while the adapter is the recovery path.

---

## R-2198. streamrip's status errors are classified by their text, so a track id holding 404 reads as not found

**Found:** at the review of #1143, R-2168, 2026-12-01.

**The mechanism.** streamrip raises aiohttp's `ClientResponseError`, which
carries `.status` and a text naming the URL. `classify_unavailable` reads a
status off `response.status_code`, which these errors lack, then falls back
to finding "404" in the text, which the URL holds for a track id containing
it. A 401 on any track reads as a transient, never as `auth-failed`.

**Measured cost.** Driven at the review of #1143 on errors shaped from
memory of aiohttp, not installed: key 140455 with a 502, 429 or 401 read
`unavailable-permanent`; key 123456 with a 502 read transient.

**Closes when:** the adapter reads `.status` off the tool's errors and
answers the contract's vocabulary itself. Ledger only.

---

## R-2199. An expired stored token is refused by the streamrip adapter's account ask rather than refreshed

**Found:** at the build of #1143, R-2168, 2026-12-01.

**The mechanism.** The adapter asks the provider's sessions endpoint whose the
stored access token is before streamrip's login, as the card's approach says.
A token already past its expiry is refused by that endpoint, so the run ends
`auth-failed` with `reauthenticate-provider`, though streamrip's own refresh
path, with a valid refresh token, would have opened it.

**Measured cost.** Not reachable on a stand in; read from the order. A user
who leaves the streamrip adapter unused for longer than the token lives must
sign in again, where refreshing first and then asking would not. Together
with the token not being stored after a refresh, a run within a day of
expiry works and one after it does not.

**Closes when:** the adapter refreshes an expired token first and asks the
sessions endpoint with the refreshed one, or the stored token is kept fresh.
Ledger only.

---

## R-2200. The streamrip source's fetch assumes one request at a time and a key safe as a file name

**Found:** at the review of #1143, R-2168, 2026-12-01.

**The mechanism.** The source drives every coroutine on one event loop it
owns, so two threads sharing it fail with "This event loop is already
running". `fetch` joins the request key into the landed path unchecked.

**Measured cost.** Not reachable: driven at the review of #1143,
`acquire_paced` with concurrency two failed six or seven of eight tracks, but
the one caller checked passes one request per call; a key `../escaped` landed
outside staging only on a stand in that answers any id.

**Closes when:** the source runs one loop per thread or refuses concurrency,
and `fetch` names the file from a checked key.
Ledger only.

---

## R-2201. A file the streamrip adapter lands carries no tags

**Found:** at the review of #1143, R-2168, 2026-12-01.

**The mechanism.** streamrip 2.1.0 tags a file in its media layer's
postprocess, which the adapter does not reach: it downloads the stream bytes
from `get_downloadable` alone, so the landed file is untagged.

**Measured cost.** Driven at the review of #1143 with a real untagged FLAC
through `acquire.cli.handle`: the file read name = the track id, artist and
genre empty.

**Closes when:** the adapter tags the landed file from the track answer, or
the intake fills the tags from the provider. Ledger only while the adapter is
the recovery path.

---

## R-2202. Under allow_lossy_marked the streamrip adapter refuses a lossy file streamrip stepped down to, naming a remedy already taken

**Found:** at the review of #1143, R-2168, 2026-12-01.

**The mechanism.** streamrip 2.1.0's `get_downloadable` steps a tier down on
its own when a manifest will not read. A lossless run handed an `m4a` is
refused in `fetch` before anything downloads, under either policy, because
the offer already read lossless and a file taken there would rest its marker
on the landing probe alone; round two drove a truncated AAC that the probe
could not read landing unmarked.

**Measured cost.** Driven at the review of #1143: policy `allow_lossy_marked`,
quality `lossless`, a stepped down `m4a` reads `refused-by-policy` with
`relax-lossless-policy`, a remedy already taken. A track the user would have
kept marked is not acquired.

**Closes when:** the source can tell the shared loop the file it fetched is
lossy, so the marker is owed whatever the probe reads. Ledger only.

---

## R-2203. A streamrip track with no lyrics may read as permanently unavailable

**Found:** at the review of #1143, R-2168, 2026-12-01.

**The mechanism.** streamrip 2.1.0's `TidalClient.get_metadata` for a track
also requests its lyrics and catches only `TypeError`, while its request
helper raises `NonStreamableError("TIDAL: Track not found")` on any 404. If
the provider answers 404 for a track with no lyrics, as tidalapi's own lyrics
read expects, `offer` raises that and the track reads `unavailable-permanent`.

**Measured cost.** Read, not driven: the provider's answer was not asked and
the stand in makes no lyrics call. A track that exists would be quarantined
and never queued again.

**Closes when:** the offer reads the track's quality without the lyrics
request, or a not found from the lyrics call is told apart from the track's.
Ledger only.

---

## R-2204. streamrip refreshes a PKCE session's token under its own client id

**Found:** at the review of #1143, R-2168, 2026-12-01.

**The mechanism.** The stored session is a PKCE one. Within a day of its
expiry streamrip 2.1.0's login posts its refresh token with the client id and
secret embedded in streamrip, not the client that minted it.

**Measured cost.** Unmeasured: if the provider refuses that, every run within
a day of expiry ends `auth-failed` with `reauthenticate-provider`, and a new
sign in mints another PKCE session with the same life. The first thing for
an attended sitting that chooses the streamrip adapter to read.

**Closes when:** a refresh under streamrip is seen to work on a real session,
or the adapter refreshes through the client that minted the session.
Ledger only.

---

## R-2205. A token streamrip refreshes is not stored, so each run near expiry refreshes again

**Found:** at the build of #1143, R-2168, 2026-12-01.

**The mechanism.** The streamrip adapter builds its client's configuration in
memory from the materialised session file. streamrip 2.1.0's refresh path
writes the new access token and expiry into that configuration only, and the
adapter never writes them back into the file, so `materialised_session`'s
write back finds the file unchanged and the keychain keeps the old token.

**Measured cost.** Read, not measured live: every run within a day of the
stored expiry refreshes again, one extra call to the provider's token
endpoint per run, and once the stored access token expires every run is
refused by the account ask (its own residual) until the user signs in again.
Writing the refresh back adds a path that writes, which the card kept out of
its scope.

**Closes when:** the adapter writes a refreshed token back into the session
file in the stored session's shape, so the existing write back stores it.
Ledger only.

---

## R-2206. A provider quality name streamrip 2.1.0 does not list reads as tier zero and is refused

**Found:** at the build of #1143, R-2168, 2026-12-01.

**The mechanism.** `streamrip.provider_tier` reads the track answer's
`audioQuality` by the four names streamrip 2.1.0 itself maps (`LOW`, `HIGH`,
`LOSSLESS`, `HI_RES`) and `HI_RES_LOSSLESS`, which the vendored adapter
reads. Any other name the provider may answer reads as tier zero, so a
lossless track under it is refused under strict policy.

**Measured cost.** Not measured: no other name is known in the tree. The cost is a lossless
track refused, never a lossy one taken.

**Closes when:** the provider's current quality names are confirmed and each
lossless one mapped to a lossless tier. Ledger only.

---

## R-2207. A track under seventy five seconds with no breakdown is labelled loudest though its clip starts at thirty percent without any loudness compared

**Found:** at the review of #1151, U987, 2026-12-01.

**The mechanism.** `swipe.clip_start._loudest_start` looks for the loudest thirty seconds lying wholly between thirty and seventy percent of the track. Under seventy five seconds no such window fits, so the start is pinned to thirty percent and no window is compared, yet the answer still names the rule `loudest`.

**Measured cost.** Driven by the review: a seventy second track of forty seconds of breakdown then thirty full gives a start of 21 seconds, missing the loud stretch at 40. Short tracks are rare in a DJ library and the clip still plays inside the track; nothing calls the detector yet.

**Closes when:** a short track either searches every window that fits or reports its own rule, decided once the first attended card hears real clips. Ledger only.

---

## R-2208. The clip detector holds about five times its input in memory, so a long mix decoded at full rate takes gigabytes

**Found:** at the review of #1151, U987, 2026-12-01.

**The mechanism.** `swipe.clip_start` converts the samples to float64 and takes one FFT over every half second frame at once, so the peak is about five times the size of a float32 input.

**Measured cost.** Measured by the review, one run each: about 861 MB peak for a ten minute track at 44.1 kHz, about 447 MB for the same at 22.05 kHz mono, about 5 GB for a one hour mix at 44.1 kHz. No caller exists yet, so nobody pays it today.

**Closes when:** the card that cuts clips decodes at a low rate (the energy curve needs nothing above a few kilohertz) or the curve is built in blocks. Ledger only.

---

## R-2209. A phone's batch already recorded is refused whole on a resend once a genre it names has left the taxonomy

**Found:** at the review of #1149, U985, 2026-12-01.

**The mechanism.** `crate swipe record` judges every genre answer against the active taxonomy before it looks at what the store already holds. A batch recorded while its genre was declared is refused `swipe-batch-invalid` when sent again after the genre left the taxonomy copy, and a new answer sent in the same batch is refused with it. The refusal's step, send the batch again once it is corrected, is not something a phone can do.

**Measured cost.** Driven by the reviewer with a hand edit of the taxonomy copy; `crate taxonomy alias` and `folder` were not driven as producers. The service card that resends batches does not exist yet.

**Closes when:** a resent answer already held is answered `already recorded` before its genre is judged, or the service card decides how a phone learns a genre was withdrawn. Ledger only.

---

## R-2210. Three inputs to crate swipe record leave as an internal error rather than a named refusal

**Found:** at the review of #1149, U985, 2026-12-01.

**The mechanism.** A `phone_time` at the edge of the calendar with an offset (`0001-01-01T00:00:00+05:00`) overflows converting to UTC; a lone surrogate in a title fails encoding at the insert; a store file overwritten or truncated raises the driver's database error with no path. Each exits INTERNAL, "this is a defect; report it", with nothing recorded. The last is the review queue's path on the base too, but `swipe-store-unusable` is declared for it.

**Measured cost.** Driven through the verb by the reviewer. Nothing is half recorded in any of the three; the cost is a wrong sentence and a wrong exit code.

**Closes when:** each is refused `swipe-batch-invalid` or `swipe-store-unusable` naming what was wrong. Ledger only.

---

## R-2211. A phone whose clock runs ahead wins its rows against every later answer

**Found:** at the review of #1149, U985, 2026-12-01.

**The mechanism.** Decision 10 ranks swipes by the phone's own time and nothing bounds it, so an answer stamped years ahead stands over every answer any phone gives until then. A year before 1000 is written without its leading zero on Linux and ranks wrongly as text.

**Measured cost.** Driven by the reviewer with a hand written batch; unmeasured against any real phone, whose clock the service card will read.

**Closes when:** the service card refuses or clamps a phone time far from the Mac's when the batch arrives, and phone times are written with a four digit year. Ledger only.

---

## R-2212. An undo that already took back a swipe cannot move to a swipe made before it that arrives later

**Found:** at the review of #1149, U985, 2026-12-01.

**The mechanism.** An undo takes back the phone's last swipe made before it, among those already recorded, and history is never rewritten. A batch is taken in the phones' time order, and a swipe arriving after an undo that found nothing is recorded as undone. One order is left: an undo that already took back an earlier swipe, then, in a later batch, a swipe of the same phone made between the two. The undo stays on the earlier swipe and the later one stands.

Round two drove four more orders the rule cannot repair, each needing out of order delivery or a clock that steps back: an undo stamped earlier than its swipe no longer undoes it; two late swipes arriving in the wrong order after an early undo take back the earlier one; a swipe already retracted counts as sitting between an unspent undo and a late swipe; and an early undo that later took a late swipe still says, on a resend and in `verdicts`, that it found nothing, while the swipe carries `undone_by`.

**Measured cost.** Driven with hand written batches; not driven against a phone; it needs one phone's answers delivered out of time order across two batches, which depends on the service card's retry.

**Closes when:** each phone numbers its answers in its own order and the store resolves an undo by that number rather than by time, which the service card can give. Ledger only.

---

## R-2213. Guards of the swipe answers that kill no test

**Found:** at the review of #1149, U985, 2026-12-01.

**The mechanism.** Mutated one at a time by the reviewer, `tests/test_swipe_verdicts.py` stayed green for: `_text` accepting any type but a boolean; `verdicts` counting `unresolved` over the rows shown; `record` reporting the batch size as `unresolved`; `Answer.content()` leaving out `location`; and leaving out `phone_time`. The two tests named for a torn write and for reaching rekordbox check less than their names say, though the behaviour held when the reviewer drove it for real (a writer killed in a transaction with the log torn; an audit hook over both verbs).

Round two mutated the undo fix one guard at a time and 16 of 24 survived: in `_undo_target` the `<=` made `<` and `undone_by IS NULL` dropped; in `_early_undo` each of its scoping clauses (phone, row, time bound, `retracts IS NULL`, the reason match, the spent check, the between check's phone, row and bounds) and its order; the genre value strip in `genres_named`; the `undone_by` key in `verdicts`. The code was driven right on each by the reviewer; only the tests are missing.

**Measured cost.** None driven: each is a test that would not notice a later change.

**Closes when:** a test pins each. Ledger only.

---

## R-2214. With the library root away, crate swipe record makes a root and a store there and reports clean

**Found:** at the review of #1149, U985, 2026-12-01.

**The mechanism.** The store is made with `mkdir_private`, which refuses under the mount slot of a drive that is away (U982) but not a root that is simply absent elsewhere, so a record makes the root and `.cratekit/local/swipe/answers.db` and answers `recorded`, and `swipe verdicts` lists an empty store. `review list` does the same on the base.

**Measured cost.** Driven by the reviewer with the root moved away in a disposable library; the Mac's volume case, under the mount slot, was read and not driven.

**Closes when:** both verbs run the library's mounted precondition before opening the store. Ledger only.

---

## R-2215. crate master's FLAC block size fix is proven on ffmpeg 6.1 only, and the cloud cannot run a downloaded ffmpeg 9

**Found:** at the build of #1167, R-2167, 2026-12-01.

**The mechanism.** The frames loudnorm hands the FLAC encoder were measured on
ffmpeg 6.1 and match both sizes ffmpeg 9.0.2 refused, and the chain and the
encoder now state the block size. Whether 9.0.2 honours `-frame_size` or opens
the encoder from the first frame regardless is not read: either holds, since
`asetnsamples` makes that first frame the block, but neither was driven on 9.
An ffmpeg 9.0.2 was reachable from the container (conda-forge), and running
the downloaded binary was refused by the session's permission gate, as it was
for U983.

**Measured cost.** None yet; a refusal on the Mac names its cause through
U983's excerpt.

**Closes when:** the standing macOS battery on ffmpeg 9.0.2 reads every
mastering test in `tests/modules/test_tools.py` green. Ledger only: the
battery is owed by `main` and settles it with no card.

---

## R-2216. crate favorites add runs the genre additive half over every favourite, so it adds genre Favorites memberships owed by rows nobody named

**Found:** at the build of #1153, U989, 2026-12-01.

**The mechanism.** `favorites/add.py` runs `genre_favorites.refresh_additive`
after the placement, as an adoption's end runs it. That half plans the whole
mirror and adds every favourite its genre folder's Favorites lacks, not only
the rows `favorites add` was given. The card asked for the additive half and
no new writer, so this was the conservative reading: the gate shows the count
as `genre adds for other favourites`, the digest covers it, and a run whose
named rows take nothing opens no gate whatever the other favourites owe.

**Measured cost.** None driven to a wrong state: every membership it adds is
one `crate favorites refresh` would add, and it removes nothing. A person
reads a count beside their rows that is not about them.

**Closes when:** the genre engine offers an additive half scoped to named
rows and `favorites add` uses it, or Phillip says the whole half is wanted.
Ledger only.

---

## R-2217. crate favorites add refuses outright when the routing tree is on the bridge, where a landing would place the heart and skip the genre half

**Found:** at the build of #1153, U989, 2026-12-01.

**The mechanism.** `favorites/add.py` predicts the genre adds with
`genre_favorites.plan_refresh` before the gate, and every refusal it raises
but an empty source is the verb's, so a routing tree on the bridge refuses
`tree-unconverged` and nothing is placed. A landing on the same library
places the heart and reports the genre half skipped. The card names a tree on
the bridge among the refusals that stand, so the verb refuses rather than
place a favourite it cannot finish.

**Measured cost.** On a library whose routing tree is not cut over, `favorites
add` cannot be used at all. Phillip's library is cut over, so not driven
against a real one.

**Closes when:** a decision says whether a bridged tree should place and
skip, and the verb follows it. Ledger only.

---

## R-2218. With All Favorites empty, crate favorites add cannot show the genre Favorites its rows will join before its gate

**Found:** at the build of #1153, U989, 2026-12-01.

**The mechanism.** `genre_favorites.plan_refresh` refuses an empty source,
so `favorites/add.py` cannot plan the genre half until the placement fills
All Favorites. The gate then says the genre Favorites are planned after the
placement, the digest covers only that they were unread, and the half runs
after the commit with whatever it finds.

**Measured cost.** Only the first favourite of a library meets it. Driven by
the review: the gate listed no genre add, and the write made the genre
folder's Favorites holding the row, the add a refresh would make; nothing is
removed. The gate's sentence was the refusal's, corrected in the fix round.

**Closes when:** the genre plan takes an empty source when asked to plan
additions only, and the verb digests those too. Ledger only.

---

## R-2219. crate favorites add gives a row filed in a month but absent from All Favorites the day's month as well

**Found:** at the review of #1153, U989, 2026-12-01.

**The mechanism.** `favorites/add.py` counts a row already placed only when
All Favorites and a dated playlist beside it both hold it, the backfill's
rule. A row a person took out of All Favorites and left in `2026-10` is
planned as a heart dated by the day given, so it joins All Favorites and
`2026-11` too. A landing's `plan_owned` does the same, so it is parity with a
landed heart, but `placement.filed` states the opposite intent.

**Measured cost.** Driven by the review on a fixture: the row ends in both
months. A second month, never a removal; the producer, a person's hand edit,
was built by hand.

**Closes when:** a row a dated playlist already files joins All Favorites
alone, in the landing, the backfill and this verb together. Ledger only.

---

## R-2220. crate favorites add's gate and answer under-report the genre half it runs

**Found:** at the review of #1153, U989, 2026-12-01.

**The mechanism.** Three shapes in `favorites/add_cli.py` and `add.py`, each
driven by the review on a fixture. The gate's `month playlist(s) to create`
and the answer's `created` count only months, never a genre folder's
Favorites playlist the additive half makes. The undo clause names the
placement's session and never the genre half's, which records its own. A run
whose rows were owed only their genre Favorites, whose genre half then
skipped, still carries `favorites-added` saying every playlist read back,
beside the skip note.

**Measured cost.** A count one short, a session not named, and a success
note beside a skip that says otherwise; no wrong write, nothing removed. The
skip was stubbed, not produced.

**Closes when:** the plan carries `RefreshPlan.creates`, the answer names
both sessions, and the added note is built from what each half wrote.
Ledger only.

---

## R-2221. crate favorites add carries small edges the two reviews left, none a wrong write

**Found:** at the reviews of #1153, U989, 2026-12-01.

**The mechanism.** Each driven by the reviews on fixtures. The plan asks
`convergence.assert_tree_writable` on a read handle before the gate when the
genre half will run, the first caller to do so off a write path, and that
check marks a tree whose recorded sequence went backward. With no live Pink
row, the note and the idle sentence carry the colour table's refusal
sentence, written for `sync favorites`. An empty `--rows` value beside a row
id is read as absent. Guards that kill no test: the empty rows file refusal,
the undecodable file branch, the placement read back asked before the genre
half, the unread and other favourites terms of the digest and of
`genre_runs`, naming every unknown row rather than the first, the byte order
mark read (held only by a literal pin), and the rows' file order.

**Measured cost.** None named: the mark is the engine's own rule on real
evidence, the wording is a sentence about another verb, the empty value names
no more than the run says, and the zero guards are a later edit's risk.

**Closes when:** the notes carry their own sentence, an empty `--rows` value
refuses, and each zero guard has a test. Ledger only.

---

## R-2222. A deal is recorded before its reply is built, so a failure after the commit holds the dealt tracks back

**Found:** at the review of #1150, U986, 2026-12-01.

**The mechanism.** `store.deal` commits the dealt rows, then `deal_cli.deal` reads each track's vocals level from its file. A location that will not decode and an `OSError` from the file are now caught and answer no reading, but any other failure in building the reply leaves the phone with an error while its tracks are held for `swipe.unanswered_days`.

**Measured cost.** Driven by the reviewer with a `file://nas` location before the fix; no other producer is known.

**Closes when:** the reply is built before the deal is committed, or a failed reply takes the deal back. Ledger only.

---

## R-2223. With the library root away, crate swipe deal makes a root and an empty store and deals every track as never judged

**Found:** at the review of #1150, U986, 2026-12-01.

**The mechanism.** The R-2214 shape one verb over: the store is made with `mkdir_private`, which refuses under the mount slot of a drive that is away but not a root simply absent elsewhere, so a deal with the database outside the root recreates the root and a fresh store and deals every row as never judged. `library.mounted` is named in the entry's doctor checks and never run by the verb.

**Measured cost.** Driven by the reviewer with an acknowledged database outside the root; the Mac's mount slot case was not driven.

**Closes when:** the store's open refuses an absent library root, closing R-2214 for both verbs. Ledger only.

---

## R-2224. A swipe from before a deal again that arrives after it answers the new deal

**Found:** at the review of #1150, U986, 2026-12-01.

**The mechanism.** A deal is answered by a swipe of that phone whose arrival comes after it, never by clocks. A swipe made on the first deal that reaches the Mac only after the row was dealt again, past `swipe.unanswered_days`, answers the second deal, so its wait, often lapsed, deals the row a third time while the second copy may still be unanswered on the phone.

**Measured cost.** Driven in the pure order by the reviewer; the phone app that would produce it is not built.

**Closes when:** the service card carries the deal a swipe answers, and the deck matches on it. Ledger only.

---

## R-2225. The human output of crate swipe playlists shows only the top level nodes

**Found:** at the review of #1150, U986, 2026-12-01.

**The mechanism.** `swipe playlists` answers a nested tree on the review set surface, and the default renderer prints only the top level items, so a person reading it cannot find a playlist inside a folder or its id.

**Measured cost.** Read by the reviewer; the card asks for JSON, which carries the whole tree.

**Closes when:** the renderer walks `children`, or the verb gains a flat human view. Ledger only.

---

## R-2226. A deal reads a favourite as Pink alone, and a library with no Pink colour reads none, silently

**Found:** at the review of #1150, U986, 2026-12-01.

**The mechanism.** `deal_cli._pink` reads the Pink rows, the standing favourite signal, and catches every refusal, so a track in All Favorites that is not Pink answers `favorite: false`, and a library with no live Pink colour answers false for every track with no warning, where the favourites sweep warns.

**Measured cost.** Not driven on a real library.

**Closes when:** the deal reads favourites through the same union the favourites sweep uses and carries its warning. Ledger only.

---

## R-2227. Three edges of crate swipe deal are unmeasured: a playlist under a removed folder, the size of the membership read, and a dislike settled no effect

**Found:** at the review of #1150, U986, 2026-12-01.

**The mechanism.** A live playlist whose folder is soft deleted is shown at the top level of the tree. The membership read binds every live row id into one `IN` list. A dislike settled `no effect` holds the row from its phone for `swipe.dislike_kept_days`, as a kept one does, by the author's conservative call.

**Measured cost.** The reviewer drove 40,000 bound ids through both SQLite builds without a refusal and the library holds about 10,000 rows; the other two were not driven against a real library.

**Closes when:** each is measured on the live library at the first phone pass, or the planner card says how a no effect dislike should wait. Ledger only.

---

## R-2228. One damaged frame in an MP3 fails its whole swipe clip, though rekordbox plays the file

**Found:** at the review of #1152, U988, 2026-12-01.

**The mechanism.** `swipe.clips._run` fails any decode or encode on which ffmpeg prints an error at error level, whatever its exit code, as `analysis.decode` does, so a damaged file never yields the part before the damage. A single damaged MP3 frame prints `Header missing` and exits 0, so the row is reported failed and gets no clip.

**Measured cost.** Driven by the review: 600 bytes zeroed in the middle of an MP3 fail the row, which the run reports and passes over; a truncated MP3 is cut. How many library files carry such a frame is not measured. The track has no clip on the phone, and the listing says so.

**Closes when:** the cutter tolerates a recoverable frame error in the window it encodes, or the first attended card measures the count as negligible. Ledger only.

---

## R-2229. The swipe clip index is rewritten whole after every cut, so a first run over the library writes gigabytes of index

**Found:** at the review of #1152, U988, 2026-12-01.

**The mechanism.** `swipe.clips.cut_all` writes `index.json` whole, atomically and fsynced, after every track, so a stopped run resumes where it left off. Its size grows with the clips held, so the total written grows with the square of the row count.

**Measured cost.** Measured by the review at 20,000 entries: 3.84 MB and 0.132 s per write, about 38 GB written to the boot disk and 22 minutes over a first `--all` of 20,000 rows, against about 10.5 hours of cutting. Disk wear and time; nothing is lost.

**Closes when:** the index is appended to or written every N tracks and on stop, keeping the resume. Ledger only.

---

## R-2230. A swipe clip decodes the whole track into memory, and a memory error stops the run rather than passing the file over

**Found:** at the review of #1152, U988, 2026-12-01.

**The mechanism.** `swipe.clips.decode` reads the whole first audio stream at 11,025 Hz mono and `clip_start` holds several copies (R-2208 records the detector's peak). A `MemoryError` is not a `ClipFailed`, so `cut_all` does not pass the file over and the run stops; a rerun reaches the same file and stops again.

**Measured cost.** Measured by the review: peak 164 MB for a six minute track, 1,409 MB for a one hour mix, linear, so about 4 GB for a three hour recording. Whether a Mac reaches a memory error is not measured; recorded sets are under `Set_Recordings`, rarely rows.

**Closes when:** the decode is bounded (a window, or a lower rate for long files) or a memory error passes the file over. Ledger only.

---

## R-2231. A non square embedded picture becomes a squashed square swipe cover

**Found:** at the review of #1152, U988, 2026-12-01.

**The mechanism.** The cover is made by `art.to_cdj_jpeg_remembered` at 600 pixels, which resizes to a square without cropping, as it does for art embedded for CDJs. A 1200 by 600 picture becomes 600 by 600, squashed.

**Measured cost.** Driven by the review with a patched picture reader; no real file was driven. A distorted image on the phone, nothing lost. Also, the first picture that decodes is taken as the front cover, since `read_pictures` carries no picture type.

**Closes when:** the phone's cover is cropped or letterboxed to a square and chosen by its picture type. Ledger only.

---

## R-2232. A swipe re-cut that fails for a reason not the file's still removes the row's earlier clip

**Found:** at the review of #1152, U988, 2026-12-01.

**The mechanism.** When a row's file has changed size or modification time, `swipe.clips.cut_all` cuts it again, and on any `ClipFailed` it removes the earlier clip and cover so the old file's audio is never played for the new file. A full disk, a timeout or a nonzero exit raise the same `ClipFailed` as an undecodable file, so a tag write that only moved the modification time, followed by a failure of that kind, loses a clip of the same audio.

**Measured cost.** Driven by the round two review with a stand in encoder failing on "No space left on device" after the modification time moved: the row's clip and cover were removed and the run listed the row failed, saying so. The next successful run cuts it again; no source is touched. A real full disk was not driven.

**Closes when:** a failure that is not the file's keeps the earlier clip, for example by telling a decode failure from an encode or system failure. Ledger only.

---

## R-2233. A job's total failure refusal says retry later while the job's record says crate job resume

**Found:** at the build of R-2190, #1170, 2026-12-01.

**The mechanism.** `jobs.evidence_or_raise` gives a retryable total failure the
`retry-later` remedy, while `jobs_drive._failure_verdict` records the same
job's verdict with `resume-job`. `jobs_drive.drive` raises the first after
recording the second, fresh job or resumed. #1170's scenario asked that the
refusal name `crate job resume` as the record does; that clause is not met,
since `tests/test_jobs.py::test_an_all_failed_job_that_includes_a_retryable_cause_stays_retryable`
has pinned `retry-later` since U10 and changing it for a resume alone would
make a fresh refusal and a resumed one disagree.

**Measured cost.** Driven at the review of R-2190 through `acquire download`:
a total failure of two 429s prints "no-evidence ... fix: the provider is
unavailable; retry later", exit 1, while the record, and asking the same verb
again, says "fix: crate job resume <id>", exit 41. When the last item failed
for a broken adapter the text still blames the provider. Not false, since a
later resume works, but two answers for one job disagree on what to type.

**Closes when:** a total failure from the job engine names the resume its
record names, fresh and resumed alike, with the U10 pin re-pinned. Ledger
only: "retry later" is a weaker instruction, not a false one, so it misses the
board bar; the review leaned the other way.

---

## R-2234. Three docstrings outside the job engine say every attempted item failing always raises

**Found:** at the review of R-2190, #1170, 2026-12-01.

**The mechanism.** Since R-2190 a run that fails every item it claims, after
an earlier run of the same job landed one, returns the job failed rather than
raising `no-evidence`. `cli/handlers.py` (`run_job`), `cli/__init__.py`
(`Context.run_job`) and a comment in `label/cli.py` still say the engine
raises whenever every attempted item failed. `jobs_drive.drive`'s own
docstring was corrected; these three are outside that unit's files.

**Measured cost.** None at the command line: every caller of `run_job` calls
`raise_for_state` after the drive, so no verb exits OK. A reader of the code
is told something the engine no longer always does.

**Closes when:** the three say a total failure reads every run of the job.
Ledger only.

---

## R-2235. Two terms of a resume's total failure refusal can never change its outcome

**Found:** at the review of R-2190, #1170, 2026-12-01.

**The mechanism.** In `jobs_drive.drive` the refusal's `attempted` adds
`landed_earlier`, which matters only when it is above zero, and then
`succeeded` is too and `evidence_or_raise` returns before reading `attempted`.
The guard `verdict is not None` can never be false there, since the FAILED
transition always records a cause. Both are equivalent mutants, kept for the
count's honesty and the type checker.

**Measured cost.** None: listed so a later mutation table does not read them
as gaps in the tests.

**Closes when:** either is removed, or is read as equivalent. Ledger only.

---

## R-2236. A 403 about one heart or one track now blocks a hearts sweep or an export for good

**Found:** at the review of R-2191, #1171, 2026-12-01.

**The mechanism.** `account.provider_failure` reads 401 and 403 alike as the
provider rejecting the session (`provider_session.SESSION_REFUSED_STATUSES`),
and since R-2191 the hearts and export workers park the job on that rejection
with the item queued. A 403 that is about one item rather than the session
(a track the account may not add, say) parks the job, and every resume meets
the same 403 on the same item and parks again, so the items after it never
run. Before R-2191 that item failed alone and the rest landed.

**Measured cost.** Driven by the review with the fake account: a hearts sweep
whose second heart answers 403 every time, resumed three times, ends BLOCKED
on `credential-missing` each time with the second and third hearts pending,
and its remedy, renewing the session, cannot clear it. Whether the real
provider ever answers 403 about one item was not driven.

**Closes when:** a rejection on a write parks only when the session is
actually dead (a 401, or a fresh session's retry of the same item answering
403 again fails the item instead), with a test driving a repeated 403 to a
failed item and the rest landed. It earns an issue because a job that cannot
finish whatever the person does is a blocked verb.

---

## R-2237. A filing whose settle fails leaves a later export of the crate a stale unfiled warning

**Found:** at the review of R-2191, #1171, 2026-12-01.

**The mechanism.** `export.apply` tries a created playlist's filing, then
clears the ledger's `filing_owed` through `ledger.settle_filing`, swallowing a
failure of that write since the filing's outcome is already reported. When
that write fails, the field stays, and the next export of the same crate,
whose gate planned no filing for a recorded playlist, warns
`export-playlist-unfiled` although the playlist may be filed.

**Measured cost.** Not driven: it needs the outbound ledger to become
unwritable between the batch's own ledger write and the settle. Once, since
that later export settles the field.

**Closes when:** the settle rides the batch's own ledger write
(`record_playlist_tracks`), or a later export reads an owed filing with no
planned filing as settled. Ledger only.

---

## R-2238. Wrapping the single export worker's item in parking is equivalent to leaving it outside

**Found:** at the build of R-2191, #1171, 2026-12-01.

**The mechanism.** `export.cli.handle` runs `run_export_item` inside
`account_binding.parking()`, but `run_export_items` already raises `Parked`
through `park_refused` for a session rejected at planning or at the add, so
moving the call outside the `with` changes nothing a test can see.

**Measured cost.** None to a person; the guard is belt and braces, and the
mutation row for it was dropped as equivalent rather than reported as a zero.

**Closes when:** a later card either removes the redundant wrap or gives the
single worker a path that raises a session rejection outside
`run_export_items`. Ledger only.

---

## R-2239. A playlist made by hand and named like a month, Undated or a quarter beside All Favorites protects nothing in swipe plan

**Found:** at the round one review of #1154, U990, 2026-12-01.

**The mechanism.** `swipe/plan.py` `_favourites_nodes` takes as Cratekit's own every plain playlist beside the favourites source whose name passes `placeholders.is_filing`, the favourites module's own rule (`placement.filed` reads the same names). With All Favorites at the playlist root, that is every root playlist so named.

**Measured cost.** Driven through `swipe record` then `swipe plan`: hand made root playlists `2019-06` and `Undated`, each a row's only membership, answered `offered`, `kept_by` empty. `swipe plan` writes nothing, so nobody pays yet; `swipe apply` (U991) would remove those rows from the collection. Whether a real library holds such a playlist is unmeasured.

**Closes when:** the plan can tell a dated playlist Cratekit made from one a person named alike, for example by a record of the playlists the favourites placement made, or by keeping a dated name it cannot prove; and a test plants a hand made `YYYY-MM` beside All Favorites and reads it kept. It earns an issue because the planner that decides a removal says offered over a playlist a person made, before U991 applies it.

---

## R-2240. A playlist made by hand under the routing or intake root protects nothing in swipe plan, whose reach is every row

**Found:** at the round one review of #1154, U990, 2026-12-01.

**The mechanism.** `removed.tree_nodes` counts every live node under an adopted root as Cratekit's, the brief's definition and `sync removed`'s rule. `sync removed` only reaches rows its own pass brought; `swipe plan` reaches any row a phone disliked.

**Measured cost.** Driven on `plan_swipe`: `My picks` under the routing root, `Closing set` in a hand made folder under a genre folder, and a playlist under a native intake root, each the row's only membership, all `offered`. Prevalence in a real library unmeasured.

**Closes when:** the tree walk names only the nodes Cratekit's taxonomy or records declare (the genre folders, their bands and Favorites, the intake batches), or Phillip decides a playlist under those roots is the tree's. Ledger only: nothing writes on this answer until U991.

---

## R-2241. swipe plan answers each row's standing dislike only, so an older waiting dislike of the same row stays waiting

**Found:** at the round one review of #1154, U990, 2026-12-01.

**The mechanism.** `plan.waiting_dislikes` reads `answers.latest`, one standing swipe per row. Two phones disliking one row leave two waiting answers in the store and one item in the plan.

**Measured cost.** Driven through the verb with two phones: one item. Nothing is lost, since the standing answer decides the row; the older answer stays `waiting` until something settles it.

**Closes when:** the applier (U991) settles the superseded answers of each row it settles, or the plan names them as `no effect`. Ledger only.

---

## R-2242. Guards of swipe plan that the reviewer's mutation pass killed with no test

**Found:** at the round one review of #1154, U990, 2026-12-01.

**The mechanism.** The round one reviewer mutated 34 rows. Four the brief names were killed by none and gained tests in the fix round (the intake tree line, the artist comparison, a file resolving to no row of its own, the renumbering in the digest). Four of lower value remain unkilled: a removed membership counted live, the NFC fold in the comparison, the payload digest truncated, and twins of records that are not standing landings counted.

**Measured cost.** A maintainer cost: a regression of those four would pass the suite. Each behaves correctly when driven.

**Closes when:** a test plants each. Ledger only.

---

## R-2243. A second row claiming a disliked row's file in another case or spelling is not seen, and the row is offered

**Found:** at the round one review of #1154, U990, 2026-12-01.

**The mechanism.** The two rows check is the shared resolver, `set_playlist.collection_rows`, which compares paths in one Unicode form only.

**Measured cost.** Driven on Linux: row 2's path set to row 1's file in upper case, with the name in another case, with a double slash and with a dot segment; row 1 `offered` each time. A file URL spelling is caught. On the Mac's case insensitive volume the first two name one file; unmeasured there.

**Closes when:** the resolver folds what the volume folds, measured on the Mac. Ledger only: the resolver is shared and not this unit's.

---

## R-2244. A re-pair that mints a new phone id would park every answer sent before it and not yet read back

**Found:** at the review of #1159, U995, 2026-12-01.

**The mechanism.** The contract asks the service to refuse a batch whose
answers name a phone other than the token's. The phone stamps an answer's
phone when it first sends it and keeps that stamp on a resend, so the id is
stable. After a 401 and a re-pair that gives the phone a new id, an answer
sent under the old id and not yet read back would be refused, and the phone
parks an answer refused alone.

**Measured cost.** Argued, not driven: neither the service nor its re-pair
exists. The answers would show in History as refused, with Remove.

**Closes when:** U993 says whether a re-pair keeps a phone's id, or accepts
an answer under an id it issued earlier to the same phone. Ledger only.

---

## R-2245. The phone holds each answer ten seconds before sending it, and its undo reaches only an answer not yet sent

**Found:** at the build of #1159, U995, 2026-12-01.

**The mechanism.** The card asks for an undo of an answer not yet sent and
says nothing of when an answer is sent. `outbox.js` holds each answer
`HOLD_MS`, ten seconds, then sends it with every other due one, so the undo
has a window; once sent, the history shows the Mac's state and offers no
undo, and no `undo` kind is ever sent, though the engine reads one.
Conservative call, taken because decision 3 says undo exists on the phone
until it syncs.

**Measured cost.** A person who changes their mind more than ten seconds
later cannot take the answer back from the phone; a dislike sent is applied
at the next sync. Not driven against a real applier, which is not built.

**Closes when:** Phillip says how long the window is, or whether a sent but
unapplied answer is undone by sending the `undo` kind. Ledger only.

---

## R-2246. The phone screen's browser scenarios run in no gate, and its mutation rows were measured outside the driver

**Found:** at the build of #1159, U995, 2026-12-01.

**The mechanism.** The swipe app's phone screen is held by two halves.
`tests/test_swipe_web.py` holds its static checks and is in the battery. Its
browser scenarios, `tests/browser/swipe_app.cjs`, are not: a machine without
Node Playwright could only skip them, and `tests/test_pending_units.py`
refuses a skip built outside `tests/_pending.py`. The card allowed a CI job
for them, and the session that built it was refused the write of a workflow,
so a later change to the screen is held only by whoever remembers to run
`node tests/browser/swipe_app.cjs --all`. For the same reason the unit's
mutation rows were measured by running every scenario once per row, since
`scripts/mutate.py` drives pytest only.

**Measured cost.** None to a person today; a regression in the screen's
behaviour would merge unseen. Twenty four scenarios pass at the merge.

**Closes when:** a workflow under `.github/workflows/` runs
`node tests/browser/swipe_app.cjs --all` on every pull request that touches
`src/cratekit/swipe/web/` or `tests/browser/` (Playwright 1.63 and Chromium
installed in the job), or the driver learns a node runner. Ledger only: a
maintainer facing gap.

---

## R-2247. Four guards of the phone screen kill no browser scenario

**Found:** at the review of #1159, U995, 2026-12-01.

**The mechanism.** Round two of the review reverted each new guard alone and
ran every scenario. These survived: the phone id stamped when an answer is
first sent (`outbox.js`), the genres asked for each time the chooser opens
(`app.js`), the generation check in the deck's backoff timer (`queue.js`),
and the refusal to undo an answer already sent (`outbox.undo`, the table's
M5, which the screen cannot reach).

**Measured cost.** Maintainer facing: a regression in any of them would pass
the scenarios. Each guard works at the merge.

**Closes when:** a scenario holds each: a re-pair before a send, a genre list
that changes between two openings, a source change during a backoff. Ledger
only.

---

## R-2248. One clip that never answers stalls the phone's deck, since a load has no timeout and tracks join in deal order

**Found:** at the review of #1159, U995, 2026-12-01.

**The mechanism.** `queue.js` loads a deal's clips together but adds the
tracks in deal order, awaiting each in turn, and `api.js` gives a fetch no
timeout. A clip request that hangs holds every track behind it, and no
refill starts while that deal is still filling.

**Measured cost.** Driven by the review against the fake: with clip 1 never
answering, the deck still showed loading after four seconds though five
other clips had arrived. Whether a phone on Tailscale meets a request that
hangs rather than fails is unmeasured.

**Closes when:** a media fetch has a timeout and a track joins the deck as
its own load settles. Ledger only.

---

## R-2249. A source change, Look again or a reload drops the phone's loaded tracks, which the Mac then holds back for fourteen days

**Found:** at the review of #1159, U995, 2026-12-01.

**The mechanism.** `queue.reset` drops up to the deal size plus the tracks
loaded ahead, and a reload loses them too. The Mac recorded each as dealt to
this phone, and `deck.order` holds a dealt track nobody swiped back for
`swipe.unanswered_days`, fourteen by default.

**Measured cost.** Up to about nine tracks per reset are withheld from that
phone for two weeks. Not measured on a real library.

**Closes when:** the phone keeps its loaded deck across a reload, or the
service learns which dealt tracks a phone dropped unseen. Ledger only.

---

## R-2250. A login that fails for a reason that is not an answer from the provider now parks its job as an outage

**Found:** at the review of #1172, R-2192, 2026-12-01.

**The mechanism.** `provider_session._login` reads any login exception the
provider did not answer as a rejection as `ProviderUnavailable`, so a defect
in the client (a `TypeError`, say) becomes the run scoped
`unavailable-transient` that R-2192 now parks. The job blocks with
`retry-later` and a message saying the provider could not be reached; each
resume spends one login and meets the same defect. Before R-2192 the same
defect failed every item.

**Measured cost.** Driven by the reviewer with a fake client raising
`TypeError` from its login: BLOCKED, `retry-later`. No real client was
driven to raise one.

**Closes when:** `_login` tells an exception that carries no answer and no
network failure from an outage, and reports it as an internal defect.
Ledger only: the classification predates R-2192.

---

## R-2251. An outage on a heart or an add after the open fails each item for good, and the job cannot be retried

**Found:** at the review of #1172, R-2192, 2026-12-01.

**The mechanism.** `account.provider_failure` (`modules/outbound/account.py`)
turns a provider failure on one item's write into an item scoped
`unavailable-transient` with `retryable` left false, though its message says
to resume the job to retry the item. A provider that goes down after the open
fails every remaining item that way; the job ends failed with no evidence of
success, and `jobs.retry` refuses it as `job-not-retryable`. R-2192 parks only
the outage met at the open.

**Measured cost.** Driven by the reviewer with a stub raising
`provider_failure` on each of three hearts: every item failed and the retry
was refused, the same on base. Not driven against a live outage.

**Closes when:** an outage after the open either parks the job as R-2191
parks a rejection, or marks the item retryable so the resume its message
names can run it. Ledger only: a rare, base behaviour, outside this card.

---

## R-2252. A 403 on an export's batch add fails every track of that batch, not the one the provider refused

**Found:** at the review of R-2236, #1183, 2026-12-01.

**The mechanism.** The export worker adds a batch of up to 100 planned tracks
in one `outbound_export.apply`, and a failure of that call is every planned
track's outcome (`export/cli.py`, the batch's `except`). Since R-2236 a 403
alone on the add fails rather than parks, so a 403 about one track in the
batch fails the whole batch, as it did before R-2191; a 403 during a track's
planning fails that track alone.

**Measured cost.** Not driven against the real provider: whether it answers
403 for a whole add because of one track is unknown. The fake account's add
answering 403 every time fails all three tracks of a three track export.

**Closes when:** a refused batch add is retried track by track, or the real
provider is shown never to refuse a whole add for one track. Ledger only.

---

## R-2253. A write's 403 alone still says the session was rejected and costs the next item a login

**Found:** at the review of R-2236, #1183, 2026-12-01.

**The mechanism.** `account.provider_failure` keeps the reason
`credential-missing`, the remedy `reauthenticate-provider` and the message
"rejected the session" for a 403 alone, now marked `refused: item` and failed
rather than parked, and still drops the held adapter, so the next item logs
in again. The card's conservative call kept the cause's shape, so a 403 that
really is a dead session still sends the person to renew it.

**Measured cost.** A person whose one heart the provider refuses is told to
renew a session that may not be dead, and resuming the job says it cannot
succeed. Each refused item costs one extra login. Driven by the review with
the fake account; the wording on the real provider was not.

**Closes when:** a write's 403 alone carries its own reason and remedy (the
item refused, nothing to renew) and keeps the held session, or the real
provider's 403 on a write is shown to mean a dead session. Ledger only.

---

## R-2254. A like given after a stopped swipe pass does not stop that pass being finished

**Found:** at review round two of #1155, U991, 2026-12-01.

**The mechanism.** A row a stopped pass removed is finished by the answer its removal names while that answer waits (`swipe/apply.py: plan_apply`), whatever answer stands on the row since. A like from another phone stays waiting, the file goes to the Trash and the version is tombstoned; the gate shows the row only as to finish. An undo of the dislike itself stops the finish.

**Measured cost.** Driven: the like stays waiting and the row is finished. By decision 10 the latest answer wins, which this reading departs from for a row already out of the collection.

**Closes when:** a person decides whether a later like on a removed row stops the finish. Ledger only.

---

## R-2255. Swipe apply tombstones a version the deletion pass calls ambiguous

**Found:** at review round one of #1155, U991, 2026-12-01.

**The mechanism.** `deletion/run.py: finish_removed` tombstones every named row's version whose file stays, the ambiguous ones included, where `delete review` would not, since a tombstone for one of two rows sharing a version suppresses the other.

**Measured cost.** Driven to the tombstone; the cost needs the twin to be wanted again by a later sync, which was not driven.

**Closes when:** a person decides whether a dislike's tombstone should stand over an ambiguous version. Ledger only.

---

## R-2256. A dislike undone on the phone after its row left is said, and the row stays out

**Found:** at review round two of #1155, U991, 2026-12-01.

**The mechanism.** Once a `crate swipe apply` removal commits, an undo of that dislike recorded by `crate swipe record` (while the pass runs, or after a pass stopped part way) cannot take the removal back. `store.settle_pass` leaves the undone answer as the undo settled it, and the pass, and every later run while the answer stands, names the row and the session whose restore brings it back (`swipe-apply-undone-after-removal`). The file stays where the pass left it, in the Trash or on disk, and its tombstone, when written, stands. `crate swipe plan` (U990) says nothing of such a row.

**Measured cost.** Driven with a seam forcing the moment, as the review did: the row stays out of the collection, its removal is reported with its session, and the phone's reply said the undo took. The natural width of the window on a real library was not measured. The warning repeats on every run after a restore brought the row back, since it reads the answers and the records and not the database.

**Closes when:** the phone service (U993, U994) refuses an undo for a row a pass has taken, or a pass restores the row itself. Ledger only.

---

## R-2257. A swipe apply with nothing offered leaves its kept and no effect answers waiting

**Found:** at the build of #1155, U991, 2026-12-01.

**The mechanism.** `crate swipe apply` writes nothing when no row is offered and no stopped pass left a row to finish, the answers store included (`swipe/apply_cli.py`, `swipe/apply.py: apply`). So a dislike kept by a playlist of yours, or one whose row is already gone, stays `waiting` until some later pass offers a row, and only then reads `kept` or `no effect` with its reason. The conservative call: a kept answer is settled only behind the gate that shows it.

**Measured cost.** None to the library. The dislike is planned again on every run, and anything that reads the answers by state (the deck's waits, U986) sees it waiting longer than it is. Not driven against the deck.

**Closes when:** a person decides whether a pass with nothing to remove settles its kept and no effect answers without a gate, or behind a gate of their own. Ledger only.

---

## R-2258. A swipe pass names sync removed as the deletion pass's first position, and records an empty version for a row with no names

**Found:** at review round one of #1155, U991, 2026-12-01.

**The mechanism.** The shared commit (`sync/removed.py: commit_removal`) gives the deletion pass its first position with the actor `sync-removed` whatever verb removed the row. And a row with no artist and no title is removed, its file stays with no tombstone (no version can be composed), and the record of the version to come off the account carries empty names.

**Measured cost.** The actor is read off the watermark, nothing acts on it. The empty record was driven by SQL only; no verb that makes such a row was driven.

**Closes when:** the shared commit takes the actor from its caller, and the account record is written only for a row with a composed version. Ledger only.

---

## R-2259. The swipe apply rehearsal witnesses the live database, not the installation state

**Found:** at review round one of #1155, U991, 2026-12-01.

**The mechanism.** `swipe/apply.py: rehearse` witnesses the live database file set before and after, as `crate intake land --rehearse` does, but not the installation state the redirection (`intake/rehearsal.py: redirected`) points away from. With the redirection made a no op, the rehearsal's removal wrote `rekordbox_versions.json` into the live installation state and the witness passed.

**Measured cost.** None as shipped: the redirection is in place, and the only new file up to the gate is the run record (driven). A guard that kills no test.

**Closes when:** the rehearsal module witnesses the installation state too, for every verb that rehearses. Ledger only.

---

## R-2260. A favourites month Cratekit made before its making was recorded keeps every row it holds in swipe plan

**Found:** at the round one review of #1185, R-2239, 2026-12-01.

**The mechanism.** Since R-2239, `swipe/plan.py` counts a dated playlist beside All Favorites as Cratekit's only when a session record's `favorites_placed` names its row as made (`recorded_months`). A backfill, `favorites add` and a native landing always recorded that; `favorites split` and `organize mirror-edits` record it only from R-2239 on, and a month made by DJ_tools or before any record holds none. Each such month is read as a person's, so a favourite filed there answers `kept`, naming Cratekit's own month as a playlist of yours.

**Measured cost.** It errs on the keeping side: no row is removed that should stay, but a disliked favourite in such a month is never offered, and the screen names the month as yours. How many months of the real library carry no record was not measured.

**Closes when:** the months a library already holds can be proved Cratekit's, for example by a one time adoption a person approves, listing each unrecorded dated month beside All Favorites, or Phillip accepts the keeping. Ledger only: it removes nothing.

---

## R-2261. A batch carrying a five thousand digit integer answers 500, not 400, from the answers parser

**Found:** at the review of #1157, U993, 2026-12-01.

**The mechanism.** `answers.parse_batch` (U985) lets Python's integer limit raise inside its own error handling: a 5000 digit integer in a batch raises `AttributeError("'ValueError' object has no attribute 'msg'")`, and the service answers 500 `swipe-service-failed` with a line on standard error. Deep nesting is now answered 400.

**Measured cost.** Driven through `App.handle` with a valid token. U995's outbox builds flat answers with string fields and does not produce it; nothing is recorded either way.

**Closes when:** `parse_batch` refuses any input `json.loads` cannot read as `swipe-batch-invalid`. Ledger only.

---

## R-2262. The genres reply names the configured template while its genres come from the active copy, and the pairing limit is not exact under load

**Found:** at the review of #1157, U993, 2026-12-01.

**The mechanism.** `taxonomy` in the genres reply is `cfg.taxonomy.template` while the genres come from the active copy on the volume (`service.py`, `_genres`). The pairing limit counts failures after the store is read, so concurrent wrong posts pass the count before it is reached: of 96 concurrent wrong posts on 16 threads, 25 answered 403 before 429 began.

**Measured cost.** None measured: the phone shows the name only, and the store's five tries per code held, one phone paired from 96 posts of the right code.

**Closes when:** the genres reply names the copy it read, and the limit is taken before the store is read. Ledger only.

---

## R-2263. Every deal and playlist request copies the whole database and filters every row for a clip

**Found:** at the review of #1157, U993, 2026-12-01.

**The mechanism.** `/deal` and `/playlists` each open `rb_writer.read_only_copy`, a copy of the database, per request; the deal's clip filter resolves every scoped row's clip file.

**Measured cost.** The filter alone took 1.23, 1.40 and 1.36 s for 20,000 clip rows on this container, a fixture; the copy was not timed and no real library was measured.

**Closes when:** a deal on the real library is timed at the first attended card (#1161), and the copy is held between requests if it is slow. Ledger only.

---

## R-2264. With an ordinary library root gone, the service and the phones verbs make a fresh empty answers store and say a paired phone is not paired

**Found:** at the review of #1157, U993, 2026-12-01.

**The mechanism.** `store.open_store` makes its directory, so a library root that is an ordinary folder and has moved away gets a fresh `answers.db`: a valid token answers 401 "pair it again", `swipe phones` lists nothing as ok, `swipe pair` mints a code into it. The store's behaviour is U985's; this card adds its consumers. A root under an absent mount slot is refused `library-volume-not-mounted` by U982's guard, before the token is read, and that refusal names the library folder to an unpaired caller.

**Measured cost.** Driven with the root moved away under the running service. The documented setup, a root on a mounted volume, is refused, not reset.

**Closes when:** the store refuses to create itself under a root that held one before, or the service checks the root before reading a token. Ledger only.

---

## R-2265. Four guards of the swipe service kill no test, each covered by another layer

**Found:** at the mutation table of #1157, U993, 2026-12-01.

**The mechanism.** Measured in `docs/mutation/u993.md`, each removed alone over the whole suite: the `Bearer` scheme check (M3, any scheme's last word read as the token), the eight digit check on a code (M10), the plain row id check on a clip address (M24), and the parent check on the app's own files (M17). The other path guards are held by the composite, `docs/mutation/u993-composite.md`. No test sends a live token under another scheme, a code of another length that is a live code's digits, or a link out of the app folder; a row id that is not plain finds no index entry.

**Measured cost.** None driven: the round one reviewer found a link out of the app folder answered 404 at head, and 20 header shapes over the socket let only a live token after `Bearer` through.

**Closes when:** a test drives each guard alone. Ledger only.

---

## R-2266. A phone's label can carry text that reads as another field in the terminal listing

**Found:** at the review of #1157, U993, 2026-12-01.

**The mechanism.** `crate swipe phones` at a terminal prints each phone as `key=value` pairs joined by commas (`render.py`, `_review_item_line`), quoting nothing, and a label is the phone's own text. Pairing with the label `old, revoked_at=2026-12-01T00:00:00.000000Z` prints a live phone with a revoked time before its real one.

**Measured cost.** Driven. It needs a live pairing code, so only a phone the owner paired can do it; the JSON output is exact.

**Closes when:** the human listing quotes a value holding a comma or an equals sign. Ledger only.

---

## R-2267. Any page in a browser on the Mac, or any tailnet device, can stop pairing for ten minutes without a code

**Found:** at the review of #1157, U993, 2026-12-01.

**The mechanism.** The pairing route reads neither `Origin`, `Host` nor `Content-Type` (`src/cratekit/swipe/service.py`, `_pair`). Five wrong posts spend the live code and ten refuse every pairing for ten minutes; the in memory limit is global, not per caller.

**Measured cost.** Driven with cross site `text/plain` posts over loopback, not in a browser: five posts and the shown code answered 403, ten and a fresh code answered 429. Guessing stays bounded at five tries per code. A person pays a ten minute wait and a new code; nothing is paired or recorded.

**Closes when:** the pairing route refuses a request whose `Origin` is not the page's own, or the limit is kept per caller. Ledger only.

---

## R-2268. crate swipe playlists at a terminal prints each top level name alone, hiding the id a deal needs

**Found:** at the review of #1157, U993, 2026-12-01.

**The mechanism.** `_review_item_line` prints an item's `name` alone when it has one, so `crate swipe playlists` at a terminal shows `Crates` with no id, kind, count or child; the id `swipe deal --playlist` takes is in the JSON output only. Main's since U986; this card moved the function only, and fixed the same shape for `swipe phones` by naming the key `label`.

**Measured cost.** Driven at a terminal. The JSON output carries every id, so a person can still find it.

**Closes when:** the review set listing shows an item's id beside its name. Ledger only.

---

## R-2269. A request method the service does not route answers the standard library's HTML 501, not the contract's JSON error

**Found:** at the review of #1157, U993, 2026-12-01.

**The mechanism.** `_Handler` defines only `do_GET` and `do_POST`, so HEAD, PUT, DELETE, OPTIONS, PATCH, TRACE and CONNECT answer `http.server`'s HTML 501. A lone surrogate in an answer's title answered 500 with nothing recorded.

**Measured cost.** Driven with raw sockets. U995's client sends only GET and POST, so no phone sees it.

**Closes when:** every method answers the contract's error shape. Ledger only.

---

## R-2270. A revoked phone's waiting answers still stand and would be applied

**Found:** at the review of #1157, U993, 2026-12-01.

**The mechanism.** Revoking a phone refuses it on every route from then on, but its answers already recorded and `waiting` stay in the store, and `crate swipe verdicts --state waiting` lists them.

**Measured cost.** Driven: revoke, then `swipe verdicts`. `crate swipe apply` (#1155) landed beside this unit and reads every waiting answer, so a dislike made on a phone before it was revoked as lost can still remove a track at the next apply; not driven through `apply`.

**Closes when:** a revoked phone's waiting answers are settled `kept` with a reason at the revoke, or the applier skips them, with a test through `swipe apply`. It earns an issue: rows and files can be lost (board bar a), before #1158 applies answers with nobody at the gate.

---

## R-2271. Three service tests prove less than their names say

**Found:** at the review of #1157, U993, 2026-12-01.

**The mechanism.** `test_the_service_touches_no_rekordbox_and_no_outside_service` reads the imports of three files, while the database is reached through `deal_cli`, held by U986's own test. `test_phones_lists_and_revokes` asserts `"revoked_at=2" in` the terminal listing, which a label carrying that text would also pass. No test drives a second live service on the port.

**Measured cost.** None: the reviewer drove 39 requests across every route with the live database's bytes unchanged, `answers.db` the only file changed, no temporary copy left, and an audit hook saw no connect, lookup or process start.

**Closes when:** each test asserts what its name says. Ledger only.

---

## R-2272. Two services on one port are refused on Linux only by the kernel, unmeasured on macOS

**Found:** at the review of #1157, U993, 2026-12-01.

**The mechanism.** The server keeps the standard library's reuse of an address in TIME_WAIT, so a restart binds at once. On Linux a second live `crate swipe serve` on the same port is refused `swipe-serve-unavailable`, "Address already in use"; no test drives it, and BSD's rule on the Mac was not measured.

**Measured cost.** None on Linux. On the Mac a second service on the port would answer some requests, both over one store, which serialises its writes.

**Closes when:** the first attended card (#1161) starts the service twice on the Mac. Ledger only.

---

## R-2273. Tracks the phone's pack lets go of unanswered are held back by the Mac for fourteen days

**Found:** at the build of #1160, U996, 2026-12-01.

**The mechanism.** The pack deals up to 100 tracks ahead (`swipe/web/pack.js`),
and the Mac records each as dealt, holding it back from that phone for fourteen
days unless it is swiped. Choosing another source deletes the unanswered tracks
dealt from the old one (`Pack.switchTo`), and storage the browser clears loses
them too; neither tells the Mac, so those tracks are not dealt to that phone
again until the hold lapses.

**Measured cost.** Not driven against the service. Read from the deck's rules
in `docs/GUIDE.md`: a phone that switches source after filling its pack waits
up to two weeks to see those tracks again. Nothing is lost or written.

**Closes when:** the phone keeps another source's unanswered tracks, or the
service gains a route that releases a deal, a contract change for a later
card. Ledger only.

---

## R-2274. Every read of the phone's pack loads every clip and cover it holds

**Found:** at the review of #1160, U996, 2026-12-01.

**The mechanism.** `Pack.rows` in `swipe/web/pack.js` is a `getAll` of the one
store, which holds each track's clip and cover bytes beside its facts, and it
runs several times a swipe (the mark, the take, the top up, the read back).

**Measured cost.** On desktop Chromium with 100 tracks of real sized clips, a
read took 108 to 150 ms and materialised about 36 MB. On a phone both are
unmeasured; a slow read was what widened the race review round one found,
which is now closed by a mark kept in memory.

**Closes when:** the facts and the bytes live in separate stores, or reads go
through a cursor that leaves the bytes behind. Ledger only.

---

## R-2275. The phone's startup prune of answered rows its outbox no longer holds is held by no test

**Found:** at the review of #1160, U996, 2026-12-01.

**The mechanism.** At startup `app.js` calls `pack.prune` with the outbox's
answer ids, deleting a pack row marked with an answer the outbox lost (its
`localStorage` cleared while IndexedDB was kept). Replacing the call with a
resolved promise passes every browser scenario.

**Measured cost.** None driven. Without it such a row stays on the phone and
counts against a refused space cap.

**Closes when:** a browser scenario clears the outbox alone and reads the pack.
Ledger only.

---

## R-2276. No browser scenario holds the phone app's shell unanswered, so the worker's three second wait is held by no test

**Found:** at the review of #1160, U996, 2026-12-01.

**The mechanism.** `sw.js` serves the cached shell when the Mac has not
answered in three seconds, and keeps the late answer for next time. The
scenarios reach the cache only through an offline browser, which fails at
once, so reverting the wait passes every one of them.

**Measured cost.** Round two drove a hang: with the wait the app opened from
its cache in about nine seconds, each module import level waiting again;
without it, not at all within twenty. Not driven on a phone over a slow
tailnet.

**Closes when:** a scenario holds every shell request unanswered and reads the
app open, and one level of waiting serves the rest of that load from the cache.
Ledger only.

---

## R-2277. A hand No vocals answer cannot take the vox My Tag off a track that already carries it

**Found:** at the build of #1163, U999, 2026-12-01.

**The mechanism.** Decision 8 of idea #1148 says a hand answer outranks the model and the `vox` My Tag follows it. A No vocals answer on a row that already carries `vox`, `male vox` or `female vox` would have to remove a `djmdSongMyTag` association. The guarded writer admits no delete and no soft delete in that table (`rb_tables.REMOVABLE_TABLES` and `DELETABLE_TABLES`), and `tests/test_rb_writer_guard.py`, which no unit may edit, pins both sets and names `djmdSongMyTag` among the tables a delete is refused in even when asked for. So `swipe apply` shows such an answer as `left`, `the guarded writer removes no My Tag, so the vocal tags it carries stay`, and leaves it waiting; `metadata mytags-vocals` reads it first and never adds the tag back, but the tag already there stays, and the routing verbs that read it keep the track under `with vox`.

**Measured cost.** Driven in `tests/test_swipe_vocals.py`: a No on a row tagged `vox` and `male vox` writes nothing, the database byte identical, the answer waiting. A DJ's No vocals on a track the model called vocal does not move it out of `with vox` until the tag is taken off by hand in rekordbox. A workflow the card promised cannot finish, board bar (c).

**Closes when:** Phillip answers the question on #1163 and a card builds the chosen way: a guard widened by exactly the My Tag link table for this one removal, rehearsed and checked at an attended sitting; or an additive `no vox` value routing reads over `vox`; or the limit is accepted and documented. The waiting answers are applied by that card.

---

## R-2278. No test fails when a stopped pass's finishing rows are dropped from swipe apply's file check

**Found:** at review round two of #1156, U992, 2026-12-01.

**The mechanism.** `swipe/apply_cli.py: swipe_apply` asks the deletion pass's check before the gate when a row is offered or a stopped one finishes, and `swipe/apply.py: apply` asks it again on the write handle when either holds. Dropping `finishing` from either condition breaks no test: a pass that only finishes stopped rows would then meet the check after the gate, or not before the files move. The gap was on `main` too, where the guard was `anything`, which then meant offered or finishing.

**Measured cost.** Not driven to a failure: `finish_removed` runs the deletion pass's own checks, so a file it cannot answer still stays and is said. The cost is a refusal later than the gate says.

**Closes when:** a test drives a finishing only pass with a file the check refuses. Ledger only.

---

## R-2279. The swipe apply rehearsal places the favourites and removes the rows, but never adds the genre Favorites

**Found:** at the build of #1156, U992, 2026-12-01.

**The mechanism.** `swipe/apply.py: _rehearse_in` applies the favourites' placement (`backfill.apply`) and the removal to the scratch area's copy. The genre half, `genre_favorites.refresh_additive`, runs only on the live library, after the pass's write handle closes (`swipe/apply.py: genre_half`), through a write handle of its own, as `crate favorites add` and an adoption run it. Its adds are predicted on the read handle and digested (`favorites/add.py: predict_genre`), so the gate shows them, but they are not rehearsed.

**Measured cost.** Not driven to a failure. The genre half adds only, and a refusal there is a skip said with its reason (`swipe-apply-genre-skipped`), the placement standing, so `crate favorites refresh` adds what is owed. The conservative call was to run it as the two existing callers run it rather than open a second handle inside the rehearsal.

**Closes when:** the rehearsal runs the genre half on the area's copy too, or the genre adds move into the pass's own handle. Ledger only.

---

## R-2280. A swiped up favourite joins the month of its swipe in UTC, not in the phone's own zone

**Found:** at the build of #1156, U992, 2026-12-01.

**The mechanism.** `swipe/favourites.py: swiped_at` reads the answer's `phone_time`, which `swipe/answers.py: phone_instant` stores as a UTC instant, and the placement files the row under that instant's month (`favorites/placeholders.py: month_label`). The phone's own offset is not kept, so a swipe late on the last evening of a month west of UTC, or early on the first morning east of it, lands in the neighbouring month. `crate favorites add --date` reads a day as UTC noon, the same rule.

**Measured cost.** Not driven on a real phone. One row in the neighbouring month playlist, near a month's edge only.

**Closes when:** the batch keeps the phone's offset and the month is read in it, or Phillip says UTC is the rule. Ledger only.

---

## R-2281. A favourite undone on the phone after a swipe apply stopped past its placement is not named

**Found:** at review round one of #1156, U992, 2026-12-01.

**The mechanism.** `crate swipe apply` places the favourites first (`swipe/apply.py: _place`), then removes. When the removal refuses after the placement committed, the refusal names the placement's session (`_placed_then`) and says every answer still waits. If the favorite is then undone on the phone, the next run no longer plans it (the undo retracts it), so the track stays in All Favorites, its month and its genre Favorites, and no run names it or the session whose restore takes it out. A favourite undone while a pass runs is named (`Applied.unfavoured`); this is the stopped pass variant, the analogue of `undone_after_removal` for a placement.

**Measured cost.** Driven only with an injected refusal of the removal (round one's probe). The next `crate sync favorites` hearts a track the person undid, and nothing says so.

**Closes when:** the plan reads the swipe placement's session records, as `removed_by_swipe` reads a removal's, and names each placed row whose favorite is no longer waiting. Ledger only.
