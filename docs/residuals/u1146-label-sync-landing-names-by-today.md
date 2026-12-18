---
title: A label run's landing left at its gate overnight is still named by the day it is answered
found: at U1146's build, #1595, 2026-12-18.
issue: no
---

**The mechanism.** U1146 dates a landing by its pass's day only for a sync pass, whose `--pass` is `<run>_synced`. `label sync --go` hands `intake land` its bare run as `--pass` (`label/go.py`), which `batch_name.pass_started` reads as no pass, so its batch `<date> <Label>` is named by today.

**Measured cost.** Not driven. A label landing asked on the evening and answered the next morning plans another name, reads `decision-stale` and is rehearsed and asked again, as before U1146.

**Closes when:** a label run's landing reads the day its run began too, or the card says it should not. Ledger only.
