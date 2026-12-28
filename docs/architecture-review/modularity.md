# Modularity, boundaries and coupling: deep dive

Read at commit `2e6a81278`. A "feature package" is any package under `src/cratekit` except `core`, `write` and `cli`. There are 19, with 380 modules.
The numbers come from the project's own `scripts/refactor_measure.py`, from a static import graph that counts an import inside a function and leaves
out type only imports, and from `git diff --numstat` over first parent merges. Paths without a leading folder are under `src/cratekit`.

## What is there today

**The ladder.** `tests/test_layering.py:23` names six ranks: foundation, domain, infrastructure, write, modules, cli. `core` holds the first three and
`write` is the fourth. Every feature package shares the fifth (`tests/test_layering.py:87-88`). The shell, `cli`, is the sixth.

| Rule | Held by | Today |
|---|---|---|
| No module imports a higher rank, inside a function included | `tests/test_layering.py:207`, 563 | 0 broken |
| No private name crosses a package | `tests/test_import_rules.py:909` | 0 |
| Features reach at most 25 named core modules | `tests/test_import_rules.py:75-81`, 769 | 25 of 25 |
| Features use at most 442 core names between them | `tests/test_import_rules.py:202` | 442 of 442 |
| An always on package never imports a toggleable one at the top of a file | `tests/test_import_rules.py:909` | 0, and 205 inside functions |
| No verb dangles when a toggle is off | `tests/test_import_rules.py:883`, 909 | 0 |
| No copied block of six logical lines | `tests/test_duplication.py` | allowances empty |

**What no rule looks at: one feature package importing another.** The layering check compares ranks (`if RANK[target_layer] > own_rank`,
`tests/test_layering.py:207`), and all 19 packages have the same rank, so no import between them can fail it. The import rules even carry a passing
case named `a-toggleable-package-may-import-another` (`tests/test_import_rules.py:540`). The refactor's survey had counted this coupling, 603 names,
and the unit that wrote the rules stopped printing it "since no rule reads them" (`docs/restart/u296.md:40` and 45 to 48).

The diagram shows the 13 feature packages that import each other in a cycle. Solid arrows are the order with the fewest imports against it, where a
package may import anything below it. 564 module pairs obey it. Dotted arrows point up and carry their count of module pairs. Another 12 are not
drawn.

```mermaid
flowchart TB
  vocals --> swipe --> organize --> export --> sync --> favorites --> label
  label --> analysis --> tagging --> intake --> modules --> adopt --> acquire
  label -. 11 .-> sync
  intake -. 10 .-> favorites
  intake -. 9 .-> export
  intake -. 8 .-> sync
  intake -. 6 .-> swipe
  intake -. 5 .-> label
  adopt -. 6 .-> intake
  tagging -. 3 .-> label
  acquire -. 3 .-> intake
  modules -. 3 .-> sync
```

**Toggles.** 17 in `core/profiles.py:21-45`. The one broad reader is the parser builder (`cli/__init__.py:411`), which leaves a switched off verb out.

**Verbs.** A verb is an `Entry` row in one of five `cli/registry_*.py` parts that names its module as a string, imported only when used. The larger
passes (`sync land`, `sync night`) run other verbs in the same process through `cli/tail.py:146` and read back their JSON.

## What is sound

- **Downward direction is real.** Nothing in `core` or `write` imports a feature, not even inside a function, and a planted case proves the check sees
  that trick (`tests/test_layering.py:412`).
- **88 percent of the imports between features already follow one order**, 564 of 640 module pairs. The same order is also the best one, or within
  three imports of it, at every past commit I measured since mid October. The order exists. Nobody holds it.
- **Six packages are clean.** `deletion` imports no other feature. `backup`, `master`, `session`, `setbuilder` and `skills` are imported by none.
  `setbuilder` uses nine other packages and adds nothing to the cycle, which is the shape a new feature should copy.
- **The verb table is declarative and proven per verb.** Eight conformance checks run over every landed verb (`tests/test_cli_contract.py:935` on).
- **Important populations are derived.** `tests/test_rehearsal_coverage.py` takes "every verb that writes the database" from the registry.
- **The state file inventory forces decisions.** An entry with no fork answer fails the build (`tests/test_fork.py:336`), and so does a module that
  builds its own path under a state root (`tests/test_config.py:1037`).
- **Injection is used where it matters most.** The phone service never imports the dispatcher. It is handed one by `cli/swipe_serve.py:71` as the
  `Wiring` dataclass (`swipe/auto_apply.py:145`). MOD-1 asks for the same pattern in the landing.
- **Shared plumbing has one home.** The job artifact store is `core/jobs.py:932`, and 61 modules write their record through one atomic writer,
  `core/config.py:906`.
- **The menu bar app is a true boundary.** It starts `crate` as a process and decodes JSON (`app/Sources/CrateEngine/CrateRunner.swift:101-103`), and
  `tests/test_app_fixtures.py` writes its fixtures from the real verbs.
- **Splitting the registers per package worked.** Of 1,173 merges since 2026-11-28, 177 had a textual conflict. The pins were in 10 of those and
  `cli/registry_later.py` in 7, against 57 for `docs/GUIDE.md`.
- **Almost no dead code.** Of 9,601 top level definitions, 55 are named by no other source text, about 0.3 percent of the lines. Strings counted as
  uses, so the registry's dotted names are covered.
- **Nothing shows delivery slowing today.** 160 merges with source changes landed in the last 14 days. The findings are about where the trend leads.

## Findings

### MOD-1. Nothing holds the direction between features, and in twelve weeks the features grew one cycle of 83 modules

- **Severity:** HIGH
- **Status:** NEW. No document sets a direction. `docs/DEVELOPING.md:154-157` accepts one such import in passing (`analysis` takes `drift` from
  `intake`). In September R-248 assumed the opposite, with no test: "`label` cannot import a sibling feature package"
  (`docs/ledger/R-0157-R-0286.md:3745`).

**Evidence.** The same reading at six commits. "Against the order" is the fewest imports that must point up under the best possible order of packages,
computed exactly for each commit.

| Date | Commit | Lines | Module pairs across features | Against the order | Largest cycle | Packages in it | Names from other features | Names from `core` |
|---|---|---|---|---|---|---|---|---|
| 2026-09-08 | `0285aaedc` | 83,807 | 24 | 0 | 2 | 1 | 63 | 155 |
| 2026-10-01 | `6712d7b1c` | 131,495 | 93 | 8 | 2 | 1 | 196 | 297 |
| 2026-10-15 | `dfb63f289` | 175,627 | 238 | 24 | 25 | 6 | 432 | 333 |
| 2026-11-25 | `147574d` | 195,379 | 381 | 41 | 51 | 7 | 636 | 432 |
| 2026-12-12 | `6c4985332` | 234,200 | 509 | 57 | 60 | 8 | 803 | 438 |
| 2026-12-28 | `2e6a81278` | 273,128 | 640 | 76 | 83 | 10 | 929 | 442 |

The features were close to clean until October, and I found no decision to change that. Since the refactor epic U290 ended on 2026-11-25 the code grew
40 percent, the coupling no test holds grew 46 to 85 percent, and the one column a test holds, the last, grew 2 percent. What is held stays put. What
is only counted, or not counted, drifts. Today's cycle is `intake` 24 modules, `sync` 17, `swipe` 10, `organize` 9, `export` 8, `label` 6, `tagging`
4, `adopt` 2, `favorites` 2, `modules` 1. The next largest have 11 and 6, inside `core` and `cli`.

**It is hidden.** With top level imports only, no cycle crosses two features. Across the whole source 558 module pairs are joined only by an import
inside a function, and 703 of the 902 such statements give no reason. Taken one at a time, 45 pairs would close a cycle if moved to the top, 83 are
forced by the toggle rule (five are both), and 435 have neither excuse, though moving all 435 at once would close one of 25.

**What it costs already:**
- *The import graph cannot tell verbs apart.* A verb must be rehearsed again when its write code changes (U1092). Each of the 36 verbs I traced
  reaches 290 to 311 modules and about 166,000 lines, 61 percent of the source, whether it is `repair rows` or `sync pair`. So the list of write code
  is kept by hand (MOD-2). With the 76 upward imports gone `repair rows` reaches 31,000 lines, `adopt move` 52,000 and the median verb 92,000. This is
  reach, not proof that the code runs.
- *Words are copied to avoid an import.* `sync/mark_record.py:36` repeats a prefix "rather than imported". `cli/jobs.py:568` rewrites
  `sync/playlists.py:355`, "copied rather than imported to keep the export writer out of reach". About 28 comments say something like this, and
  `docs/solutions/` now teaches it: "write the small reading again over a clean dependency and pin the two to agree in a test"
  (`integration-issues/a-lazy-import-in-a-verb-module-is-still-an-edge-the-export-guards-walk.md:48`).
- *More changes cross features.* Merges touching two or more feature packages went from 34 to 43 to 52 percent over the last three periods of ten to
  fourteen days. The share touching three or more packages of any kind did not rise (44, 45 and 37), so read this as an early sign and not as proof.

**Why it matters as the code grows.** A module in the cycle cannot be understood, tested, moved or switched off without the other 82, and it already
spans ten of the nineteen packages. When it holds every large feature, no list of what a change can affect is shorter than "everything".

**Recommended fix.** Hold the direction first, then break the cycle a step at a time.

1. *The rule.* Add this beside `CORE_INTERFACE` in `tests/test_import_rules.py`, with an `upward` reading in `scripts/refactor_measure.py` that counts
   imports inside functions as the layering test does:

   ```python
   PACKAGE_ORDER = (  # bottom to top, an import may only point down
       "deletion", "acquire", "adopt", "modules", "intake", "tagging", "analysis",
       "label", "favorites", "sync", "export", "organize", "swipe", "vocals")
   NEVER_IMPORTED = {"backup", "master", "session", "setbuilder", "skills"}  # a new feature starts here
   CYCLE_LIMIT = 83  # moves down only
   ```
2. *The allowance.* Today's 76 module pairs are 162 names, 89 of them in `intake`. Freeze them in a new `tests/ratchets/direction/`, since the
   imports folder must stay empty (`tests/test_import_rules.py:896`). `over_allowance` and `pruned` (`scripts/refactor_measure.py:385`, 399) fit it.
3. *Break it in this order.* I removed upward imports greedily and measured after each step. Twelve steps and 17 module pairs take the cycle from 83
   to 21, and 18 of those 21 are inside `intake` alone.

| Step | The import to end | What it is for | Cycle after |
|---|---|---|---|
| 1 | `intake/rehearsal.py:521` to `swipe.apply` | `files_removed`, 16 lines | 66 |
| 2 | `adopt/filing_rule.py:60` to `intake.land_native` | `gap_changes`, 12 lines | 63 |
| 3 | `modules/outbound/sets.py:47` to `sync.playlists` | `is_swept_name`, `taken_ids`, 15 lines | 61 |
| 4 | `sync/pair_discover.py:189` to `swipe.marks` | `recorded_playlists`, 17 lines | 59 |
| 5 | `intake/land_native.py:1031`, 1279, 1350, 1424 to `favorites.backfill` | a real step of the landing | 58 |
| 6 | `intake/missing_cli.py:1231`, 1329 to `export.set_left_out` | `on_set`, `close`, 51 lines | 57 |
| 7 | `sync/mark_cli.py:676`, `export/set_proof.py:165` to `organize.account` | `intake_by_pass`, 22 lines | 40 |
| 8 | `intake/cli.py:184`, 272, 335 to `label.cli` | three account readers, 94 lines | 36 |
| 9 | `export/set_proof.py:318` to `organize.filing` | `folder_of_each`, 18 lines | 35 |
| 10 | `intake/native.py:888`, 1176, `intake/land_native.py:1033` to `sync.twins` | a real step of the landing | 27 |
| 11 | `intake/land_native.py:1186`, `intake/land_cli.py:1043`, `intake/cli.py:612`, `intake/missing_cli.py:1231` to `export.set_cli` | the set archive under a landing | 22 |
| 12 | `intake/set_playlist.py:206` to `export.set_common` | `plain_words`, 18 lines | 21 |

About nine of the seventeen are small helpers in the wrong module. Steps 5, 10 and 11 are real: the landing calls features above it so that their rows
join its commit. Turn those round. Let `intake.land_native` take a tuple of riders, each with `plan`, `write`, `recheck` and `payload`, and let the
shell hand it the favourites, the twins and the set archive, as `cli/swipe_serve.py:71` hands over `Wiring`. Verify with the rule, the limit, and
unchanged verb output and rehearsal digests.

**Effort:** S for the rule, the allowance and the limit. S to M for the helpers. M for the riders. **Risk of ignoring it:** the starting allowance
grows. It would have been 24 in mid October, 41 in late November and is 76 now. The landing, which writes the library, sits at the centre of it.

### MOD-2. Every other way to share code has been closed, so shared code moves sideways into features

- **Severity:** MEDIUM. It drives MOD-1, and a direction rule without this fix would only bring copying back.
- **Status:** NEW as a whole. Each placement is KNOWN AND ACCEPTED (U331, `docs/DEVELOPING.md:151-156`), and R-1746, open, warned that the ceiling
  punishes giving a helper one home.

**Evidence.** The ways to share a helper were closed one after another, each for a good reason:
1. *Copying.* In September builders copied a helper up to six times and would not reach across (R-240, R-248, R-274). All three name "one module in
   `core`" as the honest home. The duplication test now refuses copies.
2. *Core.* The interface has 25 places and 25 modules. The ceiling has 442 places and 442 names. It "moves down only"
   (`tests/test_import_rules.py:117-118`), yet since it reached 432 on 2026-11-24 it has gone up nine times and never down. It works as an approval
   gate, which is useful, and not as a ratchet.
3. *What is left* is another feature, or the shell:
   - `rehearsal` went from `core` to `intake`. R-1891 gave the reason on 2026-11-22, it "has no other feature package user". Today 45 modules in nine
     other packages, the shell included, import the family that grew around it. U1092 put the rehearsal rule there too, "since core's interface list
     is at its cap of 25" (`docs/restart/u1092.md:5`).
   - `swipe/store.py:208-213`: the phones' answers inherit from the review queue's class "only for its `core.private_store` base", because
     `private_store` is off the list.
   - `cli/restore_prune.py:12-13` and `cli/tag_writes.py:38-39`: code placed in the shell to avoid a new core name.
   - `docs/restart/r2140.md:8`: a safety check asked for in `account_binding` went into a verb instead.

181 of the 380 feature modules (48 percent) are now imported from another package. `acquire.match` serves 39 modules in 10 packages, `label.catalogue`
and `modules.outbound.account` 24 each. That is a shared layer without a name, while `pool` and `taxonomy_word` each hold one of the 25 places and
serve one feature package.

**The write fingerprint is as wide as this.** `WRITE_SOURCES` names seven whole packages (`intake/rehearsal_verbs.py:55`, spelled again at
`intake/land_cli.py:1072`), 53 percent of the source. Of 196 merges since 2026-12-10 that changed source, 161 (82 percent) touched one of them, so
nearly every update makes every verb unproven again. That is safe and deliberate ("a wider net rehearses more, never less"). It is also kept by hand
in the other direction: a verb whose code lives elsewhere must add its own module. Of the 33 verbs on the rule three do not name even their handler
(`cli/verbs/route_inbox.py:39`, `cli/verbs/route_pending.py:43`, `cli/verbs/route_resort.py:36`). Their write engines are in `write`, so I found no
unguarded write, only a list that no general test holds.

**Why it matters as the code grows.** Every helper that two features share must raise an argued ceiling or land in a feature. The second is easier, so
features become each other's library.

**Recommended fix.** Add one rank, `shared`, between `write` and `modules` in `LAYERS`, for packages that serve features and are not core. They may
import `core` and `write` and nothing above.
- `cratekit.rehearse`: the six `intake/rehearsal*.py` modules and `intake/file_steps.py`, 2,595 lines. They import a feature in two places only,
  `intake/rehearsal.py:521` and `intake/rehearsal_scoped.py:256`. Pass both in.
- `cratekit.account`, the session with the streaming account and what reads it: `acquire/provider_session.py`, `account_binding.py`, `adapter.py` and
  `listing.py`, `label/catalogue.py`, `modules/outbound/account.py` and its `service.py`, 4,152 lines. Together they need no other feature, but for
  one annotation that names `label.registry`. The readers inside `label/cli.py` and `intake/cli.py` follow with MOD-3.

Simulated on the graph, these moves alone take the imports that point up from 76 to 56 and the cycle from 83 to 66. Count names for `shared` as for
`core`, one list per package. After MOD-1, derive `Verb.sources` from the verb's imports and delete the hand lists.

**Effort:** M for the two packages, mostly import lines and pins. S for the derived sources, later. **Risk of ignoring it:** the count stays near 442
and looks healthy while the real shared layer grows out of sight.

### MOD-3. Engines live in command modules and are used as libraries

- **Severity:** MEDIUM
- **Status:** NEW

**Evidence.** The registry names 125 handler modules with 63,780 lines, 23 percent of the source. 33,066 of those lines are functions and classes that
take neither the command context nor a parser. 26 of the 125 are imported by another package, in 104 module pairs, 83 of them from a feature package:

| Command module | Other package importers | What they come for |
|---|---|---|
| `intake/cli.py` | 22 in 6 packages | `list_playlist_readable` (249), `thawed` (141), `queue_playlist` (866) |
| `acquire/match_cli.py` | 19 in 6 | `library_view` (689), `library_template` (684), `adjudicate` (357) |
| `intake/missing_cli.py` | 11 in 5 | `job_reports`, `synced_name`, `held_back` (1490) |
| `sync/mark_cli.py` | 6 in 5 | the marking engine: `plan_pass` (1114), `apply_pass` (1561), `owned_whole` (624) |

`organize/account.py` is the clearest case. It plans and applies the account's marks by calling `mark_cli.pass_name_of`, `plan_pass` and `apply_pass`
(lines 172, 174, 223), so one feature runs another's command file as its engine. The handler in `sync/mark_cli.py` starts at line 1663 of 1,723. The
right shape is known here: eight of the ten recent verbs in MOD-5's table put the engine in its own module, as `intake/unland.py` beside
`intake/unland_cli.py`.

**Forwards hide it further.** `intake/land_cli.py:71` answers any unknown name from `land_native`, so callers write `land_cli.ask_then_write` for a
function that is not there. The test that proves every commit was opened for writing cannot follow two paths for this reason and lists them by hand
(`tests/test_write_intent_guard.py:37`, 42).

**Why it matters as the code grows.** Each new caller (the app, the phone, the night pass) drags in parser and gate code or goes through argv (MOD-4).

**Recommended fix.** One more rule in `tests/test_import_rules.py`: a module the registry names is imported by the shell and its own package only,
with today's 83 pairs as the allowance. Then move the engines with no change of behaviour, to `intake/listing.py`, `acquire/library_view.py` and
`sync/marking.py`, and call the landing's names where they are defined. The first two clear nearly half of the 83.

**Effort:** M. **Risk of ignoring it:** the parser file of one verb becomes the product's internal interface.

### MOD-4. Passes run verbs through argv and read their JSON by string key

- **Severity:** MEDIUM
- **Status:** KNOWN AND ACCEPTED (U152, U190). `cli/tail.py:3-5` gives the reason: each step runs "under its own run and gates, so nothing a step
  decides is decided again here".

**Evidence.** `cli/tail.py:146-161` builds an argument list, runs the dispatcher with `--output json` and returns a dictionary, or `{}` when the text
is not JSON. Callers include `cli/sync_land.py:1010`, 1415 and 1530, `cli/sync_pair_step.py:234`, `cli/sync_night.py:986`, `cli/land_set.py:235` and
`cli/sync_bandcamp.py:158`. The eight modules that chain verbs hold 7,725 lines and 608 reads by string key over 161 distinct keys, some of them of
run records. 424 of the 608 are `.get`, so a renamed key reads as `None` and not as an error, unless a test drives that path. Context is lost too: a
nested pass writes no progress events (R-2089, open). The pass is reused the same way. `cli/verbs/intake_playlist.py:216-236` builds `sync land`'s
parser, rewrites the run's verb and argv in place, parses a made up argument and calls the pass.

**What still stands.** Running the real verb gives one gate, one record and one refusal per step, and a pass can resume anywhere. Keep that.

**Why it matters as the code grows.** Every new step adds keys that nothing checks from both sides. The Swift app has fixtures that hold its decoders
to the verbs. The Python passes have none.

**Recommended fix.** Keep the dispatch and give the answer a type. Beside each verb a pass runs, put a small frozen dataclass with `from_envelope`,
which refuses on a missing key. Begin with the three calls in `cli/sync_land.py`. Hold it with one test that feeds each verb's conformance envelope to
its reader. Give `sync land` a function that takes options.

**Effort:** M, one verb at a time. **Risk of ignoring it:** a renamed field becomes a quiet "nothing to do" in an unattended night pass.

### MOD-5. A new verb means about twenty five files, and several of the registers could be derived

- **Severity:** MEDIUM
- **Status:** NEW. The installation half of one row below is KNOWN AND OPEN (R-2753).

**Evidence.** Over all 157 unit merges since 2026-12-01 that changed source, the median is 22 files (41 at the ninetieth percentile), 5 of them
source, in 3 packages. 57 percent touched a ratchet or pin file. Ten recent units that each added a verb (two files of another kind in U1125 and in
U1101 are in the total only):

| Unit and verb | Kind | Files | Source files, packages, lines added | Tests | Pins | Docs | Unit records |
|---|---|---|---|---|---|---|---|
| U1203 `tag measure` | read only | 25 | 11 in 5, 1,846 | 2 | 4 | 1 | 7 |
| U1103 `report tag-writes` | read only | 26 | 9 in 3, 690 | 6 | 1 | 1 | 9 |
| U1171 `inbox split` | gated | 33 | 13 in 3, 1,404 | 5 | 3 | 3 | 9 |
| U1156 `intake unland` | gated | 23 | 6 in 4, 856 | 2 | 3 | 2 | 10 |
| U1142 `playlist add` | gated | 26 | 7 in 4, 1,187 | 5 | 4 | 3 | 7 |
| U1135 `intake land-set` | chain | 21 | 7 in 3, 643 | 3 | 1 | 3 | 7 |
| U1125 `tag peak` | gated | 68 | 26 in 8, 1,800 | 22 | 4 | 2 | 12 |
| U1117 `adopt backfill` | gated | 38 | 14 in 4, 889 | 5 | 2 | 2 | 15 |
| U1101 `restore prune` | gated | 36 | 14 in 3, 326 | 6 | 3 | 3 | 8 |
| U1097 `playlist redate` | gated | 21 | 8 in 3, 1,303 | 4 | 1 | 2 | 6 |

All ten touched a registry part, `tests/test_cli_contract.py` and `docs/GUIDE.md`. All seven gated ones touched `cli/gate_names.py`.

**The checklist as it stands.** "Enforced by" names the test that goes red without the edit.

| Edit | Where | Enforced by | Could be derived |
|---|---|---|---|
| **(a) A read only verb** | | | |
| Handler module and `Entry` row | `cli/registry_later.py`, 1,395 of its 1,500 lines used | `tests/test_cli_contract.py:835`, 850 | no |
| A sample command line, one of 160 in one table | `tests/test_cli_contract.py:972` | the conformance tests | could sit beside the verb |
| A place in the guide, with its flags | `docs/GUIDE.md` | `tests/test_docs_current.py:251`, 258 | the flag list |
| Each new refusal word | `REASONS`, `core/cause.py:544` | an unknown reason is refused | no |
| The same word again | `tests/_pinned_reserved_populations.py` | `tests/test_reserved_causes.py:3345` | yes |
| Every hyphenated literal in the module | `tests/ratchets/reserved_causes/`, 4,976 lines | the same test | yes, it restates the source |
| New terms | `CONCEPTS.md` | **nothing** | no |
| **(b) A gated verb that writes the database, all of (a) and** | | | |
| The gate's plain name | `cli/gate_names.py:18` | `tests/test_gate_names.py:19`, 24 | yes, a field of `GateSpec` |
| Why the sample misses the gate, then the gate again | `tests/test_cli_contract.py:1669`, 2466, the same 23 names | 2484 | drop the second list |
| Its kind of rehearsal | `tests/test_rehearsal_coverage.py:42`, 33 names | the same file | yes, a field of `Entry` |
| `VERB`, `classify`, the digest, `--rehearse` | the handler | the same file | partly, MOD-6 |
| Its own code in the write fingerprint | `Verb.sources` | six suites for some verbs, **no general test** | yes, after MOD-1 |
| The capture it takes | `tests/test_write_session.py:1871` | the same test | no, a decision |
| A write path the trace cannot follow | `tests/test_write_intent_guard.py:25` | 165 | fewer after MOD-3 |
| A file it tags, renames or trashes | `tests/test_music_file_writers.py` | the same file | no, a decision |
| A queued worker | `cli/handlers.py:41` | `tests/test_handlers.py:84` | no |
| Its name in the rule's prose | `CLAUDE.md` | **nothing** | yes |
| **(c) A new state file** | | | |
| Root, path, why, snapshot role, fork answer | `core/state_files.py:331` | `tests/test_config.py:242`, 387, 1037, `tests/test_fork.py:336` | no, decisions |
| Reader, version constant, refusal, lock | the owning module | nothing common | yes, one record helper |
| Whether a rehearsal copies it | `intake/rehearsal.py:45`, 65 | **nothing asks** | yes, a field of the entry |
| Whether a rehearsal watches it | `intake/rehearsal_scoped.py:243` | **nothing asks** | yes, a field of the entry |

**Counter evidence.** Nearly every edit is enforced, so the cost is time and not mistakes, and the pins rarely conflict.

**Why it matters as the code grows.** The registers do not shrink with practice, and two rows of (c) can be wrong in silence: a library file is copied
into every rehearsal unless listed, and an installation file is not copied unless listed.

**Recommended fix.** In order of value: put the plain name on `GateSpec` and the kind of rehearsal on `Entry`, and delete two tables. Add two fields
with no default to `StateFile` for the rehearsal, as `fork` has none. Let a command write the pin files and review the diff. Drop
`EXPECTED_UNREACHABLE_GATES`. Verify by adding a throwaway verb and counting the files.

**Effort:** M in all, each step S. **Risk of ignoring it:** none to a user, a steady tax on every card.

### MOD-6. Three verdict engines answer one rehearsal question, and they already disagree

- **Severity:** MEDIUM
- **Status:** NEW. One effect is KNOWN AND OPEN as R-2866, a pair plan the app can never approve.

**Evidence.** What requires a rehearsal has one definition (`intake/rehearsal_rule.py:131`). What the kept rehearsals say has three:
`intake/rehearsal_verbs.py:87`, `intake/rehearsal_scoped.py:67` and `intake/land_cli.py:1433`. Around them stand four wrappers
(`intake/rehearsal_ask.py` and `rehearsed.py` in `favorites`, `tagging` and `organize`) and two separate paths (`swipe/apply.py:825`,
`intake/unland.py:551`). I put one stand in plan that needs no rehearsal to all three, in a scratch folder with no library:

| What was kept | `rehearsal_verbs` | `rehearsal_scoped` | the landing |
|---|---|---|---|
| nothing | `skipped` | `none` | `skipped` |
| this plan, under older write code | `differs-in-writes` | `differs-in-writes` | `equal` |
| this plan, under today's code | `equal` | `equal` | `equal` |

The second row matters. The app may apply over `equal` and not over `differs-in-writes` (`intake/rehearsal_verbs.py:43`), so the same facts let it
apply a landing and stop it applying a pair. The landing asks `requirement.required` before it compares the write code
(`intake/land_cli.py:1460-1463`) and the other two do not. The first row has no effect today, since `intake/rehearsal_scoped.py:160` asks the rule
before the verdict. Every difference I found fails to the safe side.

**Why it matters as the code grows.** Nine units have changed these rule files in three weeks. A correction has to be made three times, and the one
for two rehearsals kept in the same second is in one engine only (`intake/rehearsal_scoped.py:81`).

**Recommended fix.** Inside the new `cratekit.rehearse`, one `verdict(requirement, kept, digest, lines)` that is handed the kept records, so "by
digest" and "by scope" become two ways to look up and not two judgements. The landing adds only its reading of a difference in paths. First step: a
test that puts the table above to all three. It fails today on two rows. This would close R-2866.

**Effort:** M. **Risk of ignoring it:** the next change to the safety rule reaches two engines of three.

### MOD-7. Long files are back, and a few change for many unrelated reasons

- **Severity:** MEDIUM
- **Status:** KNOWN AND OPEN (R-2034, R-2078). R-2078 records that no further card is filed for size.

**Evidence.** U290 ended on 2026-11-25 with one file over 1,500 lines. There are 20 now, 17 outside the pair engine. Length is a weak sign alone, so
this counts the distinct units that changed each file since then, and the jobs it does:

| File | Lines | Units | What it does |
|---|---|---|---|
| `cli/sync_land.py` | 2,249 | 26 | the pass, resume, the rekordbox guard (337), owned playlists (684), mirror downloads (1138), the `--only` filter (1231), download (1498), attended endings (1599), the staging folder's guard (1719), one recording (1819) |
| `intake/land_native.py` | 1,545 | 22 | planner (919), set archive (1181), owned hearts (1269), classification (1468), the gate's screen |
| `intake/land_cli.py` | 1,545 | 17 | two media (566, 851), set archive (1039), the rehearsal engine (1199 to 1526) |
| `organize/mirror_edits.py` | 1,730 | 17 | genre edits (266), band moves (754), Peak moves (867), favourites (1046), inbox (1117), the write (1295) |
| `sync/removed.py` | 1,571 | 14 | not read closely |
| `sync/mark_cli.py` | 1,723 | 9 | an engine and its command (MOD-3) |
| `intake/native.py` | 1,637 | 9 | the native plan and `apply_rows` (835), one function of 250 lines |
| `modules/tools/backup.py` | 1,919 | 8 | `run_backup` (1251) is 317 lines, `_plan_files` (702) 153 |
| `sync/twins.py` | 2,056 | 7 | folders and homes (88), backfill (555), moves (1532), landing twins (1831) |
| `write/rebuild.py`, `cli/setup.py`, `core/review.py` | 1,658, 1,678, 1,597 | 6, 3, 3 | one job each, long and stable |

Leave the last row alone, and `cli/gates.py` (1,560 lines, 10 units), which is also one job. `core/cause.py` (41 units) and `core/state_files.py` (27)
change often because they are tables, see MOD-10.

**Why it matters as the code grows.** Parallel builders are the working method here, and two cards that share a file wait for each other. 13 percent
of the unit merges since 2026-12-01 touched `cli/sync_land.py`. The pair engine shows the end state: 20 open pull requests, all of them editing
`sync/pair_plan.py`.

**Recommended fix.** Split by reason to change, not by length. From `cli/sync_land.py` take the staging guard, the mirror downloads, the attended
endings and the recording choice, each already a run of functions. Take the rehearsal engine out of `intake/land_cli.py` (MOD-6) and the riders out of
`intake/land_native.py` (MOD-1). Hold it with a list of today's long files that may only shrink.

**Effort:** L in all, S to M per file, each when a card is about to work there. **Risk of ignoring it:** queues on the same few files.

### MOD-8. A toggle hides a verb. It does not switch a feature off

- **Severity:** LOW
- **Status:** KNOWN AND OPEN for the homes (R-2040, R-2044). KNOWN AND ACCEPTED for `web` and `desktop` (`CUT.md:26-27`).

**Evidence.** With `labels` off, 12 verbs leave the command line and `intake/cli.py:184` still imports `label.cli` to read any playlist. 33 modules
outside `label` import it whatever the toggle says. 97 of the 160 verbs have no toggle. `web` and `desktop` gate nothing, no source file imports
`fastapi`, `uvicorn` or `webview`, and the `all` extra still installs them (`pyproject.toml:145`).

**Why it matters as the code grows.** The rule that such imports sit inside functions forces 83 hidden pairs and so helps hide MOD-1. The project's
own count of these imports went from 109 to 205 since 2026-11-21.

**Recommended fix.** Say in `core/profiles.py` that a toggle is a presentation setting. Move the account reading out of `label` (MOD-2) and most of
the 33 go. Ask again whether the two extras stay, a choice of 2026-08-24, before the Swift app. **Effort:** S. **Risk of ignoring it:** low.

### MOD-9. Split modules read their parent at call time, which is one module in several files

- **Severity:** LOW
- **Status:** KNOWN AND ACCEPTED (U300, U329, `docs/DEVELOPING.md:296-349`)

**Evidence.** The guarded writer, the session and the restore are 23 files and 11,138 lines. A part reads its parent through `_writer()`, `_session()`
or `_restore()` about 130 times, so that a test patching the parent is seen (`core/rb_call_time.py:14`, `core/session_call_time.py:14`,
`core/restore_perform.py:35`). Each returns a bare module and there is no type checker, so a wrong name fails only when its line runs. The writer's
family is a cycle of 11 modules and the session's one of 6. The files read well and are guarded by name (`tests/test_split_modules.py`), so this is
fine for a write path that should rarely change. It is a file split, not a decomposition.

**Why it matters as the code grows.** Each new part adds names that only a run can check, on the code that writes the library.

**Recommended fix.** Do not use the pattern for new code. Pass the collaborator in, as `Wiring` does. If a type checker is added, start here.
**Effort:** S. **Risk of ignoring it:** low while there are three such families.

### MOD-10. Two central tables in core hold mostly feature facts

- **Severity:** LOW
- **Status:** KNOWN AND ACCEPTED (KTD21 for the state files, KTD25 for the refusals)

**Evidence.** 181 of the 333 entries of `REASONS` (`core/cause.py:544`) are spelled in just one feature package and 35 in several. 63 of the 129 rows
of `STATE_FILES` (`core/state_files.py:331`) are named by one feature and 15 by several. One closed table is why a word cannot mean two exit codes and
why a restore knows every file, and rows rarely conflict, so I would keep both for now.

**Why it matters as the code grows.** `core` can never settle while feature facts live in it. 40 and 26 merges changed these two files since 25 November.

**Recommended fix.** When either file passes about 2,000 lines, let each package declare its rows in a data only module and let `core` assemble them
under the same tests. **Effort:** M, later. **Risk of ignoring it:** low.

### MOD-11. A few ideas have two or three designs

- **Severity:** LOW
- **Status:** NEW

**Evidence.** *Keeping a plan between two commands* has three: `RunState.frozen` (`cli/gates.py:552`), used by four verbs that each write their own
freeze and thaw, `sync/held_plan.py` with a closed codec and 30 days (line 34), and `organize/mirror_frozen.py` with a version constant at 9 and 7
days (lines 41, 44). *A small JSON record* is read and written by 60 modules, 45 with their own version constant, and only 13 use the shared
`config.read_json` family. *Artifacts* means a job's reports in four packages and "every file a run creates" in `sync/artifacts.py`.

**Why it matters as the code grows.** Each new gated verb or state file picks one design or writes another, and a fix to one does not reach the rest.

**Recommended fix.** Make `sync/held_plan.py` the one way to hold a plan. Add one record helper (path key, version, reader, refusal) and use it for
the next new state file, moving old ones only when touched. Rename `sync/artifacts.py`. **Effort:** M. **Risk of ignoring it:** a fourth design.

### MOD-12. Small leaks at the edges

- **Severity:** LOW
- **Status:** NEW

**Evidence.** The dispatcher looks up feature modules by name in `sys.modules` (`cli/__init__.py:608`, 652, 691, 698, 718) and lists 13 verbs (942).
`cli/exit_codes.py:11-12` says nothing in `src/` reads its table, and five modules do (`session/restore_cli.py:38`). `MODULE_PACKAGES`
(`tests/test_layering.py:97-106`), which guards strings that name a feature, leaves out `organize`, `session`, `skills` and `modules`. Nothing uses
the gap.

**Why it matters as the code grows.** Each is edited by hand as features are added, and only the list of 13 verbs has a test behind it.

**Recommended fix.** Let a module register its end of run line with the dispatcher. Derive `MODULE_PACKAGES` from the folder. Fix the docstring.
**Effort:** S. **Risk of ignoring it:** low.

## What breaks first at scale

1. **Knowing what a change can affect.** The cycle went from 2 modules to 83 in twelve weeks. The write fingerprint, the export guards and a
   reviewer's own reading all drift towards "everything" (MOD-1, MOD-2).
2. **The landing.** It sits at the centre of the cycle, gains a step from each feature and writes the library (MOD-1, MOD-7).
3. **The unattended passes.** Each new step adds string keys that nothing checks from both sides (MOD-4).
4. **The rehearsal rule.** Three engines must change together, and already do not (MOD-6).
5. **The cost of a card.** Five registers per verb are affordable at three new verbs a week, today's rate, and not at fifteen (MOD-5).

**The target structure.** A rank may import any rank below it and nothing may point up. `workflow` is for later. When the passes leave the shell they
are handed the dispatcher, as the phone service is today.

```mermaid
flowchart TB
  shell["cli: dispatcher, gates, rendering"] --> passes["workflow, later: sync land, sync night, tail"]
  passes --> leaves["never imported: backup, master, session, setbuilder, skills, new features"]
  leaves --> ordered["ordered features: vocals at the top, deletion at the bottom"]
  ordered --> shared["shared: rehearse, account"]
  shared --> write --> core
```

**What to do before scaling, in order.** First the direction rule, its allowance and the limit (S). Then the misplaced helpers (S to M). Then
`cratekit.rehearse` with one verdict in it, and `cratekit.account` (M). Then the landing's riders (M). None of these changes what a verb does, except
that one verdict replaces three. The rest can wait until a card is already in the file.

## Not checked

- The pair engine, `sync/pair_*.py` and `modules/outbound/pairs.py`, is counted in every total but judged in its own note, [the playlist sync engine](sync-pair-engine.md).
- Which code truly runs for a verb. Reach is read from imports, so it overstates.
- The effort of the moves is my estimate. I simulated the graph and moved no code.
- The 28 copied words and the 703 unexplained imports were found by pattern. I opened a sample. Some of the 703 may be there for start up time.
- Modularity inside the Swift app and the phone's JavaScript, and `sync/removed.py` beyond its size and churn.
