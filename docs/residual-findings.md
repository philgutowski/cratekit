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
