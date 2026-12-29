# U1245, the icon's place and the launch's look at it, measured with a Linux Swift toolchain

No Python guard changed, so `scripts/mutate.py`, which drives pytest, has no row here. The
guards are Swift, in `app/Sources/CrateEngine/IconPlace.swift`, and were measured on fenced
copies of `app/` with a Swift 6.0.3 toolchain in the container
(`docs/solutions/workflow-issues/the-engines-swift-tests-run-in-a-cloud-container-with-a-linux-toolchain.md`):
each row's one textual change, asserted to occur exactly once, applied to a copy alone, built,
`IconPlaceTests` run (17 tests; a row that killed none there would have run all 348), the failing
cases read off the log, and the file restored and checked; git was never invoked on the tree.
Code as at `ffb1b5524`, the review fix commit. Baseline: 348 tests, none failing.

A small card that writes nothing, so a small table on the new guards. The delegate and the views
build only on the App workflow and have no row: they hold no arithmetic.

Result: 12 of 12 killed; the null control, over all 348 tests, killed 0.

| Row | The guard reverted | Result | Killed by |
|---|---|---|---|
| NULL_CONTROL | a comment added, a semantically empty change | survived, 0 | none |
| M1_notch_never_read | shown: an icon in the notch's columns counts as shown | killed, 6 | `testAFrameThatCannotBeReadIsNeverHidden`, `testAMenuBarThatHidesItselfIsItsOwnDisplaysWhereTwoAreStacked`, `testAMenuBarThatHidesItselfIsReadByItsColumn`, `testASecondDisplayIsReadAgainstItsOwnFrame`, `testAnIconUnderTheNotchIsHidden`, `testMostOfTheIconDecidesAtTheNotchsEdge` |
| M2_off_the_display_shown | shown: an icon on no display counts as shown | killed, 1 | `testAnIconOffTheDisplayIsHidden` |
| M3_unread_frame_kept | read: an empty frame is read as a place | killed, 1 | `testAFrameThatCannotBeReadIsNeverHidden` |
| M4_no_frame_reads_hidden | read: no frame, or no display, reads as hidden | killed, 1 | `testAFrameThatCannotBeReadIsNeverHidden` |
| M5_every_icon_must_show | read: an icon on two menu bars must be seen on both | killed, 1 | `testOneIconSeenOnAnyMenuBarIsEnough` |
| M6_notch_from_zero | notch: its left edge ignores where the display starts | killed, 1 | `testASecondDisplayIsReadAgainstItsOwnFrame` |
| M7_stacked_display_wins | shown: an icon just above a display is read as the one stacked over it | killed, 2 | `testAMenuBarThatHidesItselfIsItsOwnDisplaysWhereTwoAreStacked`, `testAMenuBarThatHidesItselfIsReadByItsColumn` |
| M8_hidden_never_reset | take: a seen or unread look does not break the run of hidden ones | killed, 1 | `testTheWatchShowsOnlyAnIconHiddenThreeTimesInARow` |
| M9_unknown_counts_as_hidden | take: a look that could not read the place counts toward hidden | killed, 2 | `testTheWatchShowsOnlyAnIconHiddenThreeTimesInARow`, `testTheWatchStopsSilentlyOnAnIconSeenOrUnread` |
| M10_one_look_is_enough | agree: one hidden look opens the window | killed, 1 | `testTheWatchShowsOnlyAnIconHiddenThreeTimesInARow` |
| M11_right_area_by_its_origin | notch: its right edge is read off the area's own origin | killed, 1 | `testASecondDisplayIsReadAgainstItsOwnFrame` |
| M12_overlapping_areas_trap | notch: areas that leave no gap still make a range | killed, 1 | `testAreasThatMeetOrStandAloneAreNoNotch` |
