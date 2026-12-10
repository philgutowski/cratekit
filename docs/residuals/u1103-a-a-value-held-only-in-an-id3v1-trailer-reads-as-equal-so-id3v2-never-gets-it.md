---
title: A tag write equal to a value an MP3 holds only in its ID3v1 trailer is a no op, so the ID3v2 tag never gets the field
found: at the review of #1464, U1103, 2026-12-10.
issue: no
---

**The mechanism.** `core.tags._rewrite` compares the tag values mutagen reads before and after the edit and saves only when they differ (U1103). On an MP3 whose ID3v2 tag lacks a field that its ID3v1 trailer carries, mutagen merges the v1 value into what it reads, so a write of that same value compares equal and nothing is saved: the v2 tag stays without the field. Before U1103 the save wrote it into v2.

**Measured cost.** Driven on fixtures: a v1 only MP3 given `title` "Hello" kept no ID3v2; an MP3 with v2 lacking TCON and a v1 genre "House" given genre "House" kept no TCON. Whether rekordbox reads a v1 genre or title was not measured, and no verb that writes a value equal to a v1 only one was driven.

**Closes when:** the comparison reads the ID3v2 frames alone (mutagen's v1 merge left out), or a test shows rekordbox reads the v1 value. Ledger only.
