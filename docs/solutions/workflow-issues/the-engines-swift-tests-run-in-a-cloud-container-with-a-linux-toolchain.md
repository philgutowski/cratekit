---
title: "The menu bar app's engine and its tests build and run in a cloud container, with a Linux Swift toolchain and four fences"
date: 2026-12-08
category: workflow-issues
module: "app/Sources/CrateEngine, app/Tests/CrateEngineTests, .github/workflows/app.yml"
problem_type: workflow_issue
component: development_workflow
severity: medium
root_cause: incorrect_assumption
resolution_type: workflow_improvement
applies_when:
  - "a cloud card changes app/ and would otherwise learn whether it compiles only from CI's macOS App job"
  - "a Swift guard needs a mutation row measured"
tags: [swift, menu-bar-app, cloud, linux, mutation]
---

# The engine's Swift tests run here

METHOD and the `cloud-unit` skill say no container compiles Swift, so a Swift
card pushes each change and reads the App job's log, and a Swift mutation row
is a pushed revert read on a run. That holds for the `CratekitBar` views
(SwiftUI and AppKit), but not for `CrateEngine`, which imports Foundation
alone but for two files, nor for its tests. U1083 built its whole engine side
against a Linux toolchain and had the App job green on its first push.

**The toolchain.** The container's proxy serves `download.swift.org`; the
Ubuntu 24.04 tarball of Swift 6.0.3
(`swift-6.0.3-release/ubuntu2404/swift-6.0.3-RELEASE/swift-6.0.3-RELEASE-ubuntu24.04.tar.gz`)
unpacks to a `usr/bin/swift` that needs no install. Keep it in the session's
scratch directory, never in the checkout.

**The fences**, on a copy of `app/` and never on the tree:

- drop `Sources/CratekitBar` and its `executable` and `executableTarget` lines
  from `Package.swift`;
- wrap `MenuBarMark.swift` and `MenuBarMarkTests.swift` whole in
  `#if canImport(AppKit)`;
- wrap `Pairing.swift`'s `CoreGraphics` and `CoreImage` imports and its
  `PairingQR` enum in `#if canImport(CoreImage)`;
- in `StatusTests.swift` fence `import AppKit` and the one `NSImage`
  assertion, and in `SwipeTests.swift` fence `import CoreImage` and make
  `scanned` return its payload without CoreImage.

Then `swift build --build-tests` and `swift test --skip-build` run every
other engine test, 218 at U1083's base. `testOutputLargerThanAPipeBufferIsReadWhole`
fails now and then on Linux, a pipe timing, and passes alone.

**What it does not prove.** The views still compile only on the App job, and
a Foundation difference between the platforms (date formatting, locale) can
pass here and fail there, so the App job stays the gate. A mutation row
measured here says so in its table (`docs/mutation/u1083-swift.md`).
