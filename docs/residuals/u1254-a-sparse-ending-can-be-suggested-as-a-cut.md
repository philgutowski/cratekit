---
title: The suggested CUT at a master's end can name a sparse real ending and miss dead air that crosses a part join
found: at the review of #2132, U1254, 2027-01-01.
issue: no
---

**The mechanism.** `find_tail` follows the end back through any sound under a second with a silent run of 5 seconds before it. Notes that short and that far apart, or short notes over a pad below -50 dB, read as bumps in dead air. And each part is scanned alone, so a quiet run split by the join into two pieces under 5 seconds is seen in neither.

**Measured cost.** Synthetic only. Ten seconds of music, then a plucked note every 7 seconds for a minute, was suggested as a cut from 0:00:15; a pad at -54 dBFS with a half second note every 8 seconds likewise. Two parts with 5.6 seconds of quiet across their join gave no suggestion for 48 seconds of dead air. Nothing is ever cut, and the warning says to listen from there first. No real closing passage was driven.

**Closes when:** a real recording shows either one, and the scan is tuned on it. Ledger only.
