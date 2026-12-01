---
title: Four guards of the swipe service kill no test, each covered by another layer
found: at the mutation table of #1157, U993, 2026-12-01.
issue: no
---

**The mechanism.** Measured in `docs/mutation/u993.md`, each removed alone over the whole suite: the `Bearer` scheme check (M3, any scheme's last word read as the token), the eight digit check on a code (M10), the plain row id check on a clip address (M24), and the parent check on the app's own files (M17). The other path guards are held by the composite, `docs/mutation/u993-composite.md`. No test sends a live token under another scheme, a code of another length that is a live code's digits, or a link out of the app folder; a row id that is not plain finds no index entry.

**Measured cost.** None driven: the round one reviewer found a link out of the app folder answered 404 at head, and 20 header shapes over the socket let only a live token after `Bearer` through.

**Closes when:** a test drives each guard alone. Ledger only.
