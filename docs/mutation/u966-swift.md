# U966, the Swift guards, measured on the App workflow

No container compiles Swift, so `scripts/mutate.py` cannot measure the guards
the status path added under `app/Sources/CrateEngine/`. Each was reverted
alone in its own pushed commit on `cloud/1085-the-menu-bar-app-shows-whether-c`
and read on the App workflow's push run on that commit; a row is killed when
the run failed at its Test step, and the tests named are the ones the log
reports as failed. Rows M1 to M3 were reverted on `e423052f`. Rows M4 to M12
were first pushed as a chain (runs 45598153535 to 45598414143), each carrying
the earlier rows' changes in other files, so that pass is void; they were
pushed again, each differing from the clean base `c02fa404` by its one change
in one file (`git diff --stat` checked for every row), and every guard was
restored byte for byte at `a43c93a5` (run 46470397127, green, 62 tests).

| Row | The guard reverted | Commit | Run | Result | Killed by |
|---|---|---|---|---|---|
| M1_unknown_word_read_ok | an `attention` word the app does not know shows the ok icon | `29bcbd8b` | 45598054961 | killed | `testAnUnknownAttentionWordReadsFailNamingTheWord` |
| M2_failure_keeps_current | a failed call leaves the last reading as current | `82035b4c` | 45598088859 | killed | `testAFailedCallKeepsTheLastReadingLabelledWithItsTime`, `testTheRefresherKeepsTheLastReadingThroughAFailure` |
| M3_failed_icon_last_word | after a failed call the icon shows the last good reading's word | `96f3199c` | 45598119986 | killed | `testAFailedCallKeepsTheLastReadingLabelledWithItsTime`, `testTheRefresherKeepsTheLastReadingThroughAFailure` |
| M4_no_single_flight | a refresh while a call runs starts another call | `610929de` | 46470022281 | killed | `testOverlappingRefreshesRunOneCall` |
| M5_unreadable_not_read | a source's unreadable object is not read as unreadable | `a68574dd` | 46470061921 | killed | `testEachAttentionFixtureMapsToItsIcon`, `testTheFailFixtureShowsEachUnreadableSourceWithItsMessage`, `testEachSourceCarriesItsUnreadableMessage` |
| M6_version_unchecked | a glance of another version is decoded as version 1 | `779b4116` | 46470103750 | killed | `testAGlanceOfAnotherVersionIsRefusedByName`, `testEachFailedCallIsAFailureWithItsMessage` |
| M7_missing_key_read_as_null | an absent required key reads as null | `6d372c77` | 46470143020 | killed | `testAPortionMissingItsAgeIsMalformedButANullAgeIsNone`, `testEveryRequiredKeyIsRequired` |
| M8_nonzero_exit_read | an envelope with a non zero exit is read as a reading | `5272945c` | 46470186884 | killed | `testEachFailedCallIsAFailureWithItsMessage` |
| M9_old_mark_dropped | an old gate is not marked old | `088b8a21` | 46470228968 | killed | `testTheGateFixtureListsEachGateItsAgeItsWriteAndTheOldOne`, `testTheMenuListsEachSourceInOrder` |
| M10_writes_database_unsaid | a gate that writes the database says it writes none | `670e5c0e` | 46470272766 | killed | `testTheGateFixtureListsEachGateItsAgeItsWriteAndTheOldOne`, `testTheMenuListsEachSourceInOrder` |
| M11_reading_untimed | the current reading does not say when it was read | `61d48520` | 46470312920 | killed | `testTheCurrentReadingSaysWhenItWasRead` |
| M12_other_unreadable_dropped | an unreadable key the app does not know is dropped | `e38ec0b5` | 46470354863 | killed | `testAKeyThisAppDoesNotKnowIsSaidWhenItCouldNotBeRead` |

**12 of 12 killed.**

The `swipe` key and the `swipes-waiting` word were added after this table,
when `main`'s U1009 gave the glance both. Their decoding and their menu lines
are tested (`testSwipeFactsShowEachPhoneWhyTheyWaitAndTheLastApply`,
`testEachSwipeReasonIsSaidAndAnUnknownOneIsMarked`,
`testASwipeObjectMissingAKeyIsMalformed`, and the `status_swipes_waiting`
fixture) but carry no row: M5 and M7 already read the shared decoder paths
they go through.
