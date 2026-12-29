import Foundation
import XCTest

@testable import CrateEngine

/// Back up now (U1081): the one backup a person types, run from the app over
/// a fake crate, held while anything else runs, and every ending read off
/// envelopes tests/test_app_backup_fixtures.py writes from the real verb.
final class BackupRunTests: XCTestCase {
    static let day = 86_400

    /// Answers each call from a queue, records it, and, while `holding`,
    /// waits for one `release` per call before answering.
    private final class Fake: @unchecked Sendable {
        private let lock = NSLock()
        private var queue: [VerbResult]
        private var made: [VerbCall] = []
        private let gate = DispatchSemaphore(value: 0)
        let holding: Bool

        init(_ queue: [VerbResult], holding: Bool = false) {
            self.queue = queue
            self.holding = holding
        }

        var calls: [VerbCall] {
            lock.lock()
            defer { lock.unlock() }
            return made
        }

        func release() { gate.signal() }

        private func take(_ call: VerbCall) -> VerbResult {
            lock.lock()
            defer { lock.unlock() }
            made.append(call)
            return queue.isEmpty ? VerbResult.launchFailed("no fixture left") : queue.removeFirst()
        }

        func run(_ call: VerbCall) async -> VerbResult {
            let next = take(call)
            if holding {
                await withCheckedContinuation { (continuation: CheckedContinuation<Void, Never>) in
                    DispatchQueue.global().async {
                        self.gate.wait()
                        continuation.resume()
                    }
                }
            }
            return next
        }
    }

    private func controller(_ fake: Fake) -> BackupController {
        BackupController(run: { call, _ in await fake.run(call) })
    }

    private func fixture(_ name: String, replacing: (String, String)? = nil) throws -> VerbResult {
        var data = try Fixtures.data(name)
        if let pair = replacing {
            let (old, new) = pair
            let text = String(decoding: data, as: UTF8.self)
            XCTAssertTrue(text.contains(old), "\(name) holds no \(old)")
            data = Data(text.replacingOccurrences(of: old, with: new).utf8)
        }
        let code = try XCTUnwrap(JSONDecoder().decode(JSONValue.self, from: data)["exit_code"]?.numberValue)
        return CrateRunner.read(data, status: Int32(code), stderr: "")
    }

    private func queuedJob() throws -> String {
        let data = try Fixtures.data("backup_queued")
        return try XCTUnwrap(JSONDecoder().decode(JSONValue.self, from: data)["data"]?["job_id"]?.stringValue)
    }

    static func ages(_ seconds: Int) -> String {
        """
        {"files": {"state": "known", "age_seconds": \(seconds), "completed_at": "2026-01-01T00:00:00+00:00"},
         "database": {"state": "known", "age_seconds": \(seconds), "completed_at": "2026-01-01T00:00:00+00:00"}}
        """
    }

    static func state(_ overrides: [String: String] = [:]) throws -> StatusState {
        MenuSummaryTests.state(try StatusTests.glance(overrides))
    }

    // MARK: the call

    func testAClickRunsTheBackupAPersonTypesOnceAndNothingElse() async throws {
        let fake = Fake([try fixture("backup_queued"), try fixture("backup_done")])
        let made = controller(fake)
        let ending = try await XCTUnwrap(made.start(.available)).value
        let job = try queuedJob()
        XCTAssertEqual(fake.calls.map(\.arguments), [["backup", "run"], ["backup", "run", "--job", job]])
        XCTAssertTrue(fake.calls.allSatisfy { $0.timeout == .infinity }, "a backup is never cut off by the app")
        for call in fake.calls {
            for word in ["--dry-run", "--check", "--full", "--library-emptied", "restore"] {
                XCTAssertFalse(call.arguments.contains(word), "\(word) in \(call.arguments)")
            }
        }
        guard case .backedUp(let ages) = ending else { return XCTFail("not backed up: \(ending)") }
        XCTAssertEqual(ages.count, 2)
        XCTAssertTrue(ages[0].hasPrefix("Files backup: "), ages[0])
        XCTAssertTrue(ages[1].hasPrefix("Database backup: "), ages[1])
        XCTAssertEqual(ending.lines.first, MenuLine(.heading, "Backed up"))
        XCTAssertEqual(made.backupsStarted, 1)
    }

    func testASecondClickWhileOneRunsStartsNothing() async throws {
        let fake = Fake([try fixture("backup_queued"), try fixture("backup_done")], holding: true)
        let made = controller(fake)
        let first = try XCTUnwrap(made.start(.available))
        XCTAssertTrue(made.phase.isRunning)
        XCTAssertNil(made.start(.available), "a second click started a second backup")
        // One release per call the first backup makes, and two spare, so a
        // second backup that wrongly started cannot hang the suite.
        for _ in 0..<4 { fake.release() }
        _ = await first.value
        XCTAssertEqual(made.backupsStarted, 1)
        XCTAssertEqual(fake.calls.count, 2)
    }

    func testAHeldButtonRunsNothing() {
        let fake = Fake([])
        let made = controller(fake)
        XCTAssertNil(made.start(.unavailable("Quit rekordbox to back up")))
        XCTAssertEqual(fake.calls, [])
        XCTAssertEqual(made.phase, .idle)
    }

    func testABackupAlreadyRunningIsFollowedNotDrivenAgain() async throws {
        let running = try fixture("backup_queued", replacing: ("\"state\": \"queued\"", "\"state\": \"running\""))
        let fake = Fake([running])
        let ending = try await XCTUnwrap(controller(fake).start(.available)).value
        XCTAssertEqual(ending, .underWay)
        XCTAssertEqual(fake.calls.map(\.arguments), [["backup", "run"]])
    }

    func testAJobAskedEarlierIsLeftToTheTerminalNeverDriven() async throws {
        let fake = Fake([try fixture("backup_twin_emptied")])
        let ending = try await XCTUnwrap(controller(fake).start(.available)).value
        XCTAssertEqual(fake.calls.map(\.arguments), [["backup", "run"]], "the emptied job was driven")
        guard case .refused(let words, let message, _) = ending else { return XCTFail("\(ending)") }
        XCTAssertEqual(words, BackupCall.askedEarlier)
        XCTAssertTrue(message.contains("--library-emptied"), message)
    }

    // MARK: the endings

    func testRekordboxRunningIsRefusedInPlainWordsNeverDone() async throws {
        let fake = Fake([try fixture("backup_queued"), try fixture("backup_refused_rekordbox")])
        let ending = try await XCTUnwrap(controller(fake).start(.available)).value
        guard case .refused(let words, let message, _) = ending else { return XCTFail("\(ending)") }
        XCTAssertEqual(words, BackupCall.said["rekordbox-running"])
        XCTAssertFalse(message.isEmpty)
        XCTAssertEqual(ending.lines.first?.kind, .problem)
        XCTAssertTrue(ending.lines[0].text.hasPrefix("Not backed up: rekordbox"), ending.lines[0].text)
    }

    func testTheLibraryDriveAwayIsRefusedInPlainWordsNeverDone() async throws {
        let fake = Fake([try fixture("backup_queued"), try fixture("backup_refused_drive")])
        let ending = try await XCTUnwrap(controller(fake).start(.available)).value
        guard case .refused(let words, _, _) = ending else { return XCTFail("\(ending)") }
        XCTAssertEqual(words, BackupCall.said["library-root-absent"])
        XCTAssertTrue(try XCTUnwrap(words).contains("Connect it"))
    }

    func testARefusalThisAppHasNoWordsForShowsItsOwnMessage() {
        let cause = """
            {"reason": "backup-transfer-failed", "code": 75, "message": "a transfer came back non zero",
             "remediation": {"remedy": null, "steps": [], "doc": null}, "scope": "run", "retryable": true,
             "origin": ["backup", "cli"], "detail": {}}
            """
        let data = StatusTests.envelope(glance: "{}", cause: cause, exitCode: 75)
        let ending = BackupEnding(driven: CrateRunner.read(data, status: 75, stderr: ""))
        XCTAssertEqual(ending, .refused(words: nil, message: "a transfer came back non zero"))
        XCTAssertEqual(ending.lines, [MenuLine(.problem, "Not backed up: a transfer came back non zero")])
    }

    func testNoEnvelopeIsAFailureNeverDone() async throws {
        let fake = Fake([try fixture("backup_queued"),
                         .undecodable(status: 1, firstBytes: "Traceback", reason: "not JSON", stderr: "boom")])
        let ending = try await XCTUnwrap(controller(fake).start(.available)).value
        guard case .failed(let message) = ending else { return XCTFail("\(ending)") }
        XCTAssertTrue(message.contains("printed no envelope"), message)
    }

    func testASucceededJobWhoseAgesAreNotBothFreshIsNotSaidAsDone() throws {
        let stale = try fixture("backup_done", replacing: ("\"state\": \"known\"", "\"state\": \"never-recorded\""))
        guard case .failed = BackupEnding(driven: stale) else { return XCTFail("a stale age read as backed up") }
    }

    // MARK: when it is offered

    func testOfferedOnlyWithRekordboxClosedAndNothingRunning() throws {
        XCTAssertEqual(BackupAvailability.of(try Self.state()), .available)
        XCTAssertEqual(BackupAvailability.of(try Self.state()).title, "Back up now")
        XCTAssertEqual(BackupAvailability.of(try Self.state(["rekordbox": "\"open\""])).title,
                       "Quit rekordbox to back up")
        XCTAssertEqual(BackupAvailability.of(try Self.state(["rekordbox": "\"unknown\""])).title,
                       "Quit rekordbox to back up")
        let job = "[{\"job_id\": \"job-1\", \"verb\": \"intake.tidal\", \"state\": \"running\"}]"
        XCTAssertEqual(BackupAvailability.of(try Self.state(["jobs_running": job])).title,
                       "Waiting for a job to finish")
        XCTAssertEqual(BackupAvailability.of(.initial).title, "Waiting for status")
        let failed = StatusState.initial.recording(.failure(.launchFailed("no crate")), at: StatusTests.noon)
        XCTAssertEqual(BackupAvailability.of(failed).title, "Waiting for status")
    }

    func testABackupTheAppDidNotStartReadsAsRunningAndHoldsTheRest() throws {
        let job = "[{\"job_id\": \"job-1\", \"verb\": \"backup.run\", \"state\": \"running\"}]"
        let state = try Self.state(["jobs_running": job, "attention": "\"running\""])
        XCTAssertEqual(BackupAvailability.of(state).title, "Backing up...")
        XCTAssertTrue(BackupAvailability.isRunning(state, backingUp: false))
        let made = MenuSummary.of(state, now: StatusTests.noon)
        XCTAssertEqual(made.library, "Library: a backup is running, rekordbox closed")
        XCTAssertEqual(made.sync, "Sync: a backup is running")
        XCTAssertFalse(made.syncEnabled)
        XCTAssertEqual(SyncAvailability.of(state).reason.map { $0.hasPrefix("Sync waits") }, true)
        XCTAssertEqual(
            SwipeReviewOutcome.held(applying: false, reviewing: false, syncRunning: false, backingUp: true),
            "A backup is running")
    }

    func testTheAppsOwnBackupHoldsSyncAndIsHeldByEachOtherRun() throws {
        let state = try Self.state()
        let made = MenuSummary.of(state, backupRunning: true, now: StatusTests.noon)
        XCTAssertEqual(made.sync, "Sync: a backup is running")
        XCTAssertFalse(made.syncEnabled)
        XCTAssertEqual(made.library, "Library: a backup is running, rekordbox closed")
        XCTAssertEqual(BackupAvailability.of(state, holds: BackupHolds(backingUp: true)).title, "Backing up...")
        XCTAssertEqual(BackupAvailability.of(state, holds: BackupHolds(syncRunning: true)).title,
                       "Waiting for the sync pass to finish")
        XCTAssertEqual(BackupAvailability.of(state, holds: BackupHolds(applying: true)).title,
                       "Waiting for the swipe apply to finish")
        XCTAssertEqual(BackupAvailability.of(state, holds: BackupHolds(reviewing: true)).title,
                       "Waiting for the swipe review to finish")
    }

    // MARK: every backup lead reaches the button

    func testADueBackupOpensLibraryAtTheButtonAndStartsNothing() throws {
        let made = MenuSummary.of(try Self.state(["attention": "\"backup-due\"", "backup": Self.ages(9 * Self.day)]),
                                  now: StatusTests.noon)
        XCTAssertEqual(made.needsYou, [MenuAction("Back up now (the last is 9 days old)...", .window(.library))])
        XCTAssertTrue(made.needsYou[0].acts(in: .needsYou))
    }

    func testSwipesHeldByTheBackupAloneOpenLibrary() throws {
        let alone = try SwipeBlockersTests.glance(reason: "backup_stale", blockers: "[\(SwipeBlockersTests.backup)]")
        XCTAssertEqual(MenuSummaryTests.summary(alone).swipe?.target, .window(.library))
        XCTAssertNil(MenuSummary.phonesBackup(MenuSummaryTests.state(alone)))
        let both = try SwipeBlockersTests.glance(
            reason: "backup_stale", blockers: "[\(SwipeBlockersTests.rekordbox), \(SwipeBlockersTests.backup)]")
        XCTAssertEqual(MenuSummaryTests.summary(both).swipe?.target, .window(.phones))
        XCTAssertEqual(MenuSummary.phonesBackup(MenuSummaryTests.state(both)),
                       MenuAction("Back up now...", .window(.library)))
    }

    func testARefusedAcknowledgmentForAnOldBackupOffersTheButton() throws {
        XCTAssertTrue(AcknowledgmentOutcome(try fixture("ack_too_old")).offersBackup)
        XCTAssertFalse(AcknowledgmentOutcome(try fixture("ack_minted")).offersBackup)
        XCTAssertTrue(try XCTUnwrap(SwipeReviewCall.said["backup-not-fresh"]).contains("Back up now"))
    }

    // MARK: the app's own backups (U1102)

    func testTheAppsOwnBackupRunsEachPortionAloneInOrder() async throws {
        let fake = Fake([try fixture("backup_queued"), try fixture("backup_done"),
                         try fixture("backup_queued"), try fixture("backup_done")])
        let made = controller(fake)
        let ending = try await XCTUnwrap(made.start(.available, portions: [.database, .files])).value
        let job = try queuedJob()
        XCTAssertEqual(fake.calls.map(\.arguments), [
            ["backup", "run", "--only", "database"], ["backup", "run", "--job", job],
            ["backup", "run", "--only", "files"], ["backup", "run", "--job", job],
        ])
        guard case .backedUp(let lines) = ending else { return XCTFail("\(ending)") }
        XCTAssertEqual(lines.count, 2)
        XCTAssertEqual(made.portions, [], "the portions outlived the run")
    }

    func testAPortionAloneIsJudgedByItsOwnAgeOnly() throws {
        let staleFiles = try fixture("backup_done", replacing: (
            "\"portion\": \"files\",\n        \"state\": \"known\"",
            "\"portion\": \"files\",\n        \"state\": \"never-recorded\""))
        guard case .backedUp(let lines) = BackupEnding(driven: staleFiles, portions: [.database]) else {
            return XCTFail("a database backup was judged by the files' age")
        }
        XCTAssertEqual(lines.count, 1)
        guard case .failed = BackupEnding(driven: staleFiles) else {
            return XCTFail("Back up now read as done with the files never recorded")
        }
    }

    func testAPortionRefusedStillRunsTheRestAndSaysTheRefusal() async throws {
        let fake = Fake([try fixture("backup_refused_rekordbox"), try fixture("backup_queued"), try fixture("backup_done")])
        let ending = try await XCTUnwrap(controller(fake).start(.available, portions: [.database, .files])).value
        XCTAssertEqual(fake.calls.first?.arguments, ["backup", "run", "--only", "database"])
        XCTAssertEqual(fake.calls.count, 3, "the day's files were dropped after the database was refused")
        guard case .refused = ending else { return XCTFail("\(ending)") }
    }

    // MARK: which failure is worth trying again (U1243)

    private func refused(
        _ reason: String, retryable: Bool = false, listed: [String] = [], message: String? = nil,
        inner innerDetail: String = "{}"
    ) -> BackupEnding {
        let detail = listed.isEmpty ? "{}" : "{\"permanent_reasons\": [\(listed.map { "\"\($0)\"" }.joined(separator: ", "))]}"
        func cause(_ reason: String, _ detail: String, inner: String) -> String {
            """
            {"reason": "\(reason)", "code": 1, "message": "\(message ?? "\(reason) said")",
             "remediation": {"remedy": null, "steps": [], "doc": null}, "scope": "run", "retryable": \(retryable),
             "origin": [], "detail": \(detail), "inner": \(inner)}
            """
        }
        let whole = cause("no-evidence", detail, inner: cause(reason, innerDetail, inner: "null"))
        let data = StatusTests.envelope(glance: "{}", cause: whole, exitCode: 1)
        return BackupEnding(driven: CrateRunner.read(data, status: 1, stderr: ""))
    }

    func testEachRefusalSaysWhetherTryingAgainCanSettleIt() throws {
        for reason in BackupCall.driveAway { XCTAssertEqual(refused(reason).retry, .driveBack, reason) }
        for reason in BackupCall.settled { XCTAssertEqual(refused(reason).retry, .settled, reason) }
        // One this app does not name is tried again, never dropped.
        for reason in ["backup-transfer-failed", "backup-destination-unreadable", "rekordbox-running", "a-new-one"] {
            XCTAssertEqual(refused(reason).retry, .later, reason)
        }
        XCTAssertEqual(refused("library-root-unproven", retryable: true).retry, .later)
        XCTAssertEqual(refused("cancelled", retryable: true).retry, .settled, "a job a person cancelled ran again")
        XCTAssertEqual(BackupEnding.failed("no envelope").retry, .later)
    }

    /// A copy of `portion` that failed saying `said`, as the verb nests it.
    private func failedCopy(_ portion: String, _ said: String) -> BackupEnding {
        refused("backup-transfer-failed", retryable: true, message: "\(portion): \(portion) portion failed: \(said)",
                inner: "{\"portions\": [\"\(portion)\"]}")
    }

    func testADestinationWithNoRoomForTheDatabaseIsLeftUntilSomethingChanges() {
        for said in ["write master.db: no space left on device", "googleapi: Error 403: storageQuotaExceeded"] {
            XCTAssertEqual(failedCopy("database", said).retry, .settled, said)
        }
        XCTAssertEqual(failedCopy("database", "dial tcp: no such host").retry, .later)
    }

    func testTheNoRoomFixtureHoldsTheDatabaseAndNotTheFiles() async throws {
        let fake = Fake([try fixture("backup_queued"), try fixture("backup_no_room")])
        let endings = try await XCTUnwrap(controller(fake).begin(.available)).value
        XCTAssertEqual(endings.overall.retry, .settled)
        XCTAssertEqual(endings.overall.lines.first?.text, "Not backed up: \(BackupCall.noRoomSaid)")
        XCTAssertEqual(endings.byPortion[.database], endings.overall)
        // One job for both portions says nothing of the files, tried again.
        let files = try XCTUnwrap(endings.byPortion[.files])
        XCTAssertEqual(files.retry, .later)
        XCTAssertEqual(files.lines.map(\.text), ["Not backed up: \(BackupCall.oneJobStopped)"])
    }

    func testAFullDiskOnThisMacIsNotSaidAsAFullDestination() {
        // The stores the files portion copies first, into a folder on this Mac.
        let ending = failedCopy("files", "no private folder could be made: [Errno 28] No space left on device")
        XCTAssertEqual(ending.retry, .later)
        XCTAssertFalse(ending.lines.contains { $0.text.contains(BackupCall.noRoomSaid) })
    }

    func testTwoPortionsRefusedApartAreLeftOnlyWhenNeitherCanBeRetried() {
        let foreign = "backup-destination-foreign"
        XCTAssertEqual(refused(foreign, listed: [foreign, "rekordbox-running"]).retry, .later)
        XCTAssertEqual(refused(foreign, listed: [foreign, "library-root-unproven"]).retry, .settled)
        XCTAssertEqual(refused(foreign, listed: ["database-absent", foreign]).retry, .driveBack)
    }

    func testTheDriveAwayFixtureIsTriedAgainWhenTheDriveComesBack() async throws {
        let fake = Fake([try fixture("backup_queued"), try fixture("backup_refused_drive")])
        let endings = try await XCTUnwrap(controller(fake).begin(.available)).value
        XCTAssertEqual(endings.overall.retry, .driveBack)
        XCTAssertEqual(endings.byPortion, [.database: endings.overall, .files: endings.overall])
    }

    func testEachPortionEndsWithItsOwnEnding() async throws {
        let fake = Fake([try fixture("backup_refused_rekordbox"), try fixture("backup_queued"), try fixture("backup_done")])
        let endings = try await XCTUnwrap(controller(fake).begin(.available, portions: [.database, .files])).value
        XCTAssertEqual(endings.byPortion[.database], endings.overall)
        guard case .backedUp? = endings.byPortion[.files] else { return XCTFail("\(endings)") }
    }
}
