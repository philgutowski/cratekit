---
title: Sift says now on the answer the file's level gives, so a track moved by hand in rekordbox reads now on the wrong band, and one moved on the account is spoken as not checked by you
found: at the review of #2032, U1247, 2026-12-29.
issue: yes
---

**The mechanism.** The deal sends `vocals` and `energy_band` from the levels in the track's file. Neither reads the playlist that holds the track or its My Tag, and the deal says nothing of a band a person set anywhere but on a phone. The phone draws both as the current answer.

**Measured cost.** On a disposable library a track moved from Low to High with a stand in for a move made in rekordbox was dealt `energy_band: low` with no hand answer, which the page marks "now" on Low while the track sits in High. A `vox` tag taken off by hand has the same shape and was not driven. rekordbox itself was not driven, since a cloud session never runs it. A track moved from Low to High by the account mirror was dealt `energy_band: high` with no hand answer, so the word is true but a screen reader hears "High, current, not checked by you", when a person did set it. The person may answer again, which does no harm. A band set at the Mac by `crate tag energy` (U1244) has that shape too, read from the source and not driven: the file carries the hand mark, `deal_cli.hand_energy` reads only the phone's answers and the Peak mark, so the band reads "now" and not "by hand". Before U1247 the word was "model", which named the file's level.

**Closes when:** the deal carries the answer the track is really filed under, and whether a person set it, and the phone draws those, an old pack still drawing. It earns an issue as the product saying something false.
