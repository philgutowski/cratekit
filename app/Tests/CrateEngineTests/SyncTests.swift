import Foundation
import XCTest

@testable import CrateEngine

/// The Sync item (U967) over a fake `crate` that writes the recorded progress
/// stream of `sync land` and an ending envelope, both written by
/// tests/test_app_fixtures.py from the real verb.
final class SyncTests: XCTestCase {
    private var folder: URL!

    override func setUpWithError() throws {
        folder = FileManager.default.temporaryDirectory
            .appendingPathComponent("crate-sync-\(UUID().uuidString)", isDirectory: true)
        try FileManager.default.createDirectory(at: folder, withIntermediateDirectories: true)
    }

    override func tearDownWithError() throws {
        try? FileManager.default.removeItem(at: folder)
    }

    private func path(_ name: String) -> String { folder.appendingPathComponent(name).path }

    /// A fake crate whose body is `script`; `$DIR` is this test's folder.
    private func fake(_ script: String) throws -> String {
        let crate = path("crate")
        try ("#!/bin/sh\nDIR='\(folder.path)'\n" + script + "\n")
            .write(toFile: crate, atomically: true, encoding: .utf8)
        try FileManager.default.setAttributes([.posixPermissions: 0o755], ofItemAtPath: crate)
        return crate
    }

    /// The recorded stream, written as the lines the verb wrote.
    private func stream() throws -> [String] {
        let value = try JSONDecoder().decode([String].self, from: Fixtures.data("sync_land_progress"))
        try (value.joined(separator: "\n") + "\n")
            .write(toFile: path("stream.txt"), atomically: true, encoding: .utf8)
        return value
    }

    private func ending(_ fixture: String) throws -> SyncEnding {
        let data = try Fixtures.data(fixture)
        let status = try XCTUnwrap(JSONDecoder().decode(JSONValue.self, from: data)["exit_code"]?.numberValue)
        return SyncEnding(CrateRunner.read(data, status: Int32(status), stderr: ""))
    }

    private func controller(_ crate: String, seen: Seen) -> SyncController {
        SyncController(
            run: { call, onLine in
                await withCheckedContinuation { continuation in
                    DispatchQueue.global().async {
                        continuation.resume(
                            returning: CrateRunner(path: crate).runPass(call, onLine: onLine))
                    }
                }
            }, changed: { seen.add($0) })
    }

    private func glance(_ name: String) throws -> StatusState {
        let read = StatusOutcome(CrateRunner.read(try Fixtures.data(name), status: 0, stderr: ""))
        return StatusState.initial.recording(read, at: Date())
    }

    private func waitFor(_ file: String, seconds: TimeInterval = 10) -> Bool {
        let until = Date().addingTimeInterval(seconds)
        while Date() < until {
            if FileManager.default.fileExists(atPath: path(file)) { return true }
            usleep(20_000)
        }
        return false
    }

    // MARK: the pass

    func testAPassStreamsItsStepsInOrderAndEndsAtTheGate() async throws {
        let lines = try stream()
        let crate = try fake(
            """
            printf '%s\\n' "$@" > "$DIR/args.txt"
            cat "$DIR/stream.txt" >&2
            cat '\(Fixtures.url("sync_land_gate").path)'
            exit 12
            """)
        let seen = Seen()
        let task = try XCTUnwrap(controller(crate, seen: seen).start(.available(passRun: nil)))
        let ended = await task.value

        let args = try String(contentsOfFile: path("args.txt"), encoding: .utf8)
        XCTAssertEqual(args, "--output\njson\n--progress\njson\nsync\nland\n--pairs\n")
        guard case .atGate(let gate, let run, _, let steps, _) = ended else {
            return XCTFail("not the gate: \(ended)")
        }
        XCTAssertEqual(gate, "intake.land.native")
        XCTAssertEqual(run, "land-run")
        XCTAssertEqual(ended.lines.first?.text, "Sync stopped at the landing gate")
        XCTAssertTrue(steps.first?.contains("crate run decide land-run") == true, "\(steps)")
        XCTAssertNil(ended.passToContinue, "a landing gate's pass was left to continue")

        let shown = seen.progress.compactMap { $0.step?.index }
        XCTAssertEqual(shown, shown.sorted(), "steps went backwards")
        let recorded = lines.compactMap(ProgressEvent.decode).compactMap { event -> Int? in
            if case .step(let step) = event { return step.index }
            return nil
        }
        XCTAssertEqual(Set(shown), Set(recorded))
        let last = try XCTUnwrap(seen.progress.last)
        XCTAssertEqual(last.endedWith, 12)
        XCTAssertEqual(last.skipped, 0, "crate's closing text after end was counted")
        XCTAssertEqual(last.lines.first?.text, "step 12 of 12, land")
        XCTAssertTrue(
            seen.progress.contains { $0.lines.contains { $0.text == "intake job: 2 of 2 settled, succeeded" } },
            "a job's counts were never shown")
    }

    func testACrateThatExitsWithoutAnEnvelopeIsAFailureNamingItsStatusAndLastEvent() async throws {
        let first = try XCTUnwrap(try stream().first)
        try (first + "\n").write(toFile: path("one.txt"), atomically: true, encoding: .utf8)
        let crate = try fake("cat \"$DIR/one.txt\" >&2\nexit 3")
        let task = try XCTUnwrap(controller(crate, seen: Seen()).start(.available(passRun: nil)))
        let ended = await task.value
        guard case .failed(let message) = ended else { return XCTFail("not a failure: \(ended)") }
        XCTAssertTrue(message.contains("status 3"), message)
        XCTAssertTrue(message.contains("step 1 of 12, preflight"), message)
    }

    func testASecondClickDuringARunStartsNothing() async throws {
        let crate = try fake(
            """
            touch "$DIR/started"
            while [ ! -f "$DIR/go" ]; do sleep 0.05; done
            cat '\(Fixtures.url("sync_land_nothing").path)'
            """)
        let sync = controller(crate, seen: Seen())
        let first = try XCTUnwrap(sync.start(.available(passRun: nil)))
        XCTAssertTrue(waitFor("started"))
        XCTAssertNil(sync.start(.available(passRun: nil)), "a second pass started")
        XCTAssertEqual(sync.passesStarted, 1)
        FileManager.default.createFile(atPath: path("go"), contents: nil)
        let ended = await first.value
        XCTAssertEqual(ended, .nothingToLand(step: "missing"))
    }

    func testAnUnavailableSyncStartsNothing() throws {
        let crate = try fake("touch \"$DIR/ran\"")
        let sync = controller(crate, seen: Seen())
        XCTAssertNil(sync.start(.unavailable("a gate is waiting")))
        XCTAssertEqual(sync.passesStarted, 0)
        XCTAssertFalse(FileManager.default.fileExists(atPath: path("ran")))
    }

    func testAPassRunsInItsOwnProcessGroupSoQuittingTheAppLeavesItRunning() async throws {
        let crate = try fake(
            """
            echo $$ > "$DIR/pid"
            ps -o pgid= -p $$ | tr -d ' ' > "$DIR/pgid"
            while [ ! -f "$DIR/go" ]; do sleep 0.05; done
            cat '\(Fixtures.url("sync_land_nothing").path)'
            """)
        let sync = controller(crate, seen: Seen())
        let task = try XCTUnwrap(sync.start(.available(passRun: nil)))
        XCTAssertTrue(waitFor("pgid"))
        usleep(100_000)
        let pid = try XCTUnwrap(pid_t(String(contentsOfFile: path("pid"), encoding: .utf8)
            .trimmingCharacters(in: .whitespacesAndNewlines)))
        let pgid = try XCTUnwrap(pid_t(String(contentsOfFile: path("pgid"), encoding: .utf8)
            .trimmingCharacters(in: .whitespacesAndNewlines)))
        XCTAssertEqual(pgid, pid, "the pass does not lead a process group of its own")
        XCTAssertNotEqual(pgid, getpgrp(), "the pass is in the app's process group")
        XCTAssertEqual(kill(pid, 0), 0, "the pass is not running")
        FileManager.default.createFile(atPath: path("go"), contents: nil)
        _ = await task.value
    }

    // MARK: the endings

    func testEachEndingEnvelopeMapsToItsMessage() throws {
        guard case .atGate("intake.land.native", "land-run", "none"?, _, nil) = try ending("sync_land_gate") else {
            return XCTFail("the landing gate was not read")
        }
        let acknowledgment = try ending("sync_land_acknowledgment")
        guard case .atAcknowledgment(let summary, let ackSteps, let passRun) = acknowledgment else {
            return XCTFail("the acknowledgment was not read")
        }
        XCTAssertTrue(summary.contains("backup acknowledgment"), summary)
        XCTAssertFalse(ackSteps.isEmpty)
        XCTAssertTrue(acknowledgment.lines.contains { $0.text == ackSteps[0] }, "its steps are not shown")
        XCTAssertNotNil(passRun)
        XCTAssertEqual(acknowledgment.passToContinue, passRun)
        XCTAssertEqual(try ending("sync_land_nothing"), .nothingToLand(step: "missing"))
        XCTAssertEqual(
            try ending("sync_land_open_passes"), .openPasses(["run-fixture-one", "run-fixture-two"]))
        let refusal = try ending("sync_land_refused")
        XCTAssertNil(refusal.passToContinue, "a refusal before the chain left a pass")
        guard case .refused(let message, let steps, let status, nil, "rekordbox-running") = refusal else {
            return XCTFail("the refusal was not read")
        }
        XCTAssertTrue(message.contains("rekordbox is running"), message)
        XCTAssertFalse(steps.isEmpty)
        XCTAssertEqual(status, 21)

        let texts = try [
            "sync_land_gate", "sync_land_acknowledgment", "sync_land_nothing",
            "sync_land_open_passes", "sync_land_refused",
        ].map { try ending($0).lines.first?.text ?? "" }
        XCTAssertEqual(texts, [
            "Sync stopped at the landing gate",
            "Sync stopped at the backup acknowledgment",
            "Sync found nothing to land",
            "Sync stopped: several earlier passes are open",
            "Sync was refused (exit 21): " + message,
        ])
    }

    func testTheRehearsalsVerdictIsNamedWhenTheSummaryCarriesOne() throws {
        // As the real verb records it (U964): none, since the fakes land on the xml bridge.
        let recorded = try ending("sync_land_gate")
        XCTAssertTrue(recorded.lines.contains { $0.text == "the rehearsal's verdict: none" })
        let ended = SyncEnding(CrateRunner.read(
            try gateFixture { $0["rehearsal"] = ["verdict": "matched"] }, status: 12, stderr: ""))
        guard case .atGate(_, _, "matched"?, _, _) = ended else { return XCTFail("\(ended)") }
        XCTAssertTrue(ended.lines.contains { $0.text == "the rehearsal's verdict: matched" })
    }

    /// The gate fixture with its summary changed by `change`.
    private func gateFixture(_ change: (inout [String: Any]) -> Void) throws -> Data {
        var document = try XCTUnwrap(
            JSONSerialization.jsonObject(with: Fixtures.data("sync_land_gate")) as? [String: Any])
        var data = try XCTUnwrap(document["data"] as? [String: Any])
        var summary = try XCTUnwrap(data["summary"] as? [String: Any])
        change(&summary)
        data["summary"] = summary
        document["data"] = data
        return try JSONSerialization.data(withJSONObject: document)
    }

    func testAnEarlierStepsGateIsThatStepsWithItsStepsNeverTheLandingGate() throws {
        let bytes = try gateFixture {
            $0["stopped_at"] = "write.cloudsync.unreadable"
            $0["gate_run"] = "restamp-run"
        }
        let ended = SyncEnding(CrateRunner.read(bytes, status: 12, stderr: ""))
        guard case .waiting("write.cloudsync.unreadable"?, _, let steps, let passRun) = ended else {
            return XCTFail("read as \(ended)")
        }
        XCTAssertFalse(steps.isEmpty)
        XCTAssertNotNil(passRun)
        XCTAssertEqual(ended.passToContinue, passRun)
        XCTAssertFalse(ended.lines.contains { $0.text.contains("landing gate") })
    }

    func testThePassAnAcknowledgmentStopLeftIsContinuedByTheNextSync() async throws {
        let ack = try ending("sync_land_acknowledgment")
        let passRun = try XCTUnwrap(ack.passToContinue)
        let crate = try fake(
            """
            printf '%s\n' "$@" >> "$DIR/args.txt"
            if [ -f "$DIR/acked" ]; then cat '\(Fixtures.url("sync_land_nothing").path)'; exit 0; fi
            touch "$DIR/acked"
            cat '\(Fixtures.url("sync_land_acknowledgment").path)'
            exit 12
            """)
        let sync = controller(crate, seen: Seen())
        let firstPass = try XCTUnwrap(sync.start(.available(passRun: nil)))
        let first = await firstPass.value
        XCTAssertEqual(first, ack)
        let secondPass = try XCTUnwrap(sync.start(.available(passRun: nil)))
        _ = await secondPass.value
        let args = try String(contentsOfFile: path("args.txt"), encoding: .utf8)
        XCTAssertTrue(args.hasSuffix("sync\nland\n--pairs\n--pass-run\n\(passRun)\n"), args)
    }

    func testAFailedStepWhoseStepsSayToContinueKeepsItsPass() throws {
        func refusal(_ steps: [String]) throws -> SyncEnding {
            var document = try XCTUnwrap(
                JSONSerialization.jsonObject(with: Fixtures.data("sync_land_refused")) as? [String: Any])
            var cause = try XCTUnwrap(document["cause"] as? [String: Any])
            var remediation = try XCTUnwrap(cause["remediation"] as? [String: Any])
            remediation["steps"] = steps
            cause["remediation"] = remediation
            cause["detail"] = ["sync_land": ["summary": ["pass_run": "pass-1", "stopped_at": "analyze"]]]
            document["cause"] = cause
            let bytes = try JSONSerialization.data(withJSONObject: document)
            return SyncEnding(CrateRunner.read(bytes, status: 31, stderr: ""))
        }
        let continued = try refusal([
            "install the extra",
            "every step before analyze is kept; continue the pass with: crate sync land --pass-run pass-1",
        ])
        XCTAssertEqual(continued.passToContinue, "pass-1")
        XCTAssertNil(try refusal(["install the extra"]).passToContinue)
    }

    func testASuccessfulEnvelopeWithAnotherExitStatusIsNeverASuccess() throws {
        let ended = SyncEnding(CrateRunner.read(try Fixtures.data("sync_land_nothing"), status: 1, stderr: ""))
        guard case .failed = ended else { return XCTFail("read as a success: \(ended)") }
    }

    // MARK: the call and the glance

    func testPassRunIsPassedWhenTheNightRecordWaitsAtTheAcknowledgment() {
        // U1089. Every pass plans the paired playlists last and answers none of their gates.
        XCTAssertEqual(SyncCall.call(passRun: nil).arguments, ["--progress", "json", "sync", "land", "--pairs"])
        XCTAssertEqual(
            CrateRunner.arguments(for: SyncCall.call(passRun: "pass-1")),
            ["--output", "json", "--progress", "json", "sync", "land", "--pairs", "--pass-run", "pass-1"])
        let waiting = NightPass(
            outcome: "waiting-at-acknowledgment", line: "", gateRun: nil, passRun: "pass-1", staging: nil)
        XCTAssertEqual(SyncAvailability.passToContinue(.value(waiting)), "pass-1")
        let nothing = NightPass(outcome: "nothing-new", line: "", gateRun: nil, passRun: "pass-1", staging: nil)
        XCTAssertNil(SyncAvailability.passToContinue(.value(nothing)))
        XCTAssertNil(SyncAvailability.passToContinue(nil))
    }

    func testSyncIsAvailableOnTheQuietGlance() throws {
        XCTAssertEqual(SyncAvailability.of(try glance("status_ok")), .available(passRun: nil))
    }

    func testSyncIsUnavailableForEachBlockingGlanceStateWithItsReason() throws {
        XCTAssertEqual(
            SyncAvailability.of(.initial).reason, "Sync waits until crate status has been read")
        let reasons = try ["status_running", "status_gate", "status_backup_due", "status_fail"]
            .map { try XCTUnwrap(SyncAvailability.of(try glance($0)).reason, $0) }
        XCTAssertTrue(reasons[0].hasPrefix("Sync waits: a job is running"), reasons[0])
        XCTAssertEqual(reasons[1], "Sync waits: Landing approval is waiting; opening or dismissing it frees Sync")
        // No job's verb or id in the reason; the Jobs section keeps them under Details (U1083).
        XCTAssertEqual(reasons[0], "Sync waits: a job is running; it may start once the job ends")
        XCTAssertTrue(reasons[2].hasPrefix("Sync waits: whether rekordbox is open"), reasons[2])
        XCTAssertTrue(reasons[3].hasPrefix("Sync waits:"), reasons[3])

        // Each blocking state alone, on the quiet glance.
        let ok = try glance("status_ok").current!.glance
        func alone(_ change: (inout GlanceParts) -> Void) -> String? {
            var parts = GlanceParts(ok)
            change(&parts)
            let state = StatusState.initial.recording(.reading(parts.glance), at: Date())
            return SyncAvailability.of(state).reason
        }
        XCTAssertEqual(alone { $0.rekordbox = .value(.open) }, "Sync waits: rekordbox is open; quit it first")
        XCTAssertNotNil(alone { $0.rekordbox = .value(.unknown) })
        XCTAssertNotNil(alone { $0.jobsRunning = .value([RunningJob(jobId: "j", verb: "v", state: "running")]) })
        XCTAssertNotNil(alone { $0.gates = .unreadable("damaged") })
        let stale = BackupPortion(state: .known, ageSeconds: backupDueSeconds, completedAt: nil)
        XCTAssertEqual(
            alone { $0.backup = .value(BackupAges(files: stale, database: stale)) },
            "Sync waits: a backup is due (files); run one first")
        let fresh = BackupPortion(state: .known, ageSeconds: backupDueSeconds - 1, completedAt: nil)
        XCTAssertNil(alone { $0.backup = .value(BackupAges(files: fresh, database: fresh)) })
    }

    // MARK: the progress reader

    func testAnUnparseableLineIsSkippedAndCountedNeverShownAsProgress() {
        var progress = SyncProgress()
        progress.read("{\"schema\":\"progress/1\",\"kind\":\"step\",\"index\":2,\"of\":11,\"name\":\"sync\"}")
        progress.read("Traceback (most recent call last):")
        progress.read("{\"schema\":\"progress/2\",\"kind\":\"step\",\"index\":9,\"of\":11,\"name\":\"x\"}")
        progress.read("")
        XCTAssertEqual(progress.step?.index, 2)
        XCTAssertEqual(progress.skipped, 2)
        XCTAssertEqual(progress.lines.map(\.text), [
            "step 2 of 11, sync", "2 line(s) of crate's progress could not be read",
        ])
    }
}

/// Every phase a controller reported, in order.
private final class Seen: @unchecked Sendable {
    private let lock = NSLock()
    private var phases: [SyncPhase] = []

    func add(_ phase: SyncPhase) {
        lock.lock()
        phases.append(phase)
        lock.unlock()
    }

    var progress: [SyncProgress] {
        lock.lock()
        defer { lock.unlock() }
        return phases.compactMap { if case .running(let read) = $0 { return read } else { return nil } }
    }
}

/// A glance's parts, to change one and build it again.
private struct GlanceParts {
    var backup: Readable<BackupAges>
    var rekordbox: Readable<RekordboxState>
    var jobsRunning: Readable<[RunningJob]>
    var gates: Readable<[GateItem]>
    let base: Glance

    init(_ glance: Glance) {
        base = glance
        backup = glance.backup
        rekordbox = glance.rekordbox
        jobsRunning = glance.jobsRunning
        gates = glance.gates
    }

    var glance: Glance {
        Glance(
            version: base.version, attention: base.attention, backup: backup, rekordbox: rekordbox,
            jobsRunning: jobsRunning, gates: gates, night: base.night, swipe: base.swipe,
            otherUnreadable: base.otherUnreadable)
    }
}
