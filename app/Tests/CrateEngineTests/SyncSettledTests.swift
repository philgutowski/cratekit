import Foundation
import XCTest

@testable import CrateEngine

/// How the landing a pass stopped at ended (U1106): the app's own Approve
/// or Dismiss read off the answer's envelope, a refusal named under the
/// ending that still waits, and a gate answered elsewhere, or a pair gate
/// no longer waiting, read at the next good status reading.
final class SyncSettledTests: XCTestCase {
    static let noon = StatusTests.noon
    static let gate = SyncEnding.landingGate

    /// The pass that stopped at its landing, the real verb's fixture.
    static func atGate() throws -> SyncEnding {
        let ending = try SyncSaidTests.ending("sync_land_gate")
        guard case .atGate(_, "land-run", _, _, _) = ending else {
            throw XCTSkip("the fixture no longer stops at land-run: \(ending)")
        }
        return ending
    }

    static func pairs(_ run: String = "run-pairs") -> SyncPairs {
        SyncPairs(state: SyncPairs.waitingState, waiting: 2, run: run, gate: "sync.pair.rekordbox")
    }

    /// A pass at its landing with two playlist pairs waiting too.
    static func atGateWithPairs() -> SyncEnding {
        .atGate(gate: gate, run: "land-run", rehearsal: "skipped", steps: [], pairs: pairs())
    }

    /// `run decide`'s envelope after the continued verb ended.
    static func decided(_ data: String = #"{"totals": {"count": 1, "landed": 1, "added": 1}}"#,
                        outcome: String = "ok", cause: String = "null", status: Int32 = 0) -> VerbResult {
        let text = """
            {"envelope": 1, "schema": "review_set/1", "verb": "intake.land", "run_id": "land-run",
             "outcome": "\(outcome)", "exit_code": \(status), "started": "2026-01-01T00:00:00+00:00",
             "ended": "2026-01-01T00:00:00+00:00", "pending_human_action": null, "cause": \(cause),
             "warnings": [], "resumable": false, "data": \(data)}
            """
        return CrateRunner.read(Data(text.utf8), status: status, stderr: "")
    }

    static func cause(_ reason: String, message: String = "the guarded writer refused the commit",
                      detail: String = "{}") -> String {
        """
        {"code": 30, "detail": \(detail), "inner": null, "message": "\(message)", "origin": ["cli"],
         "reason": "\(reason)", "remediation": {"doc": null, "remedy": null, "steps": []},
         "retryable": false, "scope": "run"}
        """
    }

    static let refused = decided("{}", outcome: "refused", cause: cause("writer-refused"), status: 30)

    static func glance(_ runs: [String]) throws -> Glance {
        try SyncSaidTests.glance(gates: runs.map { SyncSaidTests.landing($0) })
    }

    // MARK: the app's own answer

    func testAnApproveThatAppliesReadsAsLandedWithWhatAndTheExitStatus() throws {
        let ending = try Self.atGate()
        let read = try XCTUnwrap(ending.answered(
            run: "land-run", gate: Self.gate, option: PlainWords.approveOption, result: Self.decided(), at: Self.noon))
        XCTAssertEqual(read.refusal, [])
        let settled = try XCTUnwrap(read.ending.settled)
        XCTAssertEqual(settled.how, .landed)
        XCTAssertEqual(settled.landed, 1)
        XCTAssertEqual(read.ending.said.sentence, "The landing was approved and applied: 1 track landed.")
        XCTAssertNil(read.ending.said.step)
        XCTAssertFalse(read.ending.stopped)
        XCTAssertEqual(read.ending.lastWords, "landed 1 track")
        XCTAssertEqual(
            LastSync(read.ending, at: Self.noon).action(now: Self.noon.addingTimeInterval(420)).title,
            "Last sync: landed 1 track, 7 min ago")
        let lines = read.ending.windowLines
        XCTAssertEqual(lines.first, MenuLine(.heading, "The landing was approved and applied: 1 track landed."))
        XCTAssertFalse(lines.contains { $0.text.contains("waits for your approval") }, "\(lines)")
        XCTAssertTrue(lines.contains(MenuLine(.detail, "intake.land ended ok (exit 0)")), "\(lines)")
        XCTAssertTrue(lines.dropFirst().allSatisfy { $0.kind == .detail }, "\(lines)")
        SyncSaidTests.assertPlain(read.ending.said.sentence)
        SyncSaidTests.assertPlain(read.ending.lastWords)
        XCTAssertNil(read.ending.passToContinue, "a landed pass is never continued")
    }

    func testAnApproveWithNoCountSaysItAppliedWithoutOne() throws {
        let read = try XCTUnwrap(Self.atGate().answered(
            run: "land-run", gate: Self.gate, option: PlainWords.approveOption, result: Self.decided("{}"),
            at: Self.noon))
        XCTAssertEqual(read.ending.said.sentence, "The landing was approved and applied.")
        XCTAssertEqual(read.ending.lastWords, "landed")
    }

    func testAnApproveTheEngineRefusesKeepsTheWaitingEndingAndNamesTheRefusal() throws {
        let ending = try Self.atGate()
        let read = try XCTUnwrap(ending.answered(
            run: "land-run", gate: Self.gate, option: PlainWords.approveOption, result: Self.refused, at: Self.noon))
        XCTAssertEqual(read.ending, ending)
        XCTAssertEqual(read.refusal.first, MenuLine(.problem, "The landing was not applied; Details says why."))
        XCTAssertTrue(read.refusal.contains(MenuLine(.detail, "the guarded writer refused the commit")), "\(read.refusal)")
        XCTAssertTrue(read.refusal.contains(MenuLine(.detail, "intake.land ended refused (exit 30)")), "\(read.refusal)")
        SyncSaidTests.assertPlain(read.refusal[0].text)
    }

    func testAnAnswerWhoseResultCannotBeReadKeepsTheEndingAndSaysSo() throws {
        let ending = try Self.atGate()
        let read = try XCTUnwrap(ending.answered(
            run: "land-run", gate: Self.gate, option: PlainWords.approveOption, result: .signalled(9, stderr: ""),
            at: Self.noon))
        XCTAssertEqual(read.ending, ending)
        XCTAssertEqual(read.refusal.first, MenuLine(
            .problem, "The landing's answer could not be read, so whether it was applied is not known; Details says why."))
        SyncSaidTests.assertPlain(read.refusal[0].text)
        XCTAssertEqual(read.refusal.last, MenuLine(.detail, "crate run decide was ended by signal 9"))
    }

    func testADismissReadsAsNothingWritten() throws {
        let read = try XCTUnwrap(Self.atGate().answered(
            run: "land-run", gate: Self.gate, option: PlainWords.dismissOption,
            result: Self.decided(#"{"totals": {"landed": 3}}"#), at: Self.noon))
        let settled = try XCTUnwrap(read.ending.settled)
        XCTAssertEqual(settled.how, .dismissed)
        XCTAssertNil(settled.landed, "a dismiss never says tracks landed")
        XCTAssertEqual(
            read.ending.said.sentence, "The landing was dismissed, so nothing was written to the rekordbox library.")
        XCTAssertEqual(read.ending.lastWords, "landing dismissed, nothing written")
        SyncSaidTests.assertPlain(read.ending.lastWords)
    }

    func testAnEnvelopeThatIsNotASuccessOrExitsNonZeroIsNeverLanded() throws {
        let ending = try Self.atGate()
        for result in [
            Self.decided(status: 1),
            Self.decided(outcome: "pending", status: 0),
        ] {
            let read = try XCTUnwrap(ending.answered(
                run: "land-run", gate: Self.gate, option: PlainWords.approveOption, result: result, at: Self.noon))
            XCTAssertEqual(read.ending, ending, "\(result)")
            XCTAssertFalse(read.refusal.isEmpty)
        }
    }

    func testADismissRefusedSaysItWasNotDismissed() throws {
        let read = try XCTUnwrap(Self.atGate().answered(
            run: "land-run", gate: Self.gate, option: PlainWords.dismissOption, result: Self.refused, at: Self.noon))
        XCTAssertEqual(read.refusal.first, MenuLine(.problem, "The landing was not dismissed; Details says why."))
    }

    func testAMovedOfferOrTheRunsNextGateChangesNothing() throws {
        let ending = try Self.atGate()
        for reason in movedReasons {
            XCTAssertNil(ending.answered(
                run: "land-run", gate: Self.gate, option: PlainWords.approveOption,
                result: Self.decided("{}", outcome: "refused", cause: Self.cause(reason), status: 30), at: Self.noon),
                reason)
        }
        let next = Self.cause(nextGateReason, detail: #"{"run_id": "land-run", "gate": "intake.land.filing"}"#)
        XCTAssertNil(ending.answered(
            run: "land-run", gate: Self.gate, option: PlainWords.approveOption,
            result: Self.decided("{}", outcome: "refused", cause: next, status: 30), at: Self.noon))
        // A next gate the cause does not name is a refusal, as the window reads it.
        let unnamed = Self.cause(nextGateReason, detail: #"{"run_id": "land-run"}"#)
        XCTAssertEqual(ending.answered(
            run: "land-run", gate: Self.gate, option: PlainWords.approveOption,
            result: Self.decided("{}", outcome: "refused", cause: unnamed, status: 30), at: Self.noon)?.refusal.count ?? 0 > 0,
            true)
        // The same gate asked again is a refusal, not the run's next approval.
        let same = Self.cause(nextGateReason, detail: #"{"run_id": "land-run", "gate": "intake.land.native"}"#)
        XCTAssertEqual(ending.answered(
            run: "land-run", gate: Self.gate, option: PlainWords.approveOption,
            result: Self.decided("{}", outcome: "refused", cause: same, status: 30), at: Self.noon)?.ending, ending)
    }

    func testAnAnswerToAnotherRunOrGateOrOptionChangesNothing() throws {
        let ending = try Self.atGate()
        XCTAssertNil(ending.answered(
            run: "other-run", gate: Self.gate, option: PlainWords.approveOption, result: Self.decided(), at: Self.noon))
        XCTAssertNil(ending.answered(
            run: "land-run", gate: "sync.pair.rekordbox", option: PlainWords.approveOption, result: Self.decided(),
            at: Self.noon))
        XCTAssertNil(ending.answered(
            run: "land-run", gate: Self.gate, option: "skip", result: Self.decided(), at: Self.noon))
        XCTAssertNil(SyncEnding.nothingToLand(step: nil).answered(
            run: "land-run", gate: Self.gate, option: PlainWords.approveOption, result: Self.decided(), at: Self.noon))
    }

    func testAnApproveReadAfterAReadingSettledItElsewhereStillReadsAsLanded() throws {
        let elsewhere = try XCTUnwrap(Self.atGate().reread(try Self.glance([]), at: Self.noon))
        XCTAssertEqual(elsewhere.settled?.how, .elsewhere)
        let read = try XCTUnwrap(elsewhere.answered(
            run: "land-run", gate: Self.gate, option: PlainWords.approveOption, result: Self.decided(), at: Self.noon))
        XCTAssertEqual(read.ending.settled?.how, .landed)
        // Once landed, a later answer to it is not this ending's to read.
        XCTAssertNil(read.ending.answered(
            run: "land-run", gate: Self.gate, option: PlainWords.dismissOption, result: Self.decided(), at: Self.noon))
    }

    // MARK: the next status reading

    func testAGateAnsweredByAnotherProcessClearsAtTheNextRead() throws {
        let ending = try Self.atGate()
        XCTAssertNil(ending.reread(try Self.glance(["land-run"]), at: Self.noon), "still listed, still waits")
        let unread = try StatusTests.glance(["gates": #"{"unreadable": "the run store could not be read"}"#])
        XCTAssertNil(ending.reread(unread, at: Self.noon), "an unreadable list changes nothing")
        let next = try XCTUnwrap(ending.reread(try Self.glance(["some-other-run"]), at: Self.noon))
        XCTAssertEqual(next.settled?.how, .elsewhere)
        XCTAssertEqual(next.settled?.run, "land-run")
        XCTAssertEqual(
            next.said.sentence, "The landing no longer waits for your approval; it was answered elsewhere.")
        XCTAssertEqual(next.lastWords, "landing answered")
        XCTAssertFalse(next.windowLines.contains { $0.kind != .detail && $0.text.contains("waits for your approval.") })
        XCTAssertTrue(MenuSummary.pending(after: next).isEmpty)
        SyncSaidTests.assertPlain(next.said.sentence)
        XCTAssertNil(next.reread(try Self.glance([]), at: Self.noon), "settled once")
    }

    func testThePairSentenceIsDroppedOnceNoPairGateWaits() throws {
        let ending = Self.atGateWithPairs()
        XCTAssertTrue(ending.said.sentence.hasSuffix("2 playlist pairs wait for your approval."))
        XCTAssertNil(ending.reread(try Self.glance(["land-run", "run-pairs"]), at: Self.noon))

        // The landing still waits, the pairs no longer do.
        let landing = try XCTUnwrap(ending.reread(try Self.glance(["land-run"]), at: Self.noon))
        XCTAssertNil(landing.pairs?.sentence)
        XCTAssertEqual(landing.pairs?.lines, [], "no gate or run said waiting in Details")
        XCTAssertEqual(landing.said.sentence, "The sync is ready to land and waits for your approval.")

        // Landed in the app with the pairs waiting: said after it, then dropped.
        let landed = try XCTUnwrap(ending.answered(
            run: "land-run", gate: Self.gate, option: PlainWords.approveOption, result: Self.decided(), at: Self.noon))
            .ending
        XCTAssertEqual(
            landed.said.sentence, "The landing was approved and applied: 1 track landed. 2 playlist pairs wait for your approval.")
        XCTAssertEqual(landed.said.step, Self.pairs().step)
        XCTAssertNil(landed.reread(try Self.glance(["run-pairs"]), at: Self.noon))
        let dropped = try XCTUnwrap(landed.reread(try Self.glance([]), at: Self.noon))
        XCTAssertEqual(dropped.said.sentence, "The landing was approved and applied: 1 track landed.")
        XCTAssertNil(dropped.said.step)
        XCTAssertEqual(dropped.settled?.how, .landed, "dropping the pairs keeps how it landed")

        // A pass that landed nothing and stopped at its pairs alone.
        let nothing = SyncEnding.nothingToLand(step: "pair", pairs: Self.pairs())
        XCTAssertEqual(nothing.lastWords, "nothing new, playlist pairs waiting")
        let cleared = try XCTUnwrap(nothing.reread(try Self.glance([]), at: Self.noon))
        XCTAssertEqual(cleared.said.sentence, "The sync found nothing new.")
        XCTAssertEqual(cleared.lastWords, "nothing new")
    }

    func testARunWhoseRecordCannotBeReadIsNotReadAsAnswered() throws {
        let unreadable = try StatusTests.glance(
            ["gates": #"[{"run_id": "land-run", "unreadable": "the record could not be read"}]"#])
        XCTAssertNil(try Self.atGate().reread(unreadable, at: Self.noon))
    }

    func testAPairStepDroppedKeepsWhatItHoldsForYourChoice() throws {
        let held = SyncPairs(
            state: SyncPairs.waitingState, waiting: 2, run: "run-pairs", gate: "sync.pair.rekordbox",
            held: ["Peak twin: 2"], message: "2 pair(s) wait")
        let ending = SyncEnding.nothingToLand(step: "pair", pairs: held)
        let dropped = try XCTUnwrap(ending.reread(try Self.glance([]), at: Self.noon))
        XCTAssertEqual(dropped.pairs?.lines, [MenuLine(.item, "held for your choice, not queued: Peak twin: 2")])
        XCTAssertNil(dropped.pairs?.sentence)
    }

    // MARK: what the menu and the window show

    func testARefusedApproveStaysRefusedWhenItsGateIsGoneAtTheNextRead() throws {
        var shown = SyncShown()
        shown.ended(try Self.atGate(), at: Self.noon)
        shown.began(run: "land-run")
        shown.answered(GateAnswer(
            run: "land-run", gate: Self.gate, option: PlainWords.approveOption, result: Self.refused), at: Self.noon)
        XCTAssertEqual(shown.windowLines[2], MenuLine(.problem, "The landing was not applied; Details says why."))
        // Still listed: still waits, the refusal named.
        shown.read(try Self.glance(["land-run"]), at: Self.noon)
        XCTAssertEqual(shown.refusal.first?.kind, .problem)
        // The decision was recorded, then refused: never answered elsewhere.
        let later = Self.noon.addingTimeInterval(60)
        shown.read(try Self.glance([]), at: later)
        XCTAssertEqual(shown.ending?.settled?.how, .refused)
        XCTAssertEqual(
            shown.ending?.said.sentence,
            "The landing was answered in the app but not carried out, so nothing landed; Details says why.")
        XCTAssertEqual(shown.last?.ending.lastWords, "landing refused, nothing landed")
        XCTAssertEqual(shown.last?.at, later)
        XCTAssertTrue(shown.windowLines.contains(MenuLine(.detail, "the guarded writer refused the commit")))
        XCTAssertEqual(shown.windowLines.filter { $0.kind != .detail }.count, 1, "\(shown.windowLines)")
        SyncSaidTests.assertPlain(try XCTUnwrap(shown.ending?.said.sentence))
        SyncSaidTests.assertPlain(try XCTUnwrap(shown.last?.ending.lastWords))
    }

    func testAReadingWhileTheAppsAnswerRunsLeavesItsGateAndPairs() throws {
        var shown = SyncShown()
        shown.ended(Self.atGateWithPairs(), at: Self.noon)
        shown.began(run: "land-run")
        shown.began(run: "run-pairs")
        shown.read(try Self.glance([]), at: Self.noon.addingTimeInterval(60))
        XCTAssertEqual(shown.ending, Self.atGateWithPairs(), "neither is read as answered while it runs")
        let landedAt = Self.noon.addingTimeInterval(120)
        shown.answered(GateAnswer(
            run: "land-run", gate: Self.gate, option: PlainWords.approveOption, result: Self.decided()), at: landedAt)
        XCTAssertEqual(shown.ending?.settled?.how, .landed)
        XCTAssertEqual(shown.last?.at, landedAt, "dated by the apply")
        XCTAssertEqual(shown.ending?.said.step, Self.pairs().step, "the pairs still wait")
        // The pair answer ends at the run's next gate, listed: still said.
        shown.answered(GateAnswer(
            run: "run-pairs", gate: "sync.pair.rekordbox", option: PlainWords.approveOption, result: Self.decided()),
            at: landedAt)
        shown.read(try Self.glance(["run-pairs"]), at: landedAt)
        XCTAssertEqual(shown.ending?.said.step, Self.pairs().step)
        shown.read(try Self.glance([]), at: landedAt.addingTimeInterval(60))
        XCTAssertNil(shown.ending?.said.step)
        XCTAssertEqual(shown.last?.at, landedAt, "dropping the pairs keeps the landing's time")
        XCTAssertEqual(shown.last?.ending.lastWords, "landed 1 track")
    }

    func testANewPassClearsWhatTheLastOneShowed() throws {
        var shown = SyncShown()
        shown.ended(try Self.atGate(), at: Self.noon)
        shown.answered(GateAnswer(
            run: "land-run", gate: Self.gate, option: PlainWords.approveOption, result: Self.refused), at: Self.noon)
        shown.started()
        XCTAssertEqual(shown, SyncShown())
        XCTAssertEqual(shown.windowLines, [])
        shown.ended(.nothingToLand(step: nil), at: Self.noon)
        XCTAssertEqual(shown.windowLines.first, MenuLine(.heading, "The sync found nothing new."))
    }

    func testAPairStepThatWaitsOnNothingIsKept() throws {
        let same = SyncPairs(state: SyncPairs.sameState, waiting: 0, run: nil, gate: nil)
        let ending = SyncEnding.nothingToLand(step: "pair", pairs: same)
        XCTAssertNil(ending.reread(try Self.glance([]), at: Self.noon))
    }

    func testEveryEndingOtherThanALandingIsLeftByAReading() throws {
        for name in ["sync_land_acknowledgment", "sync_land_refused", "sync_land_open_passes", "sync_land_nothing"] {
            XCTAssertNil(try SyncSaidTests.ending(name).reread(try Self.glance([]), at: Self.noon), name)
        }
    }

    // MARK: the gate session hands each answer on

    func testTheGateSessionHandsTheAnswerAndItsResultOn() async throws {
        let shown = try SyncSaidTests.read("run_show_landing_equal")
        let applied = Self.decided()
        let heard = Heard()
        let session = GateSession(
            run: { call, _ in call.arguments.contains("decide") ? applied : shown },
            answered: { heard.add($0) })
        let opened = await session.open("land-run")?.value
        guard case .showing(let screen, _)? = opened else { return XCTFail("\(String(describing: opened))") }
        guard case .sent(let task) = session.answer(PlainWords.approveOption, confirmedOn: screen) else {
            return XCTFail("the answer was not sent")
        }
        _ = await task.value
        XCTAssertEqual(heard.all, [GateAnswer(
            run: screen.runId, gate: screen.name, option: PlainWords.approveOption, result: applied)])
    }
}

/// The answers a session handed on, read after its task ends.
private final class Heard: @unchecked Sendable {
    private let lock = NSLock()
    private var answers: [GateAnswer] = []

    func add(_ answer: GateAnswer) {
        lock.lock()
        answers.append(answer)
        lock.unlock()
    }

    var all: [GateAnswer] {
        lock.lock()
        defer { lock.unlock() }
        return answers
    }
}
