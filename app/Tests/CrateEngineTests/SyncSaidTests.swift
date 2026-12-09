import Foundation
import XCTest

@testable import CrateEngine

/// A pass in plain words (U1082): the step in the menu, how it ended, the
/// window's ending with its Details, and the watch that notifies, read
/// without a screen over the `sync_land_*` fixtures the real verb wrote.
final class SyncSaidTests: XCTestCase {
    static let noon = StatusTests.noon

    static func ending(_ name: String) throws -> SyncEnding {
        SyncEnding(try read(name))
    }

    static func read(_ name: String, edit: ((inout [String: Any]) -> Void)? = nil) throws -> VerbResult {
        var data = try Fixtures.data(name)
        if let edit {
            var object = try XCTUnwrap(JSONSerialization.jsonObject(with: data) as? [String: Any])
            edit(&object)
            data = try JSONSerialization.data(withJSONObject: object)
        }
        let code = try XCTUnwrap(JSONDecoder().decode(JSONValue.self, from: data)["exit_code"]?.numberValue)
        return CrateRunner.read(data, status: Int32(code), stderr: "")
    }

    static func events() throws -> [String] {
        try JSONDecoder().decode([String].self, from: Fixtures.data("sync_land_progress"))
    }

    static func state(_ glance: Glance) -> StatusState {
        StatusState.initial.recording(.reading(glance), at: noon)
    }

    /// Every word a title or notice must never carry.
    static func assertPlain(_ text: String, file: StaticString = #filePath, line: UInt = #line) {
        XCTAssertFalse(text.contains("crate ") || text.contains("--"), text, file: file, line: line)
        XCTAssertFalse(text.contains("fixture") || text.contains("exit"), text, file: file, line: line)
        for word in text.split(separator: " ") {
            XCTAssertFalse(MenuSummary.looksInternal(String(word)), "\(word) in \(text)", file: file, line: line)
        }
    }

    // MARK: the step in the menu

    func testTheSyncTitleFollowsEachProgressEventWithinTheLimit() throws {
        var progress = SyncProgress()
        var titles: [String] = []
        for line in try Self.events() {
            progress.read(line)
            let made = MenuSummary.of(
                Self.state(try StatusTests.glance()), syncRunning: true, progress: progress, now: Self.noon)
            XCTAssertFalse(made.syncEnabled)
            XCTAssertLessThanOrEqual(made.sync.count, MenuSummary.titleLimit, made.sync)
            Self.assertPlain(made.sync)
            titles.append(made.sync)
        }
        XCTAssertEqual(titles.first, "Sync: step 1 of 12, checking the Mac")
        XCTAssertTrue(titles.contains("Sync: step 3 of 12, listing the playlists, 2 of 2"), "\(titles)")
        XCTAssertTrue(titles.contains("Sync: step 5 of 12, downloading"), "\(titles)")
        XCTAssertTrue(titles.contains { $0.hasPrefix("Sync: step 5 of 12, downloading, ") }, "\(titles)")
        XCTAssertTrue(titles.contains("Sync: step 12 of 12, preparing the landing"), "\(titles)")
        XCTAssertEqual(
            MenuSummary.of(Self.state(try StatusTests.glance()), syncRunning: true, now: Self.noon).sync,
            "Sync: starting")
    }

    func testAStepTheAppDoesNotKnowIsSaidByItsNumberAlone() {
        var progress = SyncProgress()
        progress.read(#"{"schema": "progress/1", "kind": "step", "index": 3, "of": 13, "name": "reticulate"}"#)
        XCTAssertEqual(SyncWords.title(progress), "Sync: step 3 of 13")
        progress.read("not an event")
        XCTAssertEqual(SyncWords.title(progress), "Sync: step 3 of 13", "a line it cannot read changes nothing")
        XCTAssertTrue(SyncWords.lines(progress).contains { $0.kind == .problem })
    }

    func testAJobOfAnotherStepAddsNoCounts() {
        var progress = SyncProgress()
        progress.read(#"{"schema": "progress/1", "kind": "step", "index": 5, "of": 12, "name": "download"}"#)
        progress.read(#"{"schema": "progress/1", "kind": "job", "job_id": "j", "step": "intake", "state": "running", "progress": {"total": 14, "settled": 2}}"#)
        XCTAssertEqual(SyncWords.title(progress), "Sync: step 5 of 12, downloading")
        progress.read(#"{"schema": "progress/1", "kind": "job", "job_id": "j", "step": "download", "state": "running", "progress": {"total": 14, "settled": 2}}"#)
        XCTAssertEqual(SyncWords.title(progress), "Sync: step 5 of 12, downloading, 2 of 14")
        XCTAssertEqual(SyncWords.lines(progress).first?.text, "Syncing, step 5 of 12, downloading")
        XCTAssertTrue(SyncWords.lines(progress).contains(MenuLine(.item, "2 of 14 done")))
    }

    func testEveryStepHasAPlainWord() {
        // sync_land.PAIRED_STEPS: the twelve, then the pair step (U1089).
        XCTAssertEqual(SyncWords.steps.count, 13)
        for (_, word) in SyncWords.steps { Self.assertPlain(word) }
    }

    // MARK: the verdict

    func testTheVerdictNamesTheWork() throws {
        var progress = SyncProgress()
        progress.read(#"{"schema": "progress/1", "kind": "step", "index": 3, "of": 12, "name": "intake"}"#)
        let quiet = Self.state(try StatusTests.glance())
        let syncing = MenuSummary.of(quiet, syncRunning: true, progress: progress, now: Self.noon)
        XCTAssertEqual(syncing.verdict, "Working: syncing, step 3 of 12")
        XCTAssertEqual(syncing.tone, .working)
        XCTAssertEqual(syncing.label, "Cratekit: Working: syncing, step 3 of 12")
        let backup = try StatusTests.glance([
            "jobs_running": #"[{"job_id": "job-1", "verb": "backup.run", "state": "running"}]"#,
        ])
        XCTAssertEqual(MenuSummary.of(Self.state(backup), now: Self.noon).verdict, "Working: a backup is running")
        let other = try StatusTests.glance([
            "jobs_running": #"[{"job_id": "job-1", "verb": "intake.tidal", "state": "running"}]"#,
        ])
        XCTAssertEqual(MenuSummary.of(Self.state(other), now: Self.noon).verdict, "Working: a job is running")
    }

    // MARK: how the last sync ended

    func testEachEndingSaysItsLastSyncLineAndWhetherItNeedsYou() throws {
        let quiet = Self.state(try StatusTests.glance())
        let cases: [(String, String, Bool)] = [
            ("sync_land_nothing", "Last sync: nothing new, 5 min ago", false),
            ("sync_land_gate", "Last sync: waiting for your approval, 5 min ago", false),
            ("sync_land_acknowledgment", "Last sync: waiting for your approval, 5 min ago", false),
            ("sync_land_refused", "Last sync: stopped, rekordbox is open, 5 min ago", true),
            ("sync_land_open_passes", "Last sync: stopped, earlier passes are open, 5 min ago", true),
        ]
        for (fixture, line, stopped) in cases {
            let ending = try Self.ending(fixture)
            let made = MenuSummary.of(
                quiet, pending: MenuSummary.pending(after: ending),
                lastSync: LastSync(ending, at: Self.noon.addingTimeInterval(-300)), now: Self.noon)
            XCTAssertEqual(made.lastSync, MenuAction(line, .window(.sync)), fixture)
            XCTAssertTrue(made.titles.contains(line), fixture)
            XCTAssertEqual(made.needsYou.contains(MenuSummary.stoppedSync), stopped, fixture)
            if stopped {
                XCTAssertEqual(made.verdict, "Needs you: a stopped sync", fixture)
                XCTAssertEqual(made.count, 1, fixture)
            }
            for title in made.titles { XCTAssertLessThanOrEqual(title.count, MenuSummary.titleLimit, title) }
            // The next pass starting clears both.
            let next = MenuSummary.of(
                quiet, syncRunning: true, pending: [], progress: SyncProgress(),
                lastSync: LastSync(ending, at: Self.noon), now: Self.noon)
            XCTAssertNil(next.lastSync, fixture)
            XCTAssertFalse(next.needsYou.contains(MenuSummary.stoppedSync), fixture)
        }
        // The landing's stop keeps the glance's one action and adds none;
        // the acknowledgment keeps today's one.
        XCTAssertEqual(MenuSummary.pending(after: try Self.ending("sync_land_gate")), [])
        XCTAssertEqual(
            MenuSummary.pending(after: try Self.ending("sync_land_acknowledgment")).map(\.title),
            ["Confirm the backups are recent..."])
        let failed = SyncEnding(.launchFailed("no such file"))
        XCTAssertEqual(failed.lastWords, "failed")
        XCTAssertEqual(MenuSummary.pending(after: failed), [MenuSummary.stoppedSync])
        XCTAssertEqual(
            LastSync(failed, at: Self.noon.addingTimeInterval(-7_300)).action(now: Self.noon).title,
            "Last sync: failed, 2 h ago")
    }

    func testANoOpThatFailedOrWarnedIsNeverSaidAsNothingNew() throws {
        let result = try Self.read("sync_land_nothing") { object in
            var data = object["data"] as! [String: Any]
            var checks = data["checks"] as! [[String: Any]]
            checks.append([
                "key": "sync.land.left-open", "title": "left open", "status": "fail",
                "detail": "1 intake job(s) this pass does not drive are still open", "remedy": NSNull(),
            ])
            data["checks"] = checks
            object["data"] = data
            object["warnings"] = [["code": "sync-land-intake-left-open", "message": "1 open intake job(s) outside this pass: id-1"]]
        }
        let ending = SyncEnding(result)
        guard case .nothingToLand(_, let warnings, _) = ending else { return XCTFail("\(ending)") }
        XCTAssertEqual(warnings.count, 2)
        XCTAssertEqual(ending.lastWords, "nothing landed, 2 warnings")
        XCTAssertEqual(SyncWatch.notice(ending).title, "Cratekit: sync finished, nothing landed")
        let details = ending.windowLines.filter { $0.kind == .detail }.map(\.text)
        XCTAssertTrue(details.contains("left open: 1 intake job(s) this pass does not drive are still open"), "\(details)")
        XCTAssertTrue(details.contains("1 open intake job(s) outside this pass: id-1"), "\(details)")
        XCTAssertEqual(ending.windowLines.first?.text, "Nothing landed, and the pass reported 2 warnings.")
    }

    // MARK: the window

    func testTheWindowOpensWithAPlainSentenceAndFoldsTheEngineUnderDetails() throws {
        for fixture in ["sync_land_gate", "sync_land_refused", "sync_land_acknowledgment", "sync_land_open_passes"] {
            let ending = try Self.ending(fixture)
            let lines = ending.windowLines
            let shown = lines.filter { $0.kind != .detail }
            XCTAssertFalse(shown.isEmpty, fixture)
            for line in shown { Self.assertPlain(line.text) }
            // Every line the engine's ending carries is still there, under Details.
            XCTAssertEqual(lines.filter { $0.kind == .detail }.suffix(ending.lines.count).map(\.text), ending.lines.map(\.text), fixture)
        }
        let gate = try Self.ending("sync_land_gate").windowLines.filter { $0.kind != .detail }.map(\.text)
        XCTAssertEqual(gate, [
            "The sync is ready to land and waits for your approval.",
            "Open the Landing approval to read the plan and approve it.",
        ])
        let refused = try Self.ending("sync_land_refused").windowLines
        XCTAssertEqual(refused.filter { $0.kind != .detail }.map(\.text), [
            "The sync stopped because rekordbox is open.", "Quit rekordbox, then sync again.",
        ])
        XCTAssertTrue(refused.contains { $0.kind == .detail && $0.text.contains("21") }, "the exit status is kept")
    }

    func testAnUnknownRefusalSaysItsMessageOnlyWhenPlain() throws {
        let plain = SyncEnding.refused(
            message: "the account is busy", steps: [], status: 1, passRun: nil, reason: "other")
        XCTAssertEqual(plain.said.sentence, "The sync stopped: the account is busy.")
        let stopped = SyncEnding.refused(message: "the account is busy.", steps: [], status: 1, passRun: nil, reason: "other")
        XCTAssertEqual(stopped.said.sentence, "The sync stopped: the account is busy.")
        let coded = SyncEnding.refused(
            message: "crate sync land is refused under run id-abc123def", steps: [], status: 1, passRun: nil, reason: "other")
        XCTAssertEqual(coded.said.sentence, "The sync stopped.")
        XCTAssertEqual(coded.lastWords, "stopped")
    }

    func testARefusalWrappedInAnotherIsReadByItsInnerReason() throws {
        let result = try Self.read("sync_land_refused") { object in
            var cause = object["cause"] as! [String: Any]
            let inner = cause
            cause["reason"] = "refused-by-policy"
            cause["inner"] = inner
            object["cause"] = cause
        }
        XCTAssertEqual(SyncEnding(result).lastWords, "stopped, rekordbox is open")
    }

    // MARK: the watch

    static func glance(gates: [String] = [], night: String = "null") throws -> Glance {
        try StatusTests.glance(["gates": "[" + gates.joined(separator: ", ") + "]", "night": night])
    }

    static func landing(_ run: String, old: Bool = false) -> String {
        MenuSummaryTests.gate(run, verb: "intake.land", gate: "intake.land.native",
                              title: "Landing approval", ago: 60, old: old)
    }

    static let stoppedNight = """
        {"outcome": "stopped", "line": "night of 2026-12-01, run at 03:17: stopped, provider-held: the streaming provider is busy; spent 0",
         "gate_run": null, "pass_run": null, "staging": null}
        """

    func testAPassThatEndsPostsItsOneNoticeAndTheNextPassClearsIt() throws {
        let quiet = try Self.glance()
        for (fixture, title) in [
            ("sync_land_nothing", "Cratekit: sync finished, nothing new"),
            ("sync_land_acknowledgment", "Cratekit: the sync is waiting for your approval"),
            ("sync_land_refused", "Cratekit: the sync stopped"),
        ] {
            var watch = SyncWatch()
            XCTAssertEqual(watch.read(quiet, sync: .idle), [], "the first reading posts nothing")
            XCTAssertEqual(watch.read(quiet, sync: SyncSeen(running: true, ended: 0, ending: nil)), [])
            let ending = try Self.ending(fixture)
            let ended = SyncSeen(running: false, ended: 1, ending: ending)
            let steps = watch.read(quiet, sync: ended)
            guard case .notify(let notice)? = steps.first, steps.count == 1 else { return XCTFail("\(steps)") }
            XCTAssertEqual(notice.title, title)
            XCTAssertEqual(notice.identifier, SyncNotice.passIdentifier)
            Self.assertPlain(notice.title)
            Self.assertPlain(notice.body)
            XCTAssertEqual(watch.read(quiet, sync: ended), [], "the same state read twice posts once")
            XCTAssertEqual(
                watch.read(quiet, sync: SyncSeen(running: true, ended: 1, ending: nil)),
                [.clear(SyncNotice.passIdentifier)])
        }
        let refused = SyncWatch.notice(try Self.ending("sync_land_refused"))
        XCTAssertEqual(refused.body, "The sync stopped because rekordbox is open. Quit rekordbox, then sync again.")
    }

    func testAPassThatLeftTracksBehindNamesTheCountInItsNotice() throws {
        // U1088: the count is read off the summary, and said only above zero.
        let result = try Self.read("sync_land_gate") { object in
            var data = object["data"] as! [String: Any]
            var summary = data["summary"] as! [String: Any]
            summary["leftovers"] = 3
            data["summary"] = summary
            object["data"] = data
        }
        XCTAssertEqual(SyncEnding.leftovers(result), 3)
        XCTAssertEqual(SyncEnding.leftovers(try Self.read("sync_land_gate")), 0)
        let gate = SyncEnding(result)
        var watch = SyncWatch()
        _ = watch.read(try Self.glance(), sync: .idle)
        let steps = watch.read(try Self.glance(), sync: SyncSeen(running: false, ended: 1, ending: gate, leftovers: 3))
        guard case .notify(let notice)? = steps.first else { return XCTFail("\(steps)") }
        XCTAssertTrue(notice.body.hasSuffix("3 tracks were left behind, refused for good or waiting on a question."), notice.body)
        Self.assertPlain(notice.body)
        XCTAssertEqual(SyncWatch.leftSaid(1), "1 track was left behind, refused for good or waiting on a question.")
        XCTAssertNil(SyncWatch.leftSaid(0))
        XCTAssertEqual(SyncWatch.notice(gate, leftovers: 0), SyncWatch.notice(gate))
    }

    func testThePassesOwnLandingIsNotNotifiedTwiceAndItsAnswerClearsIt() throws {
        var watch = SyncWatch()
        _ = watch.read(try Self.glance(), sync: .idle)
        let gate = try Self.ending("sync_land_gate")
        guard case .atGate(_, let run, _, _, _) = gate else { return XCTFail("\(gate)") }
        let steps = watch.read(try Self.glance(gates: [Self.landing(run)]),
                               sync: SyncSeen(running: false, ended: 1, ending: gate))
        XCTAssertEqual(steps.count, 1, "\(steps)")
        XCTAssertEqual(steps.first, .notify(SyncWatch.notice(gate)))
        XCTAssertEqual(watch.read(try Self.glance(), sync: SyncSeen(running: false, ended: 1, ending: gate)),
                       [.clear(SyncNotice.passIdentifier)])
    }

    func testTheLandingSeenBeforeOrAfterTheEndingIsSaidOnceByThePass() throws {
        let gate = try Self.ending("sync_land_gate")
        guard case .atGate(_, let run, _, _, _) = gate else { return XCTFail("\(gate)") }
        let ended = SyncSeen(running: false, ended: 1, ending: gate)
        // Read while the pass still ran: an approval notice, which the pass's replaces.
        var early = SyncWatch()
        _ = early.read(try Self.glance(), sync: .idle)
        XCTAssertEqual(early.read(try Self.glance(gates: [Self.landing(run)]),
                                  sync: SyncSeen(running: true, ended: 0, ending: nil)).count, 1)
        XCTAssertEqual(early.read(try Self.glance(gates: [Self.landing(run)]), sync: ended),
                       [.clear(SyncNotice.approvalIdentifier(run)), .notify(SyncWatch.notice(gate))])
        // The gates unreadable when the pass ended, then read: no second notice.
        var late = SyncWatch()
        _ = late.read(try Self.glance(), sync: .idle)
        let unread = try StatusTests.glance(["gates": #"{"unreadable": "the run store could not be read"}"#])
        XCTAssertEqual(late.read(unread, sync: ended), [.notify(SyncWatch.notice(gate))])
        XCTAssertEqual(late.read(try Self.glance(gates: [Self.landing(run)]), sync: ended), [])
    }

    func testAnotherApprovalArrivingAsAPassEndsIsStillNotified() throws {
        var watch = SyncWatch()
        _ = watch.read(try Self.glance(), sync: .idle)
        let refused = try Self.ending("sync_land_refused")
        let steps = watch.read(try Self.glance(gates: [Self.landing("id-night-9")]),
                               sync: SyncSeen(running: false, ended: 1, ending: refused))
        XCTAssertEqual(steps.count, 2, "\(steps)")
        XCTAssertTrue(steps.contains { if case .notify(let one) = $0 { return one.identifier == SyncNotice.approvalIdentifier("id-night-9") } else { return false } })
    }

    func testANewApprovalPostsOneAndItsAnswerClearsIt() throws {
        var watch = SyncWatch()
        XCTAssertEqual(watch.read(try Self.glance(gates: [Self.landing("id-run-1")]), sync: .idle), [],
                       "an approval already waiting at launch is the badge's")
        let steps = watch.read(try Self.glance(gates: [Self.landing("id-run-1"), Self.landing("id-run-2")]), sync: .idle)
        guard case .notify(let notice)? = steps.first, steps.count == 1 else { return XCTFail("\(steps)") }
        XCTAssertEqual(notice.title, "Cratekit: Landing approval is waiting")
        XCTAssertEqual(notice.identifier, SyncNotice.approvalIdentifier("id-run-2"))
        XCTAssertEqual(watch.read(try Self.glance(gates: [Self.landing("id-run-1"), Self.landing("id-run-2")]), sync: .idle), [])
        XCTAssertEqual(watch.read(try Self.glance(gates: [Self.landing("id-run-1")]), sync: .idle),
                       [.clear(SyncNotice.approvalIdentifier("id-run-2"))])
    }

    func testAnApprovalTheAppOpenedOrAnOldOneIsNotNews() throws {
        var watch = SyncWatch()
        _ = watch.read(try Self.glance(), sync: .idle)
        XCTAssertEqual(watch.read(try Self.glance(gates: [Self.landing("id-run-3")]), sync: .idle,
                                  opened: ["id-run-3"]), [])
        XCTAssertEqual(watch.read(try Self.glance(gates: [Self.landing("id-run-3"), Self.landing("id-run-4", old: true)]),
                                  sync: .idle), [])
    }

    func testANightPassNewlyStoppedPostsOne() throws {
        var watch = SyncWatch()
        XCTAssertEqual(watch.read(try Self.glance(), sync: .idle), [])
        let steps = watch.read(try Self.glance(night: Self.stoppedNight), sync: .idle)
        guard case .notify(let notice)? = steps.first, steps.count == 1 else { return XCTFail("\(steps)") }
        XCTAssertEqual(notice.title, "Cratekit: the night pass stopped")
        XCTAssertEqual(notice.body, "The streaming provider is busy.")
        XCTAssertEqual(watch.read(try Self.glance(night: Self.stoppedNight), sync: .idle), [])
        XCTAssertEqual(watch.read(try Self.glance(), sync: .idle), [.clear(SyncNotice.nightIdentifier)])

        var launched = SyncWatch()
        XCTAssertEqual(launched.read(try Self.glance(night: Self.stoppedNight), sync: .idle), [],
                       "a night already stopped at launch is the badge's")
    }

    func testAnUnreadableSourcePostsAndClearsNothing() throws {
        var watch = SyncWatch()
        _ = watch.read(try Self.glance(gates: [Self.landing("id-run-1")], night: Self.stoppedNight), sync: .idle)
        let unread = try StatusTests.glance([
            "gates": #"{"unreadable": "the run store could not be read"}"#,
            "night": #"{"unreadable": "the night record could not be read"}"#,
        ])
        XCTAssertEqual(watch.read(unread, sync: .idle), [])
        XCTAssertEqual(watch.read(try Self.glance(gates: [Self.landing("id-run-1")], night: Self.stoppedNight),
                                  sync: .idle), [], "nothing was cleared, so nothing is posted again")
    }
}
