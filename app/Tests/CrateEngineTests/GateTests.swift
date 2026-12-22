import Foundation
import XCTest

@testable import CrateEngine

/// The gate view (U968) over `run show`, `run decide` and `session ack`
/// envelopes written by tests/test_app_fixtures.py from the real verbs.
final class GateTests: XCTestCase {
    /// Every `run show` fixture the gate view reads.
    static let screens = [
        "run_show_landing_equal", "run_show_landing_paths", "run_show_landing_writes",
        "run_show_landing_none", "run_show_landing_skipped", "run_show_other_verb", "run_show_cut", "run_show_missing",
        "run_show_unland",
    ]

    private func result(_ name: String) throws -> VerbResult {
        let data = try Fixtures.data(name)
        let code = try XCTUnwrap(JSONDecoder().decode(JSONValue.self, from: data)["exit_code"]?.numberValue)
        return CrateRunner.read(data, status: Int32(code), stderr: "")
    }

    private func screen(_ name: String) throws -> GateScreen {
        guard case .envelope(let envelope, _, _) = try result(name) else {
            throw GateScreen.ReadError.malformed("\(name) is not an envelope")
        }
        return try GateScreen.read(envelope)
    }

    /// A session whose crate answers each call with the next fixture named,
    /// keeping every call it was given.
    private final class Fake: @unchecked Sendable {
        private let lock = NSLock()
        private var queue: [VerbResult]
        private(set) var calls: [VerbCall] = []

        init(_ queue: [VerbResult]) { self.queue = queue }

        func run(_ call: VerbCall) -> VerbResult {
            lock.lock()
            defer { lock.unlock() }
            calls.append(call)
            return queue.isEmpty ? .launchFailed("no fixture left") : queue.removeFirst()
        }

        var seen: [VerbCall] {
            lock.lock()
            defer { lock.unlock() }
            return calls
        }
    }

    private func session(_ fake: Fake) -> GateSession {
        GateSession(run: { call, _ in fake.run(call) })
    }

    private func opened(_ fixture: String, then: [String] = []) async throws -> (GateSession, Fake) {
        let fake = Fake(try ([fixture] + then).map(result))
        let made = session(fake)
        let phase = await made.open("run-fixture")?.value
        guard case .showing = phase else {
            XCTFail("\(fixture) was not shown: \(String(describing: phase))")
            return (made, fake)
        }
        return (made, fake)
    }

    // MARK: the screen, generically

    func testEachFixtureRendersItsFactsAndOptions() throws {
        for name in Self.screens {
            let read = try screen(name)
            XCTAssertEqual(read.runId.isEmpty, false, name)
            XCTAssertFalse(read.options.isEmpty, name)
            if name == "run_show_missing" {
                XCTAssertNotNil(read.missing, name)
                XCTAssertTrue(read.facts.isEmpty, name)
            } else {
                XCTAssertNil(read.missing, name)
                XCTAssertNotNil(read.digest, name)
                XCTAssertFalse(read.facts.isEmpty, "\(name) showed no fact")
            }
        }
    }

    func testAGateOfAVerbTheAppHasNeverSeenRendersThroughTheGenericPath() throws {
        let read = try screen("run_show_other_verb")
        XCTAssertNotEqual(read.name, GateScreen.landingGate)
        XCTAssertNil(read.verdict, "a gate other than the landing's carried a verdict")
        XCTAssertEqual(read.options, ["apply", "abort"])
        XCTAssertFalse(read.writesDatabase)
        XCTAssertTrue(read.facts.contains { if case .list = $0 { return true } else { return false } })
        XCTAssertNil(read.unavailable("apply"))
    }

    func testACutScreenSaysSo() throws {
        let read = try screen("run_show_cut")
        XCTAssertTrue(read.writesDatabase)
        XCTAssertTrue(read.cut.first?.contains("kept this screen short") == true, "\(read.cut)")
        XCTAssertTrue(read.cut.contains { $0.hasPrefix("items:") && $0.contains("left out") }, "\(read.cut)")
        XCTAssertTrue(try screen("run_show_other_verb").cut.isEmpty)
    }

    // MARK: the landing's verdict

    func testALandingAtEachVerdictEnablesApplyOnlyForEqualAndPaths() throws {
        let expected: [(String, RehearsalVerdict, Bool)] = [
            ("run_show_landing_equal", .equal, true),
            ("run_show_landing_paths", .differsInPaths, true),
            ("run_show_landing_writes", .differsInWrites, false),
            ("run_show_landing_none", .noRehearsal, false),
            ("run_show_landing_skipped", .skipped, true),
        ]
        for (name, verdict, applies) in expected {
            let read = try screen(name)
            XCTAssertEqual(read.name, GateScreen.landingGate, name)
            XCTAssertEqual(read.verdict, verdict, name)
            XCTAssertTrue(read.writesDatabase, name)
            XCTAssertEqual(read.unavailable("apply") == nil, applies, name)
            XCTAssertNil(read.unavailable("abort"), "\(name): the no answer was held back")
            XCTAssertFalse(read.facts.contains { fact in
                if case .list(let key, _) = fact { return key == GateScreen.verdictFact }
                return false
            }, "\(name): the verdict was shown among the facts as well as first")
        }
        XCTAssertFalse(try screen("run_show_landing_writes").verdictLines.isEmpty)
    }

    func testALandingWhoseVerdictIsNotShownAppliesNothing() throws {
        // The equal landing with its verdict taken off the screen, as a cut drops it.
        var document = try XCTUnwrap(
            JSONSerialization.jsonObject(with: try Fixtures.data("run_show_landing_equal")) as? [String: Any])
        var data = try XCTUnwrap(document["data"] as? [String: Any])
        var summary = try XCTUnwrap(data["summary"] as? [String: Any])
        var gate = try XCTUnwrap(summary["gate"] as? [String: Any])
        var shown = try XCTUnwrap(gate["shown"] as? [String: Any])
        shown[GateScreen.verdictFact] = nil
        gate["shown"] = shown
        summary["gate"] = gate
        data["summary"] = summary
        document["data"] = data
        let bytes = try JSONSerialization.data(withJSONObject: document)
        let read = try GateScreen.read(try Envelope.decode(bytes))
        XCTAssertNotNil(read.unavailable("apply"), "apply was offered with no verdict shown")
        XCTAssertNil(read.unavailable("abort"))
        XCTAssertFalse(RehearsalVerdict(word: "differs-somehow").appMayApply)
        XCTAssertEqual(RehearsalVerdict(word: "none"), .noRehearsal)
        XCTAssertEqual(RehearsalVerdict(word: "skipped"), .skipped)
        XCTAssertTrue(RehearsalVerdict.skipped.appMayApply)
    }

    func testApplyOnAWritesLandingIsRefusedAndSendsNothing() async throws {
        let (made, fake) = try await opened("run_show_landing_writes")
        guard case .refused(let why) = made.answer("apply", confirmedOn: made.phase.shownScreen) else {
            return XCTFail("a landing that differs in writes was answered")
        }
        XCTAssertTrue(why.contains("what is written"), why)
        XCTAssertEqual(fake.seen.count, 1)
        XCTAssertTrue(made.answersSent.isEmpty)
    }

    // MARK: the answer

    func testATapSendsTheDigestShownAndTheAppActor() async throws {
        let (made, fake) = try await opened("run_show_landing_equal", then: ["ack_minted"])
        let shown = try XCTUnwrap(made.phase.shownScreen)
        guard case .sent(let task) = made.answer("apply", confirmedOn: made.phase.shownScreen) else {
            return XCTFail("apply over an equal rehearsal was not sent")
        }
        let after = await task.value
        let call = try XCTUnwrap(fake.seen.last)
        XCTAssertEqual(
            call.arguments,
            ["--progress", "json", "run", "decide", shown.runId, shown.name, "apply",
             "--actor", "app", "--expect-digest", try XCTUnwrap(shown.digest), "--continue"])
        XCTAssertEqual(CrateRunner.arguments(for: call).prefix(2), ["--output", "json"])
        guard case .answered(let lines, _) = after else { return XCTFail("not answered: \(after)") }
        XCTAssertFalse(lines.isEmpty)
        // Answered, nothing is left to answer from this view.
        guard case .refused = made.answer("apply", confirmedOn: made.phase.shownScreen) else {
            return XCTFail("a second answer was sent")
        }
        XCTAssertEqual(made.answersSent.count, 1)
    }

    func testAStaleRefusalReloadsTheScreenAndSendsNothingMore() async throws {
        let (made, fake) = try await opened(
            "run_show_other_verb", then: ["decide_moved", "run_show_other_verb"])
        guard case .sent(let task) = made.answer("apply", confirmedOn: made.phase.shownScreen) else {
            return XCTFail("not sent")
        }
        let after = await task.value
        guard case .showing(_, let note) = after else { return XCTFail("not shown again: \(after)") }
        XCTAssertTrue(note?.said.contains("plan changed") == true, "\(String(describing: note))")
        XCTAssertTrue(note?.engine.contains("digest") == true, "the engine's message is kept for Details")
        let verbs = fake.seen.map { $0.arguments.contains("decide") ? "decide" : "show" }
        XCTAssertEqual(verbs, ["show", "decide", "show"])
        XCTAssertEqual(made.answersSent.count, 1)
    }

    func testAStaleAnswerFromTheContinuedVerbReloadsTooAndSendsNothingMore() async throws {
        let (made, fake) = try await opened(
            "run_show_other_verb", then: ["decide_stale", "run_show_other_verb"])
        guard case .sent(let task) = made.answer("apply", confirmedOn: made.phase.shownScreen) else {
            return XCTFail("not sent")
        }
        guard case .showing(_, let note) = await task.value else {
            return XCTFail("a stale refusal was shown as an ending")
        }
        XCTAssertNotNil(note)
        XCTAssertEqual(fake.seen.count, 3)
        XCTAssertEqual(made.answersSent.count, 1)
    }

    func testAConfirmationGivenOnAnotherScreenAsksAgainAndSendsNothing() async throws {
        let (made, fake) = try await opened("run_show_landing_equal")
        let other = try screen("run_show_other_verb")
        guard case .needsConfirmation(_, let asked) = made.answer("apply", confirmedOn: other) else {
            return XCTFail("a confirmation of another screen was taken")
        }
        XCTAssertEqual(asked, made.phase.shownScreen)
        XCTAssertEqual(fake.seen.count, 1)
        XCTAssertTrue(made.answersSent.isEmpty)
    }

    func testALateLoadNeverReplacesTheScreenOpenedAfterIt() async throws {
        let slow = try result("run_show_other_verb")
        let fast = try result("run_show_landing_equal")
        let made = GateSession(run: { call, _ in
            if call.arguments.last == "slow" {
                try? await Task.sleep(nanoseconds: 300_000_000)
                return slow
            }
            return fast
        })
        let first = try XCTUnwrap(made.open("slow"))
        let second = try XCTUnwrap(made.open("fast"))
        _ = await second.value
        _ = await first.value
        XCTAssertEqual(made.phase.shownScreen?.name, GateScreen.landingGate)
    }

    func testAMissingScreenOffersNoAnswer() async throws {
        let (made, fake) = try await opened("run_show_missing")
        let read = try XCTUnwrap(made.phase.shownScreen)
        for option in read.options {
            guard case .refused(let why) = made.answer(option, confirmedOn: made.phase.shownScreen) else {
                return XCTFail("\(option) was sent with no screen")
            }
            XCTAssertTrue(why.contains(try XCTUnwrap(read.missing).command), why)
        }
        XCTAssertEqual(fake.seen.count, 1)
    }

    // MARK: a gate the app never applies (U1186, R-2793)

    func testAFalseMatchRemovalOffersAbortAloneAndNamesTheTerminalCommand() async throws {
        let read = try screen("run_show_unland")
        XCTAssertEqual(read.name, "intake.unland.confirm")
        XCTAssertEqual(read.neverApplied, "A false match removal")
        XCTAssertEqual(read.offeredOptions, ["abort"])
        XCTAssertNil(read.defaultOption)
        XCTAssertNil(read.unavailable("abort"))
        XCTAssertEqual(read.unavailable("apply"),
            "A false match removal is answered only by a person at the terminal:"
                + " crate run decide run-fixture-unland intake.unland.confirm apply --continue")
        XCTAssertNil(read.verdict)
        // A tap of apply sends nothing.
        let (made, fake) = try await opened("run_show_unland")
        guard case .refused(let why) = made.answer("apply", confirmedOn: made.phase.shownScreen) else {
            return XCTFail("apply was sent on a gate the app never applies")
        }
        XCTAssertTrue(why.contains("only by a person at the terminal"), why)
        XCTAssertEqual(fake.seen.count, 1)
        XCTAssertTrue(made.answersSent.isEmpty)
    }

    func testEveryOtherGateReadsAsBefore() throws {
        for name in ["run_show_landing_equal", "run_show_other_verb", "run_show_cut"] {
            XCTAssertNil(try screen(name).neverApplied, name)
        }
        XCTAssertEqual(try screen("run_show_landing_equal").offeredOptions, ["abort", "apply"])
        XCTAssertEqual(try screen("run_show_landing_equal").defaultOption, "apply")
    }

    func testAnExplicitGateNeedsTheConfirmation() async throws {
        let (made, fake) = try await opened("run_show_landing_equal")
        let read = try XCTUnwrap(made.phase.shownScreen)
        XCTAssertEqual(read.explicit, true)
        for option in ["apply", "abort"] {
            guard case .needsConfirmation(let words, _) = made.answer(option, confirmedOn: nil) else {
                return XCTFail("\(option) on an explicit gate asked no confirmation")
            }
            // The digest is bound by the screen, never said in the confirm (U1083).
            XCTAssertFalse(words.message.contains(GateScreen.short(try XCTUnwrap(read.digest))), words.message)
            // Approve says the plan changes the library; Dismiss says nothing it planned is written.
            XCTAssertEqual(words.message.hasSuffix(PlainWords.changesLibrarySentence), option == "apply", words.message)
            XCTAssertEqual(words.message == GateScreen.noAnswerWords, option == "abort", words.message)
            XCTAssertEqual(words.button, PlainWords.label(option))
        }
        XCTAssertEqual(fake.seen.count, 1, "a confirmation sent something")
        // A gate that is not explicit asks it for every option but the no answer.
        let other = try screen("run_show_other_verb")
        XCTAssertEqual(other.explicit, false)
        XCTAssertNotNil(other.confirmation("apply"))
        XCTAssertNil(other.confirmation("abort"))
    }

    func testNothingIsSentForAGateNotShownHere() {
        let fake = Fake([])
        guard case .refused = session(fake).answer("apply", confirmedOn: nil) else {
            return XCTFail("an answer was sent with no screen shown")
        }
        XCTAssertTrue(fake.seen.isEmpty)
    }

    // MARK: the backup acknowledgment

    func testTheAckFixtureContinuesThePassWithItsPassRun() throws {
        let ending = SyncEnding(try result("sync_land_acknowledgment"))
        guard case .atAcknowledgment(_, _, let passRun) = ending else {
            return XCTFail("not the acknowledgment: \(ending)")
        }
        XCTAssertEqual(GateCall.acknowledge.arguments, ["session", "ack", "--as", "app"])
        let outcome = AcknowledgmentOutcome(try result("ack_minted"))
        guard case .minted(let ages, false) = outcome else { return XCTFail("not minted: \(outcome)") }
        XCTAssertEqual(ages.count, 2, "\(ages)")
        let go = try XCTUnwrap(outcome.continuing(passRun, availability: .available(passRun: nil)))
        XCTAssertEqual(go, .available(passRun: "id-fixture-1"))
        guard case .available(let run) = go else { return XCTFail() }
        XCTAssertEqual(
            SyncCall.call(passRun: run).arguments.suffix(2), ["--pass-run", "id-fixture-1"])
        XCTAssertNil(outcome.continuing(passRun, availability: .unavailable("rekordbox is open")))
    }

    func testTheTooOldRefusalShowsItsRemedyAndContinuesNothing() throws {
        let outcome = AcknowledgmentOutcome(try result("ack_too_old"))
        guard case .refused(let message, let remedy, _, let ages) = outcome else {
            return XCTFail("not refused: \(outcome)")
        }
        XCTAssertTrue(message.contains("days old"), message)
        XCTAssertEqual(remedy, "run-backup")
        XCTAssertFalse(ages.isEmpty)
        XCTAssertTrue(outcome.lines.contains { $0.text == "remedy: run-backup" })
        XCTAssertNil(outcome.continuing("id-fixture-1", availability: .available(passRun: nil)))
    }

    // MARK: the backup check before Approve (U1177)

    /// A session over `fixture` whose backup check answers `ack`, counting its asks.
    private final class Asked: @unchecked Sendable {
        private let lock = NSLock()
        private var count = 0
        func ask() { lock.lock(); count += 1; lock.unlock() }
        var times: Int { lock.lock(); defer { lock.unlock() }; return count }
    }

    private func checked(_ fixture: String, ack: String) async throws -> (GateSession, Fake, Asked) {
        let fake = Fake([try result(fixture)])
        let outcome = AcknowledgmentOutcome(try result(ack))
        let asked = Asked()
        let made = GateSession(run: { call, _ in fake.run(call) }, acknowledge: {
            asked.ask()
            return outcome
        })
        _ = await made.open("run-fixture")?.value
        return (made, fake, asked)
    }

    func testAWritingGateHoldsEveryAnswerButNoWhenTheBackupCheckRefuses() async throws {
        let (made, fake, asked) = try await checked("run_show_cut", ack: "ack_too_old")
        let read = try XCTUnwrap(made.phase.shownScreen)
        XCTAssertTrue(read.writesDatabase)
        XCTAssertEqual(asked.times, 1)
        let held = try XCTUnwrap(read.backupHold?.holdsApproval)
        XCTAssertTrue(held.contains("Make a backup"), held)
        for option in read.options where !read.isNoAnswer(option) {
            XCTAssertEqual(read.unavailable(option), held, option)
            guard case .refused(let why) = made.answer(option, confirmedOn: read) else {
                return XCTFail("\(option) was sent over a backup too old")
            }
            XCTAssertEqual(why, held)
        }
        XCTAssertNil(read.defaultOption)
        XCTAssertEqual(fake.seen.count, 1, "an answer was sent")
        XCTAssertTrue(made.answersSent.isEmpty)
    }

    func testAWritingGateOffersItsAnswersWhenTheBackupCheckMints() async throws {
        let (made, _, asked) = try await checked("run_show_cut", ack: "ack_minted")
        let read = try XCTUnwrap(made.phase.shownScreen)
        XCTAssertEqual(asked.times, 1)
        XCTAssertNil(read.backupHold)
        let plain = try screen("run_show_cut")
        XCTAssertEqual(read, plain)
        for option in read.options { XCTAssertEqual(read.unavailable(option), plain.unavailable(option), option) }
    }

    func testAGateThatWritesNoDatabaseAsksNoBackupCheck() async throws {
        let (made, _, asked) = try await checked("run_show_other_verb", ack: "ack_too_old")
        let read = try XCTUnwrap(made.phase.shownScreen)
        XCTAssertFalse(read.writesDatabase)
        XCTAssertEqual(asked.times, 0)
        XCTAssertNil(read.backupHold)
    }

    func testTheHoldSaysWhatIsMissing() {
        let drive = AcknowledgmentOutcome.refused(
            message: "the library volume is not mounted", remedy: "mount-library-volume", steps: [], ages: [])
        XCTAssertEqual(drive.holdsApproval,
                       "Approve waits for the library drive: connect it, then open this approval again.")
        let failed = AcknowledgmentOutcome.failed("crate session ack was stopped after 30 seconds")
        XCTAssertTrue(try XCTUnwrap(failed.holdsApproval).contains("could not run"))
        XCTAssertNil(AcknowledgmentOutcome.minted(ages: [], already: true).holdsApproval)
    }
}
