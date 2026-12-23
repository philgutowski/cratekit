---
title: A set79 row whose mix name holds a spaced dash is split inside its bracket, so its artist and title are both garbled
found: at sitting 136's run of A277, #1603, 2026-12-23.
issue: no
---

**The mechanism.** `setbuilder/set79.py` `named` hands a row's name to `tracklists.played`, which divides it at the first spaced dash. In `Chase the Sun (Makebo Remix - Extended Mix) - Planet Funk & Makebo` that dash sits inside the open bracket, so the row reads as the artist `Extended Mix) - Planet Funk & Makebo` and the title `Chase the Sun (Makebo Remix`.

**Measured cost.** Read live: 2 of 96 neighbours of one anchor, the other being Three 'N One, Reflect (Three 'N One Re - Edit). Neither was found on the account, so each was named on the gate as left out and no wrong track was picked. Driven again on the two names alone, with the same answer.

**Closes when:** a dash inside an open bracket is never the divider, `acquire/brackets.py` telling which are open. Ledger only.
