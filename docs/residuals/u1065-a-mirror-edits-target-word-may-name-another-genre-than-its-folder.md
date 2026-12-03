---
title: A mirror edit's target genre may be a word that does not name the folder it moves into
found: at review round two of #1354, U1065, 2026-12-03, one file over from the branch.
issue: no
---

**The mechanism.** `organize/mirror_edits.target_tags`, asked for the genre a
move into a NonElectronic style sub writes, answers with the first source word
the map files there or the bucket's bare name: a move into NonElectronic /
Caribbean returns `Bollywood` whatever the file's genre, and a move into
NonElectronic / Rock returns `NonElectronic`, a word the tagger's own check
refuses. U1065's genre list met the same shape and offers a folder only by a
word naming it.

**Measured cost.** The function was driven on the shipped taxonomy by the
review; an account mirror edit end to end was not, so whether that word
reaches a file's genre tag is unmeasured. If it does, a track gets a genre
nobody gave it.

**Closes when:** a card drives a mirror edit into a NonElectronic style sub on
a disposable library and either shows the word never reaches the file or makes
`target_tags` choose a word naming the folder, as `swipe.genres.folders` does.
Ledger only until driven; it earns an issue if the drive shows a file written.
