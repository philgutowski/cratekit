# Residual findings

Findings that are accepted but not yet fixed. The Definition of Done requires
this file to be current before each merge, so a known problem is a recorded
decision rather than something a future reader has to rediscover.

Each entry says what was found, why it was not fixed here, and what closes it.

The older findings are archived by number range in `docs/ledger/`, every entry
byte for byte as filed, and `board.py residuals --search WORDS` searches them
all. An amendment to an archived entry is made in its archive file.

---

## R-3163. After a sync pair that left rekordbox's order owed, an old list Tidal serves again from before the last whole sync, or one no sync read, can read as a person's move of a track with no title or artist

**Found:** at review round one of R-3110, #1928, 2026-12-26.

**The mechanism.** `pair_plan._listed_since` tells an old list by the orders Tidal is known to have had since the last whole sync. A whole sync lets go of the ones before it (`pairs.PairStore.record`), and an order no sync read was never kept. A track with no title carries no date, so where the last sync added and took off nothing, nothing else says that such a list is old, and the place it has there leads over the order made in rekordbox. A stop at a removal after a sync that skipped a side is read as that skipped side, since the kept order does not say which it was. R-3101 is the same gap for the track a stopped sync added.

**Measured cost.** Driven on fakes through `sync pair`: 1 served with no title; Tidal put to 2, 1, 3, 4 and synced, put back to 1, 2, 3, 4 and synced; rekordbox put to 2, 3, 4, 1 and rekordbox skipped; a sync served 2, 1, 3, 4 at every read, one side skipped; a sync. Both sides end 1, 2, 3, 4. Before R-3110, and with every track read, they end 2, 3, 4, 1. The same with 4 the untitled one, and with a list no sync read, though there a pair whose tracks all read ends the same way where Tidal was skipped first. And with rekordbox skipped at 2, 3, 4, 1, then 4 taken off rekordbox and a sync stopped at that removal, the same old list ends both sides 1, 2, 3 where `main` ended 2, 3, 1. It needs every read of the playlist, at any offset, to serve the old list, which was never seen: with the start of the list alone old, as measured live (R-2926), 5 of 5 such scripts ended right. No track is lost.

**Closes when:** a sitting measures whether every offset can serve an old list, and, if it can, the orders from before the last whole sync are kept as known for as long as Tidal may serve them. Ledger only: its input was never seen produced.

---

## R-3164. Where one sync pair stops among its moves and the next skips a side, a move made on Tidal before both of a track Tidal did not name does not lead once the track reads

**Found:** at the build of R-3102, #1918, 2026-12-27.

**The mechanism.** A stop keeps which tracks it could not read had been moved. Where its own move then puts another track past one of them again, a sync that skips a side reads that track as put back, and keeps nothing of it (`pair_write._unseen`). R-3102 has a second stop keep it, the whole list standing as the first one's moves can have left it, and leaves a skipped side as it was, since its card held one stop out of scope.

**Measured cost.** Driven on fakes through `sync pair`, the same on `main`: a pair synced as 1, 2, 3, 4; 4 served with no title and put before 3 on Tidal; rekordbox put to 1, 3, 2, 4 and that sync, one from before R-3054, stopped at its first move; the next sync skips either side, rekordbox put to 2, 1, 3, 4 before it or not; rekordbox put to 1, 4, 3, 2 and 4 read again: both sides end 1, 4, 3, 2 in all four, and the move made on Tidal is undone. With what R-3102 has a stop do done at a skipped side too, all four ended with that move leading. No track is lost.

**Closes when:** a sync that skips a side after one stop alone keeps such a move, as a second stop does, and one of a track nobody moved still leads nothing, driven through `sync pair`. R-3135 is another way such a move is let go of: others moved past it by the person. Ledger only, by METHOD's rule on song order findings: a stopped and a skipped sync and a track with no title come before it, and no track is lost.

---

## R-3165. A track Tidal did not name, moved there and then only partly put back after a stopped sync pair, still leads over an order made last in rekordbox once it reads

**Found:** at the review of R-3102, #1918, 2026-12-27.

**The mechanism.** A move of a track Tidal did not name is let go of only where the track is back for certain where it was before (`pair_plan._unseen_at_stop`). One moved again, neither where the person first put it nor quite where it began, is not told from one left where it was put, so it still leads.

**Measured cost.** Driven on fakes through `sync pair`: a pair synced as 1, 2, 3, 4; 2 served with no title and put behind 3 on Tidal; rekordbox put to 3, 2, 1, 4 and that sync, one from before R-3054, stopped after two moves; Tidal put to 2, 3, 1, 4; rekordbox put to 4, 3, 2, 1 and 2 read again: both sides end 3, 2, 1, 4, on `main` before R-3102 too. Since R-3102 a second stop between, rekordbox put to 4, 1, 3, 2 and stopped at its first move, ends 4, 1, 3, 2 the same way, where it ended in the order made last. The order is one move to put right, and no track is lost.

**Closes when:** a track moved on Tidal and moved again before it reads leads only by where it stands then, after one stop and after several, driven through `sync pair`. Not an issue: it takes two moves of one track Tidal does not name with a stop between, and a third order in rekordbox.

---

## R-3166. A phone's genre answer kept because the taxonomy no longer declares it gives no reason and no genre that works

**Found:** at the review of #1973, U1214, 2026-12-27.

**The mechanism.** `crate swipe apply` keeps a waiting genre answer whose word
the active taxonomy stopped declaring, by the test `tag set` asks, and writes
"no longer a genre the active taxonomy declares" beside it
(`UNDECLARED` in `src/cratekit/swipe/genres.py`). U1214 gave the refusals of
that test the taxonomy's own reason and the genres that work. This line is not
a refusal: it is stored with the answer and is part of the plan a gate's digest
covers, so a card that changed refusal wording alone left it.

**Measured cost.** Driven on a stand in database: an answer of `Electronica`
reads kept, with that sentence alone. Reached only when the taxonomy is edited
between the answer and the pass, which was not driven end to end.

**Closes when:** the kept reason carries `Taxonomy.folder_problem`. Ledger only.

---

## R-3167. Where Tidal serves a list without a track it gives no title, the sync writes its row past others with nothing named, and that place is later kept as a person's

**Found:** at the review of R-3106's merge, #1921, 2026-12-28.

**The mechanism.** A track the short list does not show, with no place left beside the others in Tidal's order, goes behind the row before it in rekordbox. `main` does so too. Nothing says that place was ours, so the next sync reads it as rekordbox's own.

**Measured cost.** Driven on fakes, no stop and no skipped sync. 1, 2, 3, 4 synced; 2 has no title; rekordbox put to 4, 2, 1, 3 and synced. Tidal put to 1, 2, 3, 4 and served without 2: `main` and this unit both write 1, 3, 4, 2 to rekordbox, unnamed. Tidal then listed whole and put to 1, 2, 4, 3, both sides end 1, 4, 2, 3 on `main` and 1, 4, 3, 2 with R-3106, though a person's rekordbox order and Tidal both had 2 ahead of 3. SO R-3106 MAKES THIS ONE WORSE: it holds 2 to its side of every row, one of which our own write gave it, where `main` puts it behind the nearest, which moved. Of 130 random histories of this shape, two tracks the person's rekordbox order and Tidal both had one way ended the other, unnamed, in 2 with R-3106 alone, 13 on `main` alone and 10 on both. No track is lost.

**Closes when:** a sync off a short list records a place it gave a track the list does not show, and the next does not read it as a person's. Ledger only, by the board bar: it needs a track with no title and a list served short, and no track is lost.

---

## R-3168. Where Tidal's order leads a sync pair and a track added on Tidal cannot stand on both Tidal's side of a row kept in rekordbox's place and of the tracks both sides hold, it goes on another side of that row than Tidal has it, nothing names it, and once the row's track reads Tidal is put so too

**Found:** at the review of R-3106, #1921, 2026-12-26.

**The mechanism.** `pair_merge.standing_as` holds a row that keeps rekordbox's place to rekordbox's side of every track rekordbox has, and Tidal's order to the rest. A track only Tidal has can then fall on the other side of that row than Tidal lists it, where a track both hold has changed sides between them. The row has its place beside every track rekordbox has, so it is not one the plan says it could not place.

**Measured cost.** Driven on fakes through `sync pair`, the same on `main` before R-3106: synced as 1, 2, 3, 4 with 3 served with no title, rekordbox put to 1, 2, 4, 3, a whole sync, then Tidal put to 2, 1, 3, 5, 4 with 5 added. Rekordbox was written 2, 1, 5, 4, 3, where Tidal has 5 behind 3, and neither the gate nor the warning names 3. Since R-3106 it can happen where no other such track follows Tidal: past three stopped syncs, rekordbox 1, 6, 3, 2, 7, 4 and Tidal 2, 7, 1, 5, 3, 6, 4 with 7 served with no title, rekordbox was written 2, 1, 5, 3, 6, 7, 4, with 5 ahead of 7, where `main` left it in Tidal's order. No track is lost.

**Closes when:** such a row is named at the gate and in the warning, in words true of it, driven through `sync pair`. Ledger only, by the board bar: it needs a track Tidal lists with no title or artist, and no track is lost.

---

## R-3169. Where a sync pair places two rows in rekordbox's place and the first goes past a track added on both sides, the second is named as having no place in Tidal's order though one that fits both exists

**Found:** at the review of R-3106, #1921, 2026-12-26.

**The mechanism.** `pair_merge.standing_as` places the rows one at a time in rekordbox's order, each past the tracks added since that Tidal lists ahead of it. It does not ask whether a later row must stand before such a track.

**Measured cost.** Driven on fakes: 1 and 3 served with no title, rekordbox 2, 4, 3, 1 synced, then 5 added last in rekordbox and Tidal put to 1, 4, 2, 5, 3. Rekordbox was written 4, 2, 5, 3, 1 with 1 named, where 4, 2, 3, 1, 5 has every track on a side one of them had it. `main` wrote 4, 3, 1, 2, 5 and named nothing.

**Closes when:** the rows are placed together, or a row goes past such a track only where every later one still has a place. Ledger only: the track is named.

---

## R-3170. Where a sync pair finishes a stopped order beside a track Tidal lists with no title or artist, two tracks that read can end in an order neither side had them in, and nothing names them

**Found:** at the merge of R-3106, #1921, driving the finish of a stopped order beside it on main, 2026-12-28.

**The mechanism.** Not traced. The stopped order is finished as it was owed, and a track the stopped sync was adding is placed by that order, though a person has moved others since and both sides have the track elsewhere.

**Measured cost.** Driven on fakes, the same on `main` and with R-3106, in five of 1,177 histories: 3 and 4 served with no title, rekordbox 3, 1, 2, 4 synced, Tidal put to 4, 3, 1, 2, rekordbox to 4, 1, 3, 5, 2 with 5 added, a sync that stopped at that add with rekordbox skipped, then Tidal put to 3, 4, 1, 5, 2. Both sides ended 3, 4, 5, 1, 2, where both had 1 ahead of 5. No track is lost.

**Closes when:** a finish leaves no two tracks in an order neither side had, or names them. Ledger only, by the board bar: it needs a stopped sync, and no track is lost.

---

## R-3171. The warning of a sync pair that skipped rekordbox says where rows with no place in Tidal's order go, though nothing was written there

**Found:** at the review of R-3106, #1921, 2026-12-26.

**The mechanism.** `pair_screen` says a row that could not be placed "goes behind the nearest track before it in rekordbox that stays" of the plan, whichever side the sync skipped, as it does the clause on rows that go where Tidal lists them.

**Measured cost.** Driven on fakes: 3 served with no title, rekordbox 1, 3, 2, 4 synced, Tidal put to 2, 1, 4, 3, and two syncs that skipped rekordbox. Each said so, and rekordbox was not touched.

**Closes when:** both clauses say the row will go there once rekordbox is synced. Ledger only: a wording.

---

## R-3172. A lapsed backup acknowledgment or an open rekordbox closes an approved adoption when its job is run late

**Found:** at the round one review of #1972, U1213, 2026-12-27.

**The mechanism.** `adopt move` checks the acknowledgment before it touches its job, so a late run refuses and the job stays queued. `adopt apply --job` leaves it to the worker, whose refusal fails the item, and the job closes. An approval found days later through the owed list is likely to meet exactly that, and must be planned and approved again. This was so before U1213, and changing it is an end the card does not name.

**Measured cost.** One more plan, rehearsal and approval. Nothing is written, and the refusal says why.

**Closes when:** `adopt apply --job` checks what a person can put right before it claims its item, as `adopt move` does. Ledger only.

---

## R-3173. A rekordbox playlist key that starts with a hyphen makes an export resume command the parser refuses

**Found:** at the round one review of #1972, U1213, 2026-12-27.

**The mechanism.** The resume line of a queued `export playlist` job prints the playlist as a bare word after the verb. A key that starts with a hyphen is read as an option, so the command the warning and the owed list give is refused before the verb runs. The line was built the same way before U1213, which only prints it in two more places.

**Measured cost.** The reviewer drove the parser alone. rekordbox gives numeric ids, so only a playlist named by a title that starts with a hyphen can meet it.

**Closes when:** the resume line puts the playlist where no value can be read as an option. Ledger only.

---

## R-3174. A queued rebuild gives no warning that nothing is written and is not on the owed list

**Found:** at the round one review of #1972, U1213, 2026-12-27.

**The mechanism.** `crate rebuild` queues a job and returns, as the approved verbs do, but its job carries no gate run, which is how U1213 tells an approval that only queued from work that waits by design. So its envelope gives no `approved-not-run` warning and the owed list does not name the job.

**Measured cost.** Read, not driven. It is a recovery verb, run by hand with somebody watching.

**Closes when:** the rebuild's queueing envelope says that nothing is written yet, with its command, and the owed list names its job. Ledger only.

---

## R-3175. A gate answered abort after its job was queued leaves the job on the owed list as approved

**Found:** at the round one review of #1972, U1213, 2026-12-27.

**The mechanism.** The owed list reads the queue and not the run's answers, so a run decided again as abort after its job was queued is still listed as approved and never run. Its command then meets the abort at the gate and writes nothing.

**Measured cost.** One line that asks for a command which declines. The entry's detail names `crate job cancel`, which clears it.

**Closes when:** the list reads the answer the run holds now, or answering abort cancels the job that run queued. Ledger only.

---

## R-3176. An approved job a dead driver left running, or one that is blocked, is not on the owed list

**Found:** at the round one review of #1972, U1213, 2026-12-27.

**The mechanism.** The `approved-not-run` kind of `crate status --owed` lists queued jobs alone, as card #1972 asks. A driver killed inside its item leaves the job `running` until the next resume moves it, and a job that stopped for a refusal a person can clear is `blocked`. Neither is listed, though each still holds an approval nobody finished.

**Measured cost.** Read, not driven on a library. `crate job list` shows both, and the same resume command finishes the first.

**Closes when:** the kind reads every open job that carries a gate run, saying which state it is in, without naming one a live driver holds. Ledger only.

---

## R-3177. Where a sync pair that skipped rekordbox stopped with Tidal's order leading, a track added on both sides that Tidal lists with no title or artist keeps rekordbox's place at the finish, and Tidal's order is undone once it reads

**Found:** at the merge of R-3117 with R-3082, #1937, 2026-12-26, driven again on 2026-12-28.

**The mechanism.** R-3051 places a row no past sync linked where Tidal's order leads, and R-3052 has the finish of a stopped order place each row where that order has it (`pair_plan._finish_followed`). The finish asks only for rows a past sync linked, so a row matched since stays behind the row before it in rekordbox. R-3107 is the same loss for a linked row beside one that follows, and R-3121 meets the same finish by another way, a linked track moved on Tidal after the stop.

**Measured cost.** Driven on fakes through `sync pair`, the same on `main` before R-3117: a pair synced as 1, 2, 3, 4; 5 added on both sides and served with no title, 6 added in rekordbox, rekordbox at 1, 2, 3, 5, 6, 4 and Tidal at 5, 4, 3, 2, 1; a sync that skipped rekordbox stopped after its add. The next sync left rekordbox at 6, 4, 3, 5, 2, 1, and with 5 read the one after put Tidal there too. With no stop, or with 5 read all along, both sides end 5, 6, 4, 3, 2, 1. No track is lost.

**Closes when:** the finish of a stopped order Tidal's order led places a row no past sync linked, of a certain match, where that order has its track, driven through `sync pair`. Ledger only, by the bar for song order after a stopped sync: no track is lost.

---

## R-3178. Where a sync pair adds a track on Tidal and stops before moving it to its place, and Tidal then lists it with no title or artist, the next whole sync puts it last in rekordbox too

**Found:** at the focused read of the merge of R-3117, #1937, 2026-12-28.

**The mechanism.** `pair_plan._put_before_unsent` (R-3081) sets a stopped order aside where it moves no track that reads, asking it of the start and the target without the tracks unread now. A stop whose only move was the track it had itself added then reads as moving nothing once that track stops reading, so nothing is finished, and rekordbox follows Tidal, where the add landed last. It asks first that what is owed be known, so on `main` before R-3117 a stopped or skipped second try, which said not known, kept clear of it. R-3117 has that try say what is owed, so it is reached there too. R-3132 is reached by the same setting aside and is another fault, of a second row added beside one owed its place.

**Measured cost.** Driven on fakes through `sync pair`: synced as 1, 2, 3, 4; 5 added first in rekordbox; a sync that skipped rekordbox added it on Tidal and stopped before its first move; then 5 served with no title, and a whole sync. Both sides end 1, 2, 3, 4, 5, the place given in rekordbox undone, on `main` and since R-3117 alike. With the sync tried again first, and stopped again or run with Tidal skipped, `main` ended 5, 1, 2, 3, 4 and R-3117 ends 1, 2, 3, 4, 5. Of 40 scripts built for that shape 16 end worse since R-3117; of 169 others in the same read, and 400 random histories beside them, none does. Where 5 reads throughout, all end right. No track is lost.

**Closes when:** a stopped order is set aside only where no track it moves is one the stop itself added, driven through `sync pair` with one try and with two. Ledger only, by the bar for song order after a stopped sync.

---

## R-3179. A sync pair queues for download a track that landed the same day as a favourite alone

**Found:** at sitting 138, 2026-12-28, reading the pair gate after the night's landing.

**The mechanism.** A row a landing adds carries no ISRC in the database until rekordbox has read its file, so a pair knows it by the landing's own record. `landed_anywhere` in `src/cratekit/sync/pair_read.py` reads the rows of the INBOX playlists landings made, and a track that came in from the hearts alone is in no INBOX playlist. The pair then finds no row for it, and its plan lists the track as one to acquire.

**Measured cost.** Three tracks landed from the hearts at 15:44Z (MARXO, BILLIE HOUSE; Elliot Thorne, Erosion; Dominique Fils-Aimé, Feeling Good) and the pair planned a minute later queued all three with three the library did lack, in job `2026-12-28T15:52:19Z-7fba1713a548655d`. No file was downloaded twice: the next pass took the job, counted the three as owned and downloaded the other three. The three reached the paired playlist one pair sync late, and the first plan's gate read as if owned tracks would be fetched again.

**Closes when:** a pair planned after a landing finds a row that landed from the hearts alone, by the ISRC in its file, and adds it to the twin in that sync, a test holding it. Ledger only, since nothing is downloaded twice and the next sync puts it right.

---

## R-3180. Where a person moved one of two tracks Tidal lists with no title or artist in rekordbox, a sync skipped rekordbox, and they put it back, the place is still counted as owed, and an order made on Tidal after is undone

**Found:** at the build of R-3115, #1935, 2026-12-26.

**The mechanism.** The order a skipped sync keeps says every row that stands apart from Tidal where rekordbox's order led, and each write after says it again until one puts the row where Tidal lists it. A person putting the row back where both sides had it, before any write gave Tidal the place, ends nothing: where Tidal's order leads the next sync, `_unread_followed` in `src/cratekit/sync/pair_plan.py` holds the row at rekordbox's place, though no place there was ever owed any more.

**Measured cost.** Driven on fakes through `sync pair`: a pair synced whole as 3, 4, 2, 1 with 4 and 1 served with no title; rekordbox put to 3, 4, 1, 2 and a sync skipped rekordbox; rekordbox put back to 3, 4, 2, 1 and Tidal to 4, 2, 1, 3. The next whole sync leaves rekordbox at 4, 2, 3, 1, and once both read Tidal is put there too, where with every track read, or with the first move never made, both end 4, 2, 1, 3. The same on `main` before R-3115. Where the sync that first reads Tidal's order skips rekordbox, `main` ended 4, 2, 1, 3, right, only because rekordbox stood in the last whole sync's order, and since R-3115 it ends as the rest do. With 4 read, neither goes wrong. Seen in one of 434 random scripts, and in one of 522 on the landing tree. It is one of the 12 histories, of 274 that reached R-3115's rule, that no longer end as with every track read, where 32 now do; of those from scripts not drawn to the card's shape it is 1 against 1. In seven more the rule keeps a place rekordbox gave over a later order on Tidal, as R-3053 has it.

**The other four.** Rekordbox was put back at a sync that skipped Tidal, so nothing was moved there around the track, and no place is owed. R-3115 reads that off the kept order, but a sync Tidal's order led came next, and the order it kept says the row is owed and not that Tidal never took it. Each ends in Tidal's last order without the rule:
- 1, 3, 4, 2 with 4 not read: rekordbox to 3, 4, 1, 2 and a stop; a sync that skips rekordbox; rekordbox back and Tidal skipped; Tidal to 4, 1, 2, 3 and rekordbox skipped; a whole sync. Both sides end 1, 2, 3, 4.
- 3, 1, 2, 4 with 3 not read: rekordbox to 3, 2, 4, 1, Tidal to 2, 3, 1, 4 and a stop; rekordbox back and Tidal skipped; Tidal to 2, 3, 4, 1 and rekordbox skipped; a whole sync. Both end 3, 2, 4, 1.
- 1, 3, 4, 2 with 3 not read: rekordbox to 4, 2, 1, 3 and Tidal skipped; rekordbox to 3, 4, 2, 1, Tidal to 1, 2, 3, 4 and two stops; rekordbox back and Tidal skipped; Tidal to 2, 3, 4, 1 and rekordbox skipped; a whole sync. Both end 2, 4, 1, 3.
- 1, 4, 2, 3 with 3 and 2 not read: Tidal to 2, 1, 4, 3 and Tidal skipped; a stop; rekordbox to 2, 4, 1, 3 and a stop; rekordbox back and Tidal skipped; Tidal to 4, 2, 1, 3 and rekordbox skipped; a whole sync. Both end 4, 1, 2, 3.

R-3082 names the same function for another cause, a stop before the reorder.

**Closes when:** a row a person put back in rekordbox before a write gave Tidal its place is owed none, nor one named by a sync that never wrote Tidal, driven through `sync pair`. Ledger only, by METHOD's rule on song order findings: a skipped sync and a track with no title come before it, and no track is lost.

---

## R-3181. Where a sync that skips a side lets one of two tracks Tidal lists with no title or artist follow Tidal and holds the other, the order it keeps says both are owed rekordbox's place, and Tidal's last order is undone

**Found:** at the review of R-3115, #1935, 2026-12-28.

**The mechanism.** What `_unread_followed` in `src/cratekit/sync/pair_plan.py` follows changes nothing of what it says is still owed, on purpose, since a sync may skip rekordbox. `pair_write` then drops a row the write left where Tidal lists it, but not one that crosses the row held beside it, so the kept order goes on naming both, and the next sync holds the one that had followed.

**Measured cost.** Driven on fakes through `sync pair`: synced whole as 1, 2, 3, 4, then 1 and 3 served with no title; rekordbox put to 1, 4, 3, 2 and a whole sync; rekordbox put to 1, 3, 2, 4 and a sync skipped Tidal; rekordbox put to 5, 1, 4, 3, 2 with 5 added and a sync skipped rekordbox; Tidal put to 4, 1, 2, 3 and a sync skipped Tidal, which held 3 and let 1 follow; 3 read again, Tidal put to 1, 4, 3, 2 and a whole sync. Both sides end 4, 3, 1, 2, 5, where before R-3115 and with every track read they end 1, 4, 3, 2, 5. Of ten other last orders on Tidal, 6 ended worse than before and 4 the same. Before R-3115 the same state was reached with Tidal put to 2, 3, 1, 4 at the fourth sync, and 5 of 26 such scripts ended apart from the read order. Six shorter forms ended as before. No track is lost.

**Closes when:** a row a skipped sync left where Tidal lists it, but for one held beside it, is said owed no more, driven through `sync pair`. Ledger only, by METHOD's rule on song order findings: skipped syncs and tracks with no title come before it, and no track is lost.

---

## R-3182. Where a skipped sync read two tracks Tidal lists with no title or artist and two others as having traded places on Tidal, the places it says are owed are held at the next sync, and Tidal's last order is undone

**Found:** at the review of R-3115, #1935, 2026-12-26.

**The mechanism.** Which of two that traded places a person moved is a guess, so the order a skipped sync keeps goes on saying both are owed rekordbox's place (`pairs.OrderLeft.owed`), and the next sync, finding nothing moved since, holds them.

**Measured cost.** Driven on fakes through `sync pair`: synced whole as 1, 3, 4, 2 with 3 and 4 served with no title; rekordbox put to 4, 3, 2, 1, Tidal to 3, 4, 2, 1, and a sync skipped rekordbox; rekordbox put back and a sync skipped rekordbox; Tidal put to 4, 3, 2, 1 and a sync skipped rekordbox. Both sides end 2, 1, 3, 4 once they read, where before R-3115 they ended 4, 3, 2, 1. A whole sync in place of the last skipped one ends 4, 3, 2, 1. With the last whole sync in another order, 1, 3, 2, 4, it departed from Tidal's order before R-3115 too, so the fault is in what is kept. No track is lost.

**A shorter script, at the build of R-3109, #1927,** first told in that entry: synced whole as 1, 2, 3, 4 with 1 and 2 served with no title; rekordbox put to 1, 4, 2, 3 and a sync skipped rekordbox; Tidal put to 2, 1, 4, 3 and a sync skipped rekordbox, which says 2 is still owed; a whole sync. Both sides end 1, 4, 2, 3 once they read, where with every track read, or without that whole sync, they end 2, 1, 4, 3. It ends the same with R-3108's change taken out. `test_known_wrong_a_trade_of_two_unread_is_owed_back_after_a_second_skipped_sync_ends_1423_not_2143` pins it.

**Closes when:** a trade a skipped sync read is kept as one, or its rows are owed no place. Ledger only: the guide says a guess among others that moved keeps rekordbox's place.

---

## R-3183. Where rekordbox is back in the last whole sync's order and one of two tracks Tidal listed with no title or artist reads again, the place still owed the other is let go

**Found:** at the review of R-3115, #1935, 2026-12-28.

**The mechanism.** `_unread_followed` in `src/cratekit/sync/pair_plan.py` holds no place where the sync that owed it moved nothing on Tidal, told by the tracks that read now standing in two orders in what that sync kept. A track that sync could not read was left out of place on Tidal. Once it reads the two orders differ, so an order that was written looks like one never taken, and the other track's row follows Tidal.

**Measured cost.** Driven on fakes through `sync pair`: synced whole as 1, 2, 3, 4, then 2 and 3 served with no title; rekordbox put to 4, 2, 1, 3, Tidal to 2, 4, 3, 1, and a sync skipped Tidal; rekordbox put back and a sync skipped rekordbox, which left Tidal at 2, 1, 4, 3; 3 read again, Tidal put to 2, 1, 3, 4 and a whole sync. Both sides end 2, 1, 3, 4, Tidal's order, as before R-3115 and as with every track read. In 70 scripts aimed at it the condition let go 15 rows, and in 14 the end changed, each time to that of every track read. No track is lost, and no script ended worse than before R-3115 by it.

**Closes when:** the kept order says whether the sync wrote Tidal, or which tracks it could not read, and the rule asks that. Ledger only, by METHOD's rule on song order findings: skipped syncs and tracks with no title come before it.

---

## R-3184. A sync pair plan that finishes a stopped order does not see a move on Tidal of a track with no title or artist, where another sync finished that order while its gate waited

**Found:** at the review of R-3111, #1929, 2026-12-28.

**The mechanism.** A plan that finishes a stopped order counts no such move (R-3054), so it holds nothing for the check to ask of (`pair_model.PairPlan.unread_move`). Where another sync finishes that order first, a plan made now would count one, and the check does not.

**Measured cost.** Two of the reviewer's random histories on fakes through `sync pair`, with the same end as on `main`: a sync stopped at an add, the plan that finishes it shown, another sync finished it whole, then the track with no title moved on Tidal and the old gate approved. The write goes ahead and that move is undone. No track is lost.

**Closes when:** the check asks of such a move once the stopped order is finished by another sync, driven through `sync pair`. Ledger only, by METHOD's rule on song order findings: a stopped sync and a track with no title come before it.

---

## R-3185. A track Tidal lists with no title or artist, whose row another sync of the pair linked while a sync pair plan led by rekordbox's order waited at its gate, loses a move made on Tidal after that

**Found:** at the review of R-3111, #1929, 2026-12-28.

**The mechanism.** The check asks only of the tracks the held plan knew a row for (`pair_model.UnreadMove`), though it reads the pair as recorded now. A row another sync linked while the gate waited, or a release Tidal put in for another, is not among them, so a move of its track is not seen. A second release linked so can also be counted where a plan would not, and stops the write once for nothing.

**Measured cost.** Driven on fakes through `sync pair` by the reviewer, the same on `main`: 1 and 5 served with no title, 5 just added in rekordbox, which stands at 2, 3, 4, 1, 5, and the plan shown; another sync runs whole; Tidal put to 5, 1, 2, 3, 4; the old gate approved. Both sides end 2, 3, 4, 1, 5 once both read, where a new plan has them end 5, 1, 2, 3, 4. The same with a sync between that skipped Tidal. One random history stopped for nothing, at the cost of one more run. Of 400 of the author's random histories, two met it, each with an untitled track's row put in for another before the plan. No track is lost.

**Closes when:** the check reads which tracks have a row from the pair as recorded then, as a plan does, driven through `sync pair`. Ledger only, by METHOD's rule on song order findings: an untitled track and a second sync at the gate come before it.

---

## R-3186. A sync pair plan led by rekordbox's order stops as moved for a track Tidal lists with no title or artist though the next plan is led by rekordbox too, where another sync of the pair stopped before its first move while the gate waited

**Found:** at the review of R-3111, #1929, 2026-12-26.

**The mechanism.** The check asks the merge who would lead a plan made now, of the pair as recorded (`pair_plan.unread_move_leads`). A write another sync left stopped is kept beside that record and the merge there is not told of it, while a plan finishes it and then counts no move (R-3054).

**Measured cost.** Driven on fakes through `sync pair` by the reviewer: 1 served with no title, rekordbox put to 1, 4, 2, 3 and the plan shown; another sync stopped before its first move; Tidal put to 2, 1, 3, 4, then both gates approved. The write stops with nothing written and names a new run, whose plan finishes the stop: both sides end 1, 4, 2, 3, as on `main`, where the write goes ahead at once. Of the random histories where such a stop came at the gate and a verdict could be compared, 14 of 24 did so, and four scripted ones of four. The cost is one more run, and no order or track is lost.

**Closes when:** the check asks of the stopped write as a plan does, driven through `sync pair`. Ledger only: the stop is on the safe side and takes two syncs at once. R-3105 names the same function for another case, a plan led by Tidal's order, which this does not touch.

---

## R-3187. A track Tidal lists with no title or artist, moved on Tidal while a sync pair plan led by rekordbox's order waits at its gate, loses that move once it reads where Tidal's first page then serves an older order

**Found:** at the review of R-3111, #1929, 2026-12-26.

**The mechanism.** The check before a write asks about a listing again where only such a track stands elsewhere in it. One Tidal's later pages show to be old is taken as no move (`pair_check._old_place_alone`), as the card asks, and the write goes ahead. Those pages show it is old, not what the playlist holds now, so a move a person made meanwhile is not seen either.

**Measured cost.** Driven on fakes through `sync pair` by the reviewer, the same before R-3111: 1 served with no title, the plan read Tidal at 2, 1, 3, 4 with rekordbox at 4, 3, 2, 1; Tidal put to 2, 3, 4, 1 at the gate and its first page serving 1, 2, 3, 4. Both sides ended 4, 3, 2, 1 once 1 read. It takes a move and a list older than the plan at once, and how often Tidal serves one is not measured. No track is lost.

**Closes when:** such a list has the run wait and continue, as one with a track that reads elsewhere does, which reverses what R-3111's card asked, or the later pages are read for where the track stands. Ledger only: its reach is unmeasured.

---

## R-3188. After a sync pair that stopped among its moves on Tidal, a place a person gave there to a track Tidal lists with no title or artist is still undone once it reads where the stopped moves may be why it stands there, though a list read settled since the stop had it elsewhere

**Found:** at the build of R-3116, #1936, 2026-12-26.

**The mechanism.** R-3116 follows such a track only where no move the stop recorded can be why it stands on that side of another track (`may_have_placed`). Where one can, what is owed stays not known and rekordbox's place is kept, though a person may have made that order. It is told off the recorded moves alone, not off the order the syncs since the stop read settled, which may show the track off the side the moves put it on. It is said of every such track of the playlist together, so one the moves may have placed holds the others too, as does one Tidal does not list at that sync.

**Measured cost.** Driven on fakes through `sync pair`, the same on `main`: a pair synced as 1, 2, 3, 4; 1 served with no title, rekordbox put to 1, 2, 4, 3, the sync stopped at its first move, which put 4 first; Tidal put to 1, 3, 2, 4 and then to 4, 1, 3, 2, each read until it settled; rekordbox put to 2, 4, 3, 1 and a sync skipped rekordbox. The next left rekordbox at 4, 3, 2, 1 and Tidal at 4, 1, 3, 2, and with 1 read again Tidal was put to 4, 3, 2, 1. No track is lost.

**Closes when:** a track the order read settled since the stop has off the side the moves put it on, and that stands on it again, is known for one a person moved, and each such track is judged apart, driven through `sync pair`. Ledger only: a `sync pair` finding about song order that needs a stopped sync first earns no issue (METHOD).

---

## R-3189. Where our own order carried a track Tidal lists with no title or artist to another place there, and a person then puts the tracks that read back as they stood at the last whole sync, the next sync reads the untitled one as moved by them and rekordbox takes that place

**Found:** at the review of R-3116, #1936, 2026-12-28.

**The mechanism.** `_unread_followed` in `pair_plan` compares Tidal's order with the one the last whole sync kept. A sync that skipped rekordbox wrote rekordbox's order there, which carried the untitled track along. Once the tracks that read stand as they did before that write, only the untitled one stands elsewhere, and it is taken for the one a person moved. R-3115 is another fault of that function, where rekordbox is the side put back in the order of the last whole sync.

**Measured cost.** Driven on fakes through `sync pair`, the same on `main`: a pair synced as 1, 2, 3, 4 with 1 served with no title; Tidal put to 2, 1, 3, 4 and a sync skipped rekordbox; rekordbox put to 3, 1, 4, 2 and a sync skipped it again; Tidal put to 2, 3, 4, 1. The next whole sync ends both sides so. Since R-3116 it is reached after a sync that stopped among its moves too: rekordbox put to 3, 1, 4, 2 and the sync stopped at its first move, Tidal put to 4, 2, 1, 3 and then to 2, 1, 3, 4, a sync skipped rekordbox, and Tidal put to 2, 3, 4, 1. Both sides end 2, 3, 4, 1, as with every track read, where before R-3116 they ended 2, 3, 1, 4, the place rekordbox was owed. 2 of 480 random histories aimed at such rules differ so, and none of 1,440 others. No track is lost.

**Closes when:** a place one of our own orders gave such a track is told from one a person gave it. Ledger only: a `sync pair` finding about song order that needs a skipped sync and an untitled track first earns no issue (METHOD).

---

## R-3190. After a sync pair that stopped among its moves on Tidal, a track Tidal lists with no title or artist that a person moved more tracks past than it stood still among is read as moved itself, and goes where the stopped moves helped put it

**Found:** at the review of R-3116, #1936, 2026-12-26.

**The mechanism.** Where a stopped sync's own move took such a track past another, R-3116 follows its place only if the fewest moves that explain Tidal's order since have the track itself moved (`surely_moved`). A person who moved more others past it than that, one at a time, leaves the same order, and no order says which it was.

**Measured cost.** Driven on fakes through `sync pair`: a pair synced as 1 to 6; 1 served with no title, rekordbox put to 1, 2, 3, 4, 6, 5, the sync stopped at its first move, which put 6 first; 2, 3, 5 and 4 put first on Tidal in turn, each read until it settled, leaving 2, 3, 5, 4, 6, 1; rekordbox put back to 1 to 6, a sync skipped rekordbox, then a whole one. Both sides end 2, 3, 5, 4, 6, 1, as they do with every track read. With no stop they end 2, 3, 5, 4, 1, 6, and before R-3116 they ended 1, 2, 3, 5, 4, 6. Reached with six tracks; the tries with four and five tied and were held back. No track is lost.

**Closes when:** the settled orders kept since the stop say which track was moved in each step. Ledger only: the end is the order Tidal shows, nearer what the person made there than the one before.

---

## R-3191. A whole sync straight after a sync pair that stopped among its moves on Tidal still undoes a place a person gave there to a track Tidal lists with no title or artist, where a sync that skips a side now keeps it

**Found:** at the merge of R-3116, #1936, with R-3118, #1938, 2026-12-27.

**The mechanism.** The sync that passes a stop with nothing left to finish places rows by what is owed only where that stop sent no move (R-3118, #1938), and R-3116 says what is owed after one that did, for the next sync. Each card put the other's half out of scope, so where no side is skipped at the sync that passes the stop, `only_says` in `plan_pair` leaves the row where rekordbox had it. That sync moves the snapshot, and the next reads the sides standing apart as a place Tidal is still owed.

**Measured cost.** Driven on fakes through `sync pair`, the same on `main`: a pair synced as 1, 2, 3, 4; 1 served with no title, rekordbox put to 1, 2, 4, 3, the sync stopped at its first move; Tidal put to 1, 3, 2, 4 and then to 1, 4, 3, 2, each read until it settled; rekordbox put to 2, 4, 3, 1 and a whole sync. Rekordbox ends 4, 3, 2, 1, and Tidal too once 1 reads. After a stop Tidal's order led, one of two such tracks moved there can go where Tidal has it and the other stay (`test_the_whole_sync_that_passes_such_a_stop_places_none_by_it`), half of the order made. No track is lost.

**Closes when:** that sync places each such row by the same answer, which already holds off where the stopped moves may be why a track stands there. With `only_says` taken out in a copy, 9 of 198 random scripts end otherwise, each as with every track read, and none worse. Two tests change their end: that one, and `test_a_stop_that_sent_moves_places_no_row_at_the_whole_sync_straight_after`. Ledger only: a `sync pair` finding about song order that needs a stopped sync first earns no issue (METHOD).

---

## R-3192. Where a skipped sync added a row last on Tidal that stands just before a track Tidal lists with no title or artist in rekordbox, a sync pair then stopped, and the next is served without that row, a later order on Tidal puts the row behind the track

**Found:** at the read of R-3120, #1941, beside what landed since, 2026-12-28.

**The mechanism.** R-3081 keeps such a row owed the place before the track it was put before, until Tidal has it. The order a stop owes rekordbox holds that row, ahead of the track, because the stop was still to give Tidal that place, and not because it followed Tidal there. R-3120 (`pair_plan._says_owed`) reads every row of that order as one the stop followed Tidal for, so the row is no longer said to be owed.

**Measured cost.** Driven on fakes through `sync pair`, against the same tree without R-3120: a pair synced as 4, 3, 2, 1 with 1 served with no title; 6 put before 1 in rekordbox and rekordbox skipped; 7 put first in rekordbox, Tidal put to 3, 4, 2, 1, 6, rekordbox skipped and the sync stopped at its add; a sync that skips rekordbox and is served without 6; Tidal put to 3, 2, 4, 1, 6, 7. Both sides end 3, 2, 4, 1, 6, 7, where without R-3120, and with 1 read all along and the same moves made, they end 3, 2, 4, 6, 1, 7. The same where 6 itself loses its title and the next sync skips Tidal. With a list served whole after the stop both trees end alike. Reached by scripts written to find it, and by none of some 2,000 random ones. No track is lost.

**Closes when:** a row a sync added last on Tidal, still owed the place before such a track, keeps it through a stop and a short list, driven through `sync pair`. Ledger only, by METHOD's rule of 2026-12-27 on song order findings.

---

## R-3193. Where a sync pair finishes a stopped order and only a track Tidal lists with no title or artist was moved on Tidal since, the row that stop was adding behind it in rekordbox goes to the front on both sides

**Found:** at the review of R-3120, #1941, 2026-12-26.

**The mechanism.** The track that moved does not read, so the account reads as standing where the stop left it and the stopped order is finished. The unread track goes where Tidal lists it now, and the row the stop added, put just behind it in rekordbox, is left with nothing readable before it, so it goes first. R-3107 is another fault of the same finish, of two such tracks, and R-3121 one of a stop that wrote rekordbox.

**Measured cost.** Driven on fakes through `sync pair`, the same on `main` before R-3120: a pair synced as 1, 2, 3, 4; 3 served with no title, 5 put first in rekordbox, Tidal put to 3, 1, 2, 4, rekordbox skipped and the sync stopped at its add; Tidal put to 3, 4, 1, 2, 5 and a whole sync, both sides so; 6 put behind 3 in rekordbox, rekordbox skipped and the sync stopped at its add; Tidal, which holds 3, 4, 1, 2, 5, 6, put to 4, 3, 1, 2, 5, 6. Both sides end 6, 4, 3, 1, 2, 5, an order nobody made. With 3 read all along they end 4, 3, 1, 2, 5, 6. A sync that skipped rekordbox in place of the whole one ends the same. No track is lost.

**Closes when:** a row added behind such a track is placed beside it, or where Tidal lists it, at the finish of a stop, driven through `sync pair`. Ledger only, by METHOD's rule of 2026-12-27 on song order findings.

---

## R-3194. Where rekordbox had given a track Tidal lists with no title or artist a place, and it was then moved on Tidal, two sync pairs in a row that skip rekordbox give the track back to rekordbox's place

**Found:** at the build of R-3120, #1941, 2026-12-26.

**The mechanism.** The first sync that skips rekordbox follows the track to where Tidal has it, writes nothing there, and says it is still owed rekordbox's place, since a move no write has taken may be put back. It also says the track was moved on Tidal (R-3042). The next sync reads that second word only where rekordbox was reordered since the last whole sync, so once another track is moved on Tidal the first word wins. R-3120 is the same loss after a stopped sync, whose own order for rekordbox settles it; with no stop there is no such order. R-3108 is another fault of what these syncs keep.

**Measured cost.** Driven on fakes through `sync pair`, the same on `main` before R-3120: a pair synced as 1, 2, 3, 4 with 3 served with no title, rekordbox put to 1, 2, 4, 3 and synced; Tidal put to 3, 1, 2, 4 and rekordbox skipped; Tidal put to 3, 4, 1, 2 and rekordbox skipped again. Both sides end 4, 1, 2, 3 once 3 reads (4, 3, 1, 2 before R-3106). With nothing skipped they end 3, 4, 1, 2. No track is lost.

**A start tried, and why it is not enough.** Reading the second word whichever way rekordbox stands mends the script above, and in the review undid a place rekordbox gave the track after its move on Tidal, which `main` keeps: rekordbox 1, 2, 4, 3, synced; Tidal 3, 1, 2, 4, rekordbox skipped; rekordbox 1, 2, 3, 4, skipped; rekordbox 1, 2, 4, 3, skipped; Tidal 3, 2, 1, 4. That ended 3, 2, 1, 4 where `main` ends 2, 1, 4, 3. It also half undid an order after the track was put back on Tidal beside a rekordbox reorder: rekordbox 1, 3, 2, 4, synced; Tidal 1, 2, 4, 3, rekordbox skipped; Tidal 1, 2, 3, 4 and rekordbox 4, 1, 2, 3, skipped; Tidal 2, 1, 3, 4, which ended 2, 3, 1, 4 where `main` ends 2, 1, 3, 4. Asking also that Tidal led the kept order mends the first only until one more skipped sync. So what the kept order says has to change: a move on Tidal that a later rekordbox order overrides is no longer one to follow.

**Closes when:** a track moved on Tidal and read so by a sync that skipped rekordbox stands there over later moves of others, and a place rekordbox gave it after that is still kept, both driven through `sync pair`. Ledger only, by METHOD's rule of 2026-12-27 on song order findings.

---

## R-3195. A row put in for another of its recording left in the collection, taken out of rekordbox or its track off Tidal, comes back at the next sync

**Found:** at the build of R-3113, #1931, 2026-12-26.

**The mechanism.** The link of the track names the row that was replaced for as long as the collection holds it, so the snapshot's own row is read as no track in what rekordbox held (`Base.rekordbox`, keyed by `as_key` in `pair_plan.plan_pair`). The track then reads as one rekordbox never had. Taken out there, it is new on Tidal and brought back; taken off Tidal, it is new in rekordbox and put back. R-3113 reads the row as its track for who changed the order alone, never for which tracks a side held, which its card put out of scope.

**Measured cost.** Driven on fakes through `sync pair`, the same on `main`: a pair synced as 1, 2, 3, 4; 9, of 4's recording, put in for 4 with 4 left in the collection, and synced. 9 taken out of the rekordbox playlist: the next sync put 4, the row that had been replaced, in its place. 4 taken off Tidal instead: the next put it back there. For a row never replaced both sides end 1, 2, 3. No track is lost. `test_a_row_taken_out_of_rekordbox_brings_the_one_left_back_as_it_did` and `test_a_row_of_a_track_taken_off_tidal_puts_it_back_where_rekordbox_moved_it` pin today's ends.

**Closes when:** a removal of such a row on either side is taken as one for a row never replaced, driven through `sync pair`, and one whose match is not certain is still never read as a removal. An issue: a track a person took off comes back, and the pair is said synced.

**Closed 2026-12-28, #1994.** Such a row is read as its track for which tracks each side held at the last sync, where one side has that track no more, the pair's record names the row alone for it and nothing else can be it (`pair_plan._stood_for`, `pairs.Pair.matched`, `docs/restart/r3195.md`), so it stays off both sides. `tests/test_sync_pair_replaced_off.py` and `tests/test_sync_pair_replaced_record.py` drive it, and the two tests named above have new ends there. Since R-3398, #2115, one case it left as not told is: a row the record names under two releases, whose own release is taken off Tidal after a whole sync. The release stays off and the row stays in rekordbox. Taken out of rekordbox instead, such a row still brings the one left back.

---

## R-3196. A row put in for one that was itself put in for another left in the collection, at a new place in rekordbox, goes where Tidal lists the track

**Found:** at the review of R-3113, #1931, 2026-12-26.

**The mechanism.** The track's link names the first row for as long as the collection holds it, and the snapshot holds the second, which is gone from the playlist. The third is in no past order, and the second is read there as no track, so rekordbox's order is said unchanged (`_put_in_for` in `pair_plan`, which reads only rows in the playlist now). A first replacement put in at a new place is read as a move, since the link names the row it replaced. R-3112 is the same end after a skipped sync, with a row removed from the collection.

**Measured cost.** Driven on fakes through `sync pair`, the same on `main`: a pair synced as 1, 2, 3, 4; 9, of 4's recording, put in for 4 with 4 left in the collection, and synced; 8, of it too, put in for 9 at the front. The next sync put rekordbox to 1, 2, 3, 8. Put in for 4 at the front instead, 9 stays there. No track is lost.

**Closes when:** the row a track was last matched to is kept beside its link, so the gone row is known as that track's, driven through `sync pair`. An issue: an order a person made in rekordbox is undone and the pair said synced.

**Closed 2026-12-28, #1995.** The pair's record names the rows each track was read as (`pairs.Pair.matched`, R-3195), and one gone from the playlist since is read as that track for who changed the order alone, while it and the first row are still in the collection and the match is certain (`pair_plan._put_in_before`, `docs/restart/r3196.md`). `tests/test_sync_pair_replaced_moved.py` drives it.

---

## R-3197. A row put in for another of its recording left in the collection, moved in rekordbox after a sync pair stopped among the moves it sent to Tidal, goes back where it was

**Found:** at the review of R-3113, #1931, 2026-12-26.

**The mechanism.** What a stopped write says rekordbox held is read by the links (`as_key` in `pair_plan.plan_pair`, `ordered.rekordbox`), and the link of such a track names the row it replaced, so the move is read as no change of rekordbox's order and the stopped order, which Tidal's led, is finished over it. R-3113 reads the row as its track only where no stopped write waits.

**Measured cost.** Driven on fakes through `sync pair`, the same on `main`: a pair synced as 1, 2, 3, 4; 9, of 4's recording, put in for 4 with 4 left in the collection, and synced. Tidal put to 2, 1, 3, 4 and 5 put second in rekordbox, the sync stopped at its first move, which landed, then 9 moved to the front. Two syncs on both sides hold 2, 1, 5, 3, 4. For a row never replaced the move stands. `test_moved_after_a_sync_stopped_among_its_moves_it_goes_back_as_it_did` pins it. No track is lost.

**Closes when:** the order a stopped write says rekordbox held is read as R-3113 reads the snapshot's, driven through `sync pair` with a stop led by each side. Ledger only, by the board bar: it needs a stopped sync, and no track is lost.

---

## R-3198. Where a track Tidal lists with no title or artist stands beside a row put in for another left in the collection, a move in rekordbox made while it does not read is half undone once it reads

**Found:** at the join of R-3113 with the cards that landed beside it, #1931, 2026-12-28.

**The mechanism.** Who changed the order is asked of the row as the track it is matched to now (R-3113), while whether a track that does not read is owed its place is asked by the links (`_unread_followed` in `pair_plan`, by `as_key`), where the row is no track. So rekordbox's order is sent, the track that does not read is said to be owed nothing, and the next sync puts it where Tidal has it. The snapshot does not say whose order it is either (`pairs.Pair.order_told`), so nothing holds it once the track reads.

**Measured cost.** Driven on fakes through `sync pair` with whole syncs alone, the pair in GIG READY and synced as 1, 2, 3, 4; 9, of 4's recording, put in for 4 with 4 left in the collection.
- 1 served with no title and 9 moved to the front in rekordbox: both sides end 1, 9, 2, 3. With no row replaced they end 4, 1, 2, 3. Before R-3113 the move was undone whole, 1, 2, 3, 9.
- Tidal put to 4, 1, 2, 3 and synced, then 2 served with no title and 1 moved to the front in rekordbox: both end 1, 2, 9, 3, 9 behind a track nobody moved it past. With no row replaced they end 1, 4, 2, 3. Before R-3113 the move was undone and 9 kept its place, 9, 1, 2, 3.

No track is lost. Of 1,225 random scripts of the review, each run with the reading, without it and with no row replaced, none ended right without it and wrong with it. `test_a_move_beside_a_track_that_does_not_read_is_half_undone_as_it_reads` pins both.

**Closes when:** `_unread_followed` reads the rows there now by what they are matched to, and a snapshot left with a track not read says which tracks stand apart by whose order, driven through `sync pair`. Ledger only, by the board bar: it needs a track with no title or artist, and no track is lost.

---

## R-3199. A row put in for another of its recording left in the collection, moved in rekordbox after a sync that wrote rekordbox and recorded no snapshot, or left an unread track apart, goes back where it was

**Found:** at the review of R-3113, #1931, 2026-12-26.

**The mechanism.** R-3113 reads such a row as its track in the last snapshot only where the pair says whose order the snapshot holds (`pairs.Pair.order_told`), since elsewhere the sides may stand apart by an order made on Tidal and never taken, or rekordbox may stand as a sync wrote it. That is not said after a sync that wrote rekordbox and stopped, was served a short list, or skipped Tidal in a pair whose Tidal order is never written, after one that left a track it could not read apart on the two sides, nor in a record from before R-3113. The row's move is then read as nobody's, as it was before, and the sync that puts it back says it again, so the next move is kept.

**Measured cost.** Driven on fakes through `sync pair`, the same on `main`: a pair outside GIG READY synced as 1, 2, 3; 9, of 3's recording, put in for 3 with 3 left in the collection, and synced. Tidal put to 2, 1, 3 and Tidal skipped at its gate, then 9 put second: the next sync put rekordbox to 2, 1, 9. `test_moved_there_after_a_sync_that_wrote_rekordbox_alone_it_goes_back_as_it_did` and `test_a_record_that_does_not_say_whose_order_it_is_moves_nothing_until_the_next` pin it. No track is lost.

**Closes when:** a sync that writes rekordbox and records no snapshot keeps the order it left there, in every pair, and a snapshot says which tracks stand apart by whose order. Ledger only: it is one move, made straight after such a sync, and a second holds.

---

## R-3200. Where the row a track's link still names is taken out of the collection while a sync pair plan waits at its gate, and a track with no title or artist is moved on Tidal, the write is refused though a new plan would write the same

**Found:** at the join of R-3113 with R-3111, #1931, 2026-12-28.

**The mechanism.** The check before the write asks who would lead a new plan with the links and matches the waiting plan had (`pair_model.UnreadMove`). With the row the link names gone from the collection, a new plan reads the link no more and the row put in as its track in every order, which can have rekordbox lead where the check says Tidal would.

**Measured cost.** Driven on fakes through `sync pair`: a pair synced as 1, 2, 3, 4; 9, of 4's recording, put in for 4 with 4 left in the collection, and synced; 1 served with no title, rekordbox put to 1, 3, 9, 2 and rekordbox skipped, then put to 9, 1, 3, 2. With the plan at its gate 4 was removed from the collection and Tidal put from 1, 3, 4, 2 to 3, 1, 4, 2: the write is refused as stale, nothing written, and the next run makes it. 6 of 393 states driven with a row or another sync changing at the gate, all of this kind.

**Closes when:** a row a plan's link names that is gone by the check has the plan made again rather than judged, driven through `sync pair`. Ledger only, by the board bar: it needs a track with no title or artist, and costs one more run.

---

## R-3201. In a pair whose Tidal order is never written, a Tidal order made while a track did not read, or put back after a sync that skipped Tidal, is never taken into rekordbox

**Found:** at the review of R-3113, #1931, 2026-12-26.

**The mechanism.** Where the last sync left the sides in another order, rekordbox leads the next with neither changed (R-1404, `pair_merge.merge`). That is right where rekordbox's order led, which such a pair never sends to Tidal. It is wrong where the sides stand apart because a track that did not read was moved on Tidal, whose place no such pair follows, and after a sync that skipped Tidal, since rekordbox is held against the snapshot and not the order that sync left. Nothing kept says which it was.

**Measured cost.** Driven on fakes through `sync pair`, the same on `main`, no row replaced: a pair outside GIG READY synced as 1, 2, 3. Tidal put to 3, 2, 1 while 3 has no title, and synced, rekordbox 2, 3, 1: once 3 reads it stays at 2, 3, 1, two syncs on. And Tidal put to 3, 1, 2 with Tidal skipped at its gate, rekordbox 3, 1, 2, then Tidal put back to 1, 2, 3: rekordbox stays at 3, 1, 2. The guide says a Tidal reorder is taken into rekordbox, and that the order made last leads after a skipped sync. No track is lost.

It is not R-1414 or R-1415, which begin with an order made in rekordbox.

**Closes when:** such a pair keeps which side led the order it left, and takes Tidal's where Tidal's was made last, both ways driven through `sync pair`, with an order made in rekordbox still standing (R-1404). Ledger only, by the board bar: it needs a track that does not read or a skipped sync, and no track is lost.

---

## R-3202. A track Tidal lists with no title or artist, moved there while a stopped sync pair's order is still to be finished, undoes the order made in rekordbox once it reads and a sync skipped a side

**Found:** at the review of R-3108, #1926, 2026-12-26.

**The mechanism.** The sync after the stop reads the move and holds the pair as it is, keeping nothing of the move. The next sync skips a side: only that one says the track was moved, so Tidal's order leads once the track reads, over the order the stop was making and over one made in rekordbox since. With every track read rekordbox's order leads. R-3108 mended the same end where a sync since the last whole one had already let the move lead (`pair_write._leading`); here the pair was synced whole in that order first, so what the track is judged from is the same order both ways. Not R-3110, which needs no stop.

**Measured cost.** Driven on fakes through `sync pair`, the same on `main`: a pair synced as 2, 3, 1, 4; 1 served with no title; rekordbox put to 1, 3, 4, 2 and the sync stopped after its first move; Tidal put to 4, 1, 2, 3 and synced; rekordbox put to 2, 3, 1, 4 and Tidal skipped at its gate. With 1 read again both sides ended 3, 1, 4, 2, an order nobody made, and with every track read 2, 3, 1, 4. No track is lost. With no order made in rekordbox after the stop it ends 3, 1, 4, 2 too, and 1, 3, 4, 2 with every track read; with no skipped side after it, right. Rare: it needs a stop, a move on Tidal and a skipped side before the track reads.

**Beside it**, in the same function and each its own fault: `r3108-a-place-put-back-after-a-write-that-sent-nothing.md` and `r3108-a-short-listing-after-a-stop.md`.

**Closes when:** the script above ends 2, 3, 1, 4 through `sync pair`, and the one with no order made in rekordbox since 1, 3, 4, 2. Ledger only, by the board bar: it needs a stopped sync, a skipped side and a track with no title before it, and no track, row or file is lost.

---

## R-3203. After sync pairs that stopped and none that skipped a side, a move on Tidal of a track with no title or artist that a write of ours put back undoes an order made in rekordbox since

**Found:** at the last review of R-3108, #1926, 2026-12-28.

**The mechanism.** `pair_write._leading` lets go of a move whose track stands, in the order kept, where it was last known, only at a sync that skips a side after one that did (`held.side_skipped`), since after stops alone R-3102 keeps a move the stops' own moves carried the rest past. At the first skipped sync after a stop the older move is kept too.

**Measured cost.** Driven on fakes through `sync pair`, the same before R-3108: a pair synced as 1, 2, 3, 4; 3 served with no title; rekordbox put to 3, 2, 1, 4 and the sync stopped after its first move; Tidal put to 1, 3, 2, 4 and synced; rekordbox put to 1, 4, 3, 2 and rekordbox skipped at its gate; rekordbox put to 1, 3, 4, 2. With 3 read again both sides end 1, 4, 2, 3, and with every track read 1, 3, 4, 2. Of 370 histories 6 end wrong so that end right without `held.side_skipped`, and none the other way. No track is lost.

**Closes when:** that half is dropped and the script ends 1, 3, 4, 2. Two tests change their end then, `test_a_move_made_before_or_after_a_stop_alone_leads_as_it_did` (its sixth script, 1243, where with every track read it ends 4231) and `test_a_move_of_a_track_not_read_leads_after_stops_alone` (its tenth, 2413, which has no run with every track read to say). Ledger only, by the board bar: it needs a stopped sync, a skipped side and a track with no title before it, and no track, row or file is lost.

---

## R-3204. A track Tidal lists with no title or artist, put back there after a sync pair whose write stopped before its first move, loses that order once it reads where a sync since skipped a side

**Found:** at the second review of R-3108, #1926, 2026-12-26.

**The mechanism.** With a stopped write in hand a sync lets go of a track that stands where it was last known before the stop, since that write's own moves may have put it there (`pair_write._leading`, where `PairPlan.stop_ways` is not empty). A write that stopped before its first move has the order it began in as its one way, so it is asked the same, though it moved nothing. The end is what it was before R-3108. Kin to R-3096.

**Measured cost.** Driven on fakes through `sync pair`, the same before R-3108: a pair synced as 1, 2, 3, 4; 1 served with no title; Tidal put to 2, 3, 1, 4 and rekordbox skipped at its gate; rekordbox put to 3, 2, 1, 4 and the sync stopped before its first move; Tidal put to 1, 2, 3, 4 and Tidal skipped at its gate. With 1 read again both sides ended 3, 2, 1, 4, and with every track read 1, 2, 3, 4. With no skipped sync after the stop it ends right. No track is lost.

**Tried at the review, each driven and none safe.** Asking whether a stop sent any move mends this and breaks five of 22 histories that end right; asking whether the stop has more than one way is wrong where every move had landed; asking whether the track stands as a way has it undoes R-3108's rule.

**Beside it**, in the same function and each its own fault: `r3108-a-move-read-while-a-stopped-write-is-in-hand.md` and `r3108-a-short-listing-after-a-stop.md`.

**Closes when:** the script above ends 1, 2, 3, 4 through `sync pair`, `test_a_move_a_sync_took_as_tidals_order_leads_over_none_made_since` holding. Ledger only, by the board bar: it needs a stopped sync, a skipped side and a track with no title before it, and no track, row or file is lost.

---

## R-3205. A track Tidal lists with no title or artist, put back there where it first stood while rekordbox's order is still owed, undoes an order made in rekordbox after the sync that skipped a side then

**Found:** at the last merge of R-3108, #1926, 2026-12-28.

**The mechanism.** Rekordbox's order, still owed, leads a sync that finds the track moved back to where Tidal is known to have had it (R-3161), so no write takes the move, and what that sync keeps says it may still lead (`pair_write._leading`). It then leads over an order made in rekordbox after that sync. Before R-3108 the track stood where it was first known, so it was read as not moved, and the later order led. Moved anywhere else it leads nothing now, where before R-3108 it undid the later order.

**Measured cost.** Driven on fakes through `sync pair`: a pair synced as 1, 2, 3, 4; 2 served with no title; Tidal put to 2, 1, 3, 4 and rekordbox skipped at its gate; rekordbox put to 1, 2, 4, 3 and Tidal skipped; Tidal put to 1, 2, 3, 4 and rekordbox skipped; rekordbox put to 4, 2, 3, 1. With 2 read again both sides end 1, 2, 4, 3, and before R-3108, and with every track read, 4, 2, 3, 1. One random history of 1,055 comparable, where 169 end right that did not. No track is lost.

**The same kept state another way**, found at the last review: 1 let lead by a sync, then 3 no longer read and 1 read again. `unread 1, rekordbox 2134, skips account, account 2134, rekordbox 4213, skips rekordbox, account 2314, skips rekordbox, rekordbox 4132, skips account, unread 3, account 2134, skips rekordbox, unread 23, rekordbox 2413`, each a side's order or the side skipped, ends 4, 1, 3, 2, and before R-3108 and with every track read 2, 4, 1, 3.

**Not mended by letting such a move go at that sync**: `test_a_move_a_sync_took_as_tidals_order_leads_over_none_made_since` has the same history with no order made in rekordbox after, where Tidal's move is the last and must lead. What the sync keeps cannot tell the two apart, since the later order is not made yet.

`test_known_wrong_an_order_made_after_one_put_back_under_an_owed_order_ends_1243_not_4231` pins it.

**Tried on a copy at that review.** In `pair_plan`, where the order kept is read (`as_left`), a move a sync already knew of leads nothing once rekordbox was reordered since that sync: 34 of 140 such histories mended, and 2 of 26 others, none broken. It does not reach a stopped order being finished, was not run over the suite, and would change ends other cards pin.

**Closes when:** both histories end in the order last made in rekordbox through `sync pair`, that test's history with none made after still ending in Tidal's. Ledger only, by the board bar: it needs skipped syncs and a track with no title before it, and no track, row or file is lost.

---

## R-3206. Two tracks Tidal lists with no title or artist, moved there after a sync pair that stopped, lose that order once they read where the next sync skipped a side and Tidal listed the playlist short of another track

**Found:** at the build of R-3108, #1926, 2026-12-26.

**The mechanism.** With a stopped write in hand `pair_write._leading` lets go of a move the first known order does not show, since the stop's own moves may read as one. Where Tidal lists the playlist short, a move past the track left out cannot be seen, so a person's own move reads the same and is let go too. Told the other way, one not read put back on Tidal then would undo an order made in rekordbox later. The two read the same off a short listing, so no rule asked there tells them apart.

**Measured cost.** Driven on fakes through `sync pair`: a pair synced as 1, 2, 3, 4; 2 and 3 served with no title; Tidal put to 2, 3, 1, 4 and rekordbox skipped at its gate; rekordbox put to 4, 1, 2, 3 and the sync stopped before its first move; Tidal put to 2, 1, 4, 3 and Tidal skipped at its gate, its playlist served without 4. With 2 and 3 read again both sides ended 4, 1, 2, 3, and with every track read, and before R-3108, 2, 1, 4, 3. One of 247 comparable histories made of a stop and a short listing; R-3108 mends 27 of them. No track is lost. The short listing is a fake's: whether Tidal serves one in the sync after a stop is not measured.

**Beside it**, in the same function and each its own fault: `r3108-a-move-read-while-a-stopped-write-is-in-hand.md` and `r3108-a-place-put-back-after-a-write-that-sent-nothing.md`.

**Closes when:** the script above ends 2, 1, 4, 3 through `sync pair`, `test_a_short_listing_after_a_stop_says_no_move_was_made_since` holding. Keeping nothing of an unread track off a short listing, and judging it at the next whole one, is the way to try. Ledger only, by the board bar: it needs a stopped sync, a skipped side and a track with no title before it, and no track, row or file is lost.

---

## R-3207. A track Tidal lists with no title or artist, left out of a short listing and moved there meanwhile, loses that move to an order made in rekordbox before Tidal listed it again

**Found:** at the last review of R-3108, #1926, 2026-12-28.

**The mechanism.** A sync Tidal's order led has let the track's earlier move go (`pair_write._leading`). Tidal then leaves the track out of a short listing, and lists it again at another place. Before R-3108 the earlier move, never let go of, still had Tidal's order lead, which happened to be right; now it leads nothing, and nothing says the track moved while it was not listed.

**Measured cost.** Driven on fakes through `sync pair`: a pair synced as 1, 2, 3, 4; 4 served with no title; Tidal put to 1, 2, 4, 3, rekordbox to 3, 1, 2, 4, and rekordbox skipped at its gate; a sync with 4 not listed; 4 listed again, first; rekordbox put to 3, 2, 1, 4 and rekordbox skipped. With 4 read again both sides end 3, 2, 1, 4, and before R-3108, and with every track read, 4, 1, 2, 3. One of 750 random histories. No track is lost. The short listing is a fake's.

**Closes when:** that script ends 4, 1, 2, 3 through `sync pair`, `test_a_move_a_sync_took_as_tidals_order_leads_over_none_made_since` holding. Ledger only, by the board bar: it needs a skipped sync and a track with no title before it, and no track, row or file is lost.

---

## R-3208. Where a track Tidal lists with no title or artist was moved on Tidal after a sync pair that stopped once it had written rekordbox, and that stop's own order puts another track on the other side of it, its row can go first, ahead of a track nobody moved it past

**Found:** at the merge review of R-3121, #1942, 2026-12-28.

**The mechanism.** The finish places such a track by the tracks held when the stop began, and where the finished order has no place for it among them, by the ones it was moved past alone (`plan_pair`, the call of `pair_plan._placed_beside`). A track the stop's own order carries past it leaves it no place among the first, and among the second the first slot that fits is the front, so a track both sides had ahead of it falls behind it.

**Measured cost.** Driven on fakes through `sync pair`: 4 served with no title, a pair synced as 1, 2, 3, 4, 6; 6 put first in rekordbox and 5 added last, and the sync stopped at its add, rekordbox written as 6, 1, 2, 3, 4, 5. Tidal put to 1, 4, 2, 3, 6, 5. Both sides end 4, 6, 1, 2, 3, 5, where 6, 1, 4, 2, 3, 5 is right. Before R-3121 rekordbox kept 6, 1, 2, 3, 4, 5, Tidal stood at the right order until 4 read, and was then put to rekordbox's. No track is lost.

Of 390 random histories, 350 of them with a stop, driven beside the cards that landed first and against the same tree without R-3121, 349 end the same, 30 better with it, 3 trade one pair for another, 3 end otherwise and neither better, and 5 worse. Two of the worse are a track put first so, after two stops with a skipped sync between them; the others are kinds the residuals beside this one name. All 40 histories with no stop end the same. None of the 5 is new with those cards.

**Closes when:** such a track is placed by the tracks held then without those the stop's own order carries past it, before it is placed by the ones it was moved past alone, driven through `sync pair`. Tried in a copy at the review: the history above then ends right, and `tests/test_sync_pair_unread_place.py` holds. No issue: a song order after a stopped sync, which the board bar keeps in the ledger.

---

## R-3209. After a sync pair that wrote rekordbox by its own order and stopped, and a sync that finished it there and skipped Tidal, a track Tidal lists with no title or artist that is then moved on Tidal keeps its old row, and Tidal's place for it is undone once it reads

**Found:** at the build of R-3121, #1942, 2026-12-26.

**The mechanism.** After a sync that skipped Tidal and finished the stop by rekordbox's order, that order is the one owed, never the stop's, so a move of the track after it is not followed (`plan_pair`, the clause before `pair_plan._finish_moved`): followed on the stop's own order it undid the later one.

**Measured cost.** Driven on fakes through `sync pair`, both sides ending as on `main`: a pair synced as 1, 2, 3, 4; 1 served with no title, 6 added on Tidal, rekordbox put to 2, 1, 4, 3 with 5 added last, and the sync stopped at its add, rekordbox written as 2, 1, 4, 6, 3, 5. A sync skipped Tidal, and Tidal was then put to 2, 3, 4, 6, 1, 5. The next left rekordbox at 2, 1, 4, 6, 3, 5 and Tidal at 2, 4, 6, 1, 3, 5, and with 1 read again Tidal was put back to rekordbox's. No track is lost.

With nothing skipped the track is followed, and so it is where the sync that follows it skips rekordbox (R-3117).

**Closes when:** a sync after a finish by rekordbox's order that skipped Tidal follows a move made since that sync onto that order, driven through `sync pair`. No issue: a song order after a stopped sync, which the board bar keeps in the ledger.

---

## R-3210. Where a track Tidal lists with no title or artist was moved on Tidal after a stop that wrote rekordbox, a second stop among its moves wrote its row there, and it was then put back, its row keeps the place the second stop gave it

**Found:** at the review of R-3121, #1942, 2026-12-26.

**The mechanism.** A stop among its moves may itself have put such a track where Tidal lists it, half done, so only one surely moved since the reading that settled is followed (`plan_pair`, `kept_after.order`). One put back before that reading is part of it. This is R-3082's conservative reading, which the card asks for, met one stop later.

**Measured cost.** Driven on fakes through `sync pair`: a pair synced as 1, 2, 3, 4; 1 served with no title, rekordbox put to 2, 1, 4, 3 with 5 added last, Tidal put to 1, 4, 3, 2, and the sync stopped at its add, rekordbox written as 1, 4, 3, 5, 2. Tidal put to 4, 3, 2, 1, 5, and the next sync stopped at its first move, which never landed, rekordbox written as 4, 3, 5, 2, 1. Tidal put back to 1, 4, 3, 2, 5. Both sides end 4, 3, 5, 2, 1. Before R-3121 both ended 1, 4, 3, 5, 2, because the first move was never followed. No track is lost.

**Closes when:** a stop's record says which of its moves landed, so a place its half done moves cannot explain is read as a person's. No issue: two stops in a row around a move and its undoing, and one drag puts it back.

---

## R-3211. Where a track Tidal lists with no title or artist was put last on Tidal after a sync pair that wrote rekordbox by its own order and stopped, and a second stop then skipped rekordbox, both sides put it near the front

**Found:** at the merge review of R-3121, #1942, 2026-12-28.

**The mechanism.** The second stop's own order has the track right, but the finish judges what moved from where the first stop began, so it takes the track for one moved since and leaves it out of that order, and the second stop's order for rekordbox's rows leaves out a track followed for a move too (`plan_pair`, `row_order`). `pair_plan._finish_followed` then puts it behind the track Tidal's half written list has it behind.

**Measured cost.** Driven on fakes through `sync pair`: a pair synced as 1, 2, 3, 4; 1 served with no title, rekordbox put to 3, 4, 1, 2 with 5 added first, and the sync stopped at its add, rekordbox written as 5, 3, 4, 1, 2. 1 put last on Tidal, 7 added behind 3 in rekordbox, and a sync that skipped rekordbox stopped at its add. Both sides end 5, 1, 3, 7, 4, 2, where 5, 3, 7, 4, 2, 1 is right. Before R-3121 Tidal ended so until 1 read, rekordbox kept 5, 3, 7, 4, 1, 2, and Tidal was then put to it. No track is lost.

With no second stop, or one that wrote rekordbox, both sides end 5, 3, 7, 4, 2, 1.

**Closes when:** a track not moved since a second stop began is placed by the order that stop owed, driven through `sync pair`. No issue: a song order after two stopped syncs, which the board bar keeps in the ledger.

---

## R-3212. Where a track that reads was moved on Tidal too, after a sync pair that stopped once it had written rekordbox, a move of a track Tidal lists with no title or artist is not followed and is undone once it reads

**Found:** at the review of R-3121, #1942, 2026-12-26.

**The mechanism.** A track that reads having moved since, nothing of the stop is finished and Tidal's order leads. The rule for a stop passed over so (`pair_plan._since_followed`, R-3082) follows a row only where the stop says the order it owed rekordbox's rows, and one that wrote rekordbox owed none. R-3121 follows a sure move at a finish alone.

R-3118, R-3119 and R-3120 name the same function and are other losses, in other states.

**Measured cost.** Driven on fakes through `sync pair`, the same on `main`: a pair synced as 1, 2, 3, 4; 1 served with no title, rekordbox put to 2, 1, 4, 3 with 5 added last, Tidal put to 1, 4, 3, 2, and the sync stopped at its add, rekordbox written as 1, 4, 3, 5, 2. Tidal then put to 3, 4, 2, 1, 5. The next left rekordbox at 1, 3, 4, 2, 5 and Tidal as it was put, and with 1 read again the one after put Tidal to 1, 3, 4, 2, 5. No track is lost.

`test_after_a_stop_that_wrote_rekordbox_it_keeps_its_place_there` holds the row where a move is not sure.

**Closes when:** the sync that passes over a stop that wrote rekordbox follows a track surely moved on Tidal since, driven through `sync pair`. No issue: a song order after a stopped sync, which the board bar keeps in the ledger.

---

## R-3213. Where a track Tidal lists with no title or artist changes sides with one other track alone on Tidal, after a sync pair that stopped once it had written rekordbox, its row stays where that write put it and both sides are put in rekordbox's order once it reads

**Found:** at the build of R-3121, #1942, 2026-12-26.

**The mechanism.** The finish of such a stop follows a track surely moved on Tidal since, and of two that changed sides alone, one of them read, which a person moved is a guess, so it is left (`pair_plan._finish_moved`, the function its sibling residual on a skipped side names for another loss, the reading the card asked for). Whichever of the two was moved, their order on Tidal is the person's, and rekordbox's row stands against it.

**Measured cost.** Driven on fakes through `sync pair`, the same on `main`: a pair synced as 1, 2, 3, 4; 1 served with no title, rekordbox put to 2, 1, 4, 3 with 5 added last, Tidal put to 1, 4, 3, 2, and the sync stopped at its add, rekordbox written as 1, 4, 3, 5, 2. Tidal then put to 4, 1, 3, 2, 5. The next left rekordbox at 1, 4, 3, 5, 2 and Tidal at 4, 1, 3, 5, 2, and with 1 read again the one after put Tidal back to 1, 4, 3, 5, 2. No track is lost.

The track that stop itself added counts for nothing, since the write began without it: with 3 the one served with no title and Tidal put to 1, 4, 2, 5, 3, past 2 and 5, both sides end 1, 4, 3, 5, 2, as on `main`.

The same reading holds after a sync since that followed the track and skipped Tidal, where the row then keeps the first move's place and not the one from before the stop. From that stop, Tidal put to 4, 3, 1, 2, 5, a sync that skipped Tidal, then Tidal put to 4, 1, 3, 2, 5: both sides end 4, 3, 1, 5, 2, on `main` 1, 4, 3, 5, 2. With 3 taken off Tidal as well and 1 put first, they end 4, 1, 5, 2 where `main` ends 1, 4, 5, 2, the place 1 was put back in.

After a stop that skipped rekordbox such a track is followed (R-3052).

**Closes when:** the finish of such a stop takes Tidal's order of two that changed sides since, whichever was moved, unless the stop's own moves may be why, driven through `sync pair`. No issue: a song order after a stopped sync, which the board bar keeps in the ledger.

---

## R-3214. After a sync pair stopped among its moves a second time, a sync that skips neither side and adds a track over an old list records that list as synced, and the half done order then goes into rekordbox

**Found:** at the review of R-3124, #1949, 2026-12-26.

**The mechanism.** R-3086 and R-3124 say which orders Tidal may stand in on what a sync that skipped a side keeps (`pairs.OrderLeft`). One that skipped neither records a snapshot instead, which ends the stop and lets go of all of it. An add moves nothing and is answered over the list the plan read, so where that was an old one the snapshot holds an order Tidal does not stand in, and the half done order, the new track last, reads as a person's at the next sync. R-3085 is a list in the order the stop was moving to, with nothing added.

**Measured cost.** Driven on fakes through `sync pair`, the same before R-3124 and after. A pair synced as 1, 2, 3, 4, a first stop, and a second that left Tidal 4, 2, 1, 3; rekordbox put to 3, 2, 1, 4 with 5 new, last, and a sync that skipped neither side served 3, 2, 1, 4 until its add landed, with no sync that skipped Tidal before it or two: the next syncs leave both sides 4, 2, 1, 3, 5. No track is lost.

**Closes when:** a sync that finishes a stopped order and only adds over a list that may be old records no snapshot from it, or keeps beside the snapshot the orders Tidal may stand in; driven through `sync pair`, with an order made on Tidal once a list shows the add still leading. Ledger only, by METHOD's rule of 2026-12-27 on song order findings: it takes a stopped sync first and no track is lost.

---

## R-3215. After a sync pair stopped among its moves once, two syncs that skip Tidal over an old list before a track is added still let the half done order into rekordbox

**Found:** at the build of R-3124, #1949, 2026-12-26.

**The mechanism.** R-3124 is this after a second stop, closed. `pair_plan._stop_left` says where a stop's moves can have left Tidal only where another stop came before it, since that card put a first stop alone out of scope. After one stop, two syncs that skipped Tidal keep the old list's order, and the add after them says nothing of where the moves had got.

**Measured cost.** Driven on fakes through `sync pair`, the same before R-3124 and after. A pair synced as 1, 2, 3, 4; rekordbox put to 4, 3, 2, 1 and the sync stopped with Tidal at 2, 1, 3, 4 (also 3, 2, 1, 4); two syncs that skipped Tidal, served 1, 4, 2, 3 (also 3, 1, 4, 2); rekordbox put to that order with 5 new, last, and one sync that skipped rekordbox added it over the same list: the next syncs leave both sides 2, 1, 3, 4, 5. With one such sync before the add, or none, it stays right. No track is lost.

**Closes when:** `_stop_left` says it after a first stop too, its last condition dropped, driven through `sync pair` with an order a person made on Tidal once a list shows the add still leading. Ledger only, by METHOD's rule of 2026-12-27 on song order findings: it takes a stopped sync first and no track is lost.

---

## R-3216. After a sync pair stopped among its moves a second time, an old list in the order that stop was going to is taken for its moves having landed where no sync knows Tidal had stood in that order, and the half done order still goes into rekordbox

**Found:** at the merge of R-3124, #1949, with R-3085, #1906, 2026-12-28.

**The mechanism.** R-3085 takes a list that shows the end of a stop's moves for their landing unless Tidal is known to have stood in that order before, and `pair_plan._stop_left` then says that order alone. Nothing knows it where a person put Tidal there and back between two syncs, or where both stops were recorded by a version from before R-3085, whose record does not say.

**Measured cost.** Driven on fakes through `sync pair`, each the same before R-3124. A pair synced as 1, 2, 3, 4, a first stop that left Tidal 2, 1, 3, 4; Tidal put to 1, 4, 2, 3 and back with no sync between; a second stop on the way to 1, 4, 2, 3 that left 4, 2, 1, 3; syncs that skipped Tidal served 1, 4, 2, 3, then 5 added last over it: both sides end 4, 2, 1, 3, 5. With the older version's records: stopped on the way to 4, 3, 2, 1, then on the way back to 1, 2, 3, 4 with Tidal at 2, 3, 1, 4; one to three syncs that skipped Tidal served 1, 2, 3, 4, and 5 added over it: both sides end 2, 3, 1, 4, 5. No track is lost.

**Closes when:** a list in that order within six hours of the last move no longer ends where the moves can have left Tidal, driven through `sync pair` with an order a person made on Tidal after it still leading. Ledger only, by METHOD's rule of 2026-12-27 on song order findings: it takes a stopped sync first and no track is lost.

---

## R-3217. Where Tidal's order leads and a sync that skipped rekordbox added a row last on Tidal, the row a person put in rekordbox just before a track Tidal lists with no title or artist goes behind it on both sides if another row between the two was moved, or added, on Tidal by a person

**Found:** at the build of R-3132, #1955, 2026-12-26.

**The mechanism.** `pair_plan._put_before` walks rekordbox's rows and puts before the unread track the run of owed rows that ends at it. A row between them that is not owed ends the run, since the skipped sync's own order has already placed what stands before a track it read. One a person has since moved on Tidal, or added there, stands elsewhere there by that person's hand and placed nothing, so the row before it is left with nothing it was put before.

**Measured cost.** Driven on fakes through `sync pair`, the same on `main`, a pair synced as 4, 3, 2, 1 with 1 served with no title. 5 and 6 added in rekordbox between 2 and 1, rekordbox skipped, then 6 moved to the head on Tidal: both sides end 6, 4, 3, 2, 1, 5, where they end 6, 4, 3, 2, 5, 1 with every track read; the same after a stop before the first move. And 5 added so and rekordbox skipped, 6 added last on Tidal and between 5 and 1 in rekordbox, a sync that stops before its first move and a whole one: both end 4, 3, 2, 1, 5, 6, where they end 4, 3, 2, 5, 1, 6 with no stop. The same end where 6, added so on Tidal, does not read either, stop or none. No track is lost. All are pinned in `tests/test_sync_pair_unread_place.py` as known wrong.

**Closes when:** a row between the two that a person moved or added on Tidal no longer ends the run, keeping Tidal's place itself, driven through `sync pair`. Ledger only, by METHOD's rule of 2026-12-27 on song order findings.

---

## R-3218. Where a sync that stopped before its first move added a row on Tidal beside one owed its place before a track listed with no title or artist, and one of the two is then moved on Tidal, or a move there changes nothing while that track does not read, the other goes before the track as rekordbox has it, where with every track read Tidal's order stands

**Found:** at the build and reviews of R-3132, #1955, 2026-12-28.

**The mechanism.** `pair_plan._added_last` takes each row the stop added as still owed the place it has in rekordbox unless that row itself moved on Tidal since (R-3081's rule for the first row, and R-3132's for those beside it). With every track read, a person's move on Tidal after the stop makes Tidal's order lead whole, the rows behind the track among them. A move past the track alone that leaves Tidal's list as it was cannot be seen at all.

**Measured cost.** Driven on fakes through `sync pair`: a pair synced as 4, 3, 2, 1 with 3 and 1 served with no title; 5 added in rekordbox just before 1 and rekordbox skipped, 6 added between them, a sync that stops before its first move, then 5 put after 4 on Tidal: both sides end 4, 5, 3, 2, 6, 1, where they ended 4, 5, 3, 2, 1, 6 before R-3132 and do with every track read. Of 810 random histories at R-3132's build and review, 175 end right with its change alone and 16 without it alone; of 760 more beside what landed since, 100 and 20. All 36 are of these two kinds, after a second stop as after one. The place kept is one the person gave the row in rekordbox, and no track is lost.

**Closes when:** which of the two orders a person means for a row they did not move is settled, and both rows follow it, driven through `sync pair`. Ledger only, by METHOD's rule of 2026-12-27 on song order findings.

---

## R-3219. Where Tidal's order leads and a sync that skipped rekordbox added a row last on Tidal, the row a person put in rekordbox just before a track Tidal lists with no title or artist goes behind it on both sides if the row's own track is listed with no title or artist by the next sync

**Found:** at the review of R-3132, #1955, 2026-12-26.

**The mechanism.** `pair_plan._put_before` moves only a row whose track reads. One that stops reading between its add and the next sync is an unread track itself, followed to where Tidal lists it, which is last as the add left it.

**Measured cost.** Driven on fakes through `sync pair`, the same on `main`: a pair synced as 4, 3, 2, 1 with 1 served with no title; 5 added in rekordbox between 2 and 1, rekordbox skipped; then 5 served with no title too, and a whole sync: both sides end 4, 3, 2, 1, 5, and stay so once both read, where they end 4, 3, 2, 5, 1 had 5 read all along. After a stop before the first move that added 6 beside 5, with 6 then not read, 5 is kept before 1 and 6 is not: 4, 3, 2, 5, 1, 6. No track is lost.

Not R-3133, where the track the row was put before is the one whose reading changes.

**Closes when:** a row owed rekordbox's place and still last on Tidal as its add left it is put before such a track though its own does not read, driven through `sync pair`. Ledger only, by METHOD's rule of 2026-12-27 on song order findings.

---

## R-3220. Where a sync that stopped before its first move added a row on Tidal beside one owed its place before a track listed with no title or artist, and a sync that skips a side is then served a list short of that row, both rows go behind that track on both sides

**Found:** at the second review of R-3132, #1955, 2026-12-27.

**The mechanism.** `pair_plan._added_unsent` reads what the stopped sync added from that stop's record only until a sync since keeps an order, since a row that order lacks may be one a person took off. One served short of the row keeps an order that lacks it too, though it says the row is still owed its place (`pairs.OrderLeft.owed`).

**Measured cost.** Driven on fakes through `sync pair`, the same on `main`: a pair synced as 4, 3, 2, 1 with 1 served with no title; 5 added in rekordbox between 2 and 1 and rekordbox skipped, 6 added between 5 and 1 and a sync that stops before its first move, a sync with Tidal skipped whose list counts 6 and leaves it out, and a whole one: both sides end 4, 3, 2, 1, 5, 6, where they end 4, 3, 2, 5, 6, 1 with every track read. The same with rekordbox skipped by the short sync where the stop had written it; right where the stop had skipped it too. No track is lost.

**Closes when:** a row the order kept since lacks and still says is owed is read from the stop, and one it lacks and does not owe is not, driven through `sync pair`. The review tried that on 60 scripts and it held, after the last review round this unit had. Ledger only, by METHOD's rule of 2026-12-27 on song order findings.

---

## R-3221. A row a sync that skipped rekordbox added last on Tidal, whose release there was since replaced with another of the same row, last too, is still put before the track Tidal lists with no title or artist

**Found:** at the review of R-3132, #1955, 2026-12-26.

**The mechanism.** `pair_plan._added_last` compares rows and not releases, so the new release reads as the add the sync made, still last.

**Measured cost.** Driven on fakes through `sync pair` with no stop, the same on `main`: 5 put before 1 in rekordbox, 1 served with no title, rekordbox skipped, then the release of 5 replaced on Tidal by another of the same recording, last: both sides end 4, 3, 2, 5, 1, where with every track read they end 4, 3, 2, 1, 5. A row a stopped sync added beside it reads the same way since R-3132. The place it takes is the one the person gave it in rekordbox, and which of the two they meant a listing does not say. No track is lost.

**Closes when:** a release that is not the one the sync added keeps Tidal's place. Ledger only: the order it ends in is one the person made.

---

## R-3222. Where a sync after a stopped sync pair added a track to Tidal and moved it over an old list, and the next sync is served that same list with the write in it, the order Tidal really holds still goes into rekordbox

**Found:** at the review of R-3123, #1948, 2026-12-26.

**The mechanism.** Which order such a write left Tidal in stays in doubt until a list holding the added track shows none of the orders in doubt. A list that is old but shows the write's own add and moves on it does just that, and reads as one from after it.

**Measured cost.** Driven on fakes through `sync pair`, the same before R-3123 and after. Finished as 4, 3, 2, 1; rekordbox put to 5, 2, 1, 3, 4 with 5 new and a sync that skipped rekordbox served 2, 1, 3, 4, so Tidal really stood 5, 4, 3, 2, 1; the next sync served 5, 2, 1, 3, 4 and the one after the true list: both sides end 5, 4, 3, 2, 1. No track is lost.

**Closes when:** the provider says which reading is from after a write, which nothing it serves does today. Ledger only: no list tells this from a right one, and it takes two old lists in a row that already show the write.

---

## R-3223. Once a stopped sync pair was finished, a sync that only moves tracks on Tidal, planned from an old list, leaves an order nobody made there, which the next sync brings into rekordbox

**Found:** at the build of R-3123, #1948, 2026-12-26.

**The mechanism.** R-3123 is this with a track added beside the moves, closed. The moves are sent by their place in the list the plan read, so over an old list they move other tracks than were meant, and the order Tidal then stands in is none known. With a track added, the write says that order is in doubt until a list holding that track shows another (`OrderLeft.may_stand`). With none added no list is known to be from after the moves by what is on it, so nothing is said. A list asked for six hours after the last move sent (R-3084) that shows none of the orders in doubt also ends one since R-3123 (`pair_write._may_stand`), and might end this one.

**Measured cost.** Driven on fakes through `sync pair`, the same before R-3123 and after. A pair synced as 1, 2, 3, 4; finished as 4, 3, 2, 1 after a stop; rekordbox put to 2, 3, 1, 4 and a sync that skipped rekordbox served 3, 2, 1, 4 throughout, so Tidal really stood 3, 4, 2, 1: the next syncs leave both sides so. Three others tried ended right: one where the moves left Tidal in an order it had stood in before, and two after a second stop, where they left it in the order that stop owed. No track is lost. It needs the old list at every reading of that sync, the one after its moves among them.

**Closes when:** the order such moves can have made of the one last kept for Tidal is not read as a person's, with something that ends that doubt, a time or a later reading; driven through `sync pair`. Ledger only, by METHOD's rule of 2026-12-27 on song order findings: a stopped and a skipped sync come before it.

---

## R-3224. Once a stopped sync pair was finished, a sync served an old list that adds two tracks Tidal held before, one of them since taken off, still leaves an order nobody made for the next sync to bring into rekordbox

**Found:** at the review of R-3123, #1948, 2026-12-26.

**The mechanism.** A track asked for again over an old list may stand where it stood, or, where a person took it off since, last. `pair_write._may_stand` says each order in doubt twice, with every track asked for again in its old place and with every one last, never one of each.

**Measured cost.** Driven on fakes through `sync pair`, the same before R-3123 and after. Finished as 4, 3, 2, 1; 5 and 6 added and moved, Tidal right at 6, 5, 4, 3, 2, 1; one of the two taken off on both sides, then put back in rekordbox, its order changed; a sync that skipped rekordbox served 2, 1, 3, 4, from before both, asked for both again: in 5 of 6 such histories the next syncs leave both sides in an order nobody made. No track is lost.

**Closes when:** each track asked for again is said in both places on its own, which doubles the orders kept with each such track, or the ones a person took off since are known. Ledger only: it takes a list older than two adds, with one of the two taken off by hand on both sides since.

---

## R-3225. Where a track kept in rekordbox's place reads again and a row a sync that skipped rekordbox added last on Tidal goes before it, a sync that skips Tidal then forgets the row's place, and the next puts it behind the track

**Found:** at the merge review of R-3133, #1956, 2026-12-28.

**The mechanism.** A row put back before a track that Tidal lists it behind is said to be still owed that place until Tidal has it (`kept_before` in `pair_plan`). Where R-3114 or R-3099 holds the track in rekordbox's place the row passes nothing in Tidal's own order, so the sync that skips Tidal says nothing is owed, and the next has Tidal's order for the row.

**Measured cost.** Driven on fakes through `sync pair`, five histories, each ending as without R-3133: a pair synced as 4, 3, 2, 1 with 4 served with no title; 4 put behind 1 in rekordbox and synced; 6 put between 1 and 4, rekordbox skipped; 4 reads again, Tidal skipped, which leaves rekordbox at 3, 2, 1, 6, 4; then a whole sync ends both sides 3, 2, 1, 4, 6. With no skip there both end 3, 2, 1, 6, 4. No track is lost.

**Closes when:** such a row is said to be owed its place until Tidal has it, driven through `sync pair` with Tidal skipped once the track reads. Ledger only, by METHOD's board bar: it takes a skipped sync and a track with no title, and nothing is lost.

---

## R-3226. Where Tidal's order leads and Tidal serves its list without the row a sync that skipped rekordbox added last there, that row goes behind the track a person put it just before in rekordbox once that track reads again

**Found:** at the review of R-3133, #1956, 2026-12-27.

**The mechanism.** A sync served the list without the row cannot place it, and may put it in rekordbox behind the row before it there, which is that sync's guess and no person's. R-3133 so asks nothing of an order such a sync kept (`pair_plan._left_behind`), and the row goes where Tidal lists it, last. To ask it, the kept order would have to say which places in it are a guess.

**Measured cost.** Driven on fakes through `sync pair`, the same on `main` at `5e72608`: a pair synced as 4, 3, 2, 1 with 1 served with no title; 6 added in rekordbox between 2 and 1, rekordbox skipped; 1 reads again, a sync served the list without 6, and a whole one: both sides end 4, 3, 2, 1, 6. The same where that sync skipped rekordbox and 1 read only after it. Served without another track instead they end 4, 3, 2, 6, 1. No track is lost.

**Closes when:** a row owed its place keeps the one the person gave it over a list served without it, a place such a sync guessed still moving nothing, driven through `sync pair`. Ledger only, by METHOD's board bar: it takes a skipped sync and a track with no title, and nothing is lost.

---

## R-3227. Where a sync that skipped rekordbox added a row last on Tidal behind a track with no title, and a person puts another row of the same recording in for that track with the old one still in the collection, a second skipped sync forgets that the added row is owed its place

**Found:** at the merge review of R-3133, #1956, 2026-12-28.

**The mechanism.** `pair_write._owed` tells what is owed from the links, and the track's link names the old row for as long as the collection holds it. The order the second skipped sync keeps so says nothing of the row, and the next sync puts it where Tidal lists it, last.

**Measured cost.** Driven on fakes through `sync pair`, the same without R-3133: a pair synced as 4, 3, 2, 1 with 1 served with no title; 6 added in rekordbox between 2 and 1, rekordbox skipped; another row put in for 1, the first left in the collection; 1 reads again, Tidal skipped, then a whole sync: both sides end 4, 3, 2, 1, 6, where they end 4, 3, 2, 6, 1 with every track read, or without the second skipped sync. The same where the row was put in before the first skipped sync. No track is lost.

**Closes when:** what is owed is told by the row put in for the linked one, as R-3113 reads a move, driven through `sync pair`. Ledger only, by METHOD's board bar: it takes a skipped sync and a track with no title, and nothing is lost.

---

## R-3228. Where Tidal's order leads and a row a sync that skipped rekordbox added last on Tidal is itself listed with no title or artist at the next sync, it goes behind the track a person put it just before in rekordbox

**Found:** at the review of R-3133, #1956, 2026-12-27.

**The mechanism.** R-3081 and R-3133 put such a row back before the track it was put before, among the tracks that read (`pair_plan._put_before`). One Tidal lists with no title by the next sync is none of those. The kept order said it is owed its place in rekordbox, and R-3081's rule reads that word only for a row that reads, so the row goes where Tidal lists it, last. A second such row that reads and stands just before it in rekordbox ends behind the track as well, since the first stands between.

**Measured cost.** Driven on fakes through `sync pair`, the same on `main` at `5e72608`: a pair synced as 4, 3, 2, 1 with 1 served with no title; 6 added in rekordbox between 2 and 1, rekordbox skipped; then 1 read again, 6 served with no title, and a whole sync: both sides end 4, 3, 2, 1, 6, and stay so once 6 reads, where they end 4, 3, 2, 6, 1 with every track read. The same with 1 still not read. No track is lost.

**Closes when:** a row still last on Tidal and owed its place stays before the track it was put before though it does not itself read, the order written on Tidal or kept as owed until it does, driven through `sync pair`. Ledger only, by METHOD's board bar: it takes a skipped sync and a track with no title, and nothing is lost.

**Closed 2026-12-29, a duplicate of R-3219**, which was filed first and stays open. What this one adds: the same where the track reads again and the row does not, and a second row that reads and stands just before this one in rekordbox ends behind the track too.

---

## R-3229. Where a person takes the row a sync that skipped rekordbox added last on Tidal off that playlist and adds it back, last again, or the service withdraws it and lists it again, the next sync Tidal's order leads puts it before the track it was put before in rekordbox

**Found:** at the review of R-3133, #1956, 2026-12-27.

**The mechanism.** The listing is the same before and after, so the row reads as standing where the add left it (`pair_plan._added_last`). Only the date Tidal gives the add could tell the two apart, and Tidal's clock may run ahead of this one's, so a date after the sync kept its order may be that sync's own add. R-3081 ends so for a track that does not read; R-3133 for one that reads again.

**Measured cost.** Driven on fakes through `sync pair`: a pair synced as 4, 3, 2, 1 with 1 served with no title; 6 added in rekordbox between 2 and 1, rekordbox skipped; 1 reads again, 6 taken off Tidal and added back; a whole sync ends both sides 4, 3, 2, 6, 1, the place rekordbox has it in. Before R-3133 they ended 4, 3, 2, 1, 6. No track is lost, and no order either side showed is undone but the one the add made.

**Closes when:** an add a person made is told from a sync's own by something other than two clocks. Ledger only: both ends are an order a person made.

---

## R-3230. Where the sync that puts a row back before a track that reads again stops among its moves on Tidal, a move a person makes on Tidal after it is undone, as after any stopped order

**Found:** at the merge review of R-3133, #1956, 2026-12-28.

**The mechanism.** That sync sent Tidal no order before R-3133, so nothing of it could be left to finish. It sends one now, and the next sync finishes a stopped order over a later move there, by the rule every stopped order has.

**Measured cost.** Driven on fakes through `sync pair`, about 490 scripts: four end worse than without R-3133. In eleven more, stopped at a first move that never landed, the sides stay apart over the three syncs driven after it, rekordbox in the person's order and Tidal as the add left it, where before both ended in the wrong one. A pair synced as 4, 3, 2, 1 with 1 served with no title; 6 added in rekordbox between 2 and 1, rekordbox skipped; 1 reads again, the next sync stops after its first move, and 4 is put behind 2 on Tidal: both sides end 4, 3, 2, 6, 1, where they ended 3, 2, 4, 1, 6 before and 3, 2, 4, 6, 1 with every track read. With every track read all along, the same stops do both without this rule. No track is lost.

**Closes when:** a move made on Tidal after a stop among a sync's moves leads over the rest of that order. Ledger only, by METHOD's board bar: it takes a skipped sync and a track with no title, and nothing is lost.

---

## R-3231. The gate of a sync pair says Tidal's order puts a row back before a track with no title that it was put just before in rekordbox, where a person has since moved or taken off that row there

**Found:** at the merge review of R-3133, #1956, 2026-12-29.

**The mechanism.** The sentence is said by the rows as the skipped sync kept them (`before_unread` in `pair_plan`), and not by rekordbox's rows now. Another row put in for one of them reads so too.

**Measured cost.** Four of the 829 histories the review drove on fakes, the same four on `main`: a pair synced as 2, 3, 4, 1 with 1 served with no title; 6 put behind 4 in rekordbox, rekordbox skipped; 6 taken off in rekordbox and Tidal skipped. The orders written are the same as without the sentence. No track is lost.

**Closes when:** the sentence is asked of the rows rekordbox holds now. Ledger only, by METHOD's board bar: it takes a skipped sync and a track with no title, and nothing is lost.

---

## R-3232. Where sync pair puts a row back before a track that reads again, the gate lists the order to write on Tidal and says only that the order follows the account's

**Found:** at the review of R-3133, #1956, 2026-12-27.

**The mechanism.** Tidal's order leads, and a row the sync before added last there is put before the track it was put before in rekordbox. Beside a track not read the gate names that (`pair_screen._goes_behind`, R-3081). Beside one that reads again it lists the order item for the account and the usual sentence on which order leads.

**Measured cost.** Read off the gate of the card's own script on fakes: the item is listed with its count of tracks, and nothing says why Tidal is reordered where its own order leads. No order and no track is lost.

**Closes when:** the gate says such a row goes back before the track, whether that one reads or not. Ledger only: the write is listed, and only its reason is not.

---

## R-3233. After an add to Tidal over an old list, a short or older list has an order made on Tidal next, while a track there has no title or artist, give way to rekordbox's

**Found:** at the review of R-3126 beside what landed since, #1950, 2026-12-28.

**The mechanism.** A short list in the order kept before the add is judged from that record (`pair_plan._stood_before`), so rekordbox's order leads and is kept as owed to Tidal. Over an order still owed, a move on Tidal made beside a track with no title does not lead alone. Before R-3126 the add's own record had Tidal lead, wrongly, and the move led with it. The same two steps with the order owed by no old list end so without R-3126 too.

**Measured cost.** Driven on fakes through `sync pair`. Rekordbox put to 4, 3, 1, 2 and sent by a sync that skipped rekordbox; rekordbox put to 2, 4, 1, 3, 5 with 5 new, and one that skipped rekordbox served 2, 4, 1, 3; a sync with 1 untitled and 3 not listed; Tidal put to 2, 4, 3, 1, 5 and synced twice, then 1 reads: both sides end 2, 4, 1, 3, 5, the order on Tidal lost, where they ended 2, 4, 3, 1, 5. Another such, Tidal put to 1, 5, 4, 3, 2, ends both sides 5, 4, 3, 1, 2, an order nobody made. No track is lost. Of 473 random histories beside `main`, 6 ended so and 146 undone before ended right.

With a second old list in place of the short one, one of 240 more: rekordbox's order sent to Tidal, rightly, with 3 untitled; 3 moved on Tidal; a sync that skipped rekordbox added 7 over a list from two adds before, which told nothing of that move; both sides end in rekordbox's order. `main` ends so too where rekordbox's order was owed by no old list.

**Closes when:** a move on Tidal leads over an order owed whether or not a track beside it reads, driven through `sync pair`. Ledger only, by METHOD's rule of 2026-12-27 on song order findings.

---

## R-3234. A sync pair that skips no side and adds a track to Tidal over an old list still has the next sync undo the order made in rekordbox

**Found:** at the review of R-3126 beside what landed since, #1950, 2026-12-28.

**The mechanism.** R-3126 keeps what stood before an add beside the order a sync keeps (`pairs.OrderLeft.before`), and a sync that skips no side keeps none: it moves the snapshot, so the old list with the new track last is recorded as both sides. The next right list reads as a person's order. With nothing added the same old list does the same, which R-3126's card put out of scope.

**Measured cost.** Driven on fakes through `sync pair`, the same before R-3126 and after. A pair synced as 1, 2, 3, 4; rekordbox put to 4, 3, 2, 1 and synced; rekordbox put to 2, 1, 3, 4, 5 with 5 new, and one sync served 2, 1, 3, 4 until its add landed: the next sync leaves both sides 4, 3, 2, 1, 5 and says it synced. No track is lost. It needs the old list at every offset, so that a second read agrees with it, in the very order rekordbox was put to: R-2975's cause, never seen live, and nothing in a container tells such a list from the current one.

**Closes when:** the snapshot of a sync that only added to Tidal says beside it what was recorded before, and a list in that order with the new track last is judged from it within the hours the provider may serve an old one, driven through `sync pair`. Ledger only: its input was never seen live, as R-2975 has it, and no track is lost.

---

## R-3235. With no stopped sync, a track added to Tidal over an old list that Tidal relinks to another release before the next sync, which does not match it, still has the order made in rekordbox undone

**Found:** at the review of R-3126, #1950, 2026-12-26.

**The mechanism.** `pair_plan._stood_before` asks a whole list to hold every track the add sent, by the id it sent. Where Tidal has moved that track to another release by the next sync and the sync does not take the two for one, the list holds no track so added, reads as one from before the add, and is judged as it was before R-3126.

**Measured cost.** Driven on fakes through `sync pair` by the review, the same before R-3126 and after: the next sync takes the order Tidal stood in before the add for a person's and has both sides in it, the track added once more beside its other release. No track is lost. It takes a relink in the minutes or hours between two syncs.

**Closes when:** such a list is asked about by the entry the add made and not the id. Ledger only.

---

## R-3236. With no stopped sync, putting Tidal back to the order before an add over a right list, the new track last, within six hours and ahead of the next sync is undone

**Found:** at the build of R-3126, #1950, 2026-12-26.

**The mechanism.** The price of R-3126, as R-3125 is R-3086's. Until a list that holds the new track is read and kept, Tidal in the order kept before the add, that track last, reads just as it does where the add was made over an old list and Tidal stood there all along. A sync with both sides skipped keeps nothing it read.

**Measured cost.** Driven on fakes through `sync pair`. Rekordbox put to 4, 3, 2, 1 and sent; Tidal and rekordbox both put to 2, 1, 3, 4 with 5 new in rekordbox; a sync that skipped rekordbox added 5; Tidal then put to 4, 3, 2, 1, 5 with no sync between: the next sync leaves both sides 2, 1, 3, 4, 5, where before R-3126 the order on Tidal led. With any sync between that skipped one side or none, or six hours on, it leads. Of 340 random histories 2 ended so and 45 undone before ended right.

The wait for a second reading keeps nothing either, so an order put on Tidal between the two, the very one the old list had, reads as Tidal unmoved, and one made in rekordbox before it leads. One of 110 random histories, driven beside `main` with R-3093, ended so.

**Closes when:** as R-3125, the write reads Tidal back once after such an add. Ledger only: it takes an order made on both sides and then put back on one, between two syncs.

---

## R-3237. With no stopped sync, a pair not synced again within six hours of a sync that added a track to Tidal over an old list still has the order made in rekordbox undone

**Found:** at the build of R-3126, #1950, 2026-12-26.

**The mechanism.** What R-3126 left. The order Tidal stood in before such an add is nobody's for six hours after it (`pair_plan._stood_before`), or until a sync reads Tidal in it with the new track, which settles it for good. A first reading past those hours is a person's, as any order but the one last kept is. Tidal may have stood there all along, which reads the same.

**Measured cost.** Driven on fakes through `sync pair`, the same before R-3126 and after. A pair synced as 1, 2, 3, 4; rekordbox put to 4, 3, 2, 1 and a sync that skipped rekordbox sent it; rekordbox put to 2, 1, 3, 4, 5 with 5 new, and one sync that skipped rekordbox served 2, 1, 3, 4 until its add landed; seven hours on, the next sync leaves both sides 4, 3, 2, 1, 5 and says it synced. No track is lost. It needs the old list at every offset, and no sync in between.

**Closes when:** the write reads Tidal back once after such an add and keeps the order read, one more request than it makes today, which the card declined, or the hours are lifted, which would undo a person's own order put back a day later. Ledger only, by METHOD's rule of 2026-12-27 on song order findings: a sync that skipped a side has to come before it, and nothing is lost.

---

## R-3238. With no stopped sync, Tidal's own order under a track just added, served again at two readings five minutes apart after a person put Tidal to another, has moves planned from it

**Found:** at the review of R-3126, #1950, 2026-12-26.

**The mechanism.** A list from between such an add and an order a person made on Tidal since reads just as one from a Tidal that never moved. R-3126 moves nothing from the first and holds the pair (`pair_plan._agreed_before`) until a reading at least five minutes later agrees, as U231 asks of a pending order. The provider may serve an old list for hours, so a second one may be as old.

**Measured cost.** Driven on fakes through `sync pair`: rekordbox put to 4, 3, 2, 1 and sent, then to 2, 1, 3, 4, 5 with 5 new and added over 2, 1, 3, 4, both by syncs that skipped rekordbox; Tidal put to 3, 4, 1, 2, 5; two syncs served 4, 3, 2, 1, 5. Both sides end 1, 2, 4, 3, 5, an order nobody made, where they ended 3, 4, 1, 2, 5. It takes the pair synced within six hours of an add made over an old list, a person's order on Tidal between, and that same old list served twice, at least five minutes apart, with no right one between. The moves then land over the person's order, which is lost, and no track is.

**Closes when:** a reading can be told from an old one, as by the time Tidal last changed the playlist. Ledger only.

---

## R-3239. Where a pair's first sync skips rekordbox, a row standing in rekordbox just before a track Tidal lists with no title or artist goes behind it on both sides at the next sync

**Found:** at the review of R-3130, #1953, 2026-12-27.

**The mechanism.** The first sync adds the row on Tidal and keeps the unread track behind the one it follows there, so the row lands behind it. R-3081 and R-3130 put such a row back by what the skipped sync says is owed rekordbox's place (`pairs.OrderLeft.owed`). A first sync says nothing of it, so the rule is not asked and the whole sync after takes Tidal's order into rekordbox.

**Measured cost.** Driven on fakes through `sync pair`, the same on `main`: rekordbox at 4, 6, 1, 3, 2 and a Tidal playlist at 4, 1, 3, 2 with 1 served with no title, paired by a sync with rekordbox skipped, then a whole one: both sides end 4, 1, 6, 3, 2, where they end 4, 6, 1, 3, 2 with every track read. Rekordbox at 4, 3, 2, 6, 1 and Tidal at 4, 3, 2, 1 end 4, 3, 2, 1, 6. No track is lost.

Neither R-3051, whose first sync writes rekordbox, nor R-3132 or R-3133, whose skipped sync comes after a whole one and says the row is owed.

**Closes when:** a first sync that skips rekordbox says which rows it added are owed rekordbox's place, or the next one reads them so, driven through `sync pair`. Ledger only, by the board bar: it needs a skipped sync and a track with no title before it, and no track, row or file is lost.

---

## R-3240. Where the sync that puts a row before a track Tidal lists with no title or artist stops among its moves on Tidal, a move a person makes there next is undone on both sides

**Found:** at the review of the merge of R-3130, #1953, 2026-12-29.

**The mechanism.** A row a sync that skipped rekordbox added goes before the unread track by an order sent to Tidal. Stopped among its moves, that order leaves Tidal as neither side had it, and a move the person makes there next is not told from the order's own, so rekordbox's order leads. R-3081 reaches it where the unread track is last on Tidal, and R-3130 where it is up the list too, since it sends an order there where none was sent.

**Measured cost.** Driven on fakes through `sync pair`: a pair synced as 4, 3, 2, 1 with 3 served with no title; 5 added in rekordbox just before 3, rekordbox skipped, the next sync stopped at its first move on Tidal, which landed; 4 put just before 1 on Tidal, then three syncs. Both sides end 4, 5, 3, 2, 1. With every track read they end 5, 3, 2, 4, 1, and before R-3130 they ended 3, 5, 2, 4, 1. Of 370 histories the review wrote to reach it, 85 end right only without R-3130's rule; of 3,371 random ones aimed at the rule, 1. Where the unread track is last, synced as 4, 2, 1, 3, all 12 driven end so with the rule and without it. Measured soon after the stop only, not six hours on. No track is lost.

**A stop before its first move takes the unread track along instead**, by R-3131's mechanism, that track keeping its place behind its rekordbox neighbour. A pair synced as 1, 2, 3, 4 with 1 served with no title; 5 added in rekordbox just before 1, rekordbox skipped, 6 added just before 1 and a sync that writes rekordbox too stopped before its first move; 5 then put last on Tidal. Both sides end 2, 3, 4, 6, 1, 5, where without R-3130's rule and with every track read they end 1, 2, 3, 4, 6, 5. With no skipped sync, 5 and 6 added at once, they end so without the rule too. Of 240 random histories aimed at rows added beside such a stop, 3 are of this shape. No track is lost.

**Closes when:** the script above ends 5, 3, 2, 4, 1 through `sync pair`, a stopped order nobody touched still finished. Ledger only, by the board bar: it needs a skipped sync, a stopped one and a track with no title before it, and no track, row or file is lost.

---

## R-3241. Where Tidal is served without a track it lists with no title or artist, at a sync that skips rekordbox and adds a row a person put in rekordbox just before that track, and the person then puts the track before the row on Tidal, the row goes back before it on both sides

**Found:** at the replay after the second review of R-3130, #1953, 2026-12-27.

**The mechanism.** The skipped sync adds the row last and keeps the track where it guesses it stands (`pairs.OrderLeft.account`), naming it as one it could not place. The row is still last at the next sync, so R-3081's rule (`pair_plan._still_last`) reads it as one nobody moved and puts it before the track, though the listing has the track before the row by the person's own move. What the order says of a track it could not place is not asked.

**Measured cost.** Driven on fakes through `sync pair`, the same on `main`: a pair synced as 3, 1, 4, 2 with 3 served with no title; 6 added in rekordbox before 3, a sync with rekordbox skipped that Tidal serves without 3, then 3 put just before 6 on Tidal and a whole sync: both sides end 1, 4, 2, 6, 3, where they end 1, 4, 2, 3, 6 with every track read. No track is lost.

Neither R-3132, a stop before its first move, nor R-3133, an unread track that reads again: here no sync stopped and the track never reads.

**Closes when:** a row last on Tidal goes before such a track only where the track is not known to have been moved past it there, driven through `sync pair`. Reading the guess as its place was tried at R-3130 and held rows back that nobody had passed. Ledger only, by the board bar: it needs a skipped sync and a track with no title before it, and no track, row or file is lost.

---

## R-3242. Where Tidal withdrew a track and listed it again last with no title or artist, and a row a sync that skipped rekordbox added is put before another such track, the returned track's row goes behind that row on both sides once it reads

**Found:** at the review of the merge of R-3130, #1953, 2026-12-29.

**The mechanism.** R-3099 keeps a returned track's row in its place in rekordbox once it reads. `pair_plan._with_rows_left` then puts a row that reads behind any track the last whole sync did not hold that Tidal lists ahead of it, unless a person gave the row that place while its track did not read (R-3114). It takes the row our own skipped sync added for a person's. Before R-3130 that row stood behind the unread track, and the returned one never met it.

**Measured cost.** Driven on fakes through `sync pair`: a pair synced as 3, 1, 4, 2 with 1 served with no title; 3 withdrawn, a whole sync, 3 listed again last with no title; 5 added in rekordbox just before 1, rekordbox skipped, 3 read again, then a whole sync. Both sides end 5, 3, 1, 4, 2. With every track read they end 3, 5, 1, 4, 2, and before R-3130 they ended 3, 1, 5, 4, 2, which is no nearer. The review saw it in 18 of 36 histories written for it, neither end right in any of the 18, and in 5 of 440 random ones with a track withdrawn. No track is lost.

**Closes when:** the script above ends 3, 5, 1, 4, 2 through `sync pair`, a track a person added on Tidal still ahead of the row. Asking `_with_rows_left` to place a returned row as it does a given one mended all 24 of the 36 that differed, in a scratch copy with no suite run on it. Ledger only, by the board bar: it needs a skipped sync and a track with no title before it, and no track, row or file is lost.

---

## R-3243. Where a sync that skipped rekordbox added a row on Tidal and moved it up its list behind a track Tidal lists with no title or artist, and a list served short comes before the whole sync, or such a track was moved on Tidal before the row was added, the row goes behind it on both sides

**Found:** at the second review of R-3130, #1953, 2026-12-27.

**The mechanism.** The kept order then holds a guess at where a track not listed stands, or a move no sync took as where the track stands, and names it (`pairs.OrderLeft.unseen`). It cannot say whether a person moved the row, the unread track or neither, so `pair_plan.plan_pair` asks R-3130's rule only where it names none, and leaves every other row to R-3081's, which puts back only one still last on Tidal. Judging from where each track was last known to stand was tried at R-3130 and undid moves a person had made on Tidal, in four ways.

**Measured cost.** Driven on fakes through `sync pair`, the same on `main`: a pair synced as 4, 1, 3, 2 with 1 served with no title; 6 added in rekordbox between 4 and 1, rekordbox skipped, then a sync served without 2, then a whole one: both sides end 4, 1, 6, 3, 2, where they end 4, 6, 1, 3, 2 with no short list. And 5 added before 1, rekordbox skipped, 1 put just before 3 on Tidal, 6 added before 1, rekordbox skipped, then a whole sync: both end 4, 5, 1, 6, 3, 2, where they end 4, 5, 6, 1, 3, 2 with every track read. One moved on Tidal is undone so too, by R-3081's rule on both: synced as 4, 3, 2, 1, 5 and 6 added before 1, rekordbox skipped, a sync served without 2, then 1 put between 5 and 6 on Tidal: both end 4, 3, 2, 5, 6, 1, where they end as Tidal has them with no short list. No track is lost.

**A stop among its moves reaches it too, since R-3116.** The sync that passes such a stop names the unread track as one that was moved, and the rule asks nothing. The shape R-3130 was amended with: a pair synced as 1, 2, 3, 4; 3 served with no title, rekordbox put to 3, 4, 1, 2, the sync stopped at its first move; Tidal put to 3, 1, 2, 4 and then to 3, 1, 4, 2, each read until it settled; a sync skipped Tidal; 5 added just before 3, and two syncs skipped rekordbox. The whole one after ends both sides 3, 5, 1, 4, 2, with R-3130's rule and without it, where they end 5, 3, 1, 4, 2 with every track read. Of 240 random histories built for it, 232 leave the same trace with the rule as without it, 162 of them ending otherwise than with every track read. Of the other 8, 4 end right with the rule, 3 of them only with it, and none only without it.

Neither R-3132, a stop before its first move, nor R-3133, an unread track that reads again, whose rows are last on Tidal.

**Closes when:** the kept order says of each unread track and each row owed its place whether a person moved it since the row was added, a list served short included, and the rule asks that, driven through `sync pair`. Ledger only, by the board bar: it needs a skipped sync and a track with no title before it, and no track, row or file is lost.

---

## R-3244. Where a sync that skipped rekordbox adds a row whose own track Tidal then lists with no title or artist, the row goes behind the other such track it was put just before in rekordbox

**Found:** at the review of R-3130, #1953, 2026-12-27.

**The mechanism.** The skipped sync says the row is owed rekordbox's place (`pairs.OrderLeft.owed`), and the next asks `pair_plan._put_before` for it. That function moves only rows whose track reads, so one that does not is left where the add put it on Tidal, behind the other unread track, and rekordbox takes that order.

**Measured cost.** Driven on fakes through `sync pair`, the same on `main`: a pair synced as 4, 3, 2, 1 with 1 served with no title; 6 added in rekordbox between 2 and 1, its track served with no title too, rekordbox skipped, then a whole sync: both sides end 4, 3, 2, 1, 6, where they end 4, 3, 2, 6, 1 with every track read, or with 6 alone unread. No track is lost. How often Tidal withholds the title of a track it was just asked to add is not measured.

Neither R-3132, a stop before its first move, nor R-3133, an unread track that reads again: here no sync stopped and neither track reads.

**The same defect as R-3219**, found by another review beside this one: one fix closes both.

**Closes when:** a row owed its place goes before the unread track it was put before whether its own track reads or not, driven through `sync pair`. Ledger only, by the board bar: it needs a skipped sync and a track with no title before it, and no track, row or file is lost.

---

## R-3245. Where a row was put in rekordbox ahead of a track Tidal lists first with no title or artist, a later move on Tidal of another such track takes Tidal's place for both, and the row goes back behind the first

**Found:** at the review of the merge of R-3131, #1954, 2026-12-29.

**The mechanism.** The row passes the unread track alone, so no order is sent and Tidal goes on listing that track first. A move on Tidal of another unread track alone then has every unread row follow Tidal, the first among them, which nobody moved.

**Measured cost.** Driven on fakes through `sync pair`, the same without R-3131: a pair synced as 1, 2, 4, 3 with 1 and 2 served with no title; 3 put to the head in rekordbox, a sync, 2 put last on Tidal, a sync: both sides end 1, 3, 4, 2, where they end 3, 1, 4, 2 with every track read. Of 270 random histories with no stop and no skip, 1 ends right only without R-3131, by this shape, and 48 only with it. No track is lost.

**Closes when:** a move on Tidal of one unread track moves no other whose place rekordbox gave it, driven through `sync pair`. Ledger only, by the board bar: it needs a track with no title before it, and no track, row or file is lost.

---

## R-3246. Where a sync pair stops as it adds a row put in rekordbox just before a track Tidal lists with no title or artist, the next sync places the row by the stopped order alone, whatever a move on Tidal of another such track says, and not at all where the row itself then has no title

**Found:** at the reviews of R-3131, #1954, 2026-12-27 and 2026-12-29.

**The mechanism.** `pair_plan._unsent_before` reads the row's place from the stopped order, for a row that reads and stands last on Tidal still. It does not ask whether a move on Tidal since leads for the row too, and a row that no longer reads is followed where Tidal lists it, which is last, as the add left it.

**Measured cost.** Driven on fakes through `sync pair`. Another moved: a pair synced as 4, 3, 2, 1 with 1 and 2 served with no title; rekordbox put to 4, 3, 6, 2, 5, 1, a sync that stops at its first add, 1 put to the head on Tidal, a sync: both sides end 1, 4, 3, 6, 2, 5, where they end 1, 4, 3, 2, 6, 5 with every track read and without R-3131. 6 stands where rekordbox had it. 4 of 90 histories written to reach it end so. The row not read: a pair synced so with 1 served with no title; 6 added in rekordbox before 1, a sync that stops at the add, 6 served with no title at the next and read after: both end 4, 3, 2, 1, 6, with R-3131 and without it, where they end 4, 3, 2, 6, 1 with every track read. No track is lost.

**Closes when:** both scripts end as with every track read, a row nobody moved anything beside still put before the track, driven through `sync pair`. Ledger only, by the board bar: it needs a stopped sync and a track with no title before it, and no track, row or file is lost.

---

## R-3247. Where a sync pair stopped as it added a row and the next, finishing it, adds a second row put in rekordbox just before a track Tidal lists with no title or artist, moving the second on Tidal takes the unread track along behind it

**Found:** at the review of R-3131, #1954, 2026-12-27.

**The mechanism.** A sync that finishes a stopped order takes the unread track where that order was taking it, and `plan_pair` puts no row it adds itself before the track while a stop is on record. The new row goes last on Tidal, behind it, and the sides are recorded apart there as R-3131 has it. Taking that guard out does not cure it.

**Measured cost.** Driven on fakes through `sync pair`, the same before R-3131: a pair synced as 4, 3, 2, 1 with 1 served with no title; rekordbox made 3, 4, 2, 6, 1 with 6 new, and a sync whose add fails and never lands; 5 added between 6 and 1, a sync, 5 put to the head on Tidal, and a sync: both sides end 5, 1, 3, 4, 2, 6, where they end 5, 3, 4, 2, 6, 1 with every track read. Where the first add had landed they end right. No track is lost.

**Closes when:** a row added by the sync that finishes a stopped order goes before the track it was put before, on Tidal too, driven through `sync pair`. Ledger only, by the board bar: it needs a stopped sync and a track with no title before it, and no track, row or file is lost.

---

## R-3248. Where a sync pair stopped before its first move, or two in a row stopped as each added a row, and a person then moves on Tidal the row standing in rekordbox just before a track Tidal lists with no title or artist, the unread track follows that row

**Found:** at the reviews of R-3131, #1954, 2026-12-27 and 2026-12-29.

**The mechanism.** What such a stop keeps has the unread track, and not the row, as the one whose place rekordbox says, so the next sync puts it behind the row just before it in rekordbox, wherever Tidal's order takes that. A stop rekordbox's order led owes rekordbox no order, and says so of every such track. A second stop begins with the row last on Tidal and before the track in rekordbox, the sides apart on the two, as a whole sync left them before R-3131. One stop alone, as it adds one row, ends right. One that adds two rows before the track does not where one is then moved past the other: which of the two was moved is a guess, so the stop's order is read for neither.

**Measured cost.** Driven on fakes through `sync pair`, the runs over a second apart. Two stops: a pair synced as 4, 3, 2, 1 with 1 served with no title; 6 added in rekordbox before 1 and a sync that stops at the add, 5 added before 6 and another that stops at the add, then 6 put to the head on Tidal and a sync: both sides end 6, 1, 4, 3, 2, 5, where they end 6, 4, 3, 2, 5, 1 with every track read and the second add lost. Before R-3131 the second stop had by chance put 1 ahead of 6 in rekordbox, and the script ended right. A stop rekordbox's order led: a pair synced as 3, 6, 4, 5, 1, 2 with 1 and 2 served with no title; 6 put last in rekordbox, a sync that stops before its first move, 5 put to the head on Tidal and a sync: rekordbox ends 5, 1, 2, 3, 6, 4 and Tidal 5, 3, 6, 4, 1, 2, with R-3131 and without it, where both end as Tidal does with every track read. Two rows: a pair synced as 1, 2, 3, 4 with 1 served with no title; 5 and 6 added in rekordbox just before 1 and a sync that stops before its first move, then 5 put last on Tidal: both sides end 2, 3, 4, 6, 1, 5, with R-3131 and without it, where they end 1, 2, 3, 4, 6, 5 with every track read. Of 300 random histories with an unread track, 1 ends right only without R-3131, by the second, and 27 only with it. No track is lost.

**Closes when:** all three scripts end as with every track read, driven through `sync pair`. Ledger only, by the board bar: it needs a stopped sync and a track with no title before it, and no track, row or file is lost.

---

## R-3249. Where a sync pair continued after a stop, or waiting at its gate, holds a plan with an order to send, a move made on Tidal since of a track it lists with no title or artist is written over, where a move of one that reads refuses the write as stale

**Found:** at the reviews of R-3131, #1954, 2026-12-27 and 2026-12-29.

**The mechanism.** The check before a write reads a move of an unread track alone only where rekordbox's order leads (R-3111) or the plan follows the track. A continue applies the plan the stopped run held, and an approved gate its own, and where neither holds the order in it goes ahead. R-3131 gives a run that adds a row before such a track an order to send, where before there was often none, so the move is undone at once and not at a later sync.

**Measured cost.** Driven on fakes through `sync pair`. A continue: a pair synced as 4, 3, 2, 1 with 1 served with no title; 6 added in rekordbox before 1, a sync that stops at the add, 1 put to the head on Tidal, and the run continued: both sides end 4, 3, 2, 6, 1, with R-3131 and without it, where a continue with every track read refuses and the next sync ends 1, 4, 3, 2, 6. A gate: a pair synced as 4, 3, 1, 2 with 1 and 2 served with no title; rekordbox put to 4, 3, 2, 1 and a sync; 6 added before 2, the plan shown, Tidal put to 1, 4, 3, 2 and both gates approved: Tidal is written 4, 3, 1, 6, 2, and was left 1, 4, 3, 2, 6 without R-3131. Both trees end 4, 3, 6, 2, 1 once every track reads; with every track read the write is refused and they end 1, 4, 3, 6, 2. 3 of 30 histories written to reach it are written over so, and 7 beside them without R-3131 too. No track is lost.

**Closes when:** a write that sends an order is refused as stale where an unread track stands elsewhere on Tidal than its plan read it, at a gate and at a continue, driven through `sync pair`. Ledger only, by the board bar: it needs a track with no title before it, and no track, row or file is lost.

---

## R-3250. Where a sync pair skips rekordbox, the account gate and the closing report list an order on Tidal, and count its calls, that the skip leaves unsent

**Found:** at the review of R-3131, #1954, 2026-12-27.

**The mechanism.** R-3131's order goes with an add only where rekordbox is written, and `apply_pair` takes the other order where it is not. The gate's items and the call estimate are read from the plan, which holds the first.

**Measured cost.** Driven on fakes through `sync pair`: a pair synced as 4, 3, 2, 1 with 1 served with no title, 6 added in rekordbox before 1 and rekordbox skipped: the account gate and the final report list the order of 5 tracks and expect 8 calls, where they expected 5 before R-3131, and no move is sent. The sentence beside the item says where the row goes when rekordbox is skipped. No track is lost and nothing is misplaced.

**Closes when:** the account gate, asked after rekordbox's was skipped, lists the order that will be sent and counts its calls. Ledger only: it says more than is done, never less.

---

## R-3251. The hours since a pair's last sync miss a sync that stopped at a removal, and the check before the write misses every stopped one

**Found:** at the review of R-3140, #1965, 2026-12-27.

**The mechanism.** The plan's sentence counts a sync that stopped since the last one on record where it kept its order or a
track it asked for (`hours_since_write`). One that stopped at its removal request alone keeps neither. The check before the
write counts no stopped sync of an earlier run at all, its words being out of R-3140's scope.

**Measured cost.** Driven by the review on fakes through `sync pair`. A sync stopped at a removal one hour ago, the last whole
one eleven: the plan says `its last sync on record was 11 hours ago`, true of the record alone. The last whole sync eighteen
hours ago and one stopped at its add eight: the check says 18 hours and the next plan 8. The pair, the step and what is
recorded are right in each.

**Closes when:** a stopped removal records its moment and the check counts what the plan does. Ledger only: words over a pair
already left alone, and the first needs a new record.

---

## R-3252. A pair left out over an old list is said to have been served other tracks than its last sync left where the list is exactly the one that sync left

**Found:** at the build of R-3140, #1965, 2026-12-27.

**The mechanism.** A pair that lacks a track an earlier sync put on Tidal has its list read again at the plan (R-3067),
whatever the last sync left. Where a later sync ran with that track already taken off, a list served from then is the one
that later sync left, and the sentence for a pair left out still ends `other than that sync left`.

**Measured cost.** Driven on fakes through `sync pair`: 6 put on Tidal by a sync that skipped rekordbox and taken off there, 5
put there seven hours later by another, then 7 and 6 added on Tidal seven hours after that, the list 1, 2 and 5 served.
The pair is left out, as it must be, and the step is right, but the message says the 3 tracks are `other than that sync left`
where they are the ones it left. It said so before R-3140 as well.

**Closes when:** the sentence compares the list with what the last sync left before saying it differs. Ledger only: the pair,
the hours and the step are right.

---

## R-3253. Where the sync sending the rest of a stopped sync pair's order stops or is left pending with every move landed, the stopped order still leads over one made in rekordbox since for a track Tidal gave no title

**Found:** at the build of R-3137, #1962, 2026-12-27.

**The mechanism.** A sync keeps what a person moved before it asks Tidal for anything, since it may stop with
nothing landed and the move still there. Where it stops with every move landed, or is left pending as Tidal
still serves an older list at the read back, the next sync finds the order
finished and sends nothing, so R-3137's rule, which asks what the sync itself sent, is not asked, and the
person's move is still said to be owed though the sync before undid it.

**Measured cost.** Driven on fakes through `sync pair`, the same before R-3137. A pair synced as 1, 2, 3, 4;
rekordbox put to 3, 1, 4, 2 and the sync stopped at its second move; track 2 served with no title and Tidal put
to 2, 1, 4, 3; a sync that skipped rekordbox sent the rest and stopped at its last move, which landed; two more
that skipped it; then 2 reads and rekordbox is put to 4, 1, 3, 2: both sides end 3, 1, 4, 2, the stopped order,
and the pair is said synced. The same with no second stop, where the sync that sent the rest was served 2, 1, 4, 3
still as it read back (at the review). No track is lost.

**Closes when:** a sync that finds such an order landed keeps no move that order undid, driven through `sync
pair`. Ledger only, by the board bar: it needs a stopped sync and a track with no title, and no track is lost.

---

## R-3254. A move on Tidal of a track with no title or artist, made between two sync pairs that stopped, is lost where the sync that finishes the order skips rekordbox

**Found:** at the last review of R-3137, #1962, 2026-12-29.

**The mechanism.** The first stop sent no move. The person then moved the track on Tidal and made an order in
rekordbox, and the second stop's order was made around that move. The sync that finishes it puts the track where the
stopped order has it, so `pair_write._unseen` keeps no move of it (`PairPlan.unread_finished`), and once it
reads rekordbox's order leads. Before R-3137 the move was kept and Tidal's order, the stopped one, led: `main` kept
the track where the person put it, and R-3137 does not.

**Measured cost.** Driven on fakes through `sync pair`: a pair synced as 1, 2, 3, 4; rekordbox put to 1, 4, 3, 2 and
the sync stopped before its first move; 4 served with no title, Tidal put to 1, 4, 2, 3, rekordbox to 1, 3, 4, 2; the
sync stopped at its second move with rekordbox skipped, then two that skipped it; 4 reads. Both sides end 1, 3, 4, 2,
before R-3137 1, 4, 3, 2, and with every track read 1, 4, 2, 3, so neither was right. Of 650 histories driven at the
review 8 end so, 6 of them distinct; 45 end right that did not, and none that ended right does not. None of 110 aimed at a
move from before one stop does. No track is lost.

**Tried.** Keeping a move the stopped order was made around, by where each stop began, brings that end back. It undid the
order made last in rekordbox in others, since a stop does not say whether a sync had taken the move already, and it is
not the right end either.

**Closes when:** the script above ends 1, 4, 2, 3 through `sync pair`, `test_nor_does_one_made_between_two_stops_that_the_second_ones_order_was_made_around` holding. Ledger only, by the board bar: it needs two stopped syncs, a skipped side and a track with no title, and no track is lost.

---

## R-3255. Where a track a stopped sync pair added is taken out of rekordbox and put back alone, an old list without it is still taken for the landing

**Found:** at the build and the review of R-3143, #1969, 2026-12-27.

**The mechanism.** R-3143 has a list lacking a track added since wait for a second reading, but where each track it lacks has a row put in rekordbox anew since the stop and the stop was moving no other track past another (`pair_stopped.may_be_from_before`, its `put_anew`). Taken off both sides and put back in rekordbox, which `tests/test_sync_pair_hidden_stop.py` holds, the list is the true one and the sync writes at once. Taken off rekordbox alone, Tidal still holds the track where the stop left it, and an old list looks the same.

**Measured cost.** The same before R-3143 and after. Synced as 1, 2, 3, 4; rekordbox put to 1, 2, 5, 3, 4 with 5 new, the sync stopped at its first move, Tidal at 5, 1, 2, 3, 4; 5 taken out of rekordbox and put back at its place. With a list old at every read and the writes reaching Tidal, driven in six shapes, rekordbox kept 1, 2, 5, 3, 4 in each. With a fake that drops what is written over the old list, both sides end 5, 1, 2, 3, 4. Whether Tidal ever does that was not measured. Old from its start alone it ends right.

**Closes when:** the list is told from one read after the track came off Tidal, with the tests above unchanged. Ledger only: it takes a stop, the row replaced by hand and an old list at every offset, and no provider was shown to end it wrong.

---

## R-3256. While a stopped sync pair waits over a list without a track added since, moving that track on Tidal to an order its moves passed through is undone or leaves the pair out

**Found:** at the review of R-3143, #1969, 2026-12-27.

**The mechanism.** R-3144 with a list that lacks the added track. The sync that read such a list used to record it, so any order made on Tidal after it led. Now it waits and the stop still stands, and an order the stop's own moves passed through is read as those moves half done (`pair_plan._pending`, `pair_plan._moved_since_stop`), which nothing in it tells from a person's.

**Measured cost.** Driven on fakes through `sync pair`: a pair synced as 4, 3, 2, 1, then as 1, 2, 3, 4; rekordbox put to 5, 4, 3, 2, 1 with 5 new; the sync stopped; one sync served 4, 3, 2, 1; 5 then moved on Tidal to 4, 3, 2, 1, 5. Stopped at its first move, both sides end 5, 4, 3, 2, 1. Stopped at its last, the pair is left out and says so, rekordbox right. Before R-3143 both ended in the person's order. With no sync between the stop and the move, both ended as now before R-3143 too. Tidal put back to 1, 2, 3, 4, 5, the order those moves began from, leaves the pair out the same way. Any other place for 5 leads, where Tidal gives it a title. With none, 14 of the 16 shapes driven at the review undo the move, where before R-3143 the old list, recorded, let all 16 stand; with no old list served all 16 are undone, before and after.

The same for a track a second stop added, whose place the first stop's moves do not name. Synced and stopped as above at the last move, then rekordbox put to 5, 4, 3, 2, 1, 6 with 6 new and stopped at that add; one sync served 4, 3, 2, 1; 6 then moved on Tidal to the front or to second: both sides end 5, 4, 3, 2, 1, 6, 4 of 4. Before R-3143 the person's order led, after a sync that took 5 out of rekordbox and sent 6 to Tidal again. With a sync that read Tidal as it stood in place of the old list, it leads before and after; with no sync between, it is undone before and after.

**Closes when:** with R-3144 and R-3087. Ledger only: it takes a stop, an old list or the track taken off, and an order that is one of the stop's own.

---

## R-3257. After a stopped sync pair waited over an old list without a track added since, moving a track Tidal lists with no title there can bring the stop's half done order into rekordbox

**Found:** at the early merge check of R-3143, #1969, 2026-12-29.

**The mechanism.** The wait keeps the order the stop's moves end in as read and settled, as R-3085's does, while Tidal stands part way through them. A sync that then finds a track with no title moved asks whether the tracks that read stand off that order (`pair_plan._readable_moved`), and takes the half done order they stand in for one a person made. R-3138 is another loss of such a move. R-1449 and R-1451 name the same function and are other faults, of a pair held too long and of who leads.

**Measured cost.** Driven on fakes through `sync pair`, on `main` with #1942 and with R-3143 beside it: a pair synced as 2, 4, 3, 1, then as 4, 2, 1, 3; rekordbox put to 2, 4, 5, 3, 1 with 5 new; the sync stopped at its second move, Tidal at 5, 3, 4, 2, 1; one sync served 2, 4, 3, 1, which waits; 1 listed with no title and put first on Tidal. Both sides end 5, 3, 4, 2, 1, the half done order. Without R-3143 both end 1, 5, 3, 4, 2, the person's, since the old list was recorded as synced. **`main` without R-3143 keeps the person's move in all 15 such shapes driven, a stop at each of three moves and 1, 2 or 4 put first or last. With R-3143, 9 of the 15 end with the other tracks in the half done order and one in the stop's order, and 5 as the person put it.** With no old list served all 15 end in the order the stop was sending, with it and without. Where Tidal had stood in the whole order, R-3085's wait does the same without R-3143. No track is lost.

**The way to try.** `_readable_moved` answering no where the settled order is the stop's end and the tracks that read stand on the moves' way to it. No shape then ended half done, but most lose the person's move to the stop's order. It changes R-3085's rule, so it was not taken here.

**Closes when:** a reading kept while a stop's landing waits is told apart from one Tidal was read to stand in, and a track with no title moved after it keeps its place, driven through `sync pair`. Ledger only, by the board bar: it takes a stopped sync, an old list and a track with no title, and no track is lost.

---

## R-3258. A withdrawn track a sync read the list without, back last before or after a stop, still ends last in rekordbox too

**Found:** at R-3150's build and its review, #1976, 2026-12-27.

**The mechanism.** `pair_plan._held_beside` keeps no row beside a stopped sync where a list read since the last whole one was without a track that is back now. It cannot tell a track Tidal withdrew again from one a person took off and put back last, so Tidal's order leads, as before R-3150. The same goes for one first back after a sync that skipped a side while it was still withdrawn, and for one missing from a short list a stopped sync kept.

**Measured cost.** Synced as 1, 2, 3, 4; 3 withdrawn and back last with no title over a skipped sync, 5 put first and that sync stopped, 3 withdrawn again over another skipped sync, then back last and read: both sides end 5, 1, 2, 4, 3 and not 5, 1, 2, 3, 4. A place in the order, no track or row.

**Closes when:** the record says which side of the two took it off. Ledger only, by METHOD's rule on sync order findings.

---

## R-3259. A withdrawn track a person moves on Tidal after a stop and puts back last, with no sync between, keeps its old place in rekordbox

**Found:** at the review of R-3150, #1976, 2026-12-27.

**The mechanism.** The check docs/residuals/r3150-a-list-read-without-it-leaves-it-last.md names tells a person's place by the lists syncs read since. A move made and undone between two of them is on no list, so the row stays where rekordbox has it, as it does with no stop (R-3099).

**Measured cost.** 3 back last over a skipped sync, 5 put first and that sync stopped at its move, 3 put first on Tidal and then last again, 3 read: both sides end 5, 1, 2, 3, 4, where before R-3150 they ended 5, 1, 2, 4, 3. A place in the order, no track or row.

**Closes when:** never by the list alone, which shows no such move. Ledger only, by METHOD's rule on sync order findings.

---

## R-3260. A track a stopped sync added last on Tidal, put elsewhere there by a person, goes to its place in rekordbox beside a withdrawn track

**Found:** at the review of R-3150, #1976, 2026-12-27.

**The mechanism.** The sync that finishes a stopped one sends the order it was asked for, and a move of the track it added itself reads as its own unfinished move.

**Measured cost.** 3 withdrawn and back last over a skipped sync, 5 put between 3 and 4 in rekordbox, that sync stopped at its add, 5 put first on Tidal: both sides end 1, 2, 3, 5, 4. Before R-3150 they ended 1, 2, 5, 4, 3, the move of 5 undone too. A place in the order, no track or row.

**Closes when:** a stop's own add found where neither its add nor its moves put it reads as a person's. Ledger only, by METHOD's rule on sync order findings.

---

## R-3261. A track a person took off Tidal and put back beside a held row, or the held one itself, gives way to rekordbox's order after a sync that skipped a side

**Found:** at the review of R-3150, #1976, 2026-12-27.

**The mechanism.** `pair_plan._held_since` reads the order the last skipped sync kept and not the ones before it, so a track off Tidal at one of them and back since reads as unmoved. Beside a stopped sync R-3150 asks every list read since; with no stop nothing does.

**Measured cost.** Synced as 1, 2, 3, 4; 2 and 3 withdrawn and back last over a skipped sync; 4 taken off Tidal, a sync with rekordbox skipped, 4 put back second, then 2 and 3 read: both sides end 1, 2, 3, 4 and not 1, 4, 2, 3. The same with the withdrawn track itself taken off and put back last. A place in the order, no track or row.

**Closes when:** `_held_since` asks the same lists `_held_beside` does. Ledger only, by METHOD's rule on sync order findings.

---

## R-3262. An issue the owner did not open is never offered, and still counts in the order the queue offers cards, in the audit and in the ready label

**Found:** at the review of #2003, U1221, 2026-12-29.

**The mechanism.** U1221 lists a card the owner did not open with why and never offers it. Four smaller readings in `scripts/board.py` still take every issue: `build_graph` counts it among the cards another one releases, which is what `next` and `cloud` rank by; `repointed_residuals` compares its title to the ledger, so `audit` can exit 2 on it; a sync gives a unit card of that kind the ready label; and `next`, when no other card is ready, says every open unit waits on another one under the line that lists it.

**Measured cost.** Driven on made up issues: the order of two cards changed, the audit printed a contradiction, the label was written. The card offered is still the owner's and nothing of the other body is printed. All 1,266 issues on the live board on 2026-12-29 were the owner's, so no live board shows it. All four predate the unit but the last line.

**Closes when:** those four read only the cards the owner opened. Ledger only: nothing is lost, no card is offered that should not be, and no live card is of this kind.

---

## R-3263. Back online with a sheet open, Sift's deck waits for its own retry, up to about half a minute

**Found:** at the review of #2010, U1228, 2026-12-29.

**The mechanism.** The `online` listener at the end of `src/cratekit/swipe/web/app.js` asks the deck to look again only where the screen is `deck`, so a connection that returns while any sheet covers the deck asks for nothing. The deck then waits for the queue's own retry, which backs off to 30 seconds. U1228 left it, since its card changes the page for Stats alone and this is the same under all four sheets.

**Measured cost.** Driven in Chromium against the fake, with an empty pack and the retries backed off: with no sheet open the card shows at once; with the source sheet or Stats open, and closed 0.7 seconds after the connection came back, the deck went on loading for about 31 seconds more. Nothing is lost and the deck recovers alone. The same on `main` before U1228.

**Closes when:** the listener reads `deckShown()`, which the reviewer drove in a copy and which showed the card at once under both sheets, with a scenario over every sheet. Ledger only.

---

## R-3264. The direction check between features misses an import that only a package's own initializer makes, and a name reached through another module that is also imported for typing

**Found:** at the review of #2009, U1227, 2026-12-29.

**The mechanism.** `scripts/refactor_measure.py` reads what an import statement names. Importing `cratekit.swipe.apply` also runs `cratekit/swipe/__init__.py`, and `largest_circle` does not follow that, so a circle closed only by an initializer is not counted. And `upward` drops a name read off a module the file also imports under `TYPE_CHECKING`, taking it for an annotation's, so `plan.apply.other()` at runtime beside a type only import of `swipe.apply` is not found.

**Measured cost.** None today. With every initializer's import added the largest circle on the tree of `b427bd02` is still 83, and the one use the second reading drops, in `intake/native.py`, is an annotation. Both shapes were driven on made up modules.

Beside R-2043, open, a third shape of the same measure: a module handed over other than by a top level import.

**Closes when:** the circle follows the initializers an import runs, and a use says which local name it was read from. Ledger only: no person using a verb pays for it.

---

## R-3265. An export's stop at a create without a known end takes some that had one, and misses a sign in refused just after a create that landed

**Found:** at the second review of #2005, U1223, 2026-12-29.

**The mechanism.** `_create` in `modules/outbound/export.py` parks on every `unavailable-transient`, which a 400, a 429 and a call that never connected also are, and its message can say to resume while its steps say to look first. The client's own create asks for the new playlist after making it: a 401 or a 403 on that read is taken for the create's own, so the playlist that landed is not said, and a later create makes a second.

**Measured cost.** Driven with the statuses set by hand on fakes and a listener: told to look for a playlist that was not made, or one stray empty playlist. Whether Tidal ever answers so there is not known.

**Closes when:** the create says whether its own request was answered, apart from the read after it. Ledger only.

---

## R-3266. The downloader's own login reads a provider that could not be reached as a session no longer valid

**Found:** at the build of #2005, U1223, 2026-12-29.

**The mechanism.** The downloader's login answers "no" over every failure. `_VendoredSource._authenticate` asks the gate first whether the call was parked or, since U1223, met silence; any other outage, a connection refused or reset or a name that does not resolve, still ends as "the stored provider session is no longer valid" and asks for a sign in.

**Measured cost.** Driven on a listener that refuses the connection: the person is told to sign in again while offline, which cannot work and is not needed. Nothing is lost.

**Closes when:** the login says an outage as one, whatever ended the call. Ledger only.

---

## R-3267. A night pass stopped by a call Tidal never answered is not continued by the next firing

**Found:** at the review of #2005, U1223, 2026-12-29.

**The mechanism.** `CONTINUES` in `cli/sync_night.py` lists the stops waiting mends, and `provider-no-answer` is not in it. It cannot simply join, since the same reason stands for a change that may have been made, which a pass continued without a look could send again.

**Measured cost.** Driven on fakes: the record holds no pass to continue, where a cooldown's does, and the next firing begins a new one. What was landed stays landed.

**Closes when:** a silence that asked for no change is continued and one that did is not. Ledger only.

---

## R-3268. One organize can make a year's folder twice on Tidal when the first create gets no answer

**Found:** at the second review of #2005, U1223, 2026-12-29.

**The mechanism.** `crate organize` goes on to its next step after one fails. The step that files sets by year and the one that tidies the account's root both reach `move_into_year` in `organize/filing.py`, which makes the year's folder when none is recorded, and a create with no answer records none.

**Measured cost.** Driven through the verb and the client on a silent listener: two folders of one year's name. It needs both kinds of move in one run and no folder for the year yet. The refusal says to look at Tidal, the second folder is recorded and reused, and nothing is lost.

**Closes when:** a later step of one organize does not make a folder whose create got no answer. Ledger only.

---

## R-3269. A queued job over a dead connection waits out the whole of a read's tries for every track

**Found:** at the review of #2005, U1223, 2026-12-29.

**The mechanism.** A read that meets silence is asked again up to six times, then fails its own item, and the job goes on to the next. Nothing counts silences in a row across items, as the gate's breaker does for rate limits.

**Measured cost.** 20 hearts with every call silent: 120 calls, about 130 minutes at the settings as shipped before the job says so. Before U1223 it never ended. The lock is let go between calls, so other commands go on. `crate job cancel` does not stop one already running (R-1119).

**Closes when:** silences in a row over more than one item park the job, one item that always hangs still failing alone. Ledger only.

---

## R-3270. A change to Tidal that was never sent can be said as one that may have been made

**Found:** at the review of #2005, U1223, 2026-12-29.

**The mechanism.** The HTTP library names silence while a secure connection is being agreed, or while a proxy opens one, a read timeout, the same as silence after the request went, so `_silence` in `core/provider_gate.py` calls the change not known. And a create that never connected keeps "no connection was made" from the gate while the outbound client, which cannot tell why a call sent once failed, adds that it may have been done all the same.

**Measured cost.** Driven on a listener that takes a connection and says nothing: the person looks at Tidal for a change that is not there. The words err on the safe side, so nothing is sent twice.

**Closes when:** the two are told apart by whether the request's first byte went. Ledger only.

---

## R-3271. After a stopped sync pair, an order a person put both sides in is undone on both where Tidal serves another release of a track since

**Found:** at the reviews of #1970, R-3148, 2026-12-27 and 2026-12-29.

**The mechanism.** Not traced. It is no question of R-3104's or R-3148's, which are asked of a track that did not read: it needs none. With no release swapped the order stays, and so it does with the swap and no stopped sync.

**Measured cost.** Driven on fakes through `sync pair`, the same before R-3148. Synced as 3, 1, 2, 4, every track read; rekordbox put to 1, 4, 3, 2 and that sync stopped before a move, rekordbox skipped; rekordbox put back to 3, 1, 2, 4, as Tidal stands; Tidal serves another release of 1: the next sync leaves both sides 4, 3, 1, 2, and the pair says synced. No track is lost.

**Closes when:** the path that answers there is found, and an order both sides stand in stays, driven through `sync pair`. Ledger only: a stopped sync has to come before it and no track is lost (METHOD's board bar).

---

## R-3272. Where a sync pair skips a side after one that stopped, rekordbox put as the stopped sync found Tidal is still undone on both where a person added a track on Tidal since

**Found:** at the fix rounds of #1970, R-3148, 2026-12-27.

**The mechanism.** R-3148 reads "as the stop found Tidal", and what the moved track passed, only while our own moves can account for where Tidal stands (`pair_plan._moved_by_none`). No order kept says where a track added since was put, so a person may have moved another past it last of all, and then only the two sides standing alike keeps rekordbox's order. A person who added it and moved nothing is held to have.

**Measured cost.** Driven on fakes through `sync pair`, the same before R-3148. Synced as 1, 2, 3, 4; 4 served with no title and put before 3 on Tidal, rekordbox put to 2, 1, 3, 4, and Tidal skipped by a sync from before R-3054; rekordbox put to 1, 3, 2, 4 and that sync stopped before a move; 5 added last on Tidal; rekordbox put to 1, 2, 4, 3 and Tidal skipped; 4 read again: both sides end 1, 3, 2, 4, 5, where with every track read they end 1, 2, 4, 5, 3. No track is lost.

**Closes when:** a track added on Tidal since the stop, with none moved there, is told from one moved past it. Ledger only: a stopped and a skipped sync have to come before it, and reading it the other way undoes an order made last on Tidal.

---

## R-3273. Where a sync pair skips a side after one that stopped, and a person then moves Tidal away and back to where that stop's moves left it, rekordbox put as the stop found Tidal is kept on both though Tidal was moved last

**Found:** by the random histories of #1970, R-3148, 2026-12-29.

**The mechanism.** R-3148 holds that nobody moved Tidal since the stop where the orders kept can account for where it stands, the same reading the residual on a track added since names. Put away and back with no sync to read it between, it stands where those moves left it, and no record shows that a person had it elsewhere.

**Measured cost.** Driven on fakes through `sync pair`. Synced as 1, 2, 3, 4; 4 served with no title and put behind 1 on Tidal; rekordbox put to 4, 3, 1, 2, and that sync, one from before R-3054, stopped with its moves pending; rekordbox skipped; Tidal put to 3, 1, 2, 4; rekordbox put to 1, 4, 2, 3, as the stop found Tidal; Tidal put back to 3, 1, 4, 2; 4 read again: both sides end 1, 4, 2, 3, where they ended 3, 1, 4, 2 before R-3148 and do with every track read. In 5 of 2,960 random histories, against 148 it puts right. No track is lost.

**Closes when:** a move made and undone between two syncs is told from none, which only the dates Tidal gives its items, or a reading kept from between, could say. Ledger only: a stopped and a skipped sync have to come before it.

---

## R-3274. A log or a run record that holds the account's old session identifier is counted by crate repair records and left as it is

**Found:** building #2016, U1234, 2026-12-29.

**The mechanism.** `crate repair records` rewrites a record only where its owner replaces it whole, under a lock or a job's own. A job's log and the night pass's log are appended to by a process that keeps the file open, a run record, a held plan and a session record carry digests and have no lock, a download's saved tail (`label-go-tails`, `sync-pass-tails`) has none either, and a file an atomic write left when it was killed is nobody's, so `record_cleanup.NO_WRITER` counts each line or record there, names the kind and leaves it.

**Measured cost.** Driven on fixtures: a log of three lines with two addresses is counted as two and unchanged. Whether a live log holds any is not read; the first count on the Mac says.

**Closes when:** the count on the Mac finds none there, or a pass rewrites a finished job's log and an ended run's record. Ledger only.

---

## R-3275. A swipe service killed during the minute it waits before an unattended apply starts no run when it is back, so the answers wait for the next sync

**Found:** at the build of #2011, U1229, 2026-12-29.

**The mechanism.** A batch asks for one run, which starts once the answers have
stopped for a minute, five at most. The ask is held in the process. A service
stopped with Ctrl-C runs it before it ends; one killed, restarted by launchd or
cut off with the Mac does not, and starting the service asks for no run, since
that would be a new trigger for the one write with no person at its gate.

**Measured cost.** Driven: nothing is lost and nothing applied twice. The
answers stay waiting in the store, the History says `waits for the next sync`,
and the next batch, an Approve, or the menu bar app at a rekordbox quit where
that is what they wait on, applies them once. Before U1229 the same gap was the
seconds a run took to begin.

**Closes when:** Phillip says whether a service that starts with an ask left
over may run it. Ledger only.

---

## R-3276. During the minute the swipe service waits before an unattended apply, crate swipe verdicts and the menu bar app still say the answers apply at the next sync

**Found:** at the review of #2011, U1229, 2026-12-29.

**The mechanism.** The wait is held in the service's own process. The phone's
History and status ask that service, so they say it. `crate swipe verdicts` and
the menu bar app read the answers store alone, which holds no run asked for, and
say `waits for the next sync` and `They apply at the phone's next sync`.

**Measured cost.** The verb was driven by the review, the app read only. The
answers are applied within a minute of the last one, five at most, with no
further sync. Nothing is written wrongly. Before U1229 the same words were
early by the seconds a run took.

**Closes when:** the store records that a run is asked for, or the words say
the next sync or a minute after the last. Ledger only.

---

## R-3277. The place a person gave in rekordbox to a track Tidal lists with no title is lost where a sync that skipped a side first missed another track Tidal withdrew, back last since

**Found:** at the merge review of R-3151, #1977, 2026-12-29.

**The mechanism.** Such a place is held after a skipped sync only where nobody moved anything on Tidal since the last whole sync (R-3114, `pair_plan._moved_since_whole`). A withdrawn track back last stands elsewhere than that sync left it, and there it reads as a person's move, though the skipped sync said the service withdrew it (R-3151).

**Measured cost.** Driven on fakes through `sync pair`, the same on `main`: a pair synced as 1, 2, 3, 4, `t4` served with no title, 4 put second in rekordbox and synced, `t3` withdrawn, one sync with a side skipped, `t3` back last, every track read: both sides end 1, 2, 4, 3. With no side skipped they end 1, 4, 2, 3. In 14 of 300 random histories of that family the place is lost, 8 of them the same without R-3151. No track is lost.

**Closes when:** a track a skipped sync says the service withdrew counts as no move there, driven through `sync pair`. Ledger only, by Phillip's rule of 2026-12-27: it takes a skipped sync and a track with no title, and no track, row or file can be lost.

---

## R-3278. A row put in rekordbox just behind a track Tidal withdrew and lists again goes ahead of it on both sides after a sync that skipped rekordbox

**Found:** building R-3151, #1977, 2026-12-27.

**The mechanism.** A row left where rekordbox has it goes behind any track new since the last whole sync that Tidal lists ahead of it, so one put first on Tidal ends first (R-3072). A sync that skips rekordbox puts a row a person added there on Tidal too, ahead of the withdrawn track, which Tidal lists last, and nothing says that place was ours and not a person's.

**Measured cost.** Driven on fakes through `sync pair`, the same on `main`: a pair synced as 1, 2, 3, 4, `t1` withdrawn and synced, back last with no title, one sync with rekordbox skipped, 5 put second in rekordbox, another such sync, then 1 reads: both sides end 5, 1, 2, 3, 4, where rekordbox had 1, 5, 2, 3, 4. With Tidal skipped at the second they end as rekordbox had them. No track is lost. R-3151's rows end so too, where on `main` they ended last, and so where such a sync brought in the row behind it on both sides alike.

**Closes when:** a row a sync of ours put on Tidal keeps the side of the held one that rekordbox has it on, driven through `sync pair`. Ledger only, by Phillip's rule of 2026-12-27: it takes a skipped sync, and no track, row or file can be lost.

---

## R-3279. A track Tidal withdrew goes last in rekordbox once it is back last, where a sync that skipped a side had already taken a new order across

**Found:** at the review of R-3151, #1977, 2026-12-27.

**The mechanism.** No row is named once either side stands in another order than the last whole sync left (`pair_plan._off_now`, `pair_write._left_in_place`), since the order kept does not say whether a person or a write of ours put a row where it is. Both sides may have that order by then, and nothing have moved since.

**Measured cost.** Driven on fakes through `sync pair`, the same on `main`: a pair synced as 1, 2, 3, 4, Tidal put in the order 2, 1, 3, 4, one sync with Tidal skipped, `t3` withdrawn, one sync with rekordbox skipped, then `t3` back last: both sides end 2, 1, 4, 3. With no side skipped they end 2, 1, 3, 4. Someone who always skips a side has it after any reorder. No track is lost.

**Closes when:** an order both sides stand in after a skipped sync is read as agreed, as a snapshot's is, driven through `sync pair`. Ledger only, by Phillip's rule of 2026-12-27: it takes a skipped sync, and no track, row or file can be lost.

---

## R-3280. A track Tidal withdrew that a whole sync kept off goes last in rekordbox once it is back last after a sync that skipped a side

**Found:** at the review of R-3151, #1977, 2026-12-27.

**The mechanism.** A sync that skips a side names only the rows whose tracks it was the first to miss. One an earlier whole sync kept off (`KEPT_BEFORE`) it leaves out, since that sync keeps one the catalogue could not answer for too, which a person may have taken off, and nothing says which it was. The order the skipped sync kept does not have the track, so back last it stands where Tidal lists it.

**Measured cost.** Driven on fakes through `sync pair`, the same on `main`: a pair synced as 1, 2, 3, 4, `t3` withdrawn and synced, 5 put last in rekordbox, one sync with rekordbox skipped, then `t3` back last: both sides end 1, 2, 4, 5, 3. With no side skipped 3 keeps its place. No track is lost.

**Closes when:** the snapshot says which of them the catalogue was known not to offer, and a skipped sync names those. Ledger only, by Phillip's rule of 2026-12-27: it takes a skipped sync, and no track, row or file can be lost.

---

## R-3281. A track a person took off Tidal, a sync with Tidal skipped took out of rekordbox, and the person then put back on Tidal is taken off there again

**Found:** building R-3151, #1977, 2026-12-27.

**The mechanism.** A sync that skips a side records no snapshot, and nothing it keeps says it took the row out of rekordbox itself. The next one finds the track in the snapshot, on Tidal and not in rekordbox, and reads that as a person taking the row out there since, whatever date Tidal gives the track. With rekordbox skipped instead, or no side skipped, the track is kept.

**Measured cost.** Driven on fakes through `sync pair`, on `main` at `f78c7e27d`: a pair synced as 1, 2, 3, 4, `t3` taken off Tidal by a person, one sync with Tidal skipped, `t3` put back last on Tidal and dated a minute after that sync: the next sync takes it off Tidal, and neither playlist has it. The gate shows the removal. R-3090 is the same row over an old list from Tidal, where it comes back.

**Closes when:** the next sync keeps a track Tidal dates later than the sync that took its row out, driven through `sync pair`. An issue: a track a person put back leaves both playlists.

**Closed 2026-12-29, #2057.** The pair says which rows a sync took out of rekordbox itself, with when that sync asked Tidal for its list (`pairs.Pair.rows_out`), and a track Tidal dates later than that is read as put back (`pair_plan.plan_pair`). It was lost only where the last whole sync held no date of the track, as of one it put on Tidal itself; `docs/restart/r3281.md`. `tests/test_sync_pair_put_back_after_skip.py` drives it.

---

## R-3282. Where Tidal withdrew three tracks, one of them first missed by a sync that skipped a side, a row R-3099 kept in rekordbox's place goes where Tidal lists it once all are back

**Found:** at the merge review of R-3151, #1977, 2026-12-29.

**The mechanism.** No row is held where Tidal lists a track the last whole sync had and the skipped sync did not see (`pair_plan._held_since`). One that whole sync itself kept off as withdrawn does not count, but it does once a row held is one a skipped sync was first to miss, since two of them back the other way about would otherwise change places. A third row, which has nothing to do with that one, is then let go too.

**Measured cost.** Driven on fakes through `sync pair`. MADE BY R-3151, not the same on `main`: a pair synced as 1, 2, 3, 4, `t3` and `t4` withdrawn and synced, `t3` back with no title, one sync with Tidal skipped, `t2` withdrawn, another such sync, then `t2` and `t4` back last and every track read: both sides end 1, 3, 2, 4, where before R-3151 they ended 1, 2, 3, 4, as they do with no side skipped. Of 58 random histories with three tracks withdrawn 25 end differently: 15 right since R-3151 alone, 8 further from right, 3 of them right before it, and 2 neither. No track is lost.

R-3261 is the other way about in the same function: a row held where it should be let go.

**Closes when:** only the rows such a track could change places with are let go, driven through `sync pair`. Ledger only, by Phillip's rule of 2026-12-27: it takes skipped syncs, and no track, row or file can be lost.

---

## R-3283. An error nothing expected inside one item of a job keeps its sentence and no traceback

**Found:** at the build of #2008, U1226, 2026-12-29.

**The mechanism.** The job driver turns whatever one item raises into that item's cause in `core/jobs_drive.py`, so the other items go on. It keeps the type and the words. The traceback file U1226 added is written where the dispatcher and the sync pass convert, in `cli/faults.py`, and `core` may not import `cli`.

**Measured cost.** Read, not driven. A download or a landing whose one item fails on a defect says what was raised and never where, at night as by day.

**Closes when:** an item's fault keeps its traceback the way a verb's does, with the same cutting. Ledger only: no such fault was met since the night began.

---

## R-3284. A night that stopped for a plain reason with tracks staged is forgotten when the next night is refused beside them

**Found:** at the review of #2008, U1226, 2026-12-29.

**The mechanism.** A refused firing keeps the last record only when that names a pass waiting at a gate, one the next firing continues, or, since U1226, one a fault or a kill ended. A pass stopped by an ordinary refusal after its download, such as `intake-list-unusable`, or by a provider that never answered (`provider-no-answer`, U1223), is none of them, so the next night, refused over the staged tracks, writes its own refusal in its place.

**Measured cost.** Driven on fakes: a night stopped as `unavailable-transient`, and one as `intake-list-unusable`, each with a track staged, then a refused night, left no pass on the record. The same before U1226. The night's record then names no pass, so its command has to be found in `crate run show` of that night's run.

**Closes when:** every stop that leaves tracks staged keeps its pass until it lands, told apart from a stop that staged nothing, which must not read as owed for ever. Ledger only.

---

## R-3285. Reading the record of a night that died takes the staging lock for a moment, and a pass starting then is refused

**Found:** at the review of #2008, U1226, 2026-12-29.

**The mechanism.** Whether a night still runs is asked of the kernel, since the words in the lock file outlive a process that died, and `flock` has no way to ask without taking. So `held_by` in `core/staging_lock.py` takes the lock and lets it go, only over a dead night's own name in the file. A pass that asks for the lock in that moment is refused as if another pass were staging, naming the dead run.

**Measured cost.** Driven in a tight loop, one process looking and one taking 3,000 times, 190 were refused. In use the look is `crate doctor`, `--last`, `schedule show` or the `crate status` the app reads every minute, each holding it for one open and close, and only after a night was killed and before the next one began. The rate there was not measured.

**Closes when:** the look asks without excluding, a shared lock the takers wait out for a moment, or the taker tries once more. Ledger only.

---

## R-3286. A playlist sync that stops part way through an order does not say where the order it had before is kept

**Found:** at the review of #2006, U1224, 2026-12-29.

**The mechanism.** `pair_orders.keep` writes both earlier orders before the first write, and `sync_pair` names the folder and the run in its closing message alone. A sync refused after that, its Tidal moves stopped part way for one, raises through a cause that never mentions `pair_orders`.

**Measured cost.** Driven on fakes: an order stopped before its first move left one kept file, and nothing in the whole envelope named it. The command that continues the run, or the next sync, names the folder. The file is there either way, and `docs/GUIDE.md` says where. Nothing false is said and no order is lost.

**Closes when:** a refusal raised after an order was kept names the folder and the run beside its steps, asserted on the envelope. Ledger only, by the board bar: nothing is lost and the guide holds the path.

---

## R-3287. The count of Tidal tracks that move is asked again where rekordbox is skipped, and no sync is known where it differs

**Found:** at the review of #2006, U1224, 2026-12-29.

**The mechanism.** R-3131 gives Tidal another order where rekordbox is skipped, so `pair_orders.account_moves` takes `rekordbox` and counts that one. `pair_screen.per_pair` and the closing message pass it, and dropping it there fails no test through the verb. The `order` item of the account gate counts the first order whatever was answered.

**Measured cost.** None found. Over the 87 tests of the unread added and later order suites the two counts were compared at every call and never differed, since R-3131 moves the place of an added track alone, which is no track that moves. The function itself is held by a test.

**Closes when:** a plan is found whose two orders move a different number of held tracks, and the item, the row and the message are tested on it, or the parameter is taken out of the counts. Ledger only, by the board bar.

---

## R-3288. The first files backup after upgrading can fail between archiving an older mirror's store log and sending the whole copy

**Found:** at the review of #2013, U1231, 2026-12-29.

**The mechanism.** A mirror written before U1231 holds a store as a database and
its log. The first run after archives the log, then sends the whole copy, since a
log left beside the new copy would be replayed over it. If the send fails, the
mirror's copy lacks what its log held until the next run.

**Measured cost.** Driven with the send made to fail: the run says it failed, no
age is published, the log is whole in the dated archive, and the next run sends
the store whole. It can happen once per library.

**Closes when:** the failure names the log it archived, or once no mirror from
before U1231 is left. Ledger only.

---

## R-3289. A restore of the mirror over a store another program is reading sets its log aside without saying so

**Found:** at the review of #2013, U1231, 2026-12-29.

**The mechanism.** `fold_target` folds each store's log into it before
`crate restore run --include-mirror` copies the mirror over the target. While
another connection is inside a read, the log cannot be folded, so it is renamed
aside, and the restore reports success without naming it.

**Measured cost.** Driven with a reader made by hand: until that reader closed,
opening the store raised `disk I/O error`; after it, every answer read back. No
program of ours was found holding a read that long, and an open idle store folds
cleanly.

**Closes when:** the restore names each log it set aside, or refuses while a store
is being read. Ledger only.

---

## R-3290. A store's rollback journal is not among the files the mirror leaves out

**Found:** at the review of #2013, U1231, 2026-12-29.

**The mechanism.** SQLite keeps a `-journal` file beside a database for a moment
while a new store is turned to write-ahead mode, and the inventory's suffixes
name only `-wal` and `-shm`. A backup whose walk meets that moment sends or
misses the file as any other.

**Measured cost.** Seen once per store, at its creation, under `strace`. With a
store held in rollback mode by hand the journal was sent and archived by the next
run; no backup failed and the copy was whole. A journal found gone and there
again would refuse the archive as any path does.

**Closes when:** the stores' excludes name `-journal` too. Ledger only.

---

## R-3291. A phone's batch that carries a held run on while a person approves that run in the app's window can save its older copy over the recorded answer

**Found:** at the review of #2017, U1235, 2026-12-29.

**The mechanism.** The service's lock covers its own run and the phones'
Approves, not the menu bar app's process. The carried on run reads its record,
rehearses, and saves it at its gate; an answer recorded in the app between the
two is saved over.

**Measured cost.** Driven interleaved in one process: the person's apply went
through whole and the answers store names who applied it. The run's own record
lost the answer, and its gate read as waiting until the next batch. Nothing was
written twice.

**Closes when:** a carried on run reads its record again before saving a gate,
and leaves one answered meanwhile alone. Ledger only.

---

## R-3292. A run held over the removal limit stays listed at its gate after a person applies the same swipes through another run at the Mac, until the next batch

**Found:** at the review of #2017, U1235, 2026-12-29.

**The mechanism.** A phone's Approve answers the held run no once it has applied
everything (`auto_apply.close_held`). The app's Review started again after the
twelve hours it reuses a waiting run for, and `crate swipe apply` at a terminal,
apply through a run of their own and leave the held one open.

**Measured cost.** Driven for the Review: the removals are applied once, and
`crate status` and the app still offer the first run. Answering it writes
nothing, and the next batch withdraws its gate.

**Closes when:** any `swipe apply` that applies closes the held run. Ledger only.

---

## R-3293. Review in the menu bar app opens the run held over the removal limit, which holds dislikes and favourites alone, so other answers need a second Review

**Found:** at the review of #2017, U1235, 2026-12-29.

**The mechanism.** Review opens the newest swipe apply run at its gate under
twelve hours old. The held run is an unattended one, planned over dislikes and
favourites; a Review of its own plans every kind.

**Measured cost.** The engine half driven, the app's half read: with two dislikes
and one vocals answer the held run shows two items, and the vocals answer waits
for a second Review. A phone's Approve plans every kind at once.

**Closes when:** the glance says which waiting run is unattended and Review
starts its own past one, or Phillip says two are fine. Ledger only.

---

## R-3294. A top folder the twins' settings map to is left out of sync pair though it is refused as a home

**Found:** at the review of #2001, U1219, 2026-12-29.

**The mechanism.** Discovery in `sync/pair_discover.py` lists what sits under a top folder
`outbound.twin_homes` or `outbound.twin_name_homes` names by its name alone, and
never asks whether that folder is refused as a home. Two words whose top folders
differ by one invisible mark are not refused by the config check either: one
write makes both folders, and the next move is refused as two of one name.

**Measured cost.** Driven with a word mapped to a keep folder: a playlist made
there by hand is listed under `not paired`, not synced. The base does the same
through `outbound.twin_homes`. It takes a setting that names a folder no twin may
sit in, and the screen says which setting keeps the playlist out.

**Closes when:** the config check or discovery refuses a top folder that is no
home. Ledger only.

---

## R-3295. A twin whose home comes from its account folder is made beside one of its name that no pair holds elsewhere

**Found:** at the review of #2001, U1219, 2026-12-29.

**The mechanism.** A twin's home by U1133 or U1204 is looked in alone, and the
year folder only when that home refuses, so a twin an interrupted run made and
never paired in `Custom Playlists <year>` is not seen by `settle` in
`sync/twins.py`, and a second is made in the home and paired. A playlist whose
name a word matches (U1219) reads the year folders and the word's own through
`Places.loose` and leaves the twin instead, whichever setting homes it, but not
a mapped folder inside the word's: one unpaired there is doubled once its
playlist is filed in a year folder alone.

**Measured cost.** Driven by the reviewer on the base commit with `sync twins
--job`: two playlists of one name, the older one paired with nothing, and the
same with the older one in a mapped folder. No track, file or row is lost.

**Closes when:** every home reads one list of the playlists no pair holds, the
mapped folders among them. Ledger only, since it needs a run cut between the
commit and the pairing, or a twin unpaired and its playlist made again, and for
the two older homes it changes a plan with every setting empty.

---

## R-3296. crate restore prune's screen lists a session that names no snapshot as holding none, and does not mark the snapshot the prune after a write keeps for it

**Found:** at the review of #2021, U1236, 2026-12-29.

**The mechanism.** The prune after a write keeps, for an open session naming no snapshot in the store, the newest good one from before it began (`restore_retention.ways_back`). The gated prune still offers that snapshot, as U1109 decided, and its screen lists the session under `holding_none`. Doctor's `restore.snapshots` line says how many of the backlog are kept that way and for which session; the screen of `cli/restore_prune.py` does not.

**Measured cost.** Driven on fixtures: answering `prune` deletes the snapshot the prune after a write had kept, listed by name with nothing beside it. A person reads and answers it, and doctor names it first.

**Closes when:** the screen marks those snapshots with the session they precede, or the gated prune keeps them too, which is Phillip's call (R-2630). Ledger only.

---

## R-3297. The intake aging report dates a joined INBOX playlist by the month in its name, not its newest landing

**Found:** at the build of #1999, U1217, 2026-12-29.

**The mechanism.** `crate report intake-aging` reads an INBOX playlist's date from its name (`modules/reports/aging.py`), and a playlist a later landing joins keeps the month it first landed. `crate inbox rotate` reads the landing records instead and counts from the newest landing that added tracks, so the report can call a playlist stale that the rotation keeps.

**Measured cost.** A line in a read only report; nothing is moved on it.

**Closes when:** the report reads the date the rotation does. Ledger only.

---

## R-3298. crate inbox split makes a second INBOX playlist for an account playlist a landing already gave one

**Found:** at the build of #1999, U1217, 2026-12-29.

**The mechanism.** `crate inbox split BATCH --jobs JOB` names its playlists against INBOX as a landing did before U1217 (`account_playlists.named`), and never asks `inbox_join.find`. Where a pass has landed the same account playlist, the split makes ` 2` beside it, and where a person deleted that playlist the split makes it again (`inbox_join.deleted`). The next landing joins the earliest landed and its gate names the other.

**Measured cost.** One extra INBOX playlist, only when a batch landed by hand is split for an account playlist a pass also landed. The review drove the first case.

**Closes when:** the split joins the playlist the finder answers, or #2000's merge covers what it leaves. Ledger only.

---

## R-3299. A track an earlier landing listed but never put in the INBOX playlist reads as taken off by hand

**Found:** at the build of #1999, U1217, 2026-12-29.

**The mechanism.** A landing that joins an INBOX playlist leaves off a row an earlier job of the playlist listed and the playlist does not hold (`account_playlists.Earlier`). The job says which rows it called missing, never which of them arrived, so a track that failed to download then, and reached the library later through another playlist or by hand, reads the same as one a person took off. A file the landing itself brings is always added, so only a track landed by another route is left off.

**Measured cost.** One track missing from the INBOX playlist, named in the landing's warning with why. `crate inbox refill --pass` or `--jobs` adds it.

**Closes when:** a landing's record says which rows of an account playlist it left out, so the next one can tell a track never held from one taken off. Ledger only.

---

## R-3300. No verb takes back an owned track a landing added to a joined INBOX playlist

**Found:** at the review of #1999, U1217, 2026-12-29.

**The mechanism.** A landing that joins an INBOX playlist adds the tracks it brought and any newly listed track the library already held, and its record tells the two apart (`added` and `owned`). `crate intake unland` takes rows out of the collection, so it undoes the first kind only: given an `owned` row it would remove a track another landing brought. Nothing removes one membership.

**Measured cost.** Undoing such a landing leaves the owned tracks in the INBOX playlist, to take off in rekordbox by hand.

**Closes when:** an undo reads the landing's record and takes its `owned` rows off the playlist alone. Ledger only.

---

## R-3301. A bare metal recovery leaves no session record, so a playlist it lost reads as deleted by a person

**Found:** by reading at review round two of #1999, U1217, 2026-12-29.

**The mechanism.** `inbox_join.deleted` explains a playlist absent from the database by a session that put an older library back after its newest landing. A captured restore records one. `bare_metal_session` keeps none, so an INBOX playlist landed after the backup it came from is read as deleted by a person, and is never made again.

A smaller neighbour: after a deletion, `inbox refill` by the account's name still offers, at its gate, to fill a playlist a person made by hand under that name.

**Measured cost.** Not driven. Whether such a recovery has run on the real library since landings began recording INBOX playlists by identifier (U113) was not checked.

**Closes when:** a bare metal recovery leaves a record a landing can read, or its guide says to land again with `crate intake playlist REF --as-pass`. Ledger only.

---

## R-3302. A merge's session record that cannot be read turns the deleted playlist rule off, unsaid

**Found:** at review round two of #1999, U1217, 2026-12-29.

**The mechanism.** `inbox_join.removals` reads what a merge removed from `detail.inbox_merge`. A group with no `keep`, no `pieces`, or a piece that names no identifier marks the whole reading unread, and `inbox_join.deleted` then answers no for every account playlist, since a record that cannot be read is no proof of a deletion.

**Measured cost.** With one such record standing, a playlist a person deleted is made again by its next landing, and neither the gate nor the report says why. Not seen: the shape of the one merge on the real library was read off the card, not off its record.

**Closes when:** the landing's screen names the record it could not read, or U1218's merge is the only writer and its shape is tested against the reader. Ledger only.

---

## R-3303. A playlist in a subfolder made again after an older database is put back returns in the top folder under its account name

**Found:** at the review of #2002, U1220, 2026-12-29.

**The mechanism.** The account keeps no subfolders, so a pair made from a playlist in a subfolder of a kept folder is named for both on the account. Made again from there after U1220, it goes in the top folder under that name.

**Measured cost.** Driven in the review: a playlist Opener in GIG READY / Halloween returned as Halloween Opener in GIG READY, holding every track.

**Closes when:** the pair keeps the subfolder it was made from and the playlist is made there again. Ledger only.

---

## R-3304. A track sync pair downloaded whose landing a restore undid waits with no verb named to land it again

**Found:** at the review of #2002, U1220, 2026-12-29.

**The mechanism.** `sync pair` queues a track the library lacks once, and reads its job as holding it for as long as the job did not fail, since a finished job is one downloaded and perhaps not landed yet. A restore to before the landing takes its row out of the collection and leaves the job finished, so every later sync says the track is queued and not in the library yet.

**Measured cost.** Driven in the review with the row and the job set by hand: after `crate restore run`, two syncs planned nothing for the track. It stays on Tidal and in no rekordbox playlist. Since U1220 the restore, the sync and the guide say it waits until it is landed again. How to land it again was not driven, nor whether its file is still where the landing took it from.

**Closes when:** the restore or the sync names each such track with the command that lands it again, or the sync queues again one whose landing the log says was undone. Earns an issue, since a sync cannot finish the pair by itself.

**Closed 2026-12-29, #2066.** The landed file is still in the library with no row, and `crate intake file FILE` adds it again. `crate restore run` names each such file with that command, `crate sync pair` each its pairs list, and neither downloads it again.

---

## R-3305. A twin or a hand pair whose rekordbox playlist an older database lacks stays paired to nothing

**Found:** at the review of #2002, U1220, 2026-12-29.

**The mechanism.** U1220 unpairs a playlist `sync pair` made itself where the database put back never held it, and a later sync makes it again. A twin and a pair made by hand are left out as holding no live playlist, as they are when a person deletes it.

**Measured cost.** Driven in the review: `sync pair` leaves each out with a warning that is true, and `sync twins` answers that the twin is already paired and plans nothing. Nothing is lost on either side, and no verb of the two repairs it.

**Closes when:** a pair left out this way says how to pair it again, or `sync twins` makes again a twin whose playlist is gone after its pair let go of rekordbox. Ledger only.

---

## R-3306. A row a restore brings back after its dislike was applied is offered to no phone again

**Found:** at the build of #2002, U1220, 2026-12-29.

**The mechanism.** Swipe answers survive a restore. An applied dislike's row can be back in the restored database, and the deck leaves out every row with a standing dislike, applied ones among them, so it is neither removed again nor offered.

**Measured cost.** Not driven, read from `swipe/deck.py`. The row stays in the library until a person removes it by hand; nothing is removed for it.

**Closes when:** a restore puts an applied answer whose row is back to waiting, or `swipe status` names such rows. Ledger only.

---

## R-3307. restore bare-metal recovers the playlist pairs newer than the database beside them and clears none

**Found:** at the review of #2002, U1220, 2026-12-29.

**The mechanism.** The mirror carries the pairs record and the database comes from a snapshot of its own day. `restore bare-metal` lets go of nothing, so the first `sync pair` on the replacement drive reads the pairs against an older database. The count each pair keeps since U1220 tells it, unless the pair was not synced since or the database has counted past it.

**Measured cost.** Driven in the review with no count kept: the next sync took a track off the account. With a count the volume guard refused the sync first, so the state after a real setup on a new drive is not measured.

**Closes when:** the recovery lets go of the rekordbox side of the pairs it laid down on the new drive. Earns an issue, since a track can leave the account, though one sync after U1220 gives each pair the count that tells it.

**Closed 2026-12-29, #2067.** The recovery lets go of the rekordbox side of every pair it laid down on the new drive, by what `restore run` uses, and the record names the new drive from then on (`restore_cli._forget_recovered_pairs`, `PairStore.forget_rekordbox`, `docs/restart/r3307.md`). `tests/test_restore_cli.py` and `tests/test_sync_pair_after_restore.py` drive it, the latter through the sync after setup. What it leaves is R-3346, R-3347 and R-3348.

---

## R-3308. A database copy put back by hand is read as the one last synced once it has counted past it

**Found:** at the build of #2002, U1220, 2026-12-29.

**The mechanism.** A pair keeps the highest update count of the database it was remembered from, and a sync that finds the database counting fewer lets go of what the pair remembers of rekordbox. A copy put back by hand is therefore told only until rekordbox, or a verb that writes, has counted past that number. A small gap, one evening of rekordbox after a copy a day old, can close it before the next sync. A pair last synced before U1220 keeps no count, so a copy is never told for it. `crate restore run` is not affected, since it lets go by itself.

**Measured cost.** `test_a_record_with_no_count_reads_as_it_always_did` drives the record with no count, which reads as it did before U1220. The passed count was not driven. The cost is the one #2002 names: each track added since the copy reads as taken out of rekordbox and is planned off the Tidal playlist, shown at `sync.pair.account` and written if approved. The guide says to use `crate restore run`, and to read that gate's removals after a copy by hand.

**Closes when:** a sync can tell the two databases apart with no count to go by, such as by a membership the pair remembers that the database holds in no row at all, live or marked removed, once an attended check has read whether rekordbox marks a membership it takes off or deletes its row.

**Closed 2026-12-29 at #2068.** The attended reading the entry waits on was already made: sitting 84 (A86, `docs/cutover.md`) read that rekordbox deletes a playlist row outright, live or flagged, so a membership in no form is what an ordinary removal leaves and is no sign. A row stamped with a number the last sync had read past is one, and lets go of every pair (`docs/restart/r3308.md`). What it cannot tell is a residual of its own, filed with it.

---

## R-3309. After a restore the account mirror reads a carried account edit as taken out of the library

**Found:** at the build of #2002, U1220, 2026-12-29.

**The mechanism.** The outbound ledger survives a restore, and each mirrored playlist in it keeps the tracks both sides last agreed on. An edit made on the account and carried into the library since the backup is in that list and on the account, and not in the restored database, so the mirror reads it as a removal made in rekordbox and plans it off. The state inventory answers `kept` for the ledger and says so.

**Measured cost.** Not driven, read from `modules/outbound/mirror_edits.py`'s own rules. The playlist is Cratekit's own copy of the library's, and the mirror's gate names each track before it goes, so what is lost is the account edit, which the restore undid in the library too.

**Closes when:** a restore lets go of what each mirrored playlist agreed on, as it does of the playlist pairs, or a decision that a mirror follows the restored library is written down. Ledger only.

---

## R-3310. An earlier genre, energy or vocals answer settles as replaced by a later one from a phone since revoked, which was never applied

**Found:** at the review of #2012, U1230, 2026-12-29.

**The mechanism.** The latest answer of a row stands whatever became of it. When a phone is revoked its waiting answers are kept, `its phone was revoked before it was applied`, yet they still stand over an earlier answer of another phone. The next pass settles that earlier answer as of no effect, replaced by a later one. Vocals and energy answers did so before; a genre answer used to stay waiting and never be applied either.

**Measured cost.** Driven by the review with a genre from two phones, the later one's phone revoked: the earlier genre reads `no effect, a later genre answer replaced it`, and neither is written. The person chooses the genre again on a phone still paired.

**Closes when:** a kept answer of a revoked phone no longer stands over another phone's, for every kind. Ledger only.

---

## R-3311. A dislike a later swipe stands over is left out of the count of swipes waiting, even where a stopped pass already took its row out

**Found:** at the build of #2012, U1230, 2026-12-29.

**The mechanism.** The count of swipes waiting leaves out a dislike that a later swipe of its row stands over, read from the answers alone. A pass that stopped after the row left, and before its answers settled, is finished by the next one from its session record, whatever the row's later swipe says. The count reads no session record, so it does not see that this one dislike still has a pass to run.

**Measured cost.** Not driven: it takes a stop between two writes and then a later swipe of a row no phone is dealt any more. The row's removal is already done, the next pass that runs for any reason finishes it, and only the count reads one short until then.

**Closes when:** the count reads the unfinished removals beside the answers. Ledger only.

---

## R-3312. An answer left out of the count as not the track shown, or as finished, is counted again only once a plan of its kind reads it

**Found:** at the build of #2012, U1230, 2026-12-29.

**The mechanism.** The count of swipes waiting takes what the last plan that read each answer said of it, since a status opens no library. An answer kept, or left for its file, is counted again as soon as what its reason rests on changes. One on a row that is not the track the phone was shown, or whose row was already gone, stays out on purpose: any write to the library would else bring it back to a person who has nothing to do for it. So a title put back by hand, or a row a restore brought back, is counted from the next plan of its kind: a phone's sync for the swipes, a review, an Approve or the phone's Stats for the rest.

**Measured cost.** Driven on fixtures: a genre left for its title, the title put right, and the count stays at nothing until a plan of every kind is made, which then counts and offers it. `crate swipe verdicts` names it with why throughout. Nothing is lost or written wrongly.

**Closes when:** something that already reads the library, such as the check after rekordbox quits, plans every kind and keeps what it says. Ledger only.

---

## R-3313. crate swipe record on a very deeply nested batch ends in an internal error, where the swipe service refuses it in words

**Found:** at the review of #2007, U1225, 2026-12-29.

**The mechanism.** The swipe service's answers route catches the `RecursionError` Python's JSON reader raises and answers with the batch's own refusal. The terminal's `crate swipe record` reads a batch through the same parser and does not catch it.

**Measured cost.** Driven with 100,000 open brackets: exit 1 and `internal-error` at the terminal, 400 and the batch refusal through the service, nothing recorded by either. No phone sends such a batch.

**Closes when:** the parser refuses the nesting itself, so both callers say it in words. Ledger only: no input a phone makes reaches it.

---

## R-3314. The phone's Approve counts "1 vocal tag" where its last apply line counts "1 vocals answer", though a No writes no tag

**Found:** at the review of #2007, U1225, 2026-12-29.

**The mechanism.** The Approve line in the phone page and its example in `docs/GUIDE.md` have said `vocal tag` for every vocals answer, a No among them. The last apply line, which counts vocals since U1225, says `vocals answer`, since a No on a row with no tag writes nothing.

**Measured cost.** Wording alone, read in the page and not driven: the count is the same in both.

**Closes when:** the Approve line, its browser scenarios and the GUIDE's example say `vocals answer`. Ledger only.

---

## R-3315. The phone still says an answer waits on the Mac after its approval read found nothing to apply, until its next status read

**Found:** at the review of #2007, U1225, 2026-12-29.

**The mechanism.** The page reads the status, and only then the approval, whose plan keeps what no pass would act on, so the Mac's count is lower from that moment. The page does not read the status again after an approval that offers nothing.

**Measured cost.** Driven in Chromium against a fake answering as the service does: `1 answer waiting on the Mac`, and the dot on the Stats button, stood 4.5 seconds later and with Stats open, with no Approve offered. The next sync cleared both.

**Closes when:** the page reads the status once more after an approval read that offers nothing. Ledger only: the next status read ends it.

---

## R-3316. A row put in for another before a pair's first sync by the version that keeps which rows are each track's, or standing in an older rekordbox database put back, still brings the replaced one back when taken out

**Found:** at the build of R-3195, #1994, 2026-12-29.

**The mechanism.** A removal of such a row is read only where the pair's record names it (`pairs.Pair.matched`), and a track's record is begun only at a sync that finds the row its link names in the playlist (`pair_write._matched_now`). One replaced before then may be a second row of its recording, the first not readable now, so it is given no record. A database put back lets go of the record with the rest of the rekordbox side (`Pair.without_rekordbox`, U1220), so a row that stood put in there is one of these. R-3317 names the same record for the opposite end, a removal taken.

**Measured cost.** Driven on fakes through `sync pair`, as `main` had it before this card: 9 put in for 4, 4 left in the collection, both synced with no record kept, then 9 taken out of rekordbox. 4 comes back, and with the track taken off Tidal instead the track comes back there. The same after a restore with 9 in the playlist restored (`test_an_older_database_put_back_lets_go_of_it_and_nothing_comes_off`). Nothing is lost, and the row that came back can be taken out for good.

**Closes when:** such a pair says which row is its track's without a guess, as by asking the person once, or its replaced rows are gone. Ledger only: it ends as it did, loses nothing, and cannot happen to a row put in since, but by a restore.

**Noted 2026-12-31, #2123.** A record is begun one other way since R-3409, for a track the account did not hold at the last whole sync (`pair_write._back_since`). It answers neither case here: there the account held the track, or rekordbox has no snapshot.

---

## R-3317. Where a second row of a track's recording left a paired playlist, lost its ISRC and came back, the row put in for another taken out takes their track off Tidal

**Found:** at the review of R-3195, #1994, 2026-12-29.

**The mechanism.** The pair names every row read as a track's while it stands in the playlist (`pairs.Pair.matched`), and the next whole sync after a row leaves lets it go. Back with no ISRC to read, it is a row no sync knows for the track's, so the other one is still named alone and its removal is read as the track's (`pair_plan._stood_for`). The residual beside it, R-3318, names the same function for the opposite end, a removal not taken.

**Measured cost.** 7 and 9 are rows of 4's recording, 9 put in for 4. In each way the track leaves its playlist on Tidal while 7 still stands in rekordbox, where `main` before this card kept it by putting 4 back. No file and no collection row is touched, only playlist entries. Each was driven on fakes through `sync pair`; for a row never replaced in 9's place `main` ends so:
- **Taken out and put back.** 7 taken out and synced, its file saved again without its tags, put back and synced, then 9 taken out, or the track off Tidal. `main` takes the track off too, driven both ways.
- **An older Cratekit between.** It drops the record, 7 loses its ISRC, 4 is put back beside the two and taken out again, a sync at each, then 9 is taken out. `main` takes the track off too, driven with 7 having lost its ISRC beside a 4 never replaced.
- **A pairs file put back from a backup**, from before 7 was put in, and 7 given another recording's ISRC by hand. `main` takes the track off too, driven both ways. With the ISRC cleared instead nothing comes off.
- **7's `UUID` changed under the same id, its ISRC lost.** What `main` does beside a row never replaced was not driven here. Nothing in `src` rewrites a collection row's `UUID`, and whether rekordbox ever does under one id is NOT MEASURED.

**Closes when:** a row once read as a track's is remembered after it leaves the playlist, and one that comes back holds a removal of the other back, driven through `sync pair`. Ledger only: each of the four needs a row that lost its ISRC and, but for the last, left what the record knew, and a row never replaced ends the same. `test_a_second_row_no_sync_can_know_again_ends_as_beside_one_never_replaced` holds the first and the third.

---

## R-3318. A row put in for another of its recording left in the collection, taken out of rekordbox while Tidal serves its playlist short, comes back for good

**Found:** at the build of R-3195, #1994, 2026-12-28.

**The mechanism.** A row put in for another is read as its track for which tracks each side held only off a list served whole (`pair_plan._stood_for`, called in `plan_pair`), since one withheld may be another release of the recording. Off a short one the track reads as one rekordbox never had, so the row it was put in for is added. The snapshot does not move, but that row stands in the playlist at the next whole list, so nothing says the track was taken off.

**Measured cost.** Driven on fakes through `sync pair`, the same on `main`: a pair synced as 1, 2, 3, 4; 9, of 4's recording, put in for 4 with 4 left in the collection, and synced; 9 taken out of rekordbox and Tidal counting one track more than it lists. The sync adds 4, and it stays once the list is whole. For a row never replaced both sides end 1, 2, 3. No track is lost, and taken out once more, 4 stays off.

**Closes when:** a sync off a short list adds no row for a track whose own row may have been taken out, driven through `sync pair`, and still takes nothing off. Ledger only: #1994 asks that a short listing is never read as a removal, and what comes back can be taken out again.

---

## R-3319. A track Tidal withdrew and offers again without listing it, that no sync recorded as off, takes the row put in for another off its rekordbox playlist, as it does one never replaced

**Found:** at the review of R-3195, #1994, 2026-12-29.

**The mechanism.** One cause: nothing written says Tidal had the track off before it offered it again, so it stands as one a person took off does and the row goes (`pair_plan._service_edits`, `_stood_for`). A snapshot says it only at a sync of both sides, and the pair's record of rows (`PairStore.saw_rows`, in `pair_write.apply_pair`) only at a sync that gets as far as writing the pair.

**Measured cost.** 9 is put in for 4, both of one recording, and synced. Tidal withdraws the track and later offers it again, not listed. 9 leaves the rekordbox playlist, no file or collection row touched, where `main` before this card put the track back on Tidal. Each way was driven on fakes through `sync pair`, and a row never replaced ends the same on `main` in each, which is R-3095's end:
- withdrawn and offered again between two syncs;
- both sides answered `skip` at each sync while it was off;
- Tidal's list served short at that sync, and nothing else to write;
- a sync stopped, the track withdrawn after, and the run continued and refused as `decision-stale`.

A sync that skipped one side and wrote the other keeps 9, seen withdrawn or not, unless it can say a person took the track off. Whether Tidal ever offers a withdrawn track again is NOT MEASURED.

**Closes when:** a sync that finds a pair's track off Tidal writes that down though it writes nothing else to the pair, driven through `sync pair` for a row put in and one never replaced, with R-3095. Between two syncs nothing can tell. Ledger only: it needs Tidal to offer again a track it withdrew, and the row can be put back. `test_one_withdrawn_and_offered_again_that_no_sync_recorded_is_as_one_never_replaced` holds the first three.

**Noted 2026-12-31, #2123.** A file put in once its track had left both sides ends so too since R-3409, being named as the track's as any other is. Before, the track went back on Tidal for it.

---

## R-3320. A row put in for one that was itself put in for another goes where Tidal lists the track once either of the two it replaced has left the collection

**Found:** at the build of R-3196, #1995, 2026-12-28.

**The mechanism.** The pair's record names the rows each track was read as (`pairs.Pair.matched`), and `pair_plan._put_in_before` reads the one gone from the playlist as the track only while the track's link stands and that row still carries the track's ISRC. The record does not say whether a match was certain when it was made. Where the row replaced last has left the collection too, nothing is left to check it by. Where the first has, the link is dead and the row put in last is linked anew. In both, the row the snapshot holds is read as no track and rekordbox's order as unchanged. R-3316 names the same record for which tracks a side held, where no sync began it.

**Measured cost.** Driven on fakes through `sync pair`, the same on `main`: a pair synced as 1, 2, 3, 4; 9, of 4's recording, put in for 4 with 4 left in the collection, and synced; then 8, of it too, put in for 9 at the front, with either 4 or 9 removed from the collection. The next sync, with no side skipped, put rekordbox to 1, 2, 3, 8. The same with either side skipped first. No track is lost. `test_with_the_first_gone_from_the_collection_since_it_is_as_it_was` and `test_nor_is_one_that_has_left_the_collection` pin it.

**Closes when:** the pair's record says which of its matches were certain when made, the gone row is read as its track by that with either of the two gone from the collection, driven through `sync pair`, and what R-3112 says of a file merely imported again after a skipped sync is kept or decided. An issue: an ordinary sync undoes an order a person made in rekordbox and says the pair synced.

**Closed 2026-12-29, #2071.** Each whole sync says which rows put in for another were surely their track's (`pairs.Pair.put_in`), and a gone row it names is read as that track for who changed the order alone, whichever of the two has left the collection (`pair_plan._put_in_before`, `docs/restart/r3320.md`). The row a link names is never among them, so R-3112 is as it was, and so is one gone and imported again last. The two tests named above have new names and ends, and `tests/test_sync_pair_replaced_gone.py` drives the rest.

---

## R-3321. A row put in for one that only a sync that skipped a side saw put in for another goes where Tidal lists the track

**Found:** at the build of R-3196, #1995, 2026-12-28.

**The mechanism.** The rows each track was read as are kept with the pair (`pairs.Pair.matched`), and `pair_plan._put_in_before` reads only those the last whole sync's snapshot holds. A sync that skips a side moves no snapshot, so the row it saw put in stands only in the order it keeps (`pairs.OrderLeft`), and once that row is gone it is read there as no track. Nor is the row the snapshot holds read as the track there, where the record names a third row beside it and the one put in last, since that one may have stood for the track in the order kept, nor where that sync saw the row the track's link names put in, since the link may be that sync's own.

**Measured cost.** Driven on fakes through `sync pair`, the same on `main`: a pair synced as 1, 2, 3, 4; 9, of 4's recording, put in for 4 with 4 left in the collection, and a sync with either side skipped; 8, of it too, put in for 9 at the front. The next sync put rekordbox to 1, 2, 3, 8. No track is lost. `test_put_in_for_one_only_a_sync_that_skipped_a_side_saw_it_is_as_it_was` pins it. In a pair whose Tidal order is never written, which keeps no such order, 9 put in for 3 and synced as 1, 2, 9, 3 put back in for it at the front and a sync that skipped rekordbox ends 1, 2, 3 as well: `test_nor_where_such_a_sync_saw_the_first_put_back`.

**Closes when:** a row of the order a skipped sync kept is read by the record as one of the snapshot is, and a link says whether a whole sync had it. Ledger only, by METHOD's rule of 2026-12-27 on song order findings, since a skipped sync has to come before it.

---

## R-3322. A row put in for one that was itself put in for another goes where Tidal lists the track while another does not read, in a pair whose Tidal order is never written

**Found:** at the review of R-3196, #1995, 2026-12-29.

**The mechanism.** In a pair outside GIG READY a sync with nothing to write moves the snapshot where a row was replaced. Beside a track that does not read, that snapshot takes in a place a person gave the track on Tidal, never put into rekordbox, and nothing says so once it reads. With the gone row read as its track, a second replacement was such a sync, and Tidal's order was lost for good. So `plan_pair` reads the gone row as no track there while any track does not read, as `main` did.

**Measured cost.** Driven on fakes through `sync pair`, the same on `main`: outside GIG READY, synced as 1, 2, 3; 9, of 3's recording, put in for 3 with 3 left in the collection, and synced; 1 stops reading and 8, of 3 too, put in for 9 between 1 and 2. The next sync put rekordbox to 1, 2, 8. No track is lost. `test_put_in_there_beside_a_track_that_does_not_read_it_goes_back_as_it_did` pins it. The first replacement of a row beside such a move on Tidal already loses Tidal's order on `main`: synced as 1, 4, 2, 3 beside 1, 2, 3, 4, 9 put in for 4 where 4 stood, with 2 unread and moved behind 3 on Tidal, ends 1, 9, 2, 3 beside 1, 3, 2, 4 for good.

**Closes when:** a snapshot outside GIG READY says that a track that does not read stands elsewhere on Tidal than in rekordbox, and the sync that reads it takes Tidal's place for it. Ledger only, by METHOD's rule of 2026-12-27 on song order findings, since it needs a track Tidal lists with no title.

---

## R-3323. A release the service replaces in one genre band while another band still lists the old one is carried as a move

**Found:** at the review of #2027, U1242, 2026-12-29.

**The mechanism.** `mirror_swaps.find` tells no swap while the old release is still listed on any mirrored playlist, since the service replaces a release everywhere. A track that sits in two bands of the genre tree, its old release gone from one and still on the other, is then a removal from the first alone, which the edit rule reads as a move to the band it is left in. `mirror_edits.REMOVALS` holds no move, so nobody is asked who took it off, and the new release is read as an addition of its own.

**Measured cost.** Driven on the fixtures at the review: a track in Deep House Low and Med, replaced on Low alone, was planned out of Low and left in Med, and its new release was queued for download. Nothing is known to make the state: the service has not been seen to replace a release on one playlist and not on another. A listing served from before the change is held by its own rule.

**Closes when:** a move that only takes a track off is asked about as a removal is, or a swap on the account is seen to do this and is told. Ledger only.

---

## R-3324. A track the mirror added and had not read back when the service replaced its release is read as a person's addition

**Found:** at the build of #2027, U1242, 2026-12-29.

**The mechanism.** A swap is told from a playlist's snapshot, and an add the provider has not confirmed waits beside it, under `unconfirmed` (R-2986), not in it. When the service replaces such a release before the next run reads it, no snapshot holds the old one, so `mirror_swaps.find` has nothing gone to tie the new one to. The new release is read as a track a person added that no row is.

**Measured cost.** Read off the code, not driven. One track downloaded a second time, seen at the landing as a duplicate. It needs a call that failed and a release replaced between the same two runs.

**Closes when:** `find` also reads an unconfirmed add its playlist lacks as gone, or the case is seen. Ledger only.

---

## R-3325. With no vocal calibration on the machine, a band set by hand also takes the track out of its folder's with vox playlist

**Found:** at the review of #2029, U1244, 2026-12-29.

**The mechanism.** `mirror_edits._refile` derives where a track belongs with
the vocal threshold it is given. With no calibration file that is None, the
derivation places nothing in `with vox`, and the playlist the track is held in
reads as one routing does not file it into, so it is left. Beside a threshold
the same track keeps it. The function was there before this unit, and the
phone's band answers write by it too.

**Measured cost.** Driven on a fixture library by the reviewer: a track in Deep
House / High and `with vox`, no calibration file, set to Low by `tag energy`,
left both. The gate lists the playlist among those it leaves and a restore puts
it back, but a phone's answer applied at a sync has nobody reading it, and
`converge` then reports the tree matching with vocals not compared. The
membership was placed by the fixture; its likely source is a drag by hand or a
calibration file lost with a machine.

**Closes when:** `_refile` leaves a held vocal place alone where the threshold
is None, as `untagged` does for a library with no vox tag, with a test through
`tag energy` and one through a phone's answer.

R-2854 names the same function for another reason, the tools folder it does not read.
**Closed 2026-12-30, #2073.** With no calibration a band move keeps each held `with vox` of a folder the track's genre files it in, and joins none (`_vocal_held` in `src/cratekit/organize/mirror_edits.py`, `docs/restart/r3325.md`). `tests/test_tag_energy.py`, `tests/test_swipe_apply_energy.py` and `tests/test_organize_mirror_edits_vox.py` drive it through the verb, a phone's answer and the account.

---

## R-3326. A restore of a swipe apply session puts back the memberships and the Peak mark of a phone's band answer, and not the energy level or its hand mark

**Found:** at the build of #2029, U1244, 2026-12-29.

**The mechanism.** `mirror_edits.write` keeps each file's Peak mark in the
session record for every change that sets or clears it. The energy level and
its hand mark are kept only where the caller hands them in as `kept`, which
`tag energy` does (U1244) and `swipe/energies.py` does not.

**Measured cost.** Read from the code and not driven through a restore. After
one, a file keeps the level and mark the phone's answer gave it while its row
sits in the band it left, and the next `route resort` adds the row to the hand
band's playlist too. `docs/GUIDE.md` names the tags a restore puts back, and
does not claim this one.

**Closes when:** `apply_energies` hands the same `kept` list in, with a restore
test. Ledger only: nothing is lost, and the restore says what it covers.

---

## R-3327. A phone's energy answer still waiting to apply replaces a band set later at the Mac with tag energy

**Found:** at the build of #2029, U1244, 2026-12-29.

**The mechanism.** `swipe/energies.py` plans every recorded answer it has not
applied against the file's level as it stands, and asks nothing of the day on
the file's hand mark. A phone answer given before the `tag energy` run and
applied after it is planned as a fresh move.

**Measured cost.** Driven on a fixture library: a track answered Low on the
phone, then given a level in High with today's hand mark, was filed back into
Low by the next `swipe apply`, level and mark with it. Both values were set by
a person, so no automatic pass overrode one, and running `tag energy` again
puts the later choice back.

**Closes when:** an answer older than the file's hand mark is reported as
passed over and not applied. The mark holds a day and not a time, so two on
one day need a rule of their own. Ledger only: it takes both routes for one
track between two syncs.

---

## R-3328. tag energy over two rows that name one Peak marked file writes the file for the first and then says the second's kept its level and marks

**Found:** at the review of #2029, U1244, 2026-12-29.

**The mechanism.** Both rows are planned with the Peak mark the file carried.
The first write takes it off, so `mirror_edits._write_tags` finds the mark moved
at the second and does not write it, and the run refuses `tag-energy-unwritten`
in words that say the file kept its level and marks. A file with no Peak mark is
written for both.

**Measured cost.** Driven by the reviewer on a fixture given two rows on one
path: one untrue sentence, and a second run, which finished the job. No verb is
known to make two rows on one file.

**Closes when:** a file named by two rows of one plan is written once and both
rows move, or the refusal says what the file reads. Ledger only.

R-2413 names the same writer for another reason, guards no test kills.

---

## R-3329. Sift says now on the answer the file's level gives, so a track moved by hand in rekordbox reads now on the wrong band, and one moved on the account is spoken as not checked by you

**Found:** at the review of #2032, U1247, 2026-12-29.

**The mechanism.** The deal sends `vocals` and `energy_band` from the levels in the track's file. Neither reads the playlist that holds the track or its My Tag, and the deal says nothing of a band a person set anywhere but on a phone. The phone draws both as the current answer.

**Measured cost.** On a disposable library a track moved from Low to High with a stand in for a move made in rekordbox was dealt `energy_band: low` with no hand answer, which the page marks "now" on Low while the track sits in High. A `vox` tag taken off by hand has the same shape and was not driven. rekordbox itself was not driven, since a cloud session never runs it. A track moved from Low to High by the account mirror was dealt `energy_band: high` with no hand answer, so the word is true but a screen reader hears "High, current, not checked by you", when a person did set it. The person may answer again, which does no harm. A band set at the Mac by `crate tag energy` (U1244) has that shape too, read from the source and not driven: the file carries the hand mark, `deal_cli.hand_energy` reads only the phone's answers and the Peak mark, so the band reads "now" and not "by hand". Before U1247 the word was "model", which named the file's level.

**Closes when:** the deal carries the answer the track is really filed under, and whether a person set it, and the phone draws those, an old pack still drawing. It earns an issue as the product saying something false.

**Closed 2026-12-30** by #2075: the deal reads the band playlist that holds the track and its `vox` My Tag, and names an answer a person set where the track is still filed under it. A band moved on the account carries no mark, so it reads "now" and is no longer spoken as not checked (R-3365).

---

## R-3330. A backup can start between two write sessions of one apply made at the Mac

**Found:** at the review of #2022, U1237, 2026-12-29.

**The mechanism.** `crate swipe apply` answered in a terminal, or in the menu bar app's gate window, opens several guarded sessions, one after another, and the lock that keeps a backup off is held by each session and not by the whole run. A database portion waiting for the lock asks once a second and can take it in the gap. The next session then refuses `database-backup-running`. An answer that comes through the phone's service is held from the answer to the end (`cli/swipe_serve.dispatch`).

**Measured cost.** Driven by the review with the timing forced; the natural odds are not measured. Let in after the first session, the run ended partly applied and the next apply finishes the rest. Let in after the third, it ended applied and the genre Favorites were not refreshed, which `crate favorites refresh` does.

**Why not here.** The one place every such run passes, `run decide --continue`, also carries a restore, which nothing may refuse, so the lock is held by the verbs that need it and not there.

**Closes when:** a run that writes in several sessions holds the lock from its first to its last. Ledger only.

---

## R-3331. A backup asked for during a write that lasts over two minutes is refused, not kept for later

**Found:** at the build of #2022, U1237, 2026-12-29.

**The mechanism.** A database portion waits `WAIT_SECONDS`, 120, for a guarded write to end (`modules/tools/backup_alone.py`), then refuses `session-lock-held`. A landing a phone approves holds backups off from the answer to the end of the landing, so a large one can outlast the wait. The backup is not queued again by itself.

**Measured cost.** The last backup's age stands until the next backup: when rekordbox next quits, on the app's schedule, or by hand. Nothing half copied is sent.

**Closes when:** the menu bar app runs a refused backup again once the write ends. Ledger only.

**Closed 2026-12-29, #2028.** A backup the app asked for and saw refused stays owed and is tried again after 5, 15, then every 60 minutes until one lands (`BackupWatch`, `docs/restart/u1243.md`); this reason is not among the ones it holds.

---

## R-3332. An apply the menu bar app starts is not tried again when a backup refuses it

**Found:** at the build of #2022, U1237, 2026-12-29.

**The mechanism.** `crate swipe serve --apply-waiting`, which the menu bar app runs when rekordbox quits, is one run and ends. Refused `database-backup-running`, it is kept as waiting, and only the running service asks for another a minute later (`auto_apply.Runner._again`). The app starts this apply before the backup it takes when rekordbox quits, so the two meet only when a backup was already under way.

**Measured cost.** The answers wait for the next phone's sync, a person's Approve or the next time rekordbox quits. None is lost. Not seen; read from the code.

**Closes when:** the app runs the apply again once a backup it knows of ends. Ledger only.

---

## R-3333. A restore with no stamp does not say how many newer unfinished folders it stepped over

**Found:** at the second review round of #2028, U1243, 2026-12-29.

**The mechanism.** The default walk steps over folders that carry no marker, up
to 47 of them since U1243 where it was 7, and `ResolvedSnapshot` carries only the
stamp it chose. The plan and the gate name that stamp and say nothing of the
newer folders above it.

**Measured cost.** Driven over real folders: with 47 unmarked ones above it, the
good snapshot is returned as a plain stamp. The stamp is a date, so a person
reading the gate can see its age.

**Closes when:** the restore's plan says how many newer folders carry no marker.
Ledger only.

---

## R-3334. The app lets the database's backup age pass five days while the database has not changed

**Found:** at the plan of #2028, U1243, 2026-12-29.

**The mechanism.** A launch now owes a database backup only when the database
changed since its last good one, and nothing else asks between two quits of
rekordbox. With rekordbox unopened for five days the age passes the limit
`session_ack.SESSION_MAX_BACKUP_AGE` sets, though that backup still holds the
database as it is. Before U1243 a relaunch of the app happened to renew it.

**Measured cost.** Read, not driven. The glance reads `backup-due` and a live
write is refused until Back up now is clicked, which finds the database
unchanged, uploads nothing and renews the age.

**Closes when:** the app asks for the database once its age nears the limit, or
the age rule counts an unchanged database as backed up. Ledger only: one click
settles it.

---

## R-3335. A twin given by hand one of the two names of a rename whose sync was killed inside its write reads as named by Cratekit

**Found:** at round two of the review of U1238, #2023, 2026-12-29.

**The mechanism.** `pair_rename.noted` keeps the name it is about to give on the pair (`Pair.naming`) and clears it when the write ends, by an error or Ctrl-C too. A process killed inside the write leaves the note, and the next plan settles it by the name the twin carries: the new one means the rename landed, the old one that it did not. Killed before the commit with the person then typing the new name, or after it with the person putting the old one back, the twin reads as Cratekit's, since nothing kept tells the two apart.

**Measured cost.** Driven on fakes by a child killed at the commit. The person's name is followed by a later rename on Tidal, which the gate lists before anything is written. Any third name stands. No track is touched.

**Closes when:** the write's own session record says whether the rename landed, and the next plan reads that rather than the name. Ledger only: a kill inside one write and then exactly one of two names (METHOD's board bar).

---

## R-3336. After a restore, a playlist copy renamed since that backup is said to have a person's name and never follows its Tidal playlist's name again

**Found:** by the reviewer of #2068, on U1238, #2023, 2026-12-29.

**The mechanism.** `crate restore run`, or an older database copied back by hand, gives a custom playlist twin the name it had then, while its pair still records the account's newer name. `pair_rename.decide` reads any name but the recorded one as a person's, so it keeps the old one as `Pair.own_name`. It does not look at `Pair.forgotten`, which says at that very plan that the database was replaced.

**Measured cost.** Driven on fakes: a twin renamed by a sync, its old name put back and `PairStore.forget_rekordbox` run, as a restore does. The next `sync pair` says on the pair's line at its gate that the twin keeps its own name, though Cratekit gave it, and after a second rename on Tidal the twin still has the old one. No track, order or pair is touched. The way back is to give the twin its Tidal name in rekordbox, after which it follows again.

**Closes when:** a twin whose pair says `forgotten` and holds no `own_name` follows its account playlist's name at the next sync, on the gate and rehearsed like any rename, driven after `crate restore run` and after a copy put back by hand. A name a person gave still stands: one kept as `own_name` before the restore, and one typed between the restore and that sync, which the pair can tell only if it also keeps the names Cratekit gave the twin before. An issue: the product says something false, that a person gave the name (METHOD's board bar, b).

**Closed 2026-12-30, #2084.** Each rename keeps the twin's row under the name it had and the one it was given, with the number and the time stamped on it (`Pair.given`), and a twin whose row is again one of those follows (`pair_rename.decide`, `docs/restart/r3336.md`). `Pair.forgotten` is not read, since the first sync clears it.

---

## R-3337. A custom playlist twin whose Tidal playlist was renamed before a sync that ran without U1238 keeps its old name until it is given the new one by hand

**Found:** building U1238, #2023, 2026-12-29.

**The mechanism.** A pair keeps the account's name as its last sync read it, and every sync before U1238 replaced it without renaming the twin. Such a twin carries neither the recorded name nor the account's, which is exactly how a twin a person renamed looks, and no record says which it was. The rule is that a person's name stands and nothing is renamed where it is not known who did it, so the twin keeps its name and `sync-pair-name-kept` says so once. An older database put back over a renamed twin reads the same, which is a residual of its own, filed beside this one.

**Measured cost.** Driven on fakes in `tests/test_sync_pair_rename.py`: one warning and one name to give by hand in rekordbox for each such twin, and it follows the account from then on. No track, order or pair is touched.

**Closes when:** each such twin the first sync names has been given its name. Ledger only: a name, said once, with the way out in the warning.

---

## R-3338. The rotation, landing and split gates say INBOX reads "then Archive" when INBOX holds no Archive folder

**Found:** at the review of #2034, U1248, 2026-12-29.

**The mechanism.** `inbox_order.order_said`, for a landing's and a split's
gate, and `rotate_cli._order_said` take the folder's name from the taxonomy's
`[intake_old]`, never from what INBOX holds, so a library whose Archive is not
made yet is told of one in the order line.

**Measured cost.** Driven on the three verbs over an INBOX with no Archive
folder: a folder is named that is not there. The order written is right, and
the rotation's own screen says beside it that Archive is absent and not needed.
No decision rests on the words.

**Closes when:** the line names Archive only when INBOX holds it or the run
makes it. Ledger only.

---

## R-3339. A landing holding a file already landed at its own target cannot be rehearsed, so it is refused whenever a rehearsal is required

**Found:** at the build of #2034, U1248, 2026-12-29.

**The mechanism.** A staged file whose target under the batch folder is
occupied and whose row is in the collection plans as `already present` live. On
the rehearsal's copy, whose music folder is the scratch area's own, the same
file plans as an add, so the two plans differ in what is written and the
rehearsal is refused `decision-stale` with nothing kept. The live apply is then
refused `rehearsal-required`. Before U1248 it needed INBOX to hold a playlist
or folder besides `Analyze`; since U1248 `Analyze` alone is enough, because a
new playlist moves it down.

**Measured cost.** Driven on the code before U1248 with an Archive folder in
INBOX: `intake land --name BATCH --label NAME`, the same `--name` as the
landing before it, over one file that landing landed and one new file, its
rehearsal refused in 21 lines. Under the default batch name the same files
rehearse and land. Nothing is written or lost, and the new file lands once the
other leaves staging. Three label landing tests land such a file and leave
INBOX's order out for it, by the `inbox_order_left_alone` fixture. No producer was driven that stages a file
again under the batch folder it already landed in, so how often it is reached
is unmeasured.

**Closes when:** a rehearsal plans a file already landed at its target as the
live plan does. Ledger only.

---

## R-3340. A split's gate can miscount the INBOX rows that move when INBOX's places have gaps and hold a folder of a person's own

**Found:** at the review of #2034, U1248, 2026-12-29.

**The mechanism.** `split._inbox_moves` seats each playlist to be made after
the highest place in INBOX, and the binding seats it at the count of rows plus
one. With gaps the second can fall before a held folder, whose slot among the
rest is then another, so the rows named and the rows moved differ by one.

**Measured cost.** 40 random INBOXes with gaps set by raw SQL: 5 plans differed
from the write, at least one moving a row the gate had not named. The final
order was right in every one. 30 more with gaps left by Cratekit's own
`remove_playlist_node` gave none, so no producer is known.

**Closes when:** the plan seats a new playlist where the binding does, or the
binding's place is not read by the order. Ledger only.

---

## R-3341. A landing whose every track was for a paired playlist in a working folder leaves nothing to show it stood

**Found:** at both rounds of the review of #2024, U1239, 2026-12-29.

**The mechanism.** `delete review` offers a removed landed track while rekordbox holds another track of the landing, or every playlist the landing made. A landing for a playlist already paired in a working folder makes no playlist, so once its every track is out of the collection it reads as one with no playlist of its own, the class U1121 made and `docs/GUIDE.md` lists. Before U1239 its INBOX playlist was the proof.

A smaller neighbour: a landing that makes a copy and no INBOX playlist is proved by that copy alone, ahead of a hearts' month or a label year it also made. Delete the copy in rekordbox and take every track of the landing out, and it reads as rolled back though the month still stands.

**Measured cost.** Driven at the review with one track: its file is kept on the volume, never offered, and the gate counts the landing without naming the file. Most likely for a set that gains a single track, which is then disliked and removed by hand.

**Closes when:** something else a landing writes, which no database from before it can hold, proves it stood. Ledger only.

---

## R-3342. crate inbox split and crate inbox refill do not ask whether an account playlist lives in a working folder

**Found:** at the build and the review of #2024, U1239, 2026-12-29.

**The mechanism.** A landing asks the pair where an account playlist's rekordbox side sits, and one in a working folder gets no INBOX playlist. `crate inbox split BATCH --jobs JOB` asks no pair, so the playlists it makes of an old batch include one for such a playlist (R-3298 is the same verb not asking which INBOX playlist there is already). `crate inbox refill --pass` finds no INBOX playlist on the landing's record, falls back to the account's name, and offers to fill a playlist of exactly that name a person made in INBOX by hand, as R-3301 says of a deleted one. A landing through the xml bridge asks no pair either.

**Measured cost.** The refill was driven at the review: it offered two adds, shown at its gate. The split was read, not driven: one extra INBOX playlist, which the next landing never joins and the rotation ages out.

**Closes when:** both verbs read where the playlist lives as a landing does. Ledger only.

---

## R-3343. The left out warning speaks of an INBOX playlist for one that has none, and names a track an earlier part of the pass landed

**Found:** at the review of #2024, U1239, 2026-12-29.

**The mechanism.** A landing names each listed track it did not place as "not in their INBOX playlist". For an account playlist that lives in a working folder, or one whose INBOX playlist a person deleted (U1217), there is no such playlist. And where one pass lands in two parts, the second part's warning also names the tracks the first part landed, "neither owned nor landed by this landing": joining the INBOX playlist used to find them, and with none to join, R-974's reading shows.

**Measured cost.** Driven at the review: a confusing sentence and a count too high by the tracks landed before. Nothing is lost, and the next `sync pair` added every track.

**Closes when:** the warning reads the rows earlier landings recorded for the playlist, and says which playlist the track is missing from. Ledger only.

---

## R-3344. A playlist the rotation removed, put back by a restore and then deleted by the person, is made again by the next landing

**Found:** at the review of #2014, U1232, 2026-12-29.

**The mechanism.** The rotation's session record names each playlist it removed,
and `inbox_join.removals` reads it as Cratekit's own removal for good. A restore
of an older library puts the playlist back and leaves that record standing, so
when the person deletes it afterwards the deletion still reads as Cratekit's.
A merge's record has read so since U1217.

**Measured cost.** Driven with the restore imitated by SQL and its session
record, not through the verb: the next landing that brings the account playlist
a track makes one INBOX playlist the person had deleted. Nothing is lost.

**Closes when:** a removal older than a later recovery is read as Cratekit's
only while the row has not been marked removed since. Ledger only.

R-3302 is about the same reader, `inbox_join.removals`, and a different case: a record it cannot read.

---

## R-3345. A rotation killed between naming its removals and its commit leaves a record naming a playlist that is still there

**Found:** at the second review of #2014, U1232, 2026-12-29.

**The mechanism.** `apply_rotation` writes the names of what it removes to the
session record just before the commit, so a kill just after the commit never
leaves a removal that reads as a person's. A kill between the two leaves the
names with nothing removed. An ordinary refusal takes them back.

**Measured cost.** Driven with a real kill: the playlist stays, and the next
rotation plans it again. If the person deletes it by hand first, the next landing
that brings its account playlist a track makes it again. Nothing is lost.

**Closes when:** the next run settles such a record against the library.
Ledger only.

---

## R-3346. A pairs record a library kept on the replacement drive left there is read by the next sync as the recovered library's

**Found:** at the second review of #2067, R-3307, 2026-12-29.

**The mechanism.** A record names the volume it was written on. One left by a library that was kept on the replacement drive names that drive, and so does the configuration once `crate setup` records it, so `sync pair` accepts it. `restore bare-metal` lays the mirror's record over it where the mirror holds one. Where it holds none, the recovery leaves it alone, since it touches only what it laid down, and says to move it out before a sync.

**Measured cost.** Driven in the review with the volume set by the probe to the drive's own: with no count kept the sync took one track off the account, named at its account gate, and with a count it took nothing. The warning said the sync would refuse it, which was corrected; the sync's reading was not changed.

**Closes when:** a recovery refuses a drive that holds another library's state, or a record is told from this library's by more than its volume. Ledger only: it needs a mirror with no pairs, a drive that held a library with pairs from before U1220, and the warning and the gate passed over.

---

## R-3347. A recovery that fails to record the new drive after letting go of the pairs says nothing of them

**Found:** at the review of #2067, R-3307, 2026-12-29.

**The mechanism.** `restore bare-metal` lets go of the pairs inside its session and records the replacement drive's volume as the session closes. A write that fails there, as on a full disk, leaves the database down and the pairs let go of, and the bare `OSError` names neither.

**Measured cost.** Driven in the review with the failure patched in, no producer driven. Nothing leaves the account. A person reads a failure with no word of the pairs, and a rerun, once the database is removed as the refusal of a rerun asks, does the whole again.

**Closes when:** the failure of that last write is said as the recovery's own refusal, with what had landed. Ledger only.

---

## R-3348. After a recovery that put no database down the playlist pairs still name the lost drive, and sync pair refuses them

**Found:** at the review of #2067, R-3307, 2026-12-29.

**The mechanism.** Where rekordbox's database was never on the lost volume, `restore bare-metal` recovers the mirror alone and lets go of nothing, since no older database arrived. The pairs record it laid down names the lost drive's volume, and once `crate setup` records the new one a sync refuses the record as another library's, `sync-pair-store-unusable`. R-3307 has the record name the new drive only where a database landed.

**Measured cost.** Driven in the review: the report says nothing of it, and after setup the sync refuses with "recorded against library". Nothing leaves the account: the pairs sync again once `library_id` in the record is the new drive's identity, which the refusal does not say in words.

**Closes when:** a recovery has the record name the new drive in this layout too, keeping what each pair remembers. Ledger only: the live proof of the recovery was dropped, and this layout's database is alive. R-522 and R-2174 read `library_id` too, of a job and of an account binding, and are other defects.

---

## R-3349. A track whose landed file was moved after a restore undid its landing is queued for download beside it

**Found:** at the build of R-3304, #2066, 2026-12-29.

**The mechanism.** `sync pair` finds the file of a landing a restore undid where the landing's own record says it put it (`intake.undone`), and reads the track's ISRC in that file. Moved or renamed since by hand, no record says where it is, and rekordbox's row of a landed file carries no ISRC, so nothing ties the file to the account's track.

**Measured cost.** Read in the code and driven for the restore, which counts such a file, and says the same command lands it where it is now and that a sync may download its track again. In the sync, a track a pair's job had queued still waits, as before this unit. One no sync had queued is queued for download, also as before, a second copy of a file that is in the library under another name, and landing the moved file with `crate intake file` does not stop it, since no job names the track. The deletion pass's matching rules still read such a pair as twins.

**Closes when:** `crate intake file` records the ISRC its file carries, and a sync reads a row landed by it as the track, driven with the file moved between the restore and the command.

---

## R-3350. A landing of many tracks that a restore undid is landed again one command and one gate at a time

**Found:** at the build of R-3304, #2066, 2026-12-29.

**The mechanism.** The restore and the sync name each track with `crate intake file FILE`, the one verb that adds the row of a file already in the library. It takes one file and answers one gate, and `crate intake land` refuses a folder the library owns.

**Measured cost.** Driven with one and two tracks. A restore that undid a landing of 50 names 50 commands, each with its own backup check, write and gate. Backups are kept at most five days old, so a restore to the newest undoes few landings.

**Closes when:** one verb lands every file such a restore named, in one plan behind one gate, and the two messages name it.

---

## R-3351. Five writers make a playlist and record no identifier of it, so the sitting's list reads `no record` for it

**Found:** at the build of #2026, U1241, 2026-12-29.

**The mechanism.** `scripts/sitting_playlists.py` says a run made a playlist
when its session record names it. A landing's record names its INBOX, twin,
label, set and month playlists, but not the Analyze playlist it makes when
INBOX has none. `playlist add` with a new name, `sync pair` making a rekordbox
or an account side (its pair in the pairs store says one side was made, not
which), `sync twins` and the account mirror's genre playlists record counts under
a source, and no identifier.

**Measured cost.** Driven for Analyze, over a landing on a disposable library:
it is listed in the first group, `no record`, with the landing shown as going
when it was made. Its review drove the account side of a pair, the same. The other
three were read in the source, not driven. A person
closing a sitting reads one line more and the run beside it. Nothing is said to
be a test's, and nothing is missed.

**Closes when:** each of the five records the identifier of the playlist it
made. Ledger only: the list names the run that was going, and claims no maker.

---

## R-3352. A track put back on Tidal whose row a sync that skipped rekordbox found there again, taken out of rekordbox since, comes back where the last whole sync dated it

**Found:** building R-3281, #2057, 2026-12-29.

**The mechanism.** The next plan reads the track as put back on Tidal by its date, later than the snapshot's, and weighs that against
when the row left rekordbox. It reads that moment off the memberships the snapshot held alone (`plan_pair`), so off the first
removal, the sync's own, and never off the later one a person made of the row that came in since. What R-3281 keeps of a row a sync
took out is let go once a sync finds the row there again by a person's hand.

**Measured cost.** Driven on fakes through `sync pair`, the same before R-3281: a pair synced as 1, 2, 3, 4 with its dates, `t3` taken
off Tidal, a sync with Tidal skipped, `t3` put back on Tidal and its row, or another row of its recording, put back in rekordbox
by hand, a sync with rekordbox skipped, then that row taken out by hand: the next sync puts row 3 in rekordbox again. Taken
out once more after that, it stays off both sides. Where the snapshot held no date it goes at once.

**The same the other way about.** Row 3 taken out of rekordbox by hand before `t3` was taken off Tidal, a sync with Tidal skipped, `t3` put back, a second such
sync that put row 3 in, then `t3` taken off Tidal: the next sync puts it on Tidal again, since no sync had taken that row out and nothing says that one put
it in. The same before R-3281, and only where the snapshot held a date.

**With two rows of one recording.** 3 and 9 both in the playlist, `t3` taken off Tidal, a sync with Tidal skipped that took 3 out and left 9,
`t3` put back, another sync, then 9 taken out by hand: the track stays on both sides. With no sync between the last two it goes.

**Closes when:** the removal is read off every membership of that track the playlist has had since the snapshot. Ledger only, as R-3066 is: nothing is
lost, and a second removal holds.

---

## R-3353. A track taken off Tidal twice, a sync that skipped Tidal having taken its row out each time, comes back where Tidal then serves the list from between

**Found:** at the second review of R-3281, #2057, 2026-12-29.

**The mechanism.** A row a sync took out of rekordbox is kept with when that sync first asked for Tidal's list, and once a sync put it in
again and another took it out the first moment stands (`pairs.PairStore.took_out`), since the later list may itself be an old one and a
track a person put back would then be lost. So a list from between the two, with the date the track had there, reads as a put back.

**Measured cost.** Driven on fakes through `sync pair` with the old list put there by hand: `t3` off Tidal, a sync with Tidal skipped, `t3` back, a second
such sync, `t3` off again, a third, then Tidal's list from after the second. The next sync keeps the track and puts row 3 in rekordbox again.
Before R-3281 it was so where the last whole sync had dated `t3`; with no date held the track stayed off. Taken off once more, it stays off.

**Closes when:** the list a sync that skipped Tidal read is known for a current one. Ledger only: it takes three skipped syncs and an old list, and nothing
is lost.

---

## R-3354. Another row of the same recording a person puts in rekordbox after its track was taken off Tidal is taken out, where the same row put in again is kept

**Found:** at the review of R-3281, #2057, 2026-12-29.

**The mechanism.** A row a person puts in again is read as theirs by its new membership, and only of a row the snapshot held
(`plan_pair`, `readded`). Another row of that recording is matched to the track, which the snapshot held on both sides, so the track off Tidal
reads as the person's removal and that row's addition is not weighed against it.

**Measured cost.** Driven on fakes through `sync pair`, the same before R-3281, with no side skipped and nothing stopped: a pair synced
as 1, 2, 3, 4; `t3` taken off Tidal by a person, row 3 taken out of rekordbox, then 9, of the same recording, put in by hand last. The next
sync takes 9 out, and neither playlist has the track. With row 3 itself put in again the track goes on Tidal and stays. The gate
shows the removal, and the file is left alone. The same where a sync that stopped had put 4 in for 9 and the person puts 9 back, or adds 4 a second time.

**Closes when:** a row put in after the track was taken off Tidal is kept whichever row of the recording it is, driven through `sync pair`, and
one there before that still goes. An issue: a track a person put in leaves both playlists.

**Closed 2026-12-30, #2089.** A row is read as a person's addition by its track, where none of the track's memberships is the last whole sync's or a sync's own (`pair_plan._another_put_in`, `docs/restart/r3354.md`), so another row of the recording stays as the same row put in again does. One any sync has seen beside its track, by the pair's record, still goes with it. A second copy beside the first, and what a skipped, a stopped or a short sync hides, are filed apart.

---

## R-3355. A track the last whole sync put on Tidal itself, taken off both sides by a person and then put back on Tidal, is taken off there again

**Found:** at the review of R-3281, #2057, 2026-12-29.

**The mechanism.** A track is read as put back on Tidal where Tidal dates it later than the snapshot did (`plan_pair`, R-990). The
snapshot holds no date of one that sync added itself, since it was dated only by that add, and the next whole sync is what dates it. So
between the two, a later date says nothing, and the row's removal in rekordbox alone is read.

**Measured cost.** Driven on fakes through `sync pair`, the same before R-3281, with no side skipped and nothing stopped: 3 and 4 put
in rekordbox by hand and synced, `t3` then taken off Tidal and out of rekordbox by hand, and put back on Tidal later: the next
sync takes it off Tidal, and neither playlist has it. The gate shows the removal, and added once more after that it stays. Where one
more sync came first the snapshot has the date and the track is kept. `docs/GUIDE.md` says a track with no date by the last whole sync is taken
off again, of an add by a sync that stopped or skipped rekordbox (R-3046, R-3059).

**The same with no date on either side.** With no date in the snapshot, a row deleted from rekordbox with nothing left to say when, `t3` taken off by
a sync that skipped rekordbox and then put back on Tidal: the next sync takes it off Tidal again. The same before R-3281.

**Closes when:** a track the last whole sync added itself is dated in its snapshot, by Tidal's own answer to the add
(`tidal_account.answered`) or by when the sync asked, and one put back later than that stays, driven through `sync pair`. An
issue: a track a person put back leaves both playlists.

**Closed 2026-12-30, #2090.** The snapshot keeps when Tidal's answer dated each track the sync added, beside when this machine asked, and one Tidal dates later stays (`pairs.Pair.own_dated`, `pair_plan._put_back_since`, `docs/restart/r3355.md`). `tests/test_sync_pair_own_add_put_back.py` drives it. An add the answer gave no date is as it was, filed apart.

---

## R-3356. A track put back on Tidal after a sync that skipped Tidal took out the row put in for another comes back as the row it was put in for

**Found:** at the review of R-3281, #2057, 2026-12-29.

**The mechanism.** The sync puts back the row the track's link names. Where another row of its recording had been put in for that one and
synced, the link still names the first while it stands in the collection, and nothing kept of the row the sync took out (`pairs.Pair.rows_out`) is
read for which row to put in.

**Measured cost.** Driven on fakes through `sync pair`: a pair synced as 1, 2, 3, 4; 9, of 4's recording, put in for 4 with 4 left in
the collection, and synced; `t4` taken off Tidal, a sync with Tidal skipped, `t4` put back on Tidal. The next sync puts in 4 and not 9. The
track stays on both sides. Before R-3281 it was so where the last whole sync had dated `t4`; with no date the track was lost.

**Closes when:** the row put in again is the one the sync took out, driven through `sync pair`. Ledger only: it takes a skipped
sync, no track is lost, and the row can be put in again by hand.

---

## R-3357. A whole mirror run planned again in place with --folder keeps the command of the whole one.

**Found:** at the review of #2031, U1246, 2026-12-29.

**The mechanism.** A run keeps the command line it began with. One begun as `organize --only mirror`, stopped at its gate and planned again as `--run RUN_ID organize --only mirror --folder NAME`, freezes the narrower plan, and every command printed for it is still the one that names no folder.

**Measured cost.** Driven at the review: `crate run decide --continue` refuses, since the plan covers other folders than the command names, and nothing is written. The command with `--folder` typed again applies it.

**Closes when:** a run planned again in place keeps the command that planned it. Ledger only: it fails safe, and its refusal names the folders to give.

---

## R-3358. A named folder that took the old name of one left out has its first answer refused as stale.

**Found:** at the review of #2031, U1246, 2026-12-29.

**The mechanism.** The gate records the named folder's rename, `account_mirror._read`, before it asks. When a folder left out was renamed too, onto the name the first one had, its tie reads differently once that is recorded, and the plan the answer rebuilds has another digest.

**Measured cost.** Driven at the review: the answer is refused `decision-stale` though nothing moved, and nothing is written. The next plan and its answer go through.

**Closes when:** the answer's tie is read from the plan's own frozen one, or the rename is recorded by the apply. Ledger only: one refused answer, on two renames at once.

---

## R-3359. A named mirror run does not count a folder the library refuses as one it left out.

**Found:** at both reviews of #2031, U1246, 2026-12-29.

**The mechanism.** `mirror_scope.narrowed` keeps the folders left out that could be read. One the library refuses, such as two folders of one name, is in neither list, so with every other genre folder named nothing is held for it, nothing is remembered, and a track moved into it is not said to have moved.

**Measured cost.** Driven at the reviews: the track is taken off its old playlist, as a mirror naming no folder does, and the step does not say where it went; and an edit on the refused folder is decided by the next full run by its dates. A run naming no folder writes past a refused folder the same way.

**Closes when:** a refused folder is counted as one not read, by a run over named folders and by a whole one. Ledger only.

---

## R-3360. A release the service replaced stays beside the new one after a named mirror run put it on another playlist.

**Found:** at the second and third reviews of #2031, U1246, 2026-12-29.

**The mechanism.** `mirror_swaps.find` tells no swap while the old release is still listed on any mirrored playlist (U1242). When the service replaced a release, the library then moved its row to a folder a run names, and the account still takes the old release, that run puts the old one on, since the playlists listing the new one are left out and not read. The next full run finds the old release listed and follows no swap.

**Measured cost.** Driven at the reviews: the new release stays where the service put it and the old one on the named playlist, each named and held on every full run. The library's place and genre do not change, and nothing is downloaded, though one line on the account fact can say the new one is queued. Taking the new release off the playlist the track left, then putting it in place of the old one, settles it whole; the old one taken off first reads as the track put back, and rekordbox follows, as it does with no folder named when the service replaces a release on some playlists only (R-3323). Remembering what a named run put on was tried and taken out: it followed a release a person swapped by hand, and lost an edit made after an unanswered gate. Keeping the old name in the snapshot on a run over every folder too was tried and taken out: it undid a person's later move on the account each time.

**Closes when:** a named run can tell that the release was replaced before it puts it on, or the full run can tell its own listing apart by playlist. Ledger only: it is named, and has a way out the guide gives.

---

## R-3361. A database copy put back by hand is not told where every number it shares with the last sync is on no row

**Found:** at the build of #2068, R-3308, 2026-12-29.

**The mechanism.** A copy that has counted past the last sync is told by a row stamped with a number that sync had read past. Where the copy holds no such row there is nothing to read. In the fuzz the last sync had counted one change past the copy, and the one row the copy gave that number to had changed again since. Numbers the copy spent on taking rows out are on no row either, and one that went to a change of more than 64 rows at the last sync names none, so any row may hold it.

**Measured cost.** Driven on fixtures: 3 of 180 random histories with an older copy put back and counted past, each with one number between the two. The cost is R-3308's: the track added since the copy is planned off the Tidal playlist, shown at `sync.pair.account` first. `docs/GUIDE.md` says when a copy cannot be told, and to restore with `crate restore run`, which lets go by itself.

**Closes when:** a sign is found that a database's own history leaves with no row to carry it. Ledger only: it needs a copy put back outside every verb, with almost nothing changed since it was made.

---

## R-3362. With no vocal calibration, a track given another genre on the account leaves its old folder's with vox playlist and joins none in the new one

**Found:** at the build of #2073, R-3325, 2026-12-29.

**The mechanism.** The account's genre edit files the track out of its old
genre folder, `with vox` with it, since the genre places nothing there. Which
`with vox` it joins is the vox My Tag's to say, read only on a calibrated
library, so with no calibration it joins none.

**Measured cost.** Driven on a fixture library: a track in Deep House / Low and
its `with vox`, moved on the account to Tech House Med, ends in Tech House / Med
alone. The gate lists both places it leaves, a restore puts them back, and its
vox My Tag is untouched, so on a library calibrated later `route resort` files a
tagged track again. An untagged one is named nowhere.

**Closes when:** it is decided that a place held in the old folder is carried to
the new one with no calibration, or the case is seen. Ledger only.

---

## R-3363. With no vocal calibration, a track a person called not vocal in the same pass as its band stays in its folder's with vox playlist

**Found:** at the review of #2073, R-3325, 2026-12-29.

**The mechanism.** With no calibration a band move keeps the `with vox` a track
holds, and `plan_band_moves` drops what the same pass was told of its vocals,
since the vox My Tag files nothing there.

**Measured cost.** Driven by the reviewer on a fixture library, no calibration
file: a tagged track answered No vocals and Low on the phone loses the tag and
stays in `with vox`, where it left before R-3325 was built. A No answered alone left
it there before as well. A track whose energy is moved on the account and which
is taken off the account's `with vox` at once is put back there by the next
organize, as it is on a calibrated library that tagged it. The gate lists its
places as they are written and does not say the No left this one.

**Closes when:** a row answered No, or taken off `with vox` by hand, is left out
of the places kept with no calibration. Ledger only: nothing is lost, and the
playlist is one drag away.

---

## R-3364. A band move takes a track out of with vox where its genre folder holds two playlists of that name

**Found:** at the review of #2073, R-3325, 2026-12-29.

**The mechanism.** The places kept are looked up by folder and playlist name,
and the tree's reading leaves out a name two playlists share. What the track
holds is read by playlist, so the one it sits in reads as a place to leave.

**Measured cost.** Driven by the reviewer through `tag energy`, with a vocal
calibration and without: a track in one of two `with vox` under Deep House, set
to Low, ends in neither. The gate lists the playlist it leaves and a restore
puts it back. A fixture made the pair; whether rekordbox lets a person make one
was not driven.

**Closes when:** the kept places are matched by each held playlist's own folder
and name, on both paths, with a test. Ledger only: the input is unmeasured.

---

## R-3365. A band moved on the account by hand carries no hand mark, so nothing tells it from the model's band

**Found:** at the build of #2075, R-3329, 2026-12-29.

**The mechanism.** `organize`'s account edits write the level of the band a person moved a track to and no `CratekitEnergyHand` mark, where `crate tag energy` and a phone's answer write both. Every automatic writer of the level asks the mark, so a later `analyze restamp` may give the file the model's level again, and the next resort its band.

**Measured cost.** The missing mark is driven: a track moved from Low to High on the account is dealt High as "now", never "by hand". A restamp over such a file was read from the source and not driven.

**Closes when:** a band taken from an account edit writes the mark with the level, or it is decided that it should not. Ledger only until a restamp is shown to undo one.

---

## R-3366. A Vocals answer in Sift on a track whose vox was taken off by hand in rekordbox reads applied, and no tag is added

**Found:** at the review of #2075, R-3329, 2026-12-29.

**The mechanism.** `vocals.plan_vocals` never adds back a value a person took off in rekordbox (U1026), since the two cannot be ordered, and settles the answer as applied all the same.

**Measured cost.** Driven through the gate: `vox` on and recorded, taken off by hand, then Vocals answered and applied. The run exits 0 and the answer reads applied, the row carries no `vox`, and Sift shows No vocals "by hand" right after the person said Vocals. The guide says a Vocals answer adds the tag. It earns an issue as the product saying something false.

**Closes when:** the answer is settled with the reason it added nothing, or a Vocals answer given after the tag was seen gone puts it back.

**Closed 2026-12-30, #2096.** The answer reads `no effect` with the reason, that the tag was taken off by hand and that adding `vox` to the track in rekordbox puts it back (`vocals.TAKEN_OFF`, `docs/restart/r3366.md`). The tag is not put back, as U1026 has it.

---

## R-3367. A file imported again for a row put in for another is read as put there by hand once another track is dragged behind it in rekordbox

**Found:** at the review of R-3320, #2071, 2026-12-29.

**The mechanism.** Where the row put in for another has left the collection, `pair_plan._put_in_before` reads the one there now as a person's place for the track unless it stands behind every row the last whole sync had, where rekordbox puts an import (R-3112). A row dragged last since stands behind it with the membership that sync recorded, so the playlist reads the same as one where a person put the new row before it.

**Measured cost.** Driven on fakes through `sync pair`: a pair synced as 1, 2, 3, 4; 9, of 4's recording, put in for 4 at the front, and synced; 9 deleted from the collection, its file imported again as 8, last, and 3 dragged behind it. Both sides end 1, 2, 4, 3, where before R-3320 they ended 4, 1, 2, 3. With 9 left in the collection it ended so before as well. No track is lost.

The other way, a row a person did place there goes to Tidal's place, as before R-3320, where every row behind it was taken off and added back since, by a person or by a sync: 8 put in between 1 and both others added back ends 4, 1, 2, 3 on Tidal, on both trees.

**Closes when:** a row a person placed is told from one rekordbox appended, as R-3112 asks. Ledger only: nothing kept says which, and the end keeps the order rekordbox stands in.

---

## R-3368. In a pair whose Tidal order is never written, a row put in for one that was itself put in goes where Tidal lists the track once a sync that skipped a side saw it there with the first gone from the collection

**Found:** at the build of R-3320, #2071, 2026-12-29.

**The mechanism.** That sync links the track to the row there now, since its old link names a row that left, and keeps no order in such a pair. The pair's record then names the linked row beside the one the snapshot holds, and `pair_plan._put_in_before` reads neither, since a link that sync made cannot be told from one it found, as for the first put back (R-3321). `pairs.Pair.put_in` names the gone row still, so nothing more needs to be kept.

**Measured cost.** Driven on fakes through `sync pair`, the same on `main`: a pair synced as 1, 2, 3; 9, of 3's recording, put in for 3 and synced; 8 put in for 9 at the front, 3 gone from the collection, and a sync that skipped rekordbox. The next sync put rekordbox to 1, 2, 8. No track is lost. With no side skipped 8 stays at the front. `test_nor_does_a_sync_that_renewed_that_link_read_it_as_the_track` pins it.

**Closes when:** the row `put_in` names is read as its track there too, with R-3321. Ledger only, by METHOD's rule of 2026-12-27 on song order findings, since a skipped sync has to come before it.

---

## R-3369. A row put in for one that was itself put in, that one gone from the collection, beside a track that does not read and an order made on Tidal, ends half as each side had it

**Found:** at the review of R-3320, #2071, 2026-12-29.

**The mechanism.** With the gone row read as its track (`pairs.Pair.put_in`), rekordbox's order counts as changed beside a track that does not read, as it did already for one still in the collection. What joins the two orders so was not measured. R-3198 is the nearest entry, a row moved beside such a track.

**Measured cost.** Driven on fakes through `sync pair`: a pair synced as 9, 2, 3, 4, 9 put in for 1; 4 stops reading, 8 is put in for 9 as 2, 3, 8, 4 with 9 gone from the collection, and Tidal is put to 1, 2, 3, 4. A sync, two more with 3 not read, and one with every track read end rekordbox 2, 3, 4, 8 beside Tidal's 2, 3, 4, 1, an order nobody made. Before R-3320 both ended 8, 2, 3, 4, and with 9 left in the collection they ended as now. No track is lost.

**Closes when:** a move made beside a track that does not read is taken or left whole, as for a row moved so (`test_a_move_beside_a_track_that_does_not_read_is_half_undone_as_it_reads`). Ledger only, by METHOD's rule of 2026-12-27 on song order findings, since it needs a track Tidal lists with no title.

---

## R-3370. A Vocals answer waiting alone over a vox taken off by hand is counted as waiting again after every change of the rekordbox database, until a plan reads it

**Found:** at the review of R-3366, #2096, 2026-12-30.

**The mechanism.** The answer reads `no effect` and opens no gate, so with nothing else to write it stays waiting. Its kept reason rests on the rekordbox database (`vocals.TAKEN_OFF` in `swipe/apply.py`'s `RESTS`), so that it goes once the person adds `vox` back, and any other change of the database ends it too. It does not rest on Cratekit's record of the vocal tags, so with that record deleted by hand the old reason still shows until a plan reads it.

**Measured cost.** Driven on a disposable library: the answer alone, `crate swipe apply`, then a change to another row, three rounds. Each time the count read one answer waiting on a person until the next plan, which found nothing to do and put it back to none. With the record deleted the count read none, and the next `crate swipe apply` offered to add `vox`. Nothing is written wrongly, and an approved pass that writes anything settles the answer.

**Closes when:** the reason rests on the row's own vocal tags and record rather than on the whole database, or an answer of no effect is settled with no gate. Ledger only.

---

## R-3371. A newer database put back after a sync has read an older one keeps a twin's name where its row was changed since its rename

**Found:** at the last reading of the review of R-3336, #2084, 2026-12-30.

**The mechanism.** The first plan after an older database is put back records the name it brought back in place of the later one the pair held (`Pair.name_state`). When the later database then comes back, its twin is read as Cratekit's only by a row kept at its rename, so one changed since, or whose rename landed in a command that failed before it was kept, is a doubt and its name stands. Before R-3336 the first of these followed, since the pair had been left with the later name.

**Measured cost.** Driven on fakes: an older copy, a rename, the row's number moved on by hand in the table, a newer copy, the older one put back and `sync pair` run to its gate, the newer one put back and the Tidal playlist renamed. The twin keeps its name, said once with the way out. With no plan between the two it follows. No track is touched, and what rekordbox itself stamps on the row was not measured.

**Closes when:** a sync that finds a twin under its recorded name keeps the row's state then, as for a twin moved between the backup and its rename. Ledger only: two restores in the wrong order and a changed row, for one name that is said.

---

## R-3372. After a restore, a twin moved in the playlist tree between the backup and its rename keeps the name the backup gave it

**Found:** at the build of R-3336, #2084, 2026-12-30.

**The mechanism.** A rename keeps the twin's row as it stood just before it and just after (`Pair.given`): the name, the number and the time stamped on the row. A row changed after the backup and before the rename, as when the twin is dragged to another place in its folder, has other stamps than the one the backup brings back, so `pair_rename._brought_back` cannot tell that row from one a person named, and the name stands as before R-3336.

**Measured cost.** The rule driven on fakes, a row whose stamps differ standing with its name. What rekordbox itself stamps on a row dragged in the tree, or on those it passes, was not measured. The twin keeps a name of its Tidal playlist's from before, said once by `sync-pair-name-kept`, until it is given the Tidal name by hand. No track is touched.

**Closes when:** a sync that finds a twin still under its recorded name keeps the row's state then too. Ledger only: the cost is one name, and the message, that it is not the one the account last gave, is true.

---

## R-3373. After a restore, a twin given by hand the name the last sync left it with takes its Tidal playlist's newer name

**Found:** at round one of the review of R-3336, #2084, 2026-12-30.

**The mechanism.** `pair_rename.decide` reads a twin that carries the name its pair last recorded as following the account, which is also how a person has it follow again (U1238). After an older database is put back the twin carries another name, so that name on it was typed, and where that was before the first sync after the restore and the Tidal playlist was renamed since, the two are not told apart. From that first sync on the name stands. The same with no restore, where a person renames the twin and then gives it that name back between two syncs.

**Measured cost.** Driven on fakes, the same before R-3336: a twin last recorded as `Mia Dawn`, an older copy put back, the Tidal playlist renamed `Mia Late`, `Mia Dawn` typed on the twin, and the next sync renamed it. The gate lists the rename before anything is written, and no track is touched.

**Closes when:** Phillip says a name typed that is the last one Tidal gave should stand, and the row's state (`Pair.given`) is read for it. Ledger only: it takes exactly that one name, and giving it is the documented way to have a twin follow.

---

## R-3374. A change made in rekordbox after a band answer is heeded only for the places a marked track would leave

**Found:** at the review of #2097, R-2415, round two, 2026-12-30.

**The mechanism.** An answer waits until a person applies it. For a file that already carries the mark, `swipe apply` leaves the track alone where a place it would leave was given since the answer. A place taken away since is not read, so the move joins it again; and an answer on a file with no mark reads no time at all, as before R-2415.

**Measured cost.** Driven on the disposable library. Planned to the gate: a marked track in Low and Med, Medium answered, then taken out of Med by the library's own writer, is offered "leaves Low, joins Med"; the same for a second genre's band. Applied: a track with no mark, Medium answered, then dragged to Low, goes back to Med, as on the base. The gate names each, and each ends where the answer said. How rekordbox itself removes a membership was not driven.

**Closes when:** Phillip says a change made in rekordbox after an answer outranks every waiting answer, and all of them read it. Ledger only. R-2723 is the same question for a track dragged into Peak.

---

## R-3375. A Peak track dragged out goes back in its own genre's folder though its second genre's Peak playlist cannot be reached

**Found:** at the review of #2097, R-2415, 2026-12-30.

**The mechanism.** A first Peak answer waits whole where any place of it is not in the tree (`energies._unreached`). One on a file that carries the mark already moves the track in its own genre's folder and settles, the second folder left as it was.

**Measured cost.** Driven with two playlists named Peak in the second folder: the track goes to Deep House / Peak, stays in Afro House / Med, and the answer reads applied. The gate says "not in the tree yet: Afro House / Peak". Nothing is lost.

**Closes when:** both wait, or both write what they can reach. Ledger only. R-2727 is the band answer's side of the same folder.

---

## R-3376. After a restore of a swipe apply, the same band answered twice and still waiting offers to move the track again

**Found:** at the review of #2097, R-2415, 2026-12-30.

**The mechanism.** An energy answer of no effect stays waiting. A restore puts a membership back with the time it was first made, so the waiting answer reads as given after it.

**Measured cost.** Driven: a track dragged to Low, Medium answered and applied, Medium answered again (no effect, waiting), then `crate restore run` of the session. The next plan offers Low to Med again. The last answer did say Medium and the gate names the move, so nothing is written unseen.

**Closes when:** an answer of no effect is settled when a pass reads it, or Phillip confirms the last answer is meant to stand. Ledger only.

---

## R-3377. A band answered in Sift does nothing for a dragged track whose row and file name two genres

**Found:** at the review of #2097, R-2415, 2026-12-30.

**The mechanism.** The deal says "now" from the folder of the row's genre, and `swipe apply` files by the file's genre. Where the two differ, the band playlist Sift names is in a folder the plan does not ask about, so an answer the file already agrees with is of no effect.

**Measured cost.** Driven on the disposable library: the file at Afro House, the row and its playlist at Deep House, the track in Deep House / Low and marked at Med. Sift says "now" on Low, Medium is answered, and the track stays. The disagreement was set by hand; no verb that makes it was driven. `adopt move`, driven to its gate on that state, plans Low to Med in the row's own folder and leaves the two genres different.

**Closes when:** a verb that leaves a row and its file at two genres is driven, and the deal and the plan read one of them. Ledger only.

---

## R-3378. A track put back on Tidal after the sync that put it there, then taken out of rekordbox with nothing left to say when, comes back once

**Found:** at the review of R-3355, #2090, 2026-12-30.

**The mechanism.** The snapshot now says when Tidal dated a track the last whole sync put there (`pairs.Pair.own_dated`), so a later date reads as a put back. Where rekordbox deletes the row outright, nothing says whether it went before the put back or after, and a track with either time unknown stays (U202). It is the rule a track the snapshot had dated already met.

**Measured cost.** Driven on fakes through `sync pair`: 3 and 4 put in by hand and synced; `t3` taken off Tidal and put back there; row 3 taken out of rekordbox, gone outright; both sides end 1, 2, 4, 3, where before R-3355 they ended 1, 2, 4. The gate names it, and taken out once more after that sync it goes. 18 of 2160 random histories, and the same state is left by a row taken out first, which R-3355 is about: a track lost there. Since R-3379 the first tracks put on an empty playlist end so too, 12 of 1070 random histories.

**Closes when:** something rekordbox keeps says when a membership it deleted went. Ledger only: no track or row is lost, and the track is named.

---

## R-3379. A track the last whole sync put on Tidal with no date in the answer, as the first on an empty playlist, taken off both sides and put back on Tidal, is taken off there again

**Found:** at the review of R-3355, #2090, 2026-12-30.

**The mechanism.** What is left of R-3355. The snapshot keeps the date Tidal's answer gave the add. `tidal_account.add_tracks` gives none where the playlist had no last added date before the request, since nothing then says the date after it is later. An empty playlist has none, so every track of a playlist a sync has just made on Tidal, or first filled, is undated until the next whole sync. The same where the answer was served from before the add (R-3097).

**Measured cost.** Driven on fakes through `sync pair` with an answer that gives no date: 3 and 4 put in by hand and synced, `t3` taken off both sides and put back on Tidal: the next sync takes it off there and neither side has it, as before R-3355. Added once more after that it stays, and one more whole sync before the removal keeps it. That a real empty playlist gives no date was read in the client and not measured.

**Closes when:** the first tracks put on a playlist known to be empty are dated by its date after the add, any date there being from after it, driven through `sync pair`. An issue: a track a person put back leaves both playlists, with no sync stopped or skipped.

**Closed 2026-12-30, #2103.** The first tracks put on a playlist known to be empty, by its listing and its count, are dated by its date after the add, once Tidal says the playlist changed since it was opened empty (`tidal_account.add_tracks`, `docs/restart/r3379.md`). `tests/test_sync_pair_own_add_put_back.py` drives it. An answer served from before the add is as it was (R-3097).

---

## R-3380. A track the last whole sync put on Tidal, put back there and into rekordbox by a sync that skipped Tidal, then taken off Tidal again, comes back

**Found:** at the review of R-3355, #2090, 2026-12-30.

**The mechanism.** A sync that skips Tidal puts the row back in rekordbox for the put back, and no snapshot moves. `t3` taken off Tidal after it, the next plan finds a row the snapshot never held and reads it as put in by a person (`plan_pair`, `readded`). R-3281 tells its own row only where a sync had taken the row out.

**Measured cost.** Driven on fakes through `sync pair`: both off by hand, `t3` back, a sync with Tidal skipped, `t3` off Tidal: both sides end 1, 2, 4, 3, where before R-3355 they ended 1, 2, 4. It ended so before too where the snapshot held a date. Taken off once more it goes. After a sync that skipped rekordbox instead, R-3355 ends right and the code before it did not. Since R-3379 the first tracks put on an empty playlist end so too, 1 of 1070 random histories.

**Closes when:** the row a sync puts in is kept as that sync's own whoever took the one before it out. Ledger only: it needs a skipped sync, and no track is lost.

---

## R-3381. With Tidal's clock an hour behind this machine's, a track put back on Tidal within that hour is taken off there again where a list had dated it or a sync had skipped Tidal

**Found:** at the review of R-3355, #2090, 2026-12-30.

**The mechanism.** A put back of a track a list had dated counts only past the last sync's own time (`plan_pair`, `now > since`), and one after a sync that skipped Tidal only past when that sync asked for the list (R-3281). Both times are by this machine's clock and the date by Tidal's. R-3355 counts its own on one clock (`pair_plan._put_back_since`), which these do not.

**Measured cost.** Driven on fakes through `sync pair` with Tidal's clock an hour behind: `t3` put back a second time after one more whole sync, or once after a sync with Tidal skipped, both sides end 1, 2, 4. The second ended so before R-3355; the first ended 1, 2, 4, 3 there only because the first put back had been lost. How far Tidal's clock stands from a Mac's was never measured.

**Closes when:** each is held to a date of Tidal's own, or the difference is measured and is small. Ledger only: no clock that far behind was ever seen.

---

## R-3382. In a paired playlist last synced by a version from before 2026-12-29, another row of the same recording put in after its track was taken off Tidal is still taken out

**Found:** at the review of R-3354, #2089, 2026-12-30.

**The mechanism.** Such a pair's record names no row beside a track (`pairs.Pair.matched` is empty), so nothing on record tells a row put in after the track went from one a sync has already seen as its. `pair_plan._another_put_in` reads only a track that record names, and leaves the rest as they were.

**Measured cost.** Driven on fakes through `sync pair`, the same before R-3354: a pair with no such record, `t3` taken off Tidal, row 3 taken out of rekordbox and 9, of its recording, put in. The next sync takes 9 out, and neither playlist has the track; its file and its row in the collection stay. A whole sync with nothing to write does not end the state, nor one that skipped a side or stopped. A whole sync that writes does, or one that finishes what such a sync began.

**Closes when:** a whole sync records which rows it read beside their tracks though it writes nothing else, so one ordinary sync brings an older pair up to date. An issue: every pair last written before that version is in this state, and no skipped or stopped sync has to come before it.

**Closed 2026-12-30, #2104.** A whole sync with nothing to write begins the rows of each track such a pair's record names none of (`pair_write.keep_rows_read`, `docs/restart/r3382.md`), so one ordinary sync brings it up to date. `tests/test_sync_pair_rows_read_whole.py` drives it. One that skipped a side, stopped or read a short list begins none, as before.

---

## R-3383. A second copy of a row a person adds in rekordbox after its track was taken off Tidal is taken out with the first, while the first still stands there

**Found:** at the build of R-3354, #2089, 2026-12-30.

**The mechanism.** `pair_plan._another_put_in` and the reading beside it take a row for a person's addition only where none of its track's memberships is one the last whole sync held, so that a track held twice that lost a copy is not read as put back. A second copy added since stands beside the first, which is that sync's, so it says nothing.

**Measured cost.** Driven on fakes through `sync pair`, the same before R-3354, with no side skipped and nothing stopped: a pair synced as 1, 2, 3, 4; `t3` taken off Tidal by a person, row 3 still in rekordbox, then 3 added to the playlist once more. The next sync takes both copies out, and neither playlist has the track. The gate shows the removal, and the file is left alone. With the first copy taken out before the second is added, both sides keep it.

**Closes when:** a copy added since the last whole sync counts as the addition it is, though another still stands, and a track that lost one of two copies still counts as none. An issue: a track a person put in leaves both playlists.

**Closed 2026-12-30, #2105.** Each row is asked whether a copy of it stands that no sync has seen, beside one that a sync has (`pair_plan._copies_added`, `docs/restart/r3383.md`). Such a copy is the person's addition, and its track stays on both sides. A track that lost one of two copies has none. What a sync that skipped a side or stopped saw is kept in the pair's record (`pairs.Pair.stood`), and a record that does not say it ends as before. What a sync did not write down is filed apart.

---

## R-3384. Where two files of one recording stand in a paired playlist and the track is taken off Tidal, the sync after next puts it back there for the file left

**Found:** at the review of R-3354, #2089, 2026-12-30.

**The mechanism.** One file is read as the track, and the other as a row with no account track, since one track is one row (`plan_pair`, "is already the account track it matches"). The first is taken out as its track went. The snapshot recorded then holds the other as a row of no track, so the next sync matches it to the track and reads an addition.

**Measured cost.** Driven on fakes through `sync pair`, the same before R-3354, with no side skipped and nothing stopped: a pair synced as 1, 2, 3, 4; 9, of 3's recording, added beside 3, and synced; `t3` taken off Tidal. The next sync takes 3 out and leaves 9, and the one after puts `t3` on Tidal again, undoing the person's removal. The gate shows the addition. Taken off once more, it stays off.

**Closes when:** the row left is read as of the track a person took off, or the gate says the track comes back for it. An issue: an ordinary sync undoes what a person removed.

**Closed 2026-12-30, #2106.** The snapshot keeps which file a whole sync left when it took the other out for a track off Tidal, and that file is read with no track, and named so at the gate, until a person changes something (`pairs.Pair.files_left`, `pair_plan._left_alone`, `docs/restart/r3384.md`). `tests/test_sync_pair_file_left.py` drives it.

---

## R-3385. A track taken off Tidal, its row put in again in rekordbox, put on Tidal by a sync that stopped there and taken off Tidal once more, comes back once

**Found:** at the build of R-3354, #2089, 2026-12-30.

**The mechanism.** The row put in since the last whole sync is read as an addition, and the sync that stopped moved no snapshot. What it asked Tidal for (R-3067) is not read while a stopped sync is on record, so the later removal reads as the first one.

**Measured cost.** Driven on fakes through `sync pair`: a pair synced as 1, 2, 3, 4; `t3` taken off Tidal, row 3 taken out of rekordbox and put in again, a sync that stopped at its add of `t3` with the add landed, and `t3` taken off Tidal again. The next sync puts it back there. The same before R-3354 for row 3, and with R-3354 for another row of its recording, which before it was taken out and never reached Tidal. After a sync that finishes, the removal holds.

**Closes when:** a stopped sync's own add is read as held by Tidal from then on. Ledger only: rare, since a stopped sync has to come before it, and it undoes a removal once with no track or file lost.

---

## R-3386. A row put in for another that a sync skipping a side saw beside its track is taken out though a person puts it in again after the track was taken off Tidal

**Found:** at the build of R-3354, #2089, 2026-12-30.

**The mechanism.** The pair's record names each row a sync since the last whole one read as a track's (`pairs.Pair.matched`), and not when it was put in. So `pair_plan._another_put_in` reads one named there as standing before its track went, whichever membership it has now.

**Measured cost.** Driven on fakes through `sync pair`, the same before R-3354: a pair synced as 1, 2, 3, 4; 9, of 3's recording, put in for 3; a sync that skipped either side; `t3` taken off Tidal; 9 taken out and put in again. The next whole sync takes 9 out, and neither playlist has the track. With another file of the recording, or with no such sync between, it stays. `test_one_put_in_again_after_such_a_sync_goes_as_it_did` pins it.

**Closes when:** the record keeps a row's membership too. An issue, though a skipped or stopped sync has to come before it, since the track is left on neither playlist; its file and its row in the collection stay. One card carries it with the row added beside the first before a sync that skipped Tidal or stopped.

**Closed 2026-12-30, #2107.** A row the record names counts as seen unless the record keeps memberships of it and none of them stands now (`pair_plan._another_put_in`, `Pair.stood`, `docs/restart/r3386.md`), so one taken out and put in again after its track went stays. Where the record keeps none, as one from an older version does not, it ends as it did.

---

## R-3387. Another row of a recording a person adds beside the first after their track was taken off Tidal is taken out too where a sync that skipped Tidal or stopped comes next

**Found:** at the review of R-3354, #2089, 2026-12-30.

**The mechanism.** The first row is read as the track and the added one as a row of none, so the plan makes no call that names it, and `pair_write` keeps it in the pair's record among the rows seen beside the track (`PairStore.saw_rows`). The next plan reads it as standing before the track went.

**Measured cost.** Driven on fakes through `sync pair`, the same before R-3354: a pair synced as 1, 2, 3, 4; `t3` taken off Tidal; 9, of 3's recording, added with 3 still there; a sync that skipped Tidal, which takes 3 out. The next whole sync takes 9 out, and neither playlist has the track. With no such sync between, or one that skipped rekordbox, both keep it.

**Closes when:** a row of a track a person is known to have taken off is not named there. The review drove that in a tree of its own over 12 scripts, and not over the suite. An issue, though a skipped or stopped sync has to come before it, since the track is left on neither playlist; its file and its row in the collection stay. One card carries it with the row put in again after a sync that skipped a side saw it.

**Closed 2026-12-30, #2107.** A sync names no row as seen beside a track a person is known to have taken off Tidal (`pair_write._keep_rows_seen`, `docs/restart/r3386.md`). Where that sync read a short list, or got no answer on whether Tidal offers the track, that is not known, and a row put in for the first is named as before; so it is where another release of the recording is listed there still, and where the file was itself put in again after an earlier such sync saw it. Each is filed apart.

---

## R-3388. A track taken off Tidal comes back once where a row was put in for another of its recording before that, and the only sync between read a short Tidal list and had nothing to write

**Found:** at the review of R-3354, #2089, 2026-12-30.

**The mechanism.** A sync with nothing to write records nothing, and one over a short list moves no snapshot. So what is on record is what a row put in for another and the track taken off with no sync between leaves, which `pair_plan._another_put_in` reads as the person's addition, since Tidal gives no moment of a removal.

**Measured cost.** Driven on fakes through `sync pair`: a pair synced as 1, 2, 3, 4; 9, of 3's recording, put in for 3; a sync while Tidal's count was one above its list; the count right again; `t3` taken off Tidal. The next sync puts `t3` back there, where before R-3354 it took 9 out. Row 3 itself taken out and put in again ends so already, before R-3354 too. Taken off once more, it stays off. How often Tidal counts one more than it lists is not measured.

**Closes when:** a sync keeps which rows it saw beside their tracks though it writes nothing else. Ledger only: it needs a short list at the one sync between, and undoes a removal once with no track or file lost.

---

## R-3389. A sync pair with nothing to write fails where the pairs record cannot be written and an older pair's rows are still to be begun

**Found:** at the review of R-3382, #2104, 2026-12-30.

**The mechanism.** A whole sync with nothing to write begins the rows of each track an older pair's record names none of (`pair_write.keep_rows_read`). That is a write of the pairs record where the same sync made none before, and it raises where the write does.

**Measured cost.** Driven with the write made to raise "no space left": the sync ends 1 with the bare error, where it ended `no_op` before. Neither playlist is touched and nothing is lost. Only while a pair still has rows to begin, so once at most for a record that can be written. What would make the write fail was not driven.

**Closes when:** such a failure is said as a warning and the sync still ends `no_op`. Ledger only: a full disk fails the run's own record as well.

---

## R-3390. A track taken off Tidal once more comes back where a sync that skipped rekordbox had put it back there for a second copy of its row

**Found:** at the review of R-3383, #2105, 2026-12-30.

**The mechanism.** A second copy added after the track went is a person's, so the sync leaves it out of the memberships it keeps as seen (`PairStore.saw_copies`), and puts the track back on Tidal for it. With rekordbox skipped no snapshot moves, and nothing then says that this sync had the copy and the track together. Its own add names no membership either where a row stands twice, so R-3067's reading of a track taken off after a sync's own add passes it by.

**Measured cost.** Driven on fakes through `sync pair`: a pair synced as 1, 2, 3, 4; `t3` taken off Tidal, 3 added once more, a sync that skipped rekordbox, which puts `t3` back, and `t3` taken off again. The next sync puts it back, each time while rekordbox is skipped, and once more at the next whole sync. The unchanged code took both copies out at the next sync that wrote rekordbox. The same with 9, of 3's recording, put in for 3 and then added once more. Taken off after a whole sync it stays off.

**Closes when:** a sync's own add of a track whose row stands twice says which memberships it was for, and only where Tidal's list is known to be from after that add, or a late list would take a person's row out. Ledger only: a skipped sync has to come before it, and the track is left on both sides.

---

## R-3391. A track taken off Tidal comes back once where a second copy of its row was added before that, and the only sync between stopped at another playlist or read a short Tidal list

**Found:** at the review of R-3383, #2105, 2026-12-30.

**The mechanism.** What a sync saw of a pair is kept as that pair's own write begins (`PairStore.saw_copies`). A run that stops at an earlier pair never begins it, and one that reads Tidal's list short with nothing to write asks no gate and writes nothing, nor does one with both sides skipped at its gates, so the copy is on no record and reads as added after the track went. The second is R-3388 for a copy.

**Measured cost.** Driven on fakes through `sync pair`: two pairs, 3 added once more in the second, a sync whose add in the first failed, and `t3` taken off Tidal. The next sync puts `t3` back there, where the unchanged code took both copies out. The same after a sync over a list one short of its count. A single row taken out and put in again ends so already on the unchanged code. Taken off once more, the track stays off.

**Closes when:** a sync keeps what it read of each pair before it writes any, or though it writes nothing. Ledger only: a stopped sync or a short list has to come between, and the track is left on both sides.

---

## R-3392. One of two copies of a row taken out and put in again reads as an addition, so a track taken off Tidal after it, with no sync between, comes back once

**Found:** at the second review of R-3383, #2105, 2026-12-30.

**The mechanism.** `pair_plan._copies_added` reads a copy no sync has seen, beside one that a sync has, as put in since. Tidal gives no moment of a removal, so nothing says the copy came before the track went.

**Measured cost.** Driven on fakes through `sync pair`: 3 held twice at the last whole sync, one copy taken out and put in again, `t3` taken off Tidal. The next sync puts `t3` back, where the unchanged code took both copies out. With a sync between, it stays off, and so it does taken off once more. A single row taken out and put in again ends so already, as ruled at R-3354. Whether rekordbox gives a row dragged to another place a new membership was not measured: the fixtures renumber it. If it does, a drag does the same, to a single row too.

**Closes when:** a sitting reads whether a drag in rekordbox keeps a row's membership, or Tidal says when a track was removed. Ledger only: it undoes a removal once, and no track or file is lost.

---

## R-3393. Where two files of one recording stand in a paired playlist and their track is taken off Tidal, a second copy of the file its link does not name is taken out with it past a sync that skipped Tidal

**Found:** at the review of R-3384, #2106, 2026-12-30.

**The mechanism.** Read from the code. The track is read as the file its link names, so a copy of the other one makes no call in that plan, and the sync that skips Tidal keeps the copy's membership as seen (`PairStore.saw_copies`) though its track was off already. `pair_plan._copies_added` then finds no copy unseen.

**Measured cost.** Driven on fakes through `sync pair`, and the same on `main` before R-3383, after it, and with R-3386: a pair synced as 1, 2, 3, 4; 9, of 3's recording, added beside 3 and synced twice, the link naming 3; `t3` taken off Tidal; 9 added once more; a sync that skipped Tidal, which takes 3 out. The next whole sync takes both copies of 9 out, and neither playlist has the track; the files and their rows in the collection stay. With no such sync, or one that skipped rekordbox, both copies stay and `t3` goes back. So it does with 3 added once more, since R-3383. R-3384's review read the same after an add that stopped, which was not driven here.

**Closes when:** a sync that keeps a membership says whether its track was on Tidal then, so a copy put in after is told from one before. An issue, though a sync that skipped Tidal has to come between, since the track is left on neither playlist. One card carries it with the file put in again beside the first and seen by two such syncs, which the same mark would cure.

**Closed 2026-12-30, #2113.** A sync that keeps a membership says whether it was first seen once every track of its row was known to be taken off Tidal, and one that was reads as put in since (`pairs.Pair.stood_off`, `pair_write._rows_off`, `docs/restart/r3397.md`). So a second copy of the file the link does not name stays past a sync that skipped Tidal or stopped. Where another release of the recording names the file, or an older version's sync saw it, it goes as before.

---

## R-3394. A second file of a recording added after its track was taken off Tidal is taken out past a sync that skipped Tidal, where another release of the recording is still listed there

**Found:** at the review of R-3387, #2107, 2026-12-30.

**The mechanism.** `pair_write._keep_rows_seen` names no row for a track a person took off, but the other release, listed still and of the same ISRC, names each file of the recording as its own (`PairPlan.rows_for`). The next plan reads the added file as standing before the track went.

**Measured cost.** Driven on fakes through `sync pair`, the same before R-3387: a pair synced as 1, 2, 3, 4, 6, where `t3` and `t6` are two releases of one recording; `t3` taken off Tidal; 9, of that recording, added beside 3; a sync that skipped Tidal. The next whole sync takes 9 out, and both playlists hold the recording by 6 and `t6`. Put in for 3 rather than beside it, 9 stays. `test_but_one_added_beside_the_first_there_goes_as_it_did` pins it.

**Closes when:** a file is named beside the release it stands for alone. Hiding it from the listed release too was built and taken out: over 380 random histories against the base it brought back five tracks a person had taken off last, one of them past a sync that saw the file, and by a script of its own took a track off both sides with another file of it left. Ledger only: a skipped sync has to come between, and the recording stays on both sides.

---

## R-3395. A row put in after its track was taken off Tidal is taken out where the one sync between wrote something and read a short Tidal list, or skipped a side with no answer on whether Tidal offers the track

**Found:** at the review of R-3386, #2107, 2026-12-30.

**The mechanism.** `pair_write._keep_rows_seen` names no row for a track a person is known to have taken off (`PairPlan.person_took`). A sync that read a list shorter than Tidal's count, or got no answer on whether Tidal still offers the track, knows of none, so it names the row put in since as seen beside its track. The next whole sync reads it as standing before the track went.

**Measured cost.** Driven on fakes through `sync pair`, the same before this card: a pair synced as 1, 2, 3, 4; `t3` taken off Tidal; 9, of 3's recording, put in for 3, or put in again; 5 added, so that sync has something to write; Tidal counting one more than it lists at that sync, whole or with either side skipped, or no answer on the offer at one that skipped a side. The next whole sync takes 9 out, and neither playlist has the track; its file and its row in the collection stay. How often Tidal counts one more than it lists is not measured.

**Closes when:** such a sync does not name as seen a row whose track the account did not list and it cannot say was withdrawn, with a track the service withdrew and offers again still no person's removal (R-3095). An issue, though it needs that one sync between, since the track is left on neither playlist.

**Closed 2026-12-30, #2114.** A sync over a list short of Tidal's count, or with no answer on whether Tidal offers the track, names no row beside a track its list has not, but for the one the track's link names (`pair_write._perhaps_put_in_since`, `docs/restart/r3395.md`). `tests/test_sync_pair_seen_short_list.py` drives it. A file an earlier sync had named, put in again before such a sync, ends as it did, and is filed apart.

---

## R-3396. A track taken off Tidal comes back once where a file put in for another of its recording, and seen by a sync that skipped a side or stopped, was taken out and put in again just before

**Found:** at the review of R-3386, #2107, 2026-12-30.

**The mechanism.** Tidal gives no moment of a removal, so with no sync between them, a file put in again before its track was taken off reads the same as one put in again after, which R-3386 keeps (`pair_plan._another_put_in`). It is the limit R-3354 has for a file put in once.

**Measured cost.** Driven on fakes through `sync pair`: a pair synced as 1, 2, 3, 4; 9, of 3's recording, put in for 3; a sync that skipped either side, or stopped; 9 taken out and put in again; `t3` taken off Tidal. The next whole sync puts `t3` back there beside 9, where before R-3386 it took 9 out. The gate shows the addition, and taken off once more it stays off. With a sync that skipped a side between the last two, it stays off at once. `test_so_it_is_where_its_track_went_after_unless_a_sync_came_between` pins both.

**Closes when:** Tidal says when a track was taken off, or a sync runs between. Ledger only: a skipped or stopped sync has to come first, and it undoes a removal once with no track or file lost.

---

## R-3397. A file put in again beside the first of its recording after their track was taken off Tidal is taken out where a sync that skipped a side saw it before the track went, and another after

**Found:** at the review of R-3386, #2107, 2026-12-30.

**The mechanism.** The first of those syncs names the file as the track's (`pairs.Pair.matched`). The second names nothing for a track a person took off, but keeps the file's new membership (`Pair.stood`), so `pair_plan._another_put_in` finds one of those kept still standing, and reads the file as seen before the track went.

**Measured cost.** Driven on fakes through `sync pair`, the same before R-3386: a pair synced as 1, 2, 3, 4; 9, of 3's recording, added beside 3; a sync that skipped rekordbox; `t3` taken off Tidal; 9 taken out and put in again; a sync that skipped Tidal, which takes 3 out. The next whole sync takes 9 out, and neither playlist has the track; its file and its row in the collection stay. With either sync alone 9 stays. `test_one_put_in_again_beside_the_first_and_seen_again_after_goes_as_it_did` pins it.

**Closes when:** the second sync says which of the file's memberships stood while its track was on Tidal. Not keeping them was built three ways and taken out: where Tidal lists another release of the recording it brought back a track taken off. An issue, though two such syncs have to come between, since the track is left on neither playlist. One card carries it with the second copy of a file the track's link does not name.

**Closed 2026-12-30, #2113.** A sync that keeps a membership says whether it was first seen once every track of its row was known to be taken off Tidal, and one that was reads as put in since (`pairs.Pair.stood_off`, `pair_write._rows_off`, `docs/restart/r3397.md`). So a file put in again beside the first stays though two such syncs saw it. Where another release of the recording names the file, or an older version's sync saw it, it goes as before.

---

## R-3398. Where a paired playlist holds or has held two releases of one recording, a track taken off Tidal comes back at every sync while another file of the recording stands

**Found:** at the review of R-3386, #2107, 2026-12-30.

**The mechanism.** Read from the record and the code, and not proven by changing the rule. Both releases name each file of the recording as theirs in the pair's record (`pairs.Pair.matched`), and `pair_plan._stood_for` asks for one row named for one track. So no file is known as the one that stood for the release taken off, and the second file reads as an addition each time.

**Measured cost.** Driven on fakes through `sync pair`, the same before R-3386, with no side skipped and nothing stopped: a pair synced as 1, 2, 3, 4, 6, where `t3` and `t6` are two releases of one recording; `t3` taken off Tidal, 9, of that recording, added beside 3, and synced twice, which rightly keeps 9 and `t3`. `t3` is then taken off Tidal three times with two whole syncs after each, and is back each time. Taking 9 alone out brings 3 back in its place; only taking off both sides at once holds. The other release need not be listed still, nor a file be added: 7, of `t6`'s release, put in for 6, has the next sync take `t6` off, and `t3` taken off after comes back each time beside 7, which the record still names under both. With one release the first removal holds. #2106's branch, for R-3384, was driven at `c60153b58` and does the same. How often a playlist holds two releases of one recording is not measured.

**Closes when:** a track taken off Tidal stays off though another file of its recording stands, once a sync has seen that file beside it, whether another release is listed, was listed, or neither. An issue: ordinary syncs undo what a person removed, each time.

**Closed 2026-12-30, #2115.** A file no link gives to a track, read as a release the last whole sync held on Tidal and Tidal lists no more, is read as left without its track (`Pair.files_left`, R-3384) where the record names it under another release too, every membership of it stood at that sync, and the file the link names was in the playlist neither then nor now (`pair_plan._left_of_two`, `docs/restart/r3398.md`). So the release stays off and no file goes, but not where the account lists a release of the recording it did not at that sync, which the file is relinked to as before. The second case above was already held by R-3384. Taking 9 alone out of rekordbox with `t3` on Tidal still brings 3 back in its place, and what else is left is R-3400 and filed apart. `tests/test_sync_pair_two_releases.py` drives it.

---

## R-3399. Where two files of one recording stood in the playlist, a second copy of one that a sync skipping rekordbox saw beside its track brings the track back once after it is taken off Tidal

**Found:** at the review of R-3384, #2106, 2026-12-30.

**The mechanism.** Not traced to a line. A copy a sync has read beside its track is no addition made after the track went, and with one file it leaves with its track. With two files standing, and the only sync since one that skipped rekordbox, the next whole syncs read the file left as an addition once.

**Measured cost.** Driven on fakes through `sync pair`, the same on #2107's tree without R-3384: 9, of 3's recording, beside 3, synced twice; 9 or 3 added once more and 5 added; a sync that skipped rekordbox; `t3` taken off Tidal. The next whole sync leaves it off, and the one after puts it back. Without 5, and taken off once more, it stayed off.

**Closes when:** the copies such a sync saw count as read for a recording with two files as they do for one. Ledger only: a skipped sync has to come first, the track is left on both sides, and the gate shows the addition.

---

## R-3400. Where the file left by a track taken off Tidal is the one its link names, another release of the recording a person puts on Tidal brings the first release back beside it

**Found:** at the review of R-3384, #2106, 2026-12-30.

**The mechanism.** A file left is read with no track until the account lists the recording again (`pair_plan._left_alone`). Another release does so by its ISRC, and the file is then matched as ever, by its link first, which still names the release the person took off. So both are asked of Tidal.

**Measured cost.** Driven on fakes through `sync pair`, the same before R-3384: a pair synced as 1, 2, 3, 4; 9, of 3's recording, put ahead of 3 and synced; `t3` taken off Tidal, and two syncs; another release of the recording put on Tidal by hand. The next sync puts `t3` on Tidal beside it. The gate shows the addition, and taken off once more it stays off. Where the file left is not the one the link names, the other release alone stands. At the review of R-3398, #2115, 2026-12-30: the same with the other release listed all along and nothing put on Tidal. 1, 2, 3, 4, 6 with `t3` and `t6` two releases; 9, of their recording, put ahead of 3 and synced; `t3` taken off. The next sync takes 9 out, and the one after brings `t3` back once (`tests/test_sync_pair_two_releases.py`, its last test).

**Closes when:** a file left whose link names a release off the account is matched by its ISRC first. Ledger only: a second release is added once, shown at the gate, and no track or file is lost.

---

## R-3401. With the file a pair's link names out of the playlist and two others of the recording in it, the track taken off Tidal comes back where one of the two is taken out before the next sync, or the record names no rows, or the linked file has another release too

**Found:** at the review of R-3384, #2106, 2026-12-30.

**The mechanism.** The last whole sync's snapshot has each of the two as a row of no track, since the link names the file that is out. `pair_plan._beside_no_linked` reads both as left where both still stand from that sync, the pair's record names them (`Pair.matched`), and the linked file has that one release. Otherwise the file still there is matched to the track, which reads as an addition.

**Measured cost.** Driven on fakes through `sync pair`, the same before R-3384: 9 and 8, of 3's recording, beside 3, synced; 3 taken out and synced; `t3` taken off Tidal and 9 out of rekordbox. The next sync puts `t3` back on Tidal for 8. Taken off once more, it stays off. With the rows taken from the record, as an older version leaves it, it comes back each time, until one of the two files is taken out.

**Closes when:** a file the last whole sync read as a track's is known as its row whichever file the link names. Ledger only: the gate shows the addition and no track or file is lost.

---

## R-3402. Where two files of one recording stood at the last whole sync and the track is taken off Tidal, a sync that skips Tidal or stops coming first has both files taken out

**Found:** at the review of R-3384, #2106, 2026-12-30.

**The mechanism.** The sync that skips Tidal takes the first file out and moves no snapshot, so nothing says the other was left (`Pair.files_left` is recorded with the snapshot). The next sync reads that file as the track, which the last whole sync held on both sides and Tidal lacks, and takes it out as it does any one file.

**Measured cost.** Driven on fakes through `sync pair`, the same before R-3384: a pair synced as 1, 2, 3, 4; 9, of 3's recording, added beside 3 and synced; `t3` taken off Tidal; a sync that skipped Tidal, or one stopped at an add. The next whole sync takes 9 out, and neither playlist has the track, which the person had taken off Tidal. With a whole sync first, or the stopped run continued, 9 stays. Both files and their rows in the collection stay, and the gate shows the removal.

**Closes when:** a sync that takes the first file out and moves no snapshot says which files it left. Ledger only: a skipped or stopped sync has to come first, both files went with a track the person took off, and one file alone goes so too.

---

## R-3403. A track a sync that skipped rekordbox put back beside a second copy of its file comes back at every such sync, until one of both sides has run

**Found:** by the review of R-3397, #2113, 2026-12-30.

**The mechanism.** A copy put in after its track was taken off Tidal is an addition, and a sync that skips rekordbox puts the track back for it. Nothing in the record says so: that sync read the track as gone, and the word that the copy went in after it (`pairs.Pair.stood_off`) is taken back only by a sync that finds the track listed. Taken off again before one does, it reads as it did the first time.

**Measured cost.** Driven on fakes through `sync pair`: 9 beside 3 at the last whole sync, `t3` taken off, 9 added once more, a sync that skipped Tidal and one that skipped rekordbox, which puts `t3` back; then `t3` taken off and a sync that skips rekordbox, three times. `t3` came back at each, and once more at the whole sync after the last removal; taken off after that it stayed off. A second copy of 3 itself ended so before R-3397 too, and 9's two copies were both taken out instead. A file put in again beside the first brings it back once only.

**Closes when:** a sync that puts a track on Tidal for a copy says so of the copy it did it for. Ledger only: it takes syncs that skip rekordbox in a row, and no track or file is lost.

---

## R-3404. A track taken off Tidal comes back once where a second copy of its file, or a file put in again, went in with no sync to say it went in before the track went, though a sync that skipped Tidal came after

**Found:** at the build and the review of R-3397, #2113, 2026-12-30.

**The mechanism.** The limit of R-3396, reached one sync later. Tidal gives no moment of a removal, so the first sync to read a file's new membership finds the track gone whether it went before that or after, and says so of it (`pairs.Pair.stood_off`), which R-3397 and R-3393 read as put in since. That word is taken back by the next sync to find the track listed, so a track put on Tidal again and taken off once more with no sync between leaves it standing too.

**Measured cost.** Driven on fakes through `sync pair`: a pair synced as 1, 2, 3, 4; 9, of 3's recording, added beside 3 and synced; 9 added once more, or taken out and put in again; `t3` taken off Tidal; a sync that skipped Tidal. The next whole sync puts `t3` back there beside 9, where before R-3397 it took 9 out. The same where 9 went in after `t3` came off, `t3` was put back and it was taken off again, no sync between. With no sync that skipped Tidal, or one that skipped rekordbox, a second copy ended so before too, and so did one file added beside the first (R-3387). The gate shows the addition, and taken off once more after a whole sync it stays off. `test_so_it_is_put_in_before_its_track_went_unless_a_sync_came_between` pins the first.

**Closes when:** Tidal says when a track was taken off, or a sync runs between. The entry this card files beside it, on a track back at every sync that skips rekordbox, is that same word standing too long. Ledger only: a skipped or stopped sync has to come first, and it undoes a removal once with no track or file lost.

---

## R-3405. A track taken off Tidal comes back once where a file was put in for another of its recording before that, and the only syncs since read a short Tidal list, or got no answer on whether Tidal offers the track

**Found:** at the build and the review of R-3395, #2114, 2026-12-30.

**The mechanism.** A sync whose list is short of Tidal's count, or that got no answer on the offer, cannot say when or whether a person took a track off, so it names no file standing beside it as seen (`pair_write._perhaps_put_in_since`). A file put in just before the track came off then reads as one put in after. It does too where the short list only left the track out while it was there, or Tidal lists it again after, and it is taken off with no sync between that listed it. It is the limit R-3354 and R-3396 have, and what R-3388 says of a sync over a short list that had nothing to write.

**Measured cost.** Driven on fakes through `sync pair`: a pair synced as 1, 2, 3, 4; 9, of 3's recording, put in for 3; `t3` taken off Tidal; 5 added; a sync over a short list, whole or with either side skipped, or one that skipped a side with no answer. The next whole sync puts `t3` back there beside 9, where before R-3395 it took 9 out. With no sync between, or one that skipped a side and could say, `t3` came back so before too. The gate shows the addition, and taken off once more it stays off. With a sync between that lists `t3` it stays off at once. `test_one_put_in_just_before_its_track_went_brings_it_back_once` pins them. In the review's 2,150 random histories on each tree it was the one way the change ended worse, 11 times.

**Closes when:** Tidal says when a track was taken off, or which tracks a short list left out. Ledger only: such a sync has to come first, and it undoes a removal once with no track or file lost.

**Amended 2026-12-30, #2120.** The same holds of a file put in for the first and seen by a sync, then taken out and put in again just before the track came off (R-3406): it went, and now the track comes back once beside it. `test_one_put_in_again_just_before_its_track_went_brings_it_back_once` pins it.

---

## R-3406. A file put in for another of its recording and seen by a sync, then put in again after their track was taken off Tidal, is taken out where the next sync read a short Tidal list, or skipped a side with no answer on whether Tidal offers the track

**Found:** while building R-3395, #2114, 2026-12-30.

**The mechanism.** The first sync names the file as the track's (`pairs.Pair.matched`), and a row the record names stays named. The second cannot say a person took the track off, so its merge reads no addition, and it keeps the file's new membership (`Pair.stood`) as one seen. `pair_plan._another_put_in` then reads the file as standing before the track went. R-3397 is the same for a file beside the first.

**Measured cost.** Driven on fakes through `sync pair`, the same before R-3395: a pair synced as 1, 2, 3, 4; 9, of 3's recording, put in for 3; a sync that skipped rekordbox; `t3` taken off Tidal; 9 taken out and put in again; 5 added; a sync over a short list, whole or with Tidal skipped, or one that skipped Tidal and got no answer on the offer. The next whole sync takes 9 out, and neither playlist has the track; its file and its row in the collection stay. Where the second sync knows a person took the track off, 9 stays, and so it does put in beside 3.

**Closes when:** a sync that cannot say who took the track off does not keep as seen the membership of a file the record already shows was put in again. An issue, since the track is left on neither playlist.

**Closed 2026-12-30, #2120.** A sync that cannot say who took the track off keeps no membership of such a file as seen, where the record names it for that track alone, and none a sync saw of it stands any more (`pair_write._put_in_again_perhaps`). The next whole sync reads it as put in since, and the track goes back on Tidal beside it. One never taken out leaves with its track as before, and so does a second copy beside it.

---

## R-3407. A file left in rekordbox without its track is moved in the playlist when another file of the recording is added later

**Found:** by the review of R-3398, #2115, 2026-12-30.

**The mechanism.** Not traced to a line. The file added puts the track on Tidal again, so the file left is matched anew and no longer read as left (`pairs.Pair.files_left`). The sync after that puts it behind the file added.

**Measured cost.** Driven on fakes through `sync pair`, with whole syncs alone and one release (R-3384): 1, 2, 3, 4 with 9, of 3's recording, added and synced; `t3` taken off Tidal, which leaves 1, 2, 4, 9; 5 added behind 9 and synced; 8, of the same recording, added behind 5. The next sync puts `t3` on Tidal for it and the one after ends rekordbox at 1, 2, 4, 5, 8, 9, an order nobody made. The same where the playlist holds two releases, since R-3398. No file or track is lost, and it then holds.

**Closes when:** the file left keeps its place when its track comes back for another file. An issue, since ordinary syncs reach it, though only the order is changed.

**Traced and not cured, 2026-12-31, #2122.** The cause is the match in `pair_plan.plan_pair`: a track goes to the first of its files in the playlist, here the file left, so the merge puts that file where the track stands on Tidal, which is the place of the file added. The cure tried read from the last whole sync which file stands at the track's place, and gave the merge the two files under each other's key, for the order alone. Two review rounds found it worse than the fault, by whole syncs alone:
- each condition it asked put the move off to the first sync that broke it, such as the track's first file put in again or a track Tidal lists and does not name;
- with fewer conditions it took a second file standing just ahead of the first for the one at the place. 1, 2, 9, 3, 4 with 3 moved first by hand reached Tidal a sync late, and with 4 moved on Tidal between, the person's move of 3 was undone for good;
- outside GIG READY, whose Tidal order is not written, an order made by hand held for one sync and was undone at the next.
And the order says which file a later removal takes, so any cure of the order can change that. What it would need is a record of which file the track came back for, kept by the sync that puts it there, rather than one read from the order. The code tried is at `8cf70489b` on `cloud/2122-left-file-keeps-its-place`. The end as it stands loses no file or track and moves one file once.

---

## R-3408. Where a paired playlist holds two releases of one recording and both are taken off Tidal with a sync that skipped rekordbox between, a file of each stays in rekordbox

**Found:** by the review of R-3398, #2115, 2026-12-30.

**The mechanism.** Read from the ends driven, and not traced to a line. The first release's file is left without its track at the next whole sync (`docs/restart/r3398.md`), and the second's is recorded as left too, though it is the one its own link names and would go with it.

**Measured cost.** Driven on fakes through `sync pair`: 1, 2, 3, 4, 6 with `t3` and `t6` two releases of one recording; `t3` off Tidal, 9, of that recording, added, and synced twice; `t3` off, a sync that skipped rekordbox, `t6` off, and a whole sync. Rekordbox ends 1, 2, 4, 6, 9 and Tidal `t1`, `t2`, `t4`, and it holds. Before R-3398 the sync took 6 out and put `t3` back. With Tidal skipped instead, both end as now. `t6` put on Tidal again gives 6 its track, and 6 taken out leaves 9.

**Closes when:** the file the second release's link names goes with it there. Ledger only: a side has to be skipped first, both releases stay off as the person asked, and one spare file stays in rekordbox.

---

## R-3409. A track taken off Tidal comes back at every sync where the file it stands by was put in once the track had already left both sides

**Found:** by the review of R-3398, #2115, 2026-12-30.

**The mechanism.** The pair's record begins the rows of a track only at a sync that finds the row its link names in the playlist (`pair_write._matched_now`). Here that row left with the track, while the collection and so the link keep it, and the file put in later is matched by its ISRC. So the record names no row for the track, `pair_plan._stood_for` and `pair_plan._left_of_two` answer nothing, and the file reads as an addition at each sync. R-3316 names the same record for a pair an older version synced and for a database put back; this one needs neither.

**Measured cost.** Driven on fakes through `sync pair`, with whole syncs alone and one release: a pair synced as 1, 2, 3, 4; `t3` taken off Tidal and synced, which takes 3 out; 9, of 3's recording, put in and synced twice, which puts `t3` on Tidal. `t3` is then taken off three times with a sync after each, and is back each time. The same with two releases both taken off first. 9 taken out of rekordbox alone then brings 3 back in its place. All of it is the same without R-3398.

**Closes when:** a track so matched has its file named by the record, or the removal is read without it, so the track taken off Tidal stays off. An issue: ordinary syncs undo what a person removed, each time.

**Closed 2026-12-31, #2123.** A whole sync begins the record of a track the account did not hold at the last whole sync from the row it is read as (`pair_write._back_since`), so the file is named, and either taken off stays off both sides. A pair an older version left in this state is as it was until its file is taken out, which brings the first back and names it, and so is R-3316, where nothing says when the file went in (`docs/restart/r3409.md`). Such a file now ends as any its track's record names, in two ways the review drove: it goes with a track Tidal withdrew and offers again that no sync recorded as off (R-3319), and a track taken off both sides and put on Tidal again before the next sync is taken off there once more where Tidal gives no date for it (R-3097).

---

## R-3410. Where a paired playlist holds two releases of one recording and a second file of it stands ahead of the first, a release taken off Tidal comes back once

**Found:** by the review's histories of R-3406, #2120, 2026-12-30.

**The mechanism.** Read from the ends driven, and not traced to a line. The sync after the removal takes out the file that stands ahead and leaves the one the link names. The next reads that one as a file whose track Tidal does not list, and puts the track back.

**Measured cost.** Driven on fakes through `sync pair`, with whole syncs alone: 1, 2, 3, 4, 6, with `t3` and `t6` two releases of one recording; 9, of that recording, added and synced; 3 taken out and put in again behind 9, and two syncs; `t3` taken off Tidal. The next sync takes 9 out and the one after puts `t3` back on Tidal. Taken off again it takes 3 with it and stays off. The same with 9 put in for 3 and 3 added back later. With 3 ahead of 9, or with one release, it stays off the first time. R-3406's rule is not reached in any of them.

**Closes when:** the file the link names leaves with its track there, or neither sync puts it back. Ledger only: it takes two releases, undoes the removal once, and loses no track or file.

---

## R-3411. A file put in again after its track was taken off Tidal is still taken out by a sync that could not say who took it, where the pair has held another release of the recording

**Found:** by the review of R-3406, #2120, 2026-12-30.

**The mechanism.** `pair_write._put_in_again_perhaps` leaves a file the pair's record, or the sync, reads as two tracks to end as before R-3406, since it may have been put in for the other. The record keeps the name of a release that has left both sides, so the file counts as of two tracks long after.

**Measured cost.** Driven on fakes through `sync pair`, the same before R-3406: 1, 2, 3, 4, 6, with `t3` and `t6` two releases of one recording; `t6` and 6 taken out, and two whole syncs; 9, of that recording, put in for 3 and 5 added, and a sync that skipped rekordbox; `t3` taken off Tidal, 9 taken out and put in again, 8 added; a whole sync over a short Tidal list. The next whole sync takes 9 out, and neither playlist has the track; its file and its row in the collection stay. The same with both releases taken off at once. Where the middle sync can say, or there is none, 9 stays and `t3` goes back on Tidal.

**Closes when:** a release on neither side, and that no sync since has read the file as, no longer makes it one of two tracks there. An issue, since the track is left on neither playlist, though it needs two releases and a short list or an untold offer.

**Closed 2026-12-31, #2125.** Such a release counts only where a side had it at the last whole sync, or this sync or the record shows it since (`pair_write._left_both`), so 9 stays and `t3` goes back on Tidal; taken off again it stays off, and 9 is left in rekordbox without it, as where every sync could say. Both releases there at the last whole sync and taken off since end as they did: either may be what the file went in for. One put back since then and gone again may leave no trace, as where the next sync to write Tidal found it gone: 9 stays and `t3` comes back once, inside the limit of R-3405 (`docs/restart/r3411.md`).

---

## R-3412. A recorder whose clock went back to 2000 dates the master 2000, and the split takes that year

**Found:** at the review of #2132, U1254, 2027-01-01.

**The mechanism.** `tagged_day` and `recorded_on` read a date before 1990 or still to come as unknown. A clock that resets to a later year, such as 2000, gives a date that looks real.

**Measured cost.** A broadcast WAV written with the date 2000-01-01 gave a master dated so. The job's warning and the split's report both name the day and where it came from, and `--year` corrects it. No recorder that resets to 2000 was driven.

**Closes when:** a real recorder is seen to do it and its reset date is known. Ledger only.

---

## R-3413. The suggested CUT at a master's end can name a sparse real ending and miss dead air that crosses a part join

**Found:** at the review of #2132, U1254, 2027-01-01.

**The mechanism.** `find_tail` follows the end back through any sound under a second with a silent run of 5 seconds before it. Notes that short and that far apart, or short notes over a pad below -50 dB, read as bumps in dead air. And each part is scanned alone, so a quiet run split by the join into two pieces under 5 seconds is seen in neither.

**Measured cost.** Synthetic only. Ten seconds of music, then a plucked note every 7 seconds for a minute, was suggested as a cut from 0:00:15; a pad at -54 dBFS with a half second note every 8 seconds likewise. Two parts with 5.6 seconds of quiet across their join gave no suggestion for 48 seconds of dead air. Nothing is ever cut, and the warning says to listen from there first. No real closing passage was driven.

**Closes when:** a real recording shows either one, and the scan is tuned on it. Ledger only.

---

## R-3414. A short float recording whose first half second is a steady tone far over full scale is refused by loudnorm's own range check

**Found:** at the review of #2130, U1252, 2027-01-01.

**The mechanism.** A float source's drift intermediate is no longer clipped (U1252), so it can measure above 0 LUFS, which loudnorm refuses as `measured_I`. `master` then stops with ffmpeg's text and keeps no master.

**Measured cost.** A 24 s file, its first 0.5 s a steady tone at +14 to +20 dBFS and the rest at 0.05, is refused; before U1252 it mastered with the opening clipped. +12 dBFS passes, and at +14 and +20 so do 40 s and longer. Eight decaying thumps from +6 to +26 dBFS were driven and none produces it.

**Closes when:** the refusal names the cause, or the opening is held under full scale by the drift stage. Ledger only, since no recording that produces it is known.

**Closed 2027-01-01, #2131.** The refusal was loudnorm's check on its own option, and the chain holds no loudnorm now. The same 24 s file, its opening at +12, +14, +20 and +26 dBFS, masters, its written peak between -3.8 and -6.6 dBTP (`docs/restart/u1253.md`). What is left is a limit of ebur128, whose scale ends at +10 LUFS: the +26 opening left the levelled recording louder than it can read, so that master measured -12.3 LUFS where -14 was asked. The `after` figures say so, and no recording that produces it is known.

---

## R-3415. The master's reported true peak is loudnorm's figure from before the last resample, so a master can pass its ceiling unreported

**Found:** at the review of #2130, U1252, 2027-01-01.

**The mechanism.** `parse_output_loudness` reads `output_tp` from the encode's loudnorm report, and the chain resamples to the source's rate after loudnorm. In dynamic mode loudnorm limits at 192 kHz and the resample overshoots; in linear mode the figure behaves as a sample peak. The cause of the overshoot is argued from the chain, not isolated.

**Measured cost.** ffmpeg 6.1.1, 24 s of synthesized kick and hats at the default level: told -1.00 dBTP, the finished FLAC -0.54 dBFS sample peak and -0.21 dBTP. Four of four bright sources that took dynamic mode at the ceiling read -0.3 to -0.8 dBTP. Linear mode: told -3.18, measured -1.9, no ceiling passed. With `--lufs -5` the same source is told -1.00 dBTP and the master measures +0.9 dBTP with a sample at full scale. The same before U1252.

**Closes when:** the after figures are measured from the written master, which U1253 (#2131) already asks for, so this is ledger only and earns no issue of its own. U1251 (#2129) refuses dynamic mode, where every ceiling breach above was measured; whether a linear master can pass its ceiling was not found, over the sources driven.

**Amended 2027-01-01, #2129.** The linear half, measured on ffmpeg 6.1.1: noise bursts at 44.1, 48 and 96 kHz in 16 and 24 bit, each lowered to its ceiling, were told -5.19 to -5.81 dBTP and every written master measured -1.05, under -1. No linear master passed its ceiling, since the gain is read off the oversampled peak before the encode; the figure printed for the master is still wrong.

**Closed 2027-01-01, #2131.** The `after` figures are measured from the written master, its true peak oversampled to 192 kHz over every sample (`mastering._measure_master`), and one over its ceiling draws the warning `master-over-ceiling`. Kick and hats at 44.1, 48 and 96 kHz, 16 and 24 bit, read -1.09 to -1.10 dBTP at the default level and -1.05 with `--lufs -5`, each the file's own.
