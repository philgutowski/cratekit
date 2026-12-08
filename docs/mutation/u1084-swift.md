# U1084, the tailnet name guards, measured with a Linux Swift toolchain

No Python guard changed, so `scripts/mutate.py`, which drives pytest, has no row here. The
guards are Swift, in `app/Sources/CrateEngine/Tailscale.swift`, and were measured on a fenced
copy of `app/` with a Swift 6.0.3 toolchain in the container
(`docs/solutions/workflow-issues/the-engines-swift-tests-run-in-a-cloud-container-with-a-linux-toolchain.md`):
each row's one textual change, asserted to occur exactly once, applied to the copy alone,
`swift build --build-tests` and `swift test --skip-build` run, the failing test cases read off
the log, and the file restored and checked byte for byte; git was never invoked on the tree.
Code as at `bc8f9690e`, the review fix commit. Baseline: 272 tests, none failing.

A small card that writes nothing, so a small table on the new guards: the DNS label read, the
`localhost` refusal, the order of the two names, the unnamed phone's word, and the capital.

Result: 6 of 6 killed; the null control killed 0.

| Row | The guard reverted | Result | Killed by |
|---|---|---|---|
| NULL_CONTROL | a comment added, a semantically empty change | survived, 0 | none |
| N1_dns_label_ignored | TailscaleStatus.name: the MagicDNS label is never read, U1079's read | killed, 2 | `testAnIPhoneOffTheTailnetIsNamedByItsDNSLabelNeverLocalhost`, `testTheDNSLabelIsTheFirstLabelWithoutTheTrailingDot` |
| N2_localhost_named | TailscaleStatus.isLocalhost: localhost counts as a name | killed, 1 | `testAnIPhoneOffTheTailnetIsNamedByItsDNSLabelNeverLocalhost` |
| N3_host_before_dns | TailscaleStatus.name: the host name read before the MagicDNS label | killed, 1 | `testAnIPhoneOffTheTailnetIsNamedByItsDNSLabelNeverLocalhost` |
| N4_unnamed_phone_said_as_device | TailscaleStatus.name: an iOS peer named by localhost alone is said as a device | killed, 2 | `testAnIPhoneOffTheTailnetIsNamedByItsDNSLabelNeverLocalhost`, `testTheDNSLabelIsTheFirstLabelWithoutTheTrailingDot` |
| N5_opening_left_lowercase | PhoneReach.opening: a sentence opening with an unnamed phone keeps its lower case a | killed, 2 | `testAnIPhoneOffTheTailnetIsNamedByItsDNSLabelNeverLocalhost`, `testTheDNSLabelIsTheFirstLabelWithoutTheTrailingDot` |
| N6_any_name_capitalised | PhoneReach.opening: any list opening a sentence takes a capital | killed, 4 | `testAPhoneAwayFourDaysWithItsPeerOfflineSaysHowToReconnect`, `testAnIPhoneOffTheTailnetIsNamedByItsDNSLabelNeverLocalhost`, `testTheDNSLabelIsTheFirstLabelWithoutTheTrailingDot`, `testTwoPhonesOfflineAreEachNamedAndNoneGuessed` |

Two `CrateRunnerTests` process tests that read a pipe (`testOutputLargerThanAPipeBufferIsReadWhole`
on N1, `testAnEnvelopeOnStdoutIsDecoded` on N5 and on the run after the last row) failed while the
Python battery ran beside the driver; neither touches the rows' code, both are the pipe timing the
solutions entry names, and each row is killed by its `PhoneReachTests` cases alone.

A first pass at the review's head had a row removing the trailing dot strip in `label`: it
survived as an equivalent mutant, since splitting at the first dot already drops a trailing dot.
The review found the same, so the fix round removed that code and its whitespace trim, and the
row was replaced by N3, the name order the review found unpinned.
