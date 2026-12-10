# Residual findings

Findings that are accepted but not yet fixed. The Definition of Done requires
this file to be current before each merge, so a known problem is a recorded
decision rather than something a future reader has to rediscover.

Each entry says what was found, why it was not fixed here, and what closes it.

The older findings are archived by number range in `docs/ledger/`, every entry
byte for byte as filed, and `board.py residuals --search WORDS` searches them
all. An amendment to an archived entry is made in its archive file.

---

## R-2603. counter_at_commit counts another live handle's buffer entries, which commit_guarded now sets aside, so a removal's read back would report a stamp above the counter

**Found:** at the review of #1455, U1098, round two, 2026-12-10.

**The mechanism.** `rb_removal.counter_at_commit` predicts the local update count as the count now plus the length of the binding's whole buffer. Since U1098, `commit_guarded` commits inside `registry_buffer_kept(closing=db.session)`, which sets another live handle's entries aside, so the binding's autoincrement no longer counts them. `rb_positions._stamp`, reached through `close_gaps`, reads the same count. A held entry from another handle therefore makes the prediction one or more above what the commit counts. The docstring's "the count now plus the buffer's length" no longer describes what the commit does.

**Measured cost.** Driven with a second handle on a copy holding a flushed `ColorID` while `CollectionRemoval.prepare(...).commit()` ran on the live handle: `read_back()` said "localUpdateCount reads 280 after the commit, and the renumbered rows were stamped 281", so a removal that landed is told as one that did not verify. That shape was not reached through a verb: the review spied on `commit_guarded` and `counter_at_commit` across 24 write path suites, 1056 calls, and none had another live session's entry in the buffer.

**Closes when:** `counter_at_commit` counts only the entries no other live session holds (`_held_by_another(entry, db.session)` false), as the commit does, with a test of a second handle's held entry beside a removal. Ledger only: left at the two fix round cap, since no verb reaches it.

---

## R-2604. setbuild --from-sets reads only the sets set79's track page renders, never the ones its script loads later

**Found:** at the review of #1458, U1100, 2026-12-10.

**The mechanism.** set79's track page carries its sets list as `#sets-list` with `data-ssr-count` and `data-total`, and its script loads the rows past the rendered ones from a track appearances address, fifty at a time. `set79.set_rows` reads the rendered `div.set-row` rows only and never compares their count with `data-total`, so a track with more sets than the page renders is read as holding only the rendered ones, with no failure and no warning.

**Measured cost.** Driven at the review on the recorded live page with `data-total` raised to 120: eight sets, nothing said. The recorded page renders all eight of its eight sets, so whether a live page ever renders fewer than it holds, and how many, is unmeasured; the appearances address's answer was never recorded, so a reader for it cannot be built from the cloud.

**Closes when:** an attended run records a track page whose `data-total` exceeds its rendered rows, and the appearances answer for it, and the reader follows it or names the shortfall in the report.
