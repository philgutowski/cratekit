import Foundation
import XCTest

@testable import CrateEngine

/// The menu's summary and the window's sections (U1041), over the glance of
/// Phillip's screenshot and an all clear one, read without a screen.
final class MenuSummaryTests: XCTestCase {
    static let noon = StatusTests.noon
    static let hour = 3_600.0
    static let day = 86_400.0

    static func instant(_ secondsBefore: Double) -> String {
        let formatter = ISO8601DateFormatter()
        return formatter.string(from: noon.addingTimeInterval(-secondsBefore))
    }

    static func gate(
        _ run: String, verb: String, gate: String, title: String?, ago: Double, old: Bool,
        options: String = "[\"apply\", \"abort\"]", writes: Bool = true
    ) -> String {
        let named = title.map { "\"\($0)\"" } ?? "null"
        return """
            {"run_id": "\(run)", "verb": "\(verb)", "gate": "\(gate)", "options": \(options),
             "explicit": true, "writes_database": \(writes), "since": "\(instant(ago))",
             "old": \(old), "title": \(named)}
            """
    }

    /// The glance of Phillip's screenshot: six gates, four of them old, two
    /// landings alike but for their age; a backup job running; 48 answers a
    /// person applies; the night pass stopped on a line ending in a flag.
    static func screenshotGlance() throws -> Glance {
        let gates = [
            gate("id-run-a1b2c3d4e5", verb: "intake.land", gate: "intake.land.native",
                 title: "Landing approval", ago: 2 * hour, old: false),
            gate("id-run-f6a7b8c9d0", verb: "intake.land", gate: "intake.land.native",
                 title: "Landing approval", ago: 5 * hour, old: false),
            gate("id-run-0a1b2c3d4e", verb: "session.ack", gate: "session.ack.backup",
                 title: "Backup check", ago: 9 * day, old: true),
            gate("id-run-5f6a7b8c9d", verb: "delete.review", gate: "delete.review.confirm",
                 title: "Delete review", ago: 15 * day, old: true),
            gate("id-run-9e8d7c6b5a", verb: "intake.land", gate: "intake.land.native",
                 title: "Landing approval", ago: 20 * day, old: true),
            gate("id-run-4f3e2d1c0b", verb: "profile.set", gate: "profile.set.apply",
                 title: "Module change", ago: 31 * day, old: true, writes: false),
        ]
        return try StatusTests.glance([
            "attention": "\"gate\"",
            "jobs_running": "[{\"job_id\": \"job-4f2a9c1d77\", \"verb\": \"backup.run\", \"state\": \"running\"}]",
            "gates": "[" + gates.joined(separator: ", ") + "]",
            "night": """
                {"outcome": "stopped", "line": "night of 2026-12-01: stopped, provider-held: another driver has held the streaming provider for 120 seconds without finishing a call; one call at a time per account; run crate sync land --pass-run id-pass-9f8e7d6c5b",
                 "gate_run": null, "pass_run": null, "staging": null}
                """,
            "swipe": """
                {"waiting": {"phone-7c1e9a": 48}, "last_apply": null, "reason": "needs_person"}
                """,
        ])
    }

    static let phones = PhoneFacts(
        service: .value(ServiceReading(
            installed: true, loaded: "loaded", answering: true, port: 8765, problems: [],
            address: "https://mac.example.ts.net", addressSaid: "")),
        phones: .value([PairedPhone(
            phone: "phone-7c1e9a", label: "Test phone", cap: "remove",
            pairedAt: "2026-01-01T00:00:00+00:00", revokedAt: nil, lastSynced: nil)]))

    static func state(_ glance: Glance) -> StatusState {
        StatusState.initial.recording(.reading(glance), at: noon)
    }

    static func summary(_ glance: Glance, phones: PhoneFacts = phones) -> MenuSummary {
        MenuSummary.of(state(glance), phones: phones, now: noon)
    }

    // MARK: Phillip's screenshot

    /// U1064: Phillip's menu showed two entries for one waiting landing and
    /// the pass's commands as lines; a Sync pass stopped at its landing now
    /// leaves the glance's one action for that gate and no command.
    func testASyncPassStoppedAtItsLandingGivesOneActionForTheGateAndNoCommand() throws {
        guard case .reading(let glance) = StatusOutcome(
            CrateRunner.read(try Fixtures.data("status_gate"), status: 0, stderr: "")) else {
            return XCTFail("status_gate did not read as a glance")
        }
        func ending(_ name: String) throws -> SyncEnding {
            let data = try Fixtures.data(name)
            let code = try XCTUnwrap(JSONDecoder().decode(JSONValue.self, from: data)["exit_code"]?.numberValue)
            return SyncEnding(CrateRunner.read(data, status: Int32(code), stderr: ""))
        }
        let stopped = try ending("sync_land_gate")
        guard case .atGate = stopped else { return XCTFail("sync_land_gate is not the landing's stop") }
        XCTAssertEqual(MenuSummary.pending(after: stopped), [])
        let made = MenuSummary.of(
            Self.state(glance), pending: MenuSummary.pending(after: stopped),
            now: StatusFixtureTests.heldNow)
        let landing = made.needsYou.filter { $0.target == .gate(runId: "run-fixture-landing") }
        XCTAssertEqual(landing.map(\.title), ["Landing approval (started 3 h ago)..."])
        XCTAssertEqual(made.needsYou.count, 1, "\(made.needsYou)")
        XCTAssertNil(made.night, "the night pass waiting at the same gate is no second entry")
        for title in made.titles + [made.sync, made.library, made.phones] {
            XCTAssertFalse(title.contains("crate ") || title.contains("--"), title)
        }
        // The acknowledgment stop still leaves its own action.
        XCTAssertEqual(
            MenuSummary.pending(after: try ending("sync_land_acknowledgment")).map(\.title),
            ["Confirm the backups are recent..."])
    }

    func testTheScreenshotLeadsWithAPlainVerdictAndTheSwipes() throws {
        let made = Self.summary(try Self.screenshotGlance())
        XCTAssertEqual(made.verdict, "Needs you: 48 swipes, 2 approvals")
        XCTAssertEqual(made.tone, .needsYou)
        XCTAssertEqual(made.count, 50)
        XCTAssertEqual(made.badge, "50")
        XCTAssertEqual(made.needsYou.map(\.title), [
            "Review 48 swipes...",
            "Landing approval (started 2 h ago)...",
            "Landing approval (started 5 h ago)...",
        ])
        XCTAssertEqual(made.needsYou[0].target, .swipeReview, "U1078: the review, not a scroll to Phones")
        XCTAssertEqual(made.needsYou[1].target, .gate(runId: "id-run-a1b2c3d4e5"))
        XCTAssertEqual(made.library, "Library: a backup is running, rekordbox closed", "U1081: its backup job is running")
        XCTAssertEqual(made.sync, "Sync: a backup is running")
        XCTAssertFalse(made.syncEnabled)
        XCTAssertEqual(made.phones, "Phones: service on, 1 paired")
        XCTAssertEqual(made.phoneAddress, "https://mac.example.ts.net")
        XCTAssertEqual(made.night?.title, "Night pass stopped: another driver has held the\u{2026}")
        XCTAssertEqual(made.night?.target, .window(.sync))
    }

    func testTheScreenshotPutsFourOldGatesInOlderOldestFirst() throws {
        let made = Self.summary(try Self.screenshotGlance())
        XCTAssertEqual(made.older.map(\.title), [
            "Module change, 31 days", "Landing approval, 20 days",
            "Delete review, 15 days", "Backup check, 9 days",
        ])
        XCTAssertEqual(made.older.map(\.dismissable), [true, true, true, true])
        XCTAssertTrue(made.titles.contains("Older approvals (4)"))
    }

    func testNoTitleCarriesAnIdATimeOrAFlag() throws {
        let made = Self.summary(try Self.screenshotGlance())
        let all = made.titles + made.older.map(\.title)
        for title in all {
            for word in title.split(separator: " ") {
                XCTAssertFalse(MenuSummary.looksInternal(String(word)), "\(word) in \(title)")
            }
            XCTAssertNil(title.range(of: #"\d{4}-\d{2}-\d{2}"#, options: .regularExpression), title)
            XCTAssertFalse(title.contains("--"), title)
            for id in ["id-run", "job-", "phone-", "intake.land", "session.ack", "backup.run"] {
                XCTAssertFalse(title.contains(id), "\(id) in \(title)")
            }
        }
    }

    func testNoTwoTitlesAreAlikeAndTheMenuStaysSmall() throws {
        let made = Self.summary(try Self.screenshotGlance())
        XCTAssertEqual(Set(made.titles).count, made.titles.count, "\(made.titles)")
        XCTAssertEqual(Set(made.older.map(\.title)).count, made.older.count)
        XCTAssertLessThanOrEqual(made.itemCount, 12, "\(made.titles)")
        for title in made.titles + made.older.map(\.title) {
            XCTAssertLessThanOrEqual(title.count, MenuSummary.titleLimit, title)
        }
    }

    func testGatesAlikeInNameAndAgeAreToldApart() throws {
        let glance = try StatusTests.glance([
            "attention": "\"gate\"",
            "gates": "[" + [
                Self.gate("id-run-1", verb: "intake.land", gate: "intake.land.native",
                          title: "Landing approval", ago: Self.hour, old: false, writes: true),
                Self.gate("id-run-2", verb: "intake.land", gate: "intake.land.confirm",
                          title: "Landing approval", ago: Self.hour, old: false, writes: false),
                Self.gate("id-run-3", verb: "intake.land", gate: "intake.land.native",
                          title: "Landing approval", ago: Self.hour, old: false, writes: true),
            ].joined(separator: ", ") + "]",
        ])
        let titles = Self.summary(glance).needsYou.map(\.title)
        XCTAssertEqual(titles.count, 3)
        XCTAssertEqual(Set(titles).count, 3, "\(titles)")
        XCTAssertTrue(titles.contains("Landing approval (started 1 h ago, no writes)..."), "\(titles)")
        XCTAssertTrue(titles.allSatisfy { $0.count <= MenuSummary.titleLimit }, "\(titles)")
    }

    // MARK: all clear

    func testAnAllClearGlanceReadsAllGood() throws {
        let made = Self.summary(try StatusTests.glance())
        XCTAssertEqual(made.verdict, "All good")
        XCTAssertEqual(made.tone, .good)
        XCTAssertEqual(made.needsYou, [])
        XCTAssertEqual(made.older, [])
        XCTAssertNil(made.night)
        XCTAssertNil(made.badge)
        XCTAssertEqual(made.sync, "Sync now")
        XCTAssertTrue(made.syncEnabled)
        XCTAssertEqual(made.symbolName, "checkmark.circle.fill")
        XCTAssertEqual(made.verdictSymbolName, "checkmark.circle")
    }

    func testOnlyOldGatesLeaveTheVerdictAllGood() throws {
        let glance = try StatusTests.glance([
            "attention": "\"gate\"",
            "gates": "[" + Self.gate("id-run-1", verb: "delete.review", gate: "delete.review.confirm",
                                     title: "Delete review", ago: 12 * Self.day, old: true) + "]",
        ])
        let made = Self.summary(glance)
        XCTAssertEqual(made.verdict, "All good")
        XCTAssertEqual(made.older.map(\.title), ["Delete review, 12 days"])
    }

    func testAnOldGateNeverHidesADueBackup() throws {
        let nine = 9 * 86_400
        let glance = try StatusTests.glance([
            "attention": "\"gate\"",
            "backup": """
                {"files": {"state": "known", "age_seconds": \(nine), "completed_at": "2026-01-01T00:00:00+00:00"},
                 "database": {"state": "known", "age_seconds": \(nine), "completed_at": "2026-01-01T00:00:00+00:00"}}
                """,
            "gates": "[" + Self.gate("id-run-1", verb: "profile.set", gate: "profile.set.apply",
                                     title: "Module change", ago: 12 * Self.day, old: true, writes: false) + "]",
        ])
        let made = Self.summary(glance)
        XCTAssertEqual(made.verdict, "Needs you: a backup")
        XCTAssertEqual(made.needsYou, [MenuAction("Back up now (the last is 9 days old)...", .window(.library))])
        XCTAssertEqual(made.badge, "1")
    }

    func testAnOldGateNeverHidesARunningJob() throws {
        let glance = try StatusTests.glance([
            "attention": "\"gate\"",
            "jobs_running": "[{\"job_id\": \"job-1\", \"verb\": \"intake.tidal\", \"state\": \"running\"}]",
            "gates": "[" + Self.gate("id-run-1", verb: "delete.review", gate: "delete.review.confirm",
                                     title: "Delete review", ago: 12 * Self.day, old: true) + "]",
        ])
        XCTAssertEqual(Self.summary(glance).verdict, "Working: a job is running")
    }

    func testANightCauseThatReadsAsCodeIsLeftToTheWindow() {
        for line in [
            "night of 2026-12-01: refused: crate sync night runs with --budget only",
            "night of 2026-12-01: stopped, rekordbox-open: ('rekordbox',) is running, so nothing was landed",
            "night of 2026-12-01: refused: so crate sync night makes no call",
        ] {
            XCTAssertNil(MenuSummary.plainNight(line), line)
        }
        XCTAssertEqual(MenuSummary.plainNight("night of 2026-12-01: stopped, x: The account is not paired; y"),
                       "the account is not paired")
    }

    func testAPhoneLastSyncedReadsAsARelativeTime() {
        let phone = PairedPhone(
            phone: "phone-1", label: "Test phone", cap: "remove", pairedAt: "2026-01-01T00:00:00Z",
            revokedAt: nil, lastSynced: "2026-01-02T00:00:00.000000Z")
        let now = ISO8601DateFormatter().date(from: "2026-01-03T00:00:00Z")!
        XCTAssertEqual(PhoneList.line(phone, waiting: nil, now: now),
                       "Test phone: last synced 1 day ago, swipes waiting not read yet")
    }

    func testAFailIsNeverAllGood() throws {
        let made = Self.summary(try StatusTests.glance(["attention": "\"fail\""]))
        XCTAssertEqual(made.verdict, "Needs you: 1 problem")
        XCTAssertEqual(made.tone, .problem)
        XCTAssertEqual(made.needsYou.map(\.title), ["Show the problem..."])
    }

    func testAGateWithNoPlainNameIsCalledAnApprovalAndOneWithNoAbortIsNotDismissed() throws {
        let glance = try StatusTests.glance([
            "attention": "\"gate\"",
            "gates": "[" + Self.gate("id-run-1", verb: "sync.pair", gate: "sync.pair.rekordbox",
                                     title: nil, ago: 10 * Self.day, old: true,
                                     options: "[\"apply\", \"skip\"]") + "]",
        ])
        let older = try XCTUnwrap(Self.summary(glance).older.first)
        XCTAssertEqual(older.title, "Approval, 10 days")
        XCTAssertFalse(older.dismissable)
    }

    func testAFailedReadSaysSoAndNothingYetSaysReading() {
        XCTAssertEqual(MenuSummary.of(.initial).verdict, "Reading status")
        let failed = StatusState.initial.recording(.failure(.launchFailed("no crate")), at: Self.noon)
        let made = MenuSummary.of(failed)
        XCTAssertEqual(made.verdict, "Status could not be read")
        XCTAssertEqual(made.tone, .problem)
        XCTAssertEqual(made.needsYou.map(\.title), ["Show the problem..."])
    }

    func testTheAppsAcknowledgmentComesFirst() throws {
        let made = MenuSummary.of(
            Self.state(try StatusTests.glance()), phones: Self.phones,
            pending: [MenuAction(MenuSummary.backupCheckTitle, .acknowledgment(passRun: "id-pass-1"))],
            now: Self.noon)
        XCTAssertEqual(made.needsYou.first?.title, "Confirm the backups are recent...")
        XCTAssertEqual(made.verdict, "Needs you: a backup check")
    }

    // MARK: words

    func testClipCutsAtAWordAndKeepsTheOpener() {
        let long = "Landing approval for a very long named thing that runs on and on (started 2 h ago)..."
        let cut = MenuSummary.clip(long)
        XCTAssertLessThanOrEqual(cut.count, MenuSummary.titleLimit)
        XCTAssertTrue(cut.hasSuffix("\u{2026}..."), cut)
        XCTAssertFalse(cut.dropLast(4).hasSuffix(" "), cut)
        XCTAssertEqual(MenuSummary.clip("Short"), "Short")
    }

    func testSpansAreRelativeAndShort() {
        XCTAssertEqual(MenuSummary.ago(30), "just now")
        XCTAssertEqual(MenuSummary.span(300), "5 min")
        XCTAssertEqual(MenuSummary.ago(7_200), "2 h ago")
        XCTAssertEqual(MenuSummary.span(86_400), "1 day")
        XCTAssertEqual(MenuSummary.span(31 * 86_400), "31 days")
    }

    // MARK: the window

    func testTheWindowHoldsEveryLineTheOldMenuShowed() throws {
        let state = Self.state(try Self.screenshotGlance())
        let utc = TimeZone(identifier: "UTC")!
        let blocks = DetailSections.of(state, timeZone: utc)
        XCTAssertEqual(blocks.map(\.section), DetailSection.allCases)
        let shown = blocks.flatMap(\.lines)
        for line in StatusMenu.lines(for: state, timeZone: utc) {
            XCTAssertTrue(shown.contains(line), "\(line.text) is not in the window")
        }
        let older = try XCTUnwrap(blocks.first { $0.section == .older })
        XCTAssertEqual(older.lines.count, 12)
        // Each older approval in view by its plain name, its run id kept under Details (U1083).
        XCTAssertEqual(older.lines.filter { $0.kind == .item }.count, 4)
        XCTAssertEqual(older.lines.filter { $0.kind == .detail && $0.text.hasPrefix("Run id-run-") }.count, 4,
                       "the window keeps the ids")
    }

    // MARK: Dismiss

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
    }

    private func fixture(_ name: String) throws -> VerbResult {
        let data = try Fixtures.data(name)
        let code = try XCTUnwrap(JSONDecoder().decode(JSONValue.self, from: data)["exit_code"]?.numberValue)
        return CrateRunner.read(data, status: Int32(code), stderr: "")
    }

    private static let landing = OlderGate(
        runId: "id-fixture-1", gate: "intake.land.native", title: "Landing approval, 20 days",
        name: "Landing approval", age: "20 days", writesDatabase: true, dismissable: true)

    func testDismissReadsTheGateAndSendsNothingUntilConfirmed() async throws {
        let fake = Fake([try fixture("run_show_landing_writes")])
        let dismissal = GateDismissal { call in fake.run(call) }
        let step = await dismissal.prepare(Self.landing)
        guard case .confirm(let offer) = step else { return XCTFail("\(step)") }
        XCTAssertEqual(fake.calls.map(\.arguments), [["run", "show", "id-fixture-1"]])
        XCTAssertEqual(offer.question, "Dismiss the landing approval?")
        XCTAssertTrue(offer.detail.contains("20 days"), offer.detail)
        XCTAssertTrue(offer.detail.contains("Nothing it planned is written to the library."), offer.detail)
    }

    func testDismissAnswersAbortForThatRunOnlyAndNeverContinues() async throws {
        let answered = CrateRunner.read(
            StatusTests.envelope(glance: StatusTests.glanceText()), status: 0, stderr: "")
        let fake = Fake([try fixture("run_show_landing_writes"), answered])
        let dismissal = GateDismissal { call in fake.run(call) }
        guard case .confirm(let offer) = await dismissal.prepare(Self.landing) else {
            return XCTFail("not offered")
        }
        let step = await dismissal.dismiss(offer)
        XCTAssertEqual(step, .dismissed("Dismissed"))
        XCTAssertEqual(fake.calls.last?.arguments, [
            "run", "decide", "id-fixture-1", "intake.land.native", "abort", "--actor", "app",
            "--expect-digest", "digest-fixture-1",
        ])
        XCTAssertFalse(fake.calls.flatMap(\.arguments).contains("--continue"))
    }

    func testDismissRefusesAGateThatMovedOrOffersNoAbort() async throws {
        let moved = OlderGate(
            runId: "id-fixture-1", gate: "intake.land.confirm", title: "x", name: "Landing approval",
            age: "9 days", writesDatabase: true, dismissable: true)
        let fake = Fake([try fixture("run_show_landing_writes")])
        let step = await GateDismissal { call in fake.run(call) }.prepare(moved)
        guard case .failed = step else { return XCTFail("\(step)") }
        XCTAssertEqual(fake.calls.count, 1)

        let none = OlderGate(
            runId: "id-run-1", gate: "sync.pair.rekordbox", title: "x", name: "Approval",
            age: "9 days", writesDatabase: true, dismissable: false)
        let idle = Fake([])
        let refused = await GateDismissal(run: { call in idle.run(call) }).prepare(none)
        guard case .failed = refused else { return XCTFail("a gate with no abort was offered") }
        XCTAssertEqual(idle.calls, [])
    }
}
