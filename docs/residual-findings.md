# Residual findings

Findings that are accepted but not yet fixed. The Definition of Done requires
this file to be current before each merge, so a known problem is a recorded
decision rather than something a future reader has to rediscover.

Each entry says what was found, why it was not fixed here, and what closes it.

The older findings are archived by number range in `docs/ledger/`, every entry
byte for byte as filed, and `board.py residuals --search WORDS` searches them
all. An amendment to an archived entry is made in its archive file.

---

## R-2899. A night refused for a drive away spends its three retries about three hours after the refusal, so a drive plugged in later that morning still waits for a person or the next night

**Found:** at the review of #1702, U1199, 2026-12-22.

**The mechanism.** The retry keeps U1140's count, three tries an hour apart, and a drive away takes one each time (`cli/night_retry.py`, `TRIES`). On a Mac that stays awake a night refused at 03:17 has spent them by 06:17, though its budget window runs to noon and the agent carries up to six slots. The card asked for the same count, so it was kept.

**Measured cost.** Driven on the suite's stand in: away at the firing and at three hourly retries, then attached before the fourth slot, the retry answers that no try is left and no pass runs. The pass is then run by hand, as it was before the retries.

**Closes when:** a try is spent only while it can still matter, for example a drive away taking none and the window's last hour alone ending the retries, if a sitting's record shows nights spent this way. Ledger only.

---

## R-2900. A credit holding brackets of its own is misread in two rare spellings, an unbalanced title beside it and a cut named in a word the version list lacks

**Found:** at the second review of #1704, U1200, 2026-12-22.

**The mechanism.** Two edges of the nested reading. `Tide Line (feat. Mira (Sund)) (Live]` does not balance, so its credits are read flat and none is found, while its head balances alone and yields one; `Wanted.addresses` sees the two differ and composes no other spelling. And a nested credit is kept as a version only when it holds a word of the version list, so `(feat. Mira (Nightwave Dubplate))` is dropped as a credit.

**Measured cost.** Driven through `crate match run` on made up titles. The first is listed as `missing` where a deletion recorded as `(Live)` used to suppress it, so a deleted track is offered for download again. The second reads the plain file as `exact`, where it used to read as `missing`, so that cut would not be fetched. No provider row of either shape was found.

**Closes when:** the credits of a head are read with the balance of the whole spelling, and a nested credit that names an unknown cut asks a question. Ledger only until a real row of either shape is seen.

---

## R-2901. The set builder reads a title whose mix name holds brackets of its own as having no version, so it is not matched to the same track spelled plainly

**Found:** while building #1704, U1200, 2026-12-22.

**The mechanism.** `setbuilder/pairings.py` `split_version` keeps its own pattern, which allows no bracket inside a group, as the matcher's did before U1200. `Tide Line (Orla (Sund) Remix)` answers the whole string and no version. It was left alone because `track_key` is made from that split and `pairing_record` files the playlists already made on the account under it: a changed split would make a second pair of playlists for an anchor of this shape. `loose._FEATURING` has the same limit for a nested credit, and so has `intake/candidates.py` `_GROUP`, which then leaves the guest of a nested credit out of the artists it compares.

**Measured cost.** Read, not driven through a verb. A neighbour with such a name counts apart from its other spellings in the ranking.

**Closes when:** the set builder splits through `acquire/brackets.py` and a record filed under the old key is still found. Ledger only.

---

## R-2902. An answer already given about a file whose mix name holds brackets of its own is asked again or stalls after U1200

**Found:** at the review of #1704, U1200, 2026-12-22.

**The mechanism.** A candidate's identifier and a question's identity are made from the title split, which now reads `Tide Line (Orla (Sund) Remix)` as `Tide Line` and `Orla (Sund) Remix`. A row that spells the mix inside its title asks a new question. A row whose version is its own field asks the same question, but an accepted answer names the file by its old identifier, which `current_option` does not carry forward. A pass frozen by an older build keeps the old split too, so landing it on this one leaves the file out of the account playlist that asked for it.

**Measured cost.** Driven at the review on made up tracks: two accepted answers went from `verdict-accepted` to `candidate-gone` with the warning `verdict-unapplicable`, which `review clear` settles; a rejection held; the frozen pass put the file in the batch playlist and named it in the warning. Nothing is lost or written wrongly, and each happens once. Whether the live store holds such an answer was not measured.

**Closes when:** a stored answer of this shape is found live and carried forward, or none is after a few passes. Ledger only.

---

## R-2903. A sync removed rehearsal that failed keeps its area, so the command its refusal names is refused output-exists with no way past named

**Found:** at the review of #1682, U1179, 2026-12-22.

**The mechanism.** `rehearsal.open_area` names a rehearsal's folder by the
run, and one that fails keeps it. `sync removed` rehearses only under the run
its gate showed, so after a failure (rekordbox opened part way, a full disk)
the same command is refused `output-exists`, which names no step. `tag rows`,
`tag suggest` and `tag set` name the rehearsal under a run of its own
(U1179, `tagging/rehearsed.py`).

**Measured cost.** Read, not driven, for `sync removed`; driven for the tag
verbs at the review. Planning the removal again opens a run of its own.
Nothing is written either way.

**Closes when:** `open_area`'s refusal, or `sync removed`'s, names what to run.
Ledger only.

---

## R-2904. Two behaviour scenarios still apply an adopt move and a sync removed with no rehearsal, so every behaviour capture exits 1

**Found:** at the build of #1682, U1179, 2026-12-22, on the base `16c9af9b3` as well.

**The mechanism.** U1178 made `adopt move` and `sync removed` refuse an
unrehearsed apply. `tests/behaviour/adopt.py::test_move_job_queued_driven_and_reported`
and `tests/behaviour/sync.py::test_collection_removal` still answer the gate
with no `--rehearse` before it. The scenario files are collected by
`scripts/behaviour_compare.py` alone, never by the suite, so U1178's battery
did not name them.

**Measured cost.** Both fail on the base. `behaviour_compare.py capture` exits
1 there, so a restructuring card has no base capture to compare with, and
`tests/test_behaviour_compare.py::test_two_captures_of_one_commit_are_equal`
sits in the Linux baseline as if the machine caused it.

**Closes when:** both scenarios rehearse under their run before the apply, and
that test passes on Linux.

**Beside.** R-1788, R-1942, R-2660 and R-2816 name the same test for its cost
or its intermittence; this is a refusal that fails it every time.
