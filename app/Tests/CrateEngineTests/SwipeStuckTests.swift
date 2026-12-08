import Foundation
import XCTest

@testable import CrateEngine

/// A phone's answers stuck on the Mac (U1012): notified once per reason, an
/// apply on rekordbox quitting, and the swipe apply gate's counts first.
final class SwipeStuckTests: XCTestCase {
    private func glance(
        waiting: String = "{\"phone-1\": 2}", reason: String = "rekordbox_open",
        rekordbox: String = "\"open\"", lastApply: String = "null", jobs: String = "[]"
    ) throws -> Glance {
        try StatusTests.glance([
            "rekordbox": rekordbox,
            "jobs_running": jobs,
            "swipe": "{\"waiting\": \(waiting), \"last_apply\": \(lastApply), \"reason\": \"\(reason)\"}",
        ])
    }

    private func notified(_ steps: [SwipeWatchStep]) -> [SwipeReason] {
        steps.compactMap { step -> SwipeReason? in
            if case .notify(let notice) = step { return notice.reason }
            return nil
        }
    }

    private func applies(_ steps: [SwipeWatchStep]) -> Int {
        steps.filter { $0 == .apply }.count
    }

    // Each reason notifies once

    func testEachReasonNotifiesOnceUntilItClears() throws {
        var watch = SwipeWatch()
        let open = try glance()
        XCTAssertEqual(notified(watch.read(open, busy: false)), [.rekordboxOpen])
        XCTAssertEqual(watch.read(open, busy: false), [], "a second reading notified again")
        let stale = try glance(reason: "backup_stale")
        XCTAssertEqual(watch.read(stale, busy: false), [
            .clear(.rekordboxOpen),
            .notify(SwipeWatch.notice(.backupStale, waiting: 2)),
        ])
        XCTAssertEqual(watch.read(stale, busy: false), [])
        // The reason back after it cleared is a new episode, notified again.
        XCTAssertEqual(notified(watch.read(open, busy: false)), [.rekordboxOpen])
    }

    func testOnlyTheTwoStuckReasonsNotifyAndOnlyWithAnswersWaiting() throws {
        for reason in ["none", "needs_person", "a-newer-code"] {
            var watch = SwipeWatch()
            XCTAssertEqual(notified(watch.read(try glance(reason: reason), busy: false)), [], reason)
        }
        var watch = SwipeWatch()
        XCTAssertEqual(watch.read(try glance(waiting: "{}"), busy: false), [])
        XCTAssertEqual(watch.read(try glance(waiting: "{\"phone-1\": 0}"), busy: false), [])
    }

    func testAnAppliedRunDoesNotNotifyAndClearsTheReason() throws {
        var watch = SwipeWatch()
        _ = watch.read(try glance(), busy: false)
        let applied = try glance(
            waiting: "{}", reason: "none", rekordbox: "\"closed\"",
            lastApply: """
                {"at": "2026-12-01T10:00:00+00:00", "run_id": "r-1", "actor": "app",
                 "removed": 2, "favourited": 0, "genres": 0}
                """)
        XCTAssertEqual(watch.read(applied, busy: false), [.clear(.rekordboxOpen)])
        XCTAssertEqual(watch.read(applied, busy: false), [])
    }

    func testAnUnreadableSwipeSourceClearsNothingAndStartsNothing() throws {
        var watch = SwipeWatch()
        _ = watch.read(try glance(), busy: false)
        let unread = try StatusTests.glance([
            "rekordbox": "\"closed\"", "swipe": "{\"unreadable\": \"the answers store is locked\"}",
        ])
        XCTAssertEqual(watch.read(unread, busy: false), [])
        XCTAssertEqual(watch.notified, [.rekordboxOpen])
    }

    // Rekordbox quitting triggers one apply

    func testRekordboxQuittingTriggersOneApply() throws {
        var watch = SwipeWatch()
        XCTAssertEqual(applies(watch.read(try glance(), busy: false)), 0, "applied while rekordbox was open")
        let closed = try glance(rekordbox: "\"closed\"")
        XCTAssertEqual(applies(watch.read(closed, busy: false)), 1)
        // The run waited again, or has not ended: no second apply until
        // rekordbox is seen open and quits again.
        XCTAssertEqual(applies(watch.read(closed, busy: false)), 0)
        XCTAssertEqual(applies(watch.read(closed, busy: false)), 0)
        _ = watch.read(try glance(), busy: false)
        XCTAssertEqual(applies(watch.read(closed, busy: false)), 1)
    }

    func testAtLaunchRekordboxAlreadyClosedAppliesOnce() throws {
        var watch = SwipeWatch()
        let closed = try glance(rekordbox: "\"closed\"")
        XCTAssertEqual(applies(watch.read(closed, busy: false)), 1)
        XCTAssertEqual(applies(watch.read(closed, busy: false)), 0)
    }

    func testNoApplyUnlessTheAnswersWaitOnRekordboxAlone() throws {
        for reason in ["backup_stale", "needs_person", "none"] {
            var watch = SwipeWatch()
            XCTAssertEqual(applies(watch.read(try glance(reason: reason, rekordbox: "\"closed\""), busy: false)), 0, reason)
        }
        var watch = SwipeWatch()
        XCTAssertEqual(applies(watch.read(try glance(waiting: "{}", rekordbox: "\"closed\""), busy: false)), 0)
    }

    func testAnUnknownRekordboxOrARunningJobOrAPassHoldsTheApplyBack() throws {
        var watch = SwipeWatch()
        XCTAssertEqual(applies(watch.read(try glance(rekordbox: "\"unknown\""), busy: false)), 0)
        XCTAssertEqual(applies(watch.read(try glance(rekordbox: "{\"unreadable\": \"ps failed\"}"), busy: false)), 0)
        let job = "[{\"job_id\": \"j-1\", \"verb\": \"sync.land\", \"state\": \"running\"}]"
        XCTAssertEqual(applies(watch.read(try glance(rekordbox: "\"closed\"", jobs: job), busy: false)), 0)
        XCTAssertEqual(applies(watch.read(try glance(rekordbox: "\"closed\"", jobs: "{\"unreadable\": \"x\"}"), busy: false)), 0)
        XCTAssertEqual(applies(watch.read(try glance(rekordbox: "\"closed\""), busy: true)), 0)
        // Held back, still armed: the first reading free of them applies.
        XCTAssertEqual(applies(watch.read(try glance(rekordbox: "\"closed\""), busy: false)), 1)
    }

    // A phone approval landing first

    func testAPhoneApprovalLandingFirstClearsTheStuckStateAndStartsNoApply() throws {
        var watch = SwipeWatch()
        _ = watch.read(try glance(), busy: false)
        let approved = try glance(
            waiting: "{}", reason: "none", rekordbox: "\"closed\"",
            lastApply: """
                {"at": "2026-12-01T10:00:00+00:00", "run_id": "r-2", "actor": "phone-1",
                 "removed": 1, "favourited": 1, "genres": 0}
                """)
        XCTAssertEqual(watch.read(approved, busy: false), [.clear(.rekordboxOpen)])
        XCTAssertEqual(watch.notified, [])
    }

    // The apply's own envelope

    func testTheApplyCallIsTheEnginesOneUnattendedRunWithNoTimeout() {
        XCTAssertEqual(SwipeApplyCall.call.arguments, ["swipe", "serve", "--apply-waiting"])
        XCTAssertEqual(SwipeApplyCall.call.timeout, .infinity)
    }

    func testTheApplysOutcomeIsReadOffItsEnvelope() {
        let applied = SwipeTests.result(
            "{\"checks\": [], \"summary\": {\"run_id\": \"r-3\", \"outcome\": \"applied\", \"reason\": \"\", \"message\": \"\"}}")
        XCTAssertEqual(SwipeApplyOutcome(applied), .ran(outcome: "applied", reason: "", message: ""))
        XCTAssertEqual(SwipeApplyOutcome(applied).lines.first?.kind, .item)
        let waited = SwipeTests.result(
            "{\"checks\": [], \"summary\": {\"run_id\": \"\", \"outcome\": \"waiting\", \"reason\": \"backup-not-fresh\", \"message\": \"too old\"}}")
        XCTAssertEqual(SwipeApplyOutcome(waited).lines.first?.kind, .problem)
        // The plain reason in view, the engine's code under Details (U1083).
        XCTAssertEqual(SwipeApplyOutcome(waited).lines.first?.text,
                       "When rekordbox quit, the waiting swipes were not applied; Details says why")
        // An outcome with no reason or message promises Details nothing (round two).
        let off = SwipeTests.result(
            "{\"checks\": [], \"summary\": {\"run_id\": \"\", \"outcome\": \"off\", \"reason\": \"\", \"message\": \"\"}}")
        XCTAssertEqual(SwipeApplyOutcome(off).lines.first?.text, "When rekordbox quit, the waiting swipes were not applied")
        XCTAssertTrue(SwipeApplyOutcome(waited).lines.contains { $0.kind == .detail && $0.text.contains("backup-not-fresh") })
        guard case .failed = SwipeApplyOutcome(SwipeTests.result("{\"checks\": [], \"summary\": {}}")) else {
            return XCTFail("an envelope with no outcome read as a run")
        }
        guard case .failed = SwipeApplyOutcome(.launchFailed("no crate")) else {
            return XCTFail("a launch failure read as a run")
        }
    }

    // The swipe apply gate in the generic gate view

    /// `run show` of a run waiting at the swipe apply gate, in the shape the
    /// real verb's fixtures carry, with `shown` and `cut` as given.
    private func swipeScreen(shown: String, cut: String = "null") -> VerbResult {
        let data = """
            {"checks": [], "summary": {"run_id": "id-fixture-1", "verb": "swipe.apply",
             "open_gate": "\(GateScreen.swipeApplyGate)", "gate": {
              "name": "\(GateScreen.swipeApplyGate)", "options": ["apply", "abort"], "kind": "open",
              "prompt": "Apply these answers?", "explicit": true, "writes_database": true,
              "digest": "digest-fixture-1", "screen_missing": null, "cut": \(cut), "shown": \(shown)}}}
            """
        return CrateRunner.read(SwipeTests.envelope(data, verb: "run.show"), status: 0, stderr: "")
    }

    /// A fixture the real verb wrote, read with its own exit code.
    private func fixture(_ name: String) throws -> VerbResult {
        let data = try Fixtures.data(name)
        let code = try XCTUnwrap(JSONDecoder().decode(JSONValue.self, from: data)["exit_code"]?.numberValue)
        return CrateRunner.read(data, status: Int32(code), stderr: "")
    }

    private func screen(_ result: VerbResult) throws -> GateScreen {
        guard case .envelope(let envelope, _, _) = result else {
            throw GateScreen.ReadError.malformed("not an envelope: \(result)")
        }
        return try GateScreen.read(envelope)
    }

    static let wholeShown = """
        {"offered": ["a - one: /x/1", "a - two: /x/2"], "to finish": ["a - three: /x/3 (stopped)"],
         "favourites": ["b - four: /x/4 (into 2026-12)"], "genres": [], "vocals": ["c: yes"],
         "energy bands": ["e - five: /x/5 (high: into High)"],
         "kept": ["d (in Warmup)"], "digest": "sha256:abc"}
        """

    func testTheSwipeGateLeadsWithItsCounts() throws {
        let shown = try screen(swipeScreen(shown: Self.wholeShown))
        XCTAssertEqual(shown.counts, [
            .line(name: "remove", value: "3"), .line(name: "favourite", value: "1"),
            .line(name: "genres", value: "0"), .line(name: "vocals", value: "1"),
            .line(name: "energy", value: "1"),
        ])
        XCTAssertEqual(try screen(fixture("run_show_other_verb")).counts, [])
    }

    func testACutListIsCountedWithWhatItLeftOutAndAMissingListIsNotShown() throws {
        let cut = "{\"limit\": 10, \"lists\": {\"offered\": {\"kept\": 2, \"left_out\": 40}}}"
        let shown = try screen(swipeScreen(shown: Self.wholeShown, cut: cut))
        XCTAssertEqual(shown.counts.first, .line(name: "remove", value: "43"))
        let bare = try screen(swipeScreen(
            shown: "{\"digest\": \"sha256:abc\", \"count\": 4}",
            cut: "{\"limit\": 10, \"dropped\": [\"offered\", \"favourites\", \"genres\", \"vocals\", \"energy bands\"]}"))
        XCTAssertEqual(Set(bare.counts.map { fact -> String in
            if case .line(_, let value) = fact { return value }
            return ""
        }), ["not shown"])
    }

    func testAStaleDigestTapOnTheSwipeGateRefusesAndReloads() async throws {
        let first = swipeScreen(shown: Self.wholeShown)
        let moved = try fixture("decide_moved")
        let fake = Replies([first, moved, first])
        let made = GateSession(run: { call, _ in fake.next(call) })
        _ = await made.open("id-fixture-1")?.value
        let shown = try XCTUnwrap(made.phase.shownScreen)
        XCTAssertEqual(shown.name, GateScreen.swipeApplyGate)
        // Explicit and writing: one confirmation, on this very screen.
        guard case .needsConfirmation(let words, _) = made.answer("apply", confirmedOn: nil) else {
            return XCTFail("apply on the swipe gate asked no confirmation")
        }
        XCTAssertEqual(words.title, "Approve these swipes?")
        XCTAssertTrue(words.message.hasSuffix(" " + PlainWords.changesLibrarySentence), words.message)
        guard case .sent(let task) = made.answer("apply", confirmedOn: shown) else { return XCTFail("not sent") }
        let after = await task.value
        let decide = try XCTUnwrap(fake.seen.dropFirst().first)
        XCTAssertEqual(
            Array(decide.arguments.suffix(5)),
            ["--actor", "app", "--expect-digest", "digest-fixture-1", "--continue"])
        guard case .showing(_, let note) = after else { return XCTFail("not shown again: \(after)") }
        XCTAssertTrue(note?.said.contains("plan changed") == true)
        XCTAssertEqual(made.answersSent.count, 1)
    }
}

/// Answers each call with the next result given, keeping every call.
private final class Replies: @unchecked Sendable {
    private let lock = NSLock()
    private var queue: [VerbResult]
    private var calls: [VerbCall] = []

    init(_ queue: [VerbResult]) { self.queue = queue }

    func next(_ call: VerbCall) -> VerbResult {
        lock.lock()
        defer { lock.unlock() }
        calls.append(call)
        return queue.isEmpty ? .launchFailed("no result left") : queue.removeFirst()
    }

    var seen: [VerbCall] {
        lock.lock()
        defer { lock.unlock() }
        return calls
    }
}
