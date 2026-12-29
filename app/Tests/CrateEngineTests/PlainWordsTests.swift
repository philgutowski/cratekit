import Foundation
import XCTest

@testable import CrateEngine

/// One vocabulary across the menu, the Cratekit window, the approval window,
/// the confirms and the notifications (U1083): every line a person reads
/// outside Details passes `PlainWords.isPlain`, and every id, code and
/// instant the window showed before is still there, under Details.
final class PlainWordsTests: XCTestCase {
    static let now = StatusFixtureTests.heldNow
    /// The phone the status fixtures' swipes come from, paired under a name.
    static let fixturePhone = PairedPhone(
        phone: "phone-1", label: "Fixture phone", cap: "remove", pairedAt: "2025-12-01T00:00:00+00:00",
        revokedAt: nil, lastSynced: nil)

    static func state(_ name: String) throws -> StatusState {
        let read = StatusOutcome(CrateRunner.read(try Fixtures.data(name), status: 0, stderr: ""))
        guard case .reading(let glance) = read else { throw GlanceError.missing(name) }
        return StatusState.initial.recording(.reading(glance), at: now)
    }

    /// A fixture as the envelope its verb printed.
    static func envelope(_ data: Data) throws -> Envelope {
        let code = try XCTUnwrap(JSONDecoder().decode(JSONValue.self, from: data)["exit_code"]?.numberValue)
        guard case .envelope(let made, _, _) = CrateRunner.read(data, status: Int32(code), stderr: "") else {
            throw GateScreen.ReadError.malformed("not an envelope")
        }
        return made
    }

    static func screen(_ name: String) throws -> GateScreen {
        try GateScreen.read(Self.envelope(Fixtures.data(name)))
    }

    /// The words a line says in its own right: a problem's text up to the
    /// engine's message it quotes, which stays in view as the cause.
    static func own(_ line: MenuLine) -> String {
        guard line.kind == .problem, let colon = line.text.range(of: ": ") else { return line.text }
        return String(line.text[..<colon.lowerBound])
    }

    // MARK: the walk

    func testEveryFixtureIsPlainOutsideDetailsAndKeepsEveryIdUnderIt() throws {
        for (name, _, _) in StatusFixtureTests.words {
            let state = try Self.state(name)
            let glance = try XCTUnwrap(state.current?.glance)
            let utc = try XCTUnwrap(TimeZone(identifier: "UTC"))
            let blocks = DetailSections.of(state, phones: [Self.fixturePhone], timeZone: utc)
            let lines = blocks.flatMap(\.lines)
            // The window after a failed read too, which shows the last good reading.
            let failed = state.recording(.failure(.timedOut(after: 30, stderr: "")), at: Self.now)
            let kept = DetailSections.of(failed, phones: [Self.fixturePhone], timeZone: utc).flatMap(\.lines)
            for line in (lines + kept) where line.kind != .detail {
                XCTAssertTrue(PlainWords.isPlain(Self.own(line)), "\(name): \(line.text)")
            }
            for section in DetailSection.allCases {
                XCTAssertTrue(PlainWords.isPlain(section.rawValue), section.rawValue)
            }
            let summary = MenuSummary.of(
                state, phones: PhoneFacts(service: .notYet, phones: .value([Self.fixturePhone])), now: Self.now)
            for title in summary.titles + summary.older.map(\.title) {
                XCTAssertTrue(PlainWords.isPlain(title), "\(name): \(title)")
            }
            let details = lines.filter { $0.kind == .detail }.map(\.text)
            // The glance word, every run, job and phone id, and when it was read, under Details.
            XCTAssertTrue(details.contains(StatusMenu.attentionLine(glance.attention).text), name)
            XCTAssertTrue(details.contains("Read at 2026-01-01 12:00"), name)
            var ids: [String] = []
            if case .value(let items) = glance.gates {
                for item in items {
                    switch item {
                    case .gate(let gate): ids += [gate.runId, gate.verb, gate.gate, gate.since]
                    case .unreadable(let run, _): ids.append(run)
                    }
                }
            }
            if case .value(let jobs) = glance.jobsRunning { ids += jobs.flatMap { [$0.jobId, $0.verb] } }
            if case .value(let facts) = glance.swipe {
                ids += facts.waiting.keys
                if let last = facts.lastApply { ids += [last.runId, last.at] }
            }
            for id in ids {
                XCTAssertTrue(details.contains { $0.contains(id) }, "\(name): \(id) is not under Details")
            }
        }
    }

    func testTheWordsTheMenuForbidsAreCaught() {
        for line in [
            "ok: every source answered", "gate: a run is waiting", "Answer apply to intake.land.native",
            "the plan with digest sha256:0123456789ab", "Last apply: 2025-12-31T12:00:00+00:00",
            "Phone answers waiting: 2 from phone-0123456789ab", "The backup acknowledgment was recorded",
            "recorded as app, actor app", "run run-fixture-landing",
        ] {
            XCTAssertFalse(PlainWords.isPlain(line), line)
        }
        for line in [
            PlainWords.noApprovalOpen, PlainWords.waitingHeading, PlainWords.noneWaiting, PlainWords.noOlder,
            "Landing approval, waiting 2 hours, changes the rekordbox library", "Reading the plan...",
            "Last applied 2 days ago by the Mac app: 1 removed", "Sync: waiting for your approval",
        ] {
            XCTAssertTrue(PlainWords.isPlain(line), line)
        }
    }

    // MARK: the Cratekit window

    func testTheGateFixtureNamesEachApprovalAndTheOlderOne() throws {
        let blocks = DetailSections.of(try Self.state("status_gate"))
        let needs = try XCTUnwrap(blocks.first { $0.section == .needsYou }).lines
        XCTAssertTrue(needs.contains(MenuLine(.heading, "Waiting for your approval:")), "\(needs)")
        XCTAssertTrue(needs.contains(MenuLine(.item, "Landing approval, waiting 3 hours, changes the rekordbox library")),
                      "\(needs)")
        let older = try XCTUnwrap(blocks.first { $0.section == .older })
        XCTAssertEqual(older.section.rawValue, "Older approvals")
        XCTAssertEqual(older.lines.filter { $0.kind != .detail }, [MenuLine(.item, "Module change, waiting 17 days")])
        XCTAssertEqual(MenuSummary.olderTitle(1), "Older approvals (1)")
        // U1081 names the approval holding Sync.
        XCTAssertEqual(MenuSummary.of(try Self.state("status_gate"), now: Self.now).sync, "Sync: waiting for Landing approval")
    }

    func testTheSwipesAreNamedByThePhonesLabelOrItsIdSaidAsSuch() throws {
        let state = try Self.state("status_swipes_waiting")
        func phones(_ list: [PairedPhone]?) throws -> [MenuLine] {
            try XCTUnwrap(DetailSections.of(state, phones: list).first { $0.section == .phones }).lines
        }
        let paired = try phones([Self.fixturePhone])
        XCTAssertTrue(paired.contains(MenuLine(.item, "2 swipes waiting from Fixture phone")), "\(paired)")
        XCTAssertFalse(paired.contains { $0.kind != .detail && $0.text.contains("phone-1") }, "\(paired)")
        XCTAssertTrue(paired.contains(MenuLine(.detail, "Waiting by phone: 2 from phone-1")), "\(paired)")
        let unread = try phones(nil)
        XCTAssertTrue(unread.contains(MenuLine(.item, "2 swipes waiting from phone phone-1 (its name is not read yet)")))
        let gone = try phones([])
        XCTAssertTrue(gone.contains(MenuLine(.item, "2 swipes waiting from a phone no longer paired")), "\(gone)")
    }

    func testTheLastApplyDropsItsZerosAndSaysWhenAndWho() {
        func said(_ last: LastApply, phones: [PairedPhone]? = nil) -> MenuLine? {
            StatusMenu.lastApplyLines(last, phones: phones, at: Self.now).first
        }
        let one = LastApply(at: "2025-12-30T12:00:00+00:00", runId: "r-1", actor: "app", removed: 1, favourited: 0, genres: 0)
        XCTAssertEqual(said(one), MenuLine(.item, "Last applied 2 days ago by the Mac app: 1 removed"))
        let week = LastApply(at: "2025-12-25T12:00:00.123456+00:00", runId: "r-2", actor: "phone-1",
                             removed: 0, favourited: 2, genres: 1)
        XCTAssertEqual(said(week, phones: [Self.fixturePhone]),
                       MenuLine(.item, "Last applied 7 days ago by Fixture phone: 2 favourited, 1 genre set"))
        // U1225: a run that set only vocals, or only energy, says so.
        let vocals = LastApply(at: "2025-12-30T12:00:00+00:00", runId: "r-4", actor: "app",
                               removed: 0, favourited: 0, genres: 0, vocals: 1, energy: 0)
        XCTAssertEqual(said(vocals), MenuLine(.item, "Last applied 2 days ago by the Mac app: 1 vocals answer set"))
        let energy = LastApply(at: "2025-12-30T12:00:00+00:00", runId: "r-5", actor: "app",
                               removed: 0, favourited: 0, genres: 0, vocals: 0, energy: 2)
        XCTAssertEqual(said(energy), MenuLine(.item, "Last applied 2 days ago by the Mac app: 2 energy bands set"))
        // An older crate counted neither, so nothing is claimed of what it does not say.
        let older = LastApply(at: "2025-12-30T12:00:00+00:00", runId: "r-6", actor: "app",
                              removed: 0, favourited: 0, genres: 0)
        XCTAssertEqual(said(older), MenuLine(.item, "Last applied 2 days ago by the Mac app"))
        let none = LastApply(at: "not a time", runId: "r-3", actor: "session",
                             removed: 0, favourited: 0, genres: 0, vocals: 0, energy: 0)
        XCTAssertEqual(said(none), MenuLine(.item, "Last applied at a time that could not be read by a Cratekit session: nothing changed"))
        XCTAssertEqual(StatusMenu.lastApplyLines(one, phones: nil, at: Self.now).last?.kind, .detail)
    }

    // MARK: the approval window and its confirm

    func testTheConfirmSaysTheActAndWhatHappensAndNoIdOrDigest() throws {
        for name in GateTests.screens + ["run_show_landing_tags"] {
            let screen = try Self.screen(name)
            for option in screen.options {
                guard let asked = screen.confirmation(option, named: "Landing approval") else { continue }
                // The summary's sentence names the person's own playlist, held to its words by U1064's tests.
                let own = asked.message.replacingOccurrences(of: screen.summary?.headline.first ?? "", with: "")
                for words in [asked.title, own, asked.button] {
                    XCTAssertTrue(PlainWords.isPlain(words), "\(name) \(option): \(words)")
                }
                for words in [asked.title, asked.message, asked.button] {
                    XCTAssertFalse(words.contains(screen.runId) || words.contains(screen.name), words)
                    if let digest = screen.digest { XCTAssertFalse(words.contains(GateScreen.short(digest)), words) }
                }
                XCTAssertEqual(asked.button, PlainWords.label(option))
                if screen.isNoAnswer(option) {
                    // A no answer writes nothing this approval plans, and claims nothing of the run's others.
                    XCTAssertEqual(asked.message, GateScreen.noAnswerWords)
                } else {
                    XCTAssertEqual(asked.message.hasSuffix(PlainWords.changesLibrarySentence), screen.writesDatabase,
                                   "\(name): a gate that writes says so, one that does not never does")
                }
            }
        }
        let landing = try Self.screen("run_show_landing_equal")
        XCTAssertEqual(landing.confirmation("apply")?.title, "Approve this landing?")
        XCTAssertEqual(landing.confirmation("abort"), GateConfirmation(
            title: "Dismiss this landing?", message: GateScreen.noAnswerWords, button: "Dismiss"))
        // The second approval of a run of two (organize's account gate, explicit and writing):
        // Dismiss and Skip never say the run stops or that nothing is written (round two).
        let second = try Self.screen("run_show_other_verb")
        let account = GateScreen(
            runId: second.runId, verb: "organize", name: "organize.account.apply", kind: "open",
            prompt: nil, options: ["apply", "abort", "skip"], explicit: true, writesDatabase: true,
            digest: second.digest, facts: [], cut: [], missing: nil, verdict: nil, verdictLines: [],
            counts: [], summary: nil)
        for option in ["abort", "skip"] {
            let asked = try XCTUnwrap(account.confirmation(option, named: "Account tidy"))
            XCTAssertEqual(asked.title, "\(PlainWords.label(option)) the account tidy?")
            XCTAssertFalse(asked.message.contains("stops") || asked.message.contains("Nothing it planned"), asked.message)
            XCTAssertTrue(asked.message.contains("still goes ahead"), asked.message)
        }
        // A gate with no summary says its plain name, or that it is an approval.
        let other = try Self.screen("run_show_other_verb")
        XCTAssertNil(other.summary)
        XCTAssertEqual(other.confirmation("apply", named: "Module change"),
                       GateConfirmation(title: "Approve the module change?", message: "Module change.", button: "Approve"))
        XCTAssertEqual(other.confirmation("apply")?.title, "Approve this approval?")
        XCTAssertNil(other.confirmation("abort"), "the no answer of a gate that is not explicit asks nothing")
    }

    func testEachOptionIsLabelledAndWhatIsSentStaysTheOption() throws {
        XCTAssertEqual(["apply", "abort", "stop", "skip", "retry"].map(PlainWords.label),
                       ["Approve", "Dismiss", "Stop", "Skip", "Retry"])
        XCTAssertEqual(["apply", "abort", "stop", "skip", "retry"].map(PlainWords.progressing),
                       ["Approving...", "Dismissing...", "Stopping...", "Skipping...", "Retry..."])
        let screen = try Self.screen("run_show_landing_equal")
        XCTAssertEqual(screen.offeredOptions, ["abort", "apply"])
        XCTAssertEqual(screen.defaultOption, "apply")
        XCTAssertEqual(GateCall.decide(screen, "apply").arguments.prefix(8),
                       ["--progress", "json", "run", "decide", screen.runId, screen.name, "apply", "--actor"])
    }

    func testAnAnswerOpensWithAPlainSentenceAndKeepsTheEnvelopeForDetails() throws {
        let done = try Self.envelope(Fixtures.data("ack_minted"))
        XCTAssertEqual(GateResult.opening(done, status: 0), ["Done."])
        let refused = try Self.envelope(Fixtures.data("ack_too_old"))
        XCTAssertEqual(GateResult.opening(refused, status: 32), ["Stopped: \(try XCTUnwrap(refused.cause).message)"])
        XCTAssertEqual(GateResult.opening(done, status: 3), ["Stopped before it finished; Details says how it ended."])
        XCTAssertEqual(envelopeLines(refused, status: 32).first?.text.hasSuffix("(exit 32)"), true)
    }

    func testTheWindowsTitleIsTheApprovalsPlainName() throws {
        let state = try Self.state("status_gate")
        XCTAssertEqual(PlainWords.approvalTitle(run: "run-fixture-landing", in: state), "Landing approval")
        XCTAssertEqual(PlainWords.approvalTitle(run: "run-never-seen", in: state), "Cratekit approval")
        XCTAssertNil(PlainWords.approvalName(run: "run-never-seen", in: .initial))
    }

    // MARK: the backup check

    func testTheBackupCheckSaysConfirmedAndTheAgesInTheLibrarysWords() throws {
        let minted = AcknowledgmentOutcome(.envelope(try Self.envelope(Fixtures.data("ack_minted")), status: 0, stderr: ""))
        let lines = minted.lines
        XCTAssertEqual(lines.filter { $0.kind != .detail }, [
            MenuLine(.heading, "Confirmed"),
            MenuLine(.item, "Files backup: 1 day old"),
            MenuLine(.item, "Database backup: 1 day old"),
        ])
        let already = AcknowledgmentOutcome.minted(ages: [], already: true)
        XCTAssertEqual(already.lines.first?.text, "Confirmed: the backups were already checked as recent")
        let old = AcknowledgmentOutcome(.envelope(try Self.envelope(Fixtures.data("ack_too_old")), status: 32, stderr: ""))
        XCTAssertEqual(old.lines.first, MenuLine(
            .problem, "Not confirmed: a backup is five days old or more. Make a backup, then confirm again."))
        XCTAssertTrue(old.lines.contains(MenuLine(.item, "Files backup: 9 days old")))
        for outcome in [minted, already, old] {
            for line in outcome.lines where line.kind != .detail {
                XCTAssertTrue(PlainWords.isPlain(line.text), line.text)
                XCTAssertFalse(line.text.contains(" pass") || line.text.contains("as app"), line.text)
            }
        }
        XCTAssertTrue(old.lines.contains { $0.kind == .detail && $0.text.contains("acknowledgment") },
                      "the engine's message is kept under Details")
        XCTAssertEqual(MenuSummary.backupCheckTitle, "Confirm the backups are recent...")
    }

    // MARK: phones

    func testRevokeRunsNothingUntilTheConfirmsRevoke() async throws {
        let fake = SwipeTests.FakeCrate()
        fake.answer(["swipe", "phones", "--revoke", "phone-1"], SwipeTests.result(SwipeTests.phones([])))
        let panel = SwipePanel(run: { call in fake.run(call) })
        let waiting = Readable.value(SwipeFacts(waiting: ["phone-1": 2], lastApply: nil, reason: .needsPerson))
        let asked = Asked()
        await panel.revoke(Self.fixturePhone, waiting: waiting) { question in
            asked.keep(question)
            return false
        }
        let cancelled = await panel.calls
        XCTAssertTrue(cancelled.isEmpty, "Cancel ran \(cancelled)")
        XCTAssertEqual(asked.questions.first?.title, "Revoke Fixture phone?")
        XCTAssertEqual(asked.questions.first?.message,
                       "Fixture phone can no longer reach the Mac. Its 2 swipes still waiting are never applied."
                           + " Pairing it again makes it a new phone.")
        await panel.revoke(Self.fixturePhone, waiting: waiting) { _ in true }
        let revoked = await panel.calls
        XCTAssertEqual(revoked.map(\.arguments), [["swipe", "phones", "--revoke", "phone-1"]])
        let unread = RevokeQuestion(Self.fixturePhone, waiting: .unreadable("locked"))
        XCTAssertTrue(unread.message.contains("could not be read"), unread.message)
        XCTAssertTrue(RevokeQuestion(Self.fixturePhone, waiting: nil).message.contains("could not be read"))
    }

    func testTheNotificationSaysSwipes() {
        for (count, title) in [(1, "Cratekit: 1 swipe is waiting"), (3, "Cratekit: 3 swipes are waiting")] {
            for reason in [SwipeReason.rekordboxOpen, .backupStale, .needsPerson] {
                let notice = SwipeWatch.notice(reason, waiting: count)
                XCTAssertEqual(notice.title, title)
                XCTAssertTrue(PlainWords.isPlain(notice.title) && PlainWords.isPlain(notice.body), notice.body)
            }
        }
    }

    func testThePhonesSubmenuAndPairingSayWhatEachMeans() throws {
        let line = PhoneList.line(Self.fixturePhone, waiting: .value(SwipeFacts(
            waiting: ["phone-1": 2], lastApply: nil, reason: .none)), now: Self.now)
        XCTAssertEqual(line, "Fixture phone: never synced, 2 swipes waiting")
        let code = PairingCode(code: "40217736", expires: "2026-01-01T12:05:00.000000Z", cap: "mark")
        let utc = try XCTUnwrap(TimeZone(identifier: "UTC"))
        XCTAssertEqual(code.instructions(timeZone: utc), [
            "On the phone, open Sift, type this code under Code on Pair this phone, then tap Pair.",
            "This code works until 12:05, for a phone that only marks dislikes.",
        ])
        let unreadable = PairingCode(code: "40217736", expires: "soon", cap: "remove")
        XCTAssertFalse(unreadable.instructions().joined().contains("soon"))
        XCTAssertEqual(SwipeReviewOutcome.held(applying: false, reviewing: true, syncRunning: false), "Preparing the review...")
    }
}

/// The questions a revoke asked, kept across the confirm's closure.
private final class Asked: @unchecked Sendable {
    private let lock = NSLock()
    private var kept: [RevokeQuestion] = []

    func keep(_ question: RevokeQuestion) {
        lock.lock()
        kept.append(question)
        lock.unlock()
    }

    var questions: [RevokeQuestion] {
        lock.lock()
        defer { lock.unlock() }
        return kept
    }
}
