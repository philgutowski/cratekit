---
title: The account gate's line for an export's copy whose record is already under its new name kills no test, and the apply does not read its twin again
found: at the review of #1479, U1110, 2026-12-11.
issue: no
---

**The mechanism.** `_where` in `intake/redate_cli.py` shows "its record already <path>" for an export's copy whose record needs no move; replacing its condition with `False` leaves the suite green and the line reads "<path> -> <path>". `_export_retitled` reads the title, folder, the export records and the new path's holder again before the retitle, but, as U1105's found sets, not the twin, the archive mark or the Exports folder's titles.

**Measured cost.** A gate line that names a move of a record onto itself; nothing written differs. The apply's unread inputs were not driven.

**Closes when:** a test reads the gate's context for that line, and the apply reads the mark and the Exports titles again. Ledger only.
