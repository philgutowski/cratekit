# U1089 Swift mutation rows, measured on a Linux toolchain

Three rows on the menu bar app's engine (`app/Sources/CrateEngine/`), each a
mutation of the fenced Linux copy that
`docs/solutions/workflow-issues/the-engines-swift-tests-run-in-a-cloud-container-with-a-linux-toolchain.md`
describes, built with Swift 6.0.3 and its 283 engine tests run whole, at
`180ed8956`. Not the App job on macOS, so a Foundation difference between the
platforms is not measured here; the App job reads the unmutated tree on the
pull request.

| row | mutation | failures |
|---|---|---|
| SW1 | `GateCall.decide` sends no `calls to continue`: `var arguments = screen.callArguments + [` becomes `var arguments = [` | 1 (killed) |
| SW2 | `GateSession` never opens the run's next gate: `next != screen.name` becomes `next != next` | 2 (killed) |
| SW3 | `SyncPairs.of` reads no pairs off the pass: the `pairs` key read as `nopairs` | 1 (killed) |
| null | no change | 0 |

Each row was made on a fresh copy of the tree, so no row's restore is in question.
